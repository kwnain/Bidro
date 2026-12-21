"""Short "Check first" and "Our note" lines for each matched tender.

Uses the Claude API only when ANTHROPIC_API_KEY and NOTES_MODEL are set and this
month's spend is under NOTES_MONTHLY_CAP_USD. Otherwise it writes plain lines from
the tender's own fields, so the morning email never waits on the API.
"""
import json
import os
import re
import urllib.request
from datetime import date, datetime

API_URL = "https://api.anthropic.com/v1/messages"
# Rough cost guard: about 600 tokens in and 120 out per note. On Claude Haiku 5.5
# ($0.10 in / $0.50 out per million) that is about $0.00012; counted high on purpose.
EST_COST_PER_NOTE_USD = 0.0005


def plain_note(t, lang="en"):
    closes = t.get("closes_at")
    when = None
    if closes:
        d = datetime.fromisoformat(closes)
        when = f"{d.strftime('%b')} {d.day}"  # "%-d" is not supported on Windows
    if lang == "fr":
        check = "Lisez l'avis officiel pour les exigences obligatoires et les addendas."
        if t.get("addenda_count"):
            check = f"{t['addenda_count']} addenda publié(s) : lisez-les avant de chiffrer."
        note = "Vérifiez la portée et l'échéance" + (f" ({when})" if when else "") + " avant de décider."
        return check, note
    check = "Read the official posting for mandatory items and any addenda."
    if t.get("addenda_count"):
        check = f"{t['addenda_count']} addendum(s) posted, so read them before pricing."
    note = "Check the scope and the deadline" + (f" ({when})" if when else "") + " before you decide."
    return check, note


def _month():
    return date.today().strftime("%Y-%m")


def _spent(con):
    row = con.execute("select usd from notes_spend where month=?", (_month(),)).fetchone()
    return row["usd"] if row else 0.0


def _add_spend(con, usd):
    con.execute(
        "insert into notes_spend (month, usd) values (?, ?) on conflict(month) do update set usd = usd + excluded.usd",
        (_month(), usd),
    )
    con.commit()


MAX_WORDS = 20      # asked for in the prompt
HARD_MAX_WORDS = 24  # past this, ask once more; still too long means the plain lines are used


def tidy(line, lang="en"):
    """Clean one note line: no dashes (house style), capital first letter, French "ce" before a vowel."""
    line = line.strip().replace(" \u2014 ", ", ").replace("\u2014", ", ").replace("\u2013", "-")
    if lang == "fr":
        line = re.sub(r"\b([Cc])e (?=[aeiouyàâéèêëîïôûhAEIOUYÀÂÉÈÊËÎÏÔÛH])", r"\1et ", line)
    return line[:1].upper() + line[1:]


def _prompt(t, lang, retry=False):
    fr = lang == "fr"
    return (
        "You write two short lines for a small contractor about a public tender.\n"
        + ("Line 1 starts with 'À vérifier :'" if fr else "Line 1 starts with 'Check first:'")
        + " and names the one thing to check before bidding, such as a mandatory site visit, a licence, "
        "a bond, a security clearance, a pre-qualification or an amended deadline, when the tender says so.\n"
        + ("Line 2 starts with 'Notre avis :'" if fr else "Line 2 starts with 'Our note:'")
        + " and says in plain words whether it looks worth a look, and why.\n"
        f"Each line is one sentence of {MAX_WORDS} words or fewer. No prices, no promises, no dashes, "
        "nothing the tender text does not support.\n"
        + ("Write in correct Canadian French: for example 'cet appel d'offres', never 'ce appel'.\n" if fr else "")
        + (f"Your last answer was too long. Keep each line under {MAX_WORDS} words.\n" if retry else "")
        + "\nTender:\n" + json.dumps({k: t.get(k) for k in ("title", "buyer", "description", "closes_at", "addenda_count", "unspsc_text")}, ensure_ascii=False)
    )


def _ask(prompt, key, model):
    # Thinking is on by default on Claude Haiku 5.5 and would use up max_tokens on a two-line job,
    # so turn it off (allowed at the default "medium" effort).
    body = json.dumps({"model": model, "max_tokens": 200, "thinking": {"type": "disabled"},
                       "messages": [{"role": "user", "content": prompt}]}).encode()
    req = urllib.request.Request(API_URL, data=body, headers={
        "x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read())
    if data.get("stop_reason") == "refusal":
        raise ValueError("model declined")
    # Read the text block by type: the reply can hold other blocks first.
    text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    lines = [l.split(":", 1)[1].strip() for l in text.splitlines() if ":" in l]
    if len(lines) < 2:
        raise ValueError("unexpected note format")
    return lines[0], lines[1]


def ai_note(t, lang, key, model):
    """Two tidy lines, each at most HARD_MAX_WORDS words. Asks once more if too long, else raises."""
    for retry in (False, True):
        lines = tuple(tidy(l, lang) for l in _ask(_prompt(t, lang, retry), key, model))
        if all(len(l.split()) <= HARD_MAX_WORDS for l in lines):
            return lines
    raise ValueError("note too long")


def note_for(con, t, lang="en"):
    key, model = os.environ.get("ANTHROPIC_API_KEY"), os.environ.get("NOTES_MODEL")
    cap = float(os.environ.get("NOTES_MONTHLY_CAP_USD") or 0)
    if key and model and cap and _spent(con) + EST_COST_PER_NOTE_USD <= cap:
        try:
            result = ai_note(t, lang, key, model)
            _add_spend(con, EST_COST_PER_NOTE_USD)
            return result
        except Exception:
            pass
    return plain_note(t, lang)
