"""Build and send the morning alert email.

Safety rule from CLAUDE.md: until phase 5, email goes only to TEST_EMAIL.
`can_send_to` is the single gate every send passes through, and it is tested.
"""
import html
import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

from . import awards, db, matcher, notes

RED, INK, GREY, LINE = "#C8102E", "#111111", "#5A5A5A", "#E4E4E4"
PALE, BG = "#F4F4F2", "#EDEDEA"

TEXT = {
    "en": {
        "hello": "Good morning{name}. {n} tenders fit your work today.",
        "hello_one": "Good morning{name}. 1 tender fits your work today.",
        "matched": "Matched to {trades} in {area}.",
        "your_trades": "your trades",
        "days_left": "{d} days left",
        "addenda": "{n} addendum posted",
        "past_head": "Similar jobs went for {lo} to {hi}",
        "past_detail": "{n} similar federal jobs{where}, {years}, {bidders} bidders each.",
        "past_detail_nobids": "{n} similar federal jobs{where}, {years}.",
        "won_same": "The same company won {c} of {n}.",
        "won_diff": "{c} different winners, so it's open.",
        "where_in": " in {p}",
        "where_ca": " across Canada",
        "call_head": "Not sure if one is worth bidding?",
        "call_body": "Book a free 15-minute bid-or-skip call. If you want help with the bid, you get one fixed price before any work starts.",
        "book_cta": "Book a call",
        "fine": "Summaries are our own words. Always check the official posting and its addenda. Past results are what buyers published, not advice on what to charge.",
        "subject": "{n} tenders for {biz} today",
        "subject_one": "1 tender for {biz} today",
        "preview": "{buyer} wants {title}, closes {date}.",
        "top": "Good morning. {n} new tenders fit {trades} in {area} today.",
        "top_one": "Good morning. 1 new tender fits {trades} in {area} today.",
        "soon": "Closing soon or updated",
        "new": "New since our last email",
        "closes": "Closes",
        "site": "Site meeting",
        "none": "None",
        "check": "Check first",
        "past": "Past results",
        "no_past": "No published results for similar work yet.",
        "ours": "Our note",
        "open": "Open official posting",
        "help": "I want bid help",
        "notme": "Not for me",
        "book": "Want help with one of these? Book a free 15-minute call.",
        "change": "Change what I get",
        "unsub": "Unsubscribe",
        "why": "You get this because you signed up at bidro.ca.",
        "credit": "Contains information licensed under the Open Government Licence - Canada.",
        "credit_more": {
            "toronto_bids": "Contains information licensed under the Open Government Licence - Toronto.",
            "seao": "Quebec tenders: SEAO open data on Données Québec, licence CC BY 4.0 (creativecommons.org/licenses/by/4.0), sorted and shortened by Bidro."},
        "in_french": "Posting in French",
        "toronto_find": "On the city's page, search for {ref}",
        "ref_head": "Know another contractor who'd want these?",
        "ref_body": "Send them your link. It's free for them too:",
        "date_fmt": "%b %-d",
        "all_canada": "Canada",
        "w_subject": "Welcome to Bidro: {n} open tenders for {biz}",
        "w_subject_one": "Welcome to Bidro: 1 open tender for {biz}",
        "w_subject_none": "Welcome to Bidro, {biz}",
        "w_hello": "Welcome{name}. {n} open tenders fit your work right now.",
        "w_hello_one": "Welcome{name}. 1 open tender fits your work right now.",
        "w_hello_none": "Welcome{name}. Nothing open fits your work today.",
        "w_next": "From now on, new matches arrive every Monday and Thursday by 6 a.m., only when something new fits.",
        "w_new": "Open now",
    },
    "fr": {
        "hello": "Bonjour{name}. {n} appels d'offres correspondent à votre travail aujourd'hui.",
        "hello_one": "Bonjour{name}. 1 appel d'offres correspond à votre travail aujourd'hui.",
        "matched": "Sélection : {trades}, {area}.",
        "your_trades": "vos métiers",
        "days_left": "{d} jours restants",
        "addenda": "{n} addenda publié",
        "past_head": "Travaux semblables : de {lo} à {hi}",
        "past_detail": "{n} contrats fédéraux semblables{where}, {years}, {bidders} soumissionnaires chacun.",
        "past_detail_nobids": "{n} contrats fédéraux semblables{where}, {years}.",
        "won_same": "La même entreprise a gagné {c} fois sur {n}.",
        "won_diff": "{c} gagnants différents : rien n'est joué.",
        "where_in": " en {p}",
        "where_ca": " au Canada",
        "call_head": "Vous hésitez à soumissionner?",
        "call_body": "Réservez un appel gratuit de 15 minutes pour décider. Si vous voulez de l'aide, vous recevez un prix fixe avant le début du travail.",
        "book_cta": "Réserver un appel",
        "fine": "Les résumés sont rédigés par nous. Vérifiez toujours l'avis officiel et ses addendas. Les résultats passés sont ceux publiés par les acheteurs, pas un conseil de prix.",
        "subject": "{n} appels d'offres pour {biz} aujourd'hui",
        "subject_one": "1 appel d'offres pour {biz} aujourd'hui",
        "preview": "{buyer} cherche {title}, fermeture le {date}.",
        "top": "Bonjour. {n} nouveaux appels d'offres correspondent à {trades} dans {area} aujourd'hui.",
        "top_one": "Bonjour. 1 nouvel appel d'offres correspond à {trades} dans {area} aujourd'hui.",
        "soon": "Fermeture prochaine ou mise à jour",
        "new": "Nouveaux depuis notre dernier envoi",
        "closes": "Fermeture le",
        "site": "Visite des lieux",
        "none": "Aucune",
        "check": "À vérifier",
        "past": "Résultats passés",
        "no_past": "Aucun résultat publié pour des travaux semblables.",
        "ours": "Notre avis",
        "open": "Ouvrir l'avis officiel",
        "help": "Je veux de l'aide",
        "notme": "Pas pour moi",
        "book": "Besoin d'aide pour l'un d'eux? Réservez un appel gratuit de 15 minutes.",
        "change": "Modifier ce que je reçois",
        "unsub": "Se désabonner",
        "why": "Vous recevez ce courriel parce que vous vous êtes inscrit sur bidro.ca.",
        "credit": "Contient des renseignements autorisés sous la Licence du gouvernement ouvert - Canada.",
        "credit_more": {
            "toronto_bids": "Contient des renseignements visés par la Licence du gouvernement ouvert - Toronto.",
            "seao": "Appels d'offres du Québec : SEAO, données ouvertes sur Données Québec, licence CC BY 4.0 (creativecommons.org/licenses/by/4.0), triés et abrégés par Bidro."},
        "in_english": "Avis en anglais",
        "toronto_find": "Sur la page de la Ville, cherchez {ref}",
        "ref_head": "Vous connaissez un autre entrepreneur que ça intéresserait?",
        "ref_body": "Envoyez-lui votre lien. C'est gratuit pour lui aussi :",
        "date_fmt": "%Y-%m-%d",
        "all_canada": "Canada",
        "w_subject": "Bienvenue chez Bidro : {n} appels d'offres ouverts pour {biz}",
        "w_subject_one": "Bienvenue chez Bidro : 1 appel d'offres ouvert pour {biz}",
        "w_subject_none": "Bienvenue chez Bidro, {biz}",
        "w_hello": "Bienvenue{name}. {n} appels d'offres ouverts correspondent à votre travail en ce moment.",
        "w_hello_one": "Bienvenue{name}. 1 appel d'offres ouvert correspond à votre travail en ce moment.",
        "w_hello_none": "Bienvenue{name}. Aucun appel d'offres ouvert ne correspond à votre travail aujourd'hui.",
        "w_next": "Dorénavant, les nouveaux appels d'offres arrivent chaque lundi et jeudi avant 6 h, seulement quand il y a du nouveau pour vous.",
        "w_new": "Ouverts en ce moment",
    },
}

PROVINCE_NAMES = {
    "en": {"NL": "Newfoundland and Labrador", "PE": "PEI", "NS": "Nova Scotia", "NB": "New Brunswick",
           "QC": "Quebec", "ON": "Ontario", "MB": "Manitoba", "SK": "Saskatchewan", "AB": "Alberta",
           "BC": "BC", "YT": "Yukon", "NT": "the NWT", "NU": "Nunavut"},
    "fr": {"NL": "Terre-Neuve-et-Labrador", "PE": "Î.-P.-É.", "NS": "Nouvelle-Écosse", "NB": "Nouveau-Brunswick",
           "QC": "Québec", "ON": "Ontario", "MB": "Manitoba", "SK": "Saskatchewan", "AB": "Alberta",
           "BC": "C.-B.", "YT": "Yukon", "NT": "T.N.-O.", "NU": "Nunavut"},
}

FR_MONTHS = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]


def fmt_date(iso, lang, today=None):
    """Jan 8 / 8 janv., with the year when it isn't this year: Jan 8, 2027 / 8 janv. 2027."""
    if not iso:
        return "?"
    d = datetime.fromisoformat(iso)
    far = d.year != (today or date.today()).year
    if lang == "fr":
        return f"{d.day} {FR_MONTHS[d.month - 1]}" + (f" {d.year}" if far else "")
    return f"{d.strftime('%b')} {d.day}" + (f", {d.year}" if far else "")  # "%-d" is not supported on Windows


def fmt_datetime(iso, lang, today=None):
    """Closing date with weekday and time: Fri Jan 8, 2 PM / ven. 8 janv., 14 h (and the year, as in fmt_date)."""
    if not iso:
        return "?"
    d = datetime.fromisoformat(iso)
    timed = len(iso) > 10  # Toronto gives the day only; never invent an hour
    if lang == "fr":
        days = ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."]
        t = f"{d.hour} h" + (f" {d.minute:02d}" if d.minute else "")
        return f"{days[d.weekday()]} {fmt_date(iso, lang, today)}" + (f", {t}" if timed else "")
    h = d.hour % 12 or 12
    t = f"{h}" + (f":{d.minute:02d}" if d.minute else "") + (" AM" if d.hour < 12 else " PM")
    return d.strftime("%a ") + fmt_date(iso, lang, today) + (", " + t if timed else "")


def can_send_to(address, phase5_ready=None):
    """True only when sending is switched on and the address is allowed.

    Before phase 5 (BIDRO_PHASE5 not 'true'), only TEST_EMAIL is allowed, whatever
    ALLOWED_RECIPIENTS says.
    """
    if os.environ.get("SENDING_ENABLED", "false").lower() != "true":
        return False
    addr = (address or "").strip().lower()
    test = (os.environ.get("TEST_EMAIL") or "").strip().lower()
    if phase5_ready is None:
        phase5_ready = os.environ.get("BIDRO_PHASE5", "false").lower() == "true"
    if not phase5_ready:
        return bool(test) and addr == test
    allowed = {a.strip().lower() for a in (os.environ.get("ALLOWED_RECIPIENTS") or "").split(",") if a.strip()}
    return addr == test or not allowed or addr in allowed


def _money(v, lang="en"):
    """Dollar figure in thousands -> $38k / $1.2M (fr: 38 k$ / 1,2 M$)."""
    if v >= 1000:
        m = f"{v / 1000:.2f}".rstrip("0").rstrip(".")
        return f"{m.replace('.', ',')} M$" if lang == "fr" else f"${m}M"
    return f"{v:g} k$" if lang == "fr" else f"${v:g}k"


def _button(label, url, kind="plain"):
    styles = {
        "primary": f"background:{RED};color:#ffffff;border:2px solid {RED}",
        "plain": f"background:#ffffff;color:{INK};border:2px solid {INK}",
    }
    return (f'<a href="{html.escape(url)}" style="display:inline-block;padding:11px 16px;margin:0 8px 8px 0;'
            f'{styles[kind]};font:700 14px Arial,Helvetica,sans-serif;text-decoration:none;border-radius:4px">'
            f'{html.escape(label)}</a>')


def _pill(text, tone="grey"):
    colors = {"good": ("#1F6B3A", "#E6F2EA"), "warn": ("#8A4B00", "#FCF0E0"),
              "stop": (RED, "#FBE8EB"), "grey": (GREY, "#F1F1EF")}
    fg, bg = colors.get(tone, colors["grey"])
    return (f'<span style="display:inline-block;margin:0 6px 6px 0;padding:4px 10px;border-radius:99px;'
            f'background:{bg};color:{fg};font:700 12px Arial,Helvetica,sans-serif">{html.escape(text)}</span>')


def past_detail(p, s, lang):
    w = p.get("where")
    where = s["where_ca"] if w == "CA" else (s["where_in"].format(p=PROVINCE_NAMES[lang].get(w, w)) if w else "")
    key = "past_detail" if p.get("bidders") else "past_detail_nobids"
    fix = (lambda v: (v or "").replace(" to ", " à ")) if lang == "fr" else (lambda v: v)
    return s[key].format(n=p["n"], years=fix(p["years"]), bidders=fix(p.get("bidders")), where=where)


def won_line(p, s):
    if p.get("won"):
        return p["won"]
    k = p.get("won_kind")
    if not k:
        return ""
    kind, c, n = k
    return s["won_same"].format(c=c, n=n) if kind == "same" else s["won_diff"].format(c=c)


def _past_block(p, s, lang):
    """Past results box with a price-range bar. p = dict(n, years, bidders, lo, hi, min, max, won), money in $k."""
    box = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
           f'style="background:{PALE};border-radius:6px;margin:4px 0 14px"><tr><td style="padding:14px 16px">')
    if not p:
        return box + (f'<div style="font:13px/1.5 Arial,Helvetica,sans-serif;color:{GREY}">{s["no_past"]}</div>'
                      '</td></tr></table>')
    span = max(p["max"] - p["min"], 1)
    left = round((p["lo"] - p["min"]) / span * 100)
    mid = max(round((p["hi"] - p["lo"]) / span * 100), 2)
    right = max(100 - left - mid, 0)
    head = s["past_head"].format(lo=_money(p["lo"], lang), hi=_money(p["hi"], lang))
    detail = past_detail(p, s, lang)
    bar = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin:12px 0 6px;'
           f'border-collapse:separate"><tr>'
           + (f'<td width="{left}%" style="height:10px;background:{LINE};border-radius:99px 0 0 99px;font-size:0;line-height:0">&nbsp;</td>' if left else "")
           + f'<td width="{mid}%" style="height:10px;background:{RED};font-size:0;line-height:0;'
           + ('border-radius:99px 0 0 99px;' if not left else '') + ('border-radius:0 99px 99px 0;' if not right else '')
           + '">&nbsp;</td>'
           + (f'<td width="{right}%" style="height:10px;background:{LINE};border-radius:0 99px 99px 0;font-size:0;line-height:0">&nbsp;</td>' if right else "")
           + '</tr></table>')
    scale = (f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr>'
             f'<td style="font:12px Arial,Helvetica,sans-serif;color:{GREY}">{_money(p["min"], lang)}</td>'
             f'<td align="right" style="font:12px Arial,Helvetica,sans-serif;color:{GREY}">{_money(p["max"], lang)}</td>'
             f'</tr></table>')
    won_txt = won_line(p, s)
    won = f'<div style="font:13px/1.5 Arial,Helvetica,sans-serif;color:{INK};margin-top:8px">{html.escape(won_txt)}</div>' if won_txt else ""
    return (box
            + f'<div style="font:700 11px Arial,Helvetica,sans-serif;letter-spacing:.08em;text-transform:uppercase;color:{GREY}">{s["past"]}</div>'
            + f'<div style="font:700 17px Arial,Helvetica,sans-serif;color:{INK};margin-top:4px">{html.escape(head)}</div>'
            + f'<div style="font:13px/1.5 Arial,Helvetica,sans-serif;color:{GREY};margin-top:2px">{html.escape(detail)}</div>'
            + bar + scale + won + '</td></tr></table>')


def build_alert(business, prefs, matches, lang="en", site_url="http://localhost:4321",
                mailing_address="", booking_url="", note_fn=None, today=None, greeting_name="", kind="alert"):
    """The alert email, or with kind="welcome" the first email after signup: same layout,
    showing the tenders open right now and saying when the next ones come."""
    lang = lang if lang in TEXT else "en"
    s = dict(TEXT[lang])
    if kind == "welcome":
        s.update(subject=s["w_subject"], subject_one=s["w_subject_one"], hello=s["w_hello"],
                 hello_one=s["w_hello_one"], new=s["w_new"],
                 matched=s["matched"] + " " + s["w_next"])
        if not matches:
            s.update(subject=s["w_subject_none"], hello=s["w_hello_none"])
    trades = matcher.load_trades()
    trade_names = ", ".join(trades[t]["name"][lang].lower()
                            for t in prefs.get("trades", []) if t in trades) or s["your_trades"]
    area = ", ".join(prefs.get("provinces") or []) or s["all_canada"]
    n = len(matches)
    subject = (s["subject_one"] if n == 1 else s["subject"]).format(n=n, biz=business["business_name"])
    hello = (s["hello_one"] if n == 1 else s["hello"]).format(
        n=n, name=(f", {greeting_name}" if greeting_name else ""))
    today = today or date.today()
    first = matches[0]["tender"] if matches else None
    preview = s["preview"].format(buyer=first["buyer"], title=first["title"][:60],
                                  date=fmt_date(first.get("closes_at"), lang, today)) if first else ""

    groups = [(s["soon"], [m for m in matches if m["section"] in ("closing_soon", "updated")]),
              (s["new"], [m for m in matches if m["section"] == "new"])]
    parts_html, parts_text = [], [hello, s["matched"].format(trades=trade_names, area=area), ""]
    for title, items in groups:
        if not items:
            continue
        parts_html.append(
            f'<tr><td style="padding:26px 28px 0"><div style="font:700 12px Arial,Helvetica,sans-serif;letter-spacing:.1em;'
            f'text-transform:uppercase;color:{RED};border-bottom:2px solid {INK};padding-bottom:8px">{html.escape(title)}</div></td></tr>')
        parts_text.append(title.upper())
        for i, m in enumerate(items):
            t = m["tender"]
            check, ours = (note_fn or (lambda x, y: notes.plain_note(x, y, today)))(t, lang)
            token = m.get("action_token", "")
            closes = fmt_datetime(t.get("closes_at"), lang, today)
            days = (datetime.fromisoformat(t["closes_at"]).date() - today).days if t.get("closes_at") else None
            left_txt = (s["days_left"].format(d=days) if days is not None and days >= 0 else "")
            urgent = days is not None and days <= 7
            who = " · ".join(x for x in [t["buyer"], t.get("reference") or t.get("solicitation_number")] if x)
            summary = (t.get("description") or "")[:240]
            tips = list(t.get("flags", []))
            if lang == "en" and t.get("language") == "fr":
                tips.append((s["in_french"], "warn"))
            if lang == "fr" and t.get("source_id") == "toronto_bids":
                tips.append((s["in_english"], "warn"))
            if t.get("source_id") == "toronto_bids":  # the city's open data has no link per job
                tips.append((s["toronto_find"].format(ref=t["source_ref"]), "grey"))
            flags = "".join(_pill(f[0], f[1]) for f in tips)
            if t.get("addenda_count"):
                flags += _pill(s["addenda"].format(n=t["addenda_count"]), "warn")
            border = f"border-top:1px solid {LINE};" if i else ""
            parts_html.append(
                f'<tr><td style="padding:20px 28px 6px;{border}">'
                f'<div style="font:700 19px/1.3 Arial,Helvetica,sans-serif;color:{INK}">{html.escape(t["title"])}</div>'
                f'<div style="font:13px Arial,Helvetica,sans-serif;color:{GREY};margin:4px 0 12px">{html.escape(who)}</div>'
                f'<table role="presentation" cellpadding="0" cellspacing="0" style="margin-bottom:12px"><tr>'
                f'<td style="font:13px Arial,Helvetica,sans-serif;color:{GREY};padding-right:18px">{s["closes"]}<br>'
                f'<span style="font:700 16px Arial,Helvetica,sans-serif;color:{RED if urgent else INK}">{html.escape(closes)}</span></td>'
                + (f'<td style="font:13px Arial,Helvetica,sans-serif;color:{GREY}">&nbsp;<br>'
                   f'<span style="font:700 14px Arial,Helvetica,sans-serif;color:{RED if urgent else GREY}">{html.escape(left_txt)}</span></td>' if left_txt else "")
                + '</tr></table>'
                f'<div style="font:15px/1.5 Arial,Helvetica,sans-serif;color:{INK};margin-bottom:10px">{html.escape(summary)}</div>'
                + (f'<div style="margin-bottom:6px">{flags}</div>' if flags else "")
                + f'<div style="font:15px/1.5 Arial,Helvetica,sans-serif;color:{INK};border-left:3px solid {RED};'
                  f'padding-left:12px;margin:6px 0 14px">{html.escape(ours)}</div>'
                + _past_block(t.get("past"), s, lang)
                + '<div>'
                + _button(s["help"], f"{site_url}/a/{token}/help", "primary")
                + _button(s["open"], t["posting_url"])
                + f'<a href="{html.escape(site_url)}/a/{token}/not-for-me" style="display:inline-block;padding:11px 4px;'
                  f'font:14px Arial,Helvetica,sans-serif;color:{GREY}">{html.escape(s["notme"])}</a>'
                + f'</div><div style="font:12px/1.5 Arial,Helvetica,sans-serif;color:{GREY};margin:2px 0 12px">'
                  f'{s["check"]}: {html.escape(check)}</div></td></tr>')
            past = t.get("past")
            past_txt = (s["past_head"].format(lo=_money(past["lo"], lang), hi=_money(past["hi"], lang)) + ". "
                        + past_detail(past, s, lang) + (" " + won_line(past, s) if won_line(past, s) else "")) if past else s["no_past"]
            parts_text += [t["title"], who, f'{s["closes"]} {closes} {left_txt}'.strip(), summary, *(f[0] for f in tips), ours,
                           f'{s["past"]}: {past_txt}', f'{s["check"]}: {check}',
                           f'{s["help"]}: {site_url}/a/{token}/help', f'{s["open"]}: {t["posting_url"]}',
                           f'{s["notme"]}: {site_url}/a/{token}/not-for-me', ""]

    used = {m["tender"].get("source_id") for m in matches}
    credit = " ".join([s["credit"], *(line for src, line in s["credit_more"].items() if src in used)])
    unsub = f'{site_url}/u/{business["unsubscribe_token"]}'
    # No settings page yet: the link opens an email to us (it reaches Mohammed's inbox).
    subj = ("Modifier mes appels d'offres" if lang == "fr" else "Change my matches") + " (" + str(business.get("business_name", ""))[:60] + ")"
    change = "mailto:hello@bidro.ca?subject=" + urllib.parse.quote(subj)
    book_link = (f'<a href="{html.escape(booking_url)}" style="color:{RED};font-weight:700">{s["book_cta"]}</a>'
                 if booking_url else f'<b style="color:{RED}">{s["book_cta"]}</b>')
    call = (f'<tr><td style="padding:10px 28px 24px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0" '
            f'style="background:{PALE};border-left:5px solid {RED}"><tr><td style="padding:16px 18px">'
            f'<div style="font:700 17px Arial,Helvetica,sans-serif;color:{INK}">{s["call_head"]}</div>'
            f'<div style="font:14px/1.5 Arial,Helvetica,sans-serif;color:{INK};margin-top:6px">{s["call_body"]} {book_link}</div>'
            f'</td></tr></table></td></tr>')
    code = business.get("referral_code") if hasattr(business, "get") else None
    ref_link = f'{site_url}/{"fr" if lang == "fr" else ""}?ref={code}' if code else ""
    refer = (f'<tr><td style="padding:0 28px 22px;font:14px/1.5 Arial,Helvetica,sans-serif;color:{INK}">'
             f'<b>{html.escape(s["ref_head"])}</b> {html.escape(s["ref_body"])} '
             f'<a href="{html.escape(ref_link)}" style="color:{RED};font-weight:700">{html.escape(ref_link.split("://")[-1])}</a>'
             f'</td></tr>') if code else ""
    footer = (f'<tr><td style="padding:18px 28px 26px;border-top:1px solid {LINE};font:12px/1.6 Arial,Helvetica,sans-serif;color:{GREY}">'
              f'{s["why"]} <a href="{html.escape(change)}" style="color:{GREY}">{s["change"]}</a> · '
              f'<a href="{html.escape(unsub)}" style="color:{GREY}">{s["unsub"]}</a><br>'
              f'Bidro · {html.escape(mailing_address or "[mailing address]")}<br>{s["fine"]}<br>{html.escape(credit)}</td></tr>')
    header = (f'<tr><td style="background:{INK};padding:18px 28px">'
              f'<span style="font:800 24px Arial,Helvetica,sans-serif;letter-spacing:.04em;color:#ffffff">BIDRO</span>'
              f'<span style="font:800 24px Arial,Helvetica,sans-serif;color:{RED}">.</span></td></tr>'
              f'<tr><td style="padding:24px 28px 0">'
              f'<div style="font:700 24px/1.25 Arial,Helvetica,sans-serif;color:{INK}">{html.escape(hello)}</div>'
              f'<div style="font:14px/1.5 Arial,Helvetica,sans-serif;color:{GREY};margin-top:8px">'
              f'{html.escape(s["matched"].format(trades=trade_names, area=area))}</div></td></tr>')
    body = (f'<!DOCTYPE html><html lang="{lang}"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(subject)}</title></head>'
            f'<body style="margin:0;padding:0;background:{BG}">'
            f'<span style="display:none;max-height:0;overflow:hidden">{html.escape(preview)}</span>'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{BG}"><tr><td align="center" style="padding:24px 12px">'
            f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:620px;background:#ffffff;border-top:6px solid {RED}">'
            + header + "".join(parts_html) + call + refer + footer
            + '</table></td></tr></table></body></html>')
    parts_text += [s["call_head"], s["call_body"] + (f" {booking_url}" if booking_url else ""),
                   *([f'{s["ref_head"]} {s["ref_body"]} {ref_link}'] if code else []),
                   f'{s["change"]}: {change}', f'{s["unsub"]}: {unsub}',
                   f'Bidro, {mailing_address or "[mailing address]"}. {s["why"]}', s["fine"], credit]
    return {"subject": subject, "preview": preview, "html": body, "text": "\n".join(parts_text),
            "list_unsubscribe": unsub}


def build_for_business(con, b, today, kind="alert"):
    """Build one business's email from its unsent matches. Returns (email, match_ids), or (None, [])
    for an alert with nothing to send. A welcome is built even with no matches."""
    site = os.environ.get("SITE_URL", "http://localhost:4321")
    addr = os.environ.get("MAILING_ADDRESS", "")
    booking = os.environ.get("BOOKING_URL", "")
    prefs = matcher.prefs_for(con, b["id"])
    rows = con.execute(
        """select t.*, m.id as match_id, m.score, m.section, m.action_token from matches m join tenders t on t.id=m.tender_id
           where m.business_id=? and m.send_id is null order by m.score desc""", (b["id"],)).fetchall()
    if not rows and kind == "alert":
        return None, []  # nothing new: no email that day
    ms = [{"tender": matcher.tender_from_row(r), "score": r["score"], "section": r["section"],
           "action_token": r["action_token"]} for r in rows]
    trades = matcher.load_trades()
    for m in ms:
        t = m["tender"]
        mine = [(matcher.score_for_trade(t, trades[c])[0], c) for c in prefs.get("trades", []) if c in trades]
        trade = max(mine)[1] if mine and max(mine)[0] > 0 else None
        t["past"] = awards.lookup(con, t, trade, prefs.get("provinces") or [], today)
    email = build_alert(b, prefs, ms, b["language"], site, addr, booking,
                        note_fn=lambda t, lang: notes.note_for(con, t, lang), today=today, kind=kind)
    return email, [r["match_id"] for r in rows]


def preview_all(con, today, out_dir, save_send=False):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for b in con.execute("select * from businesses where status='active'").fetchall():
        b = dict(b)
        email, match_ids = build_for_business(con, b, today)
        if not email:
            continue
        stem = f'{today.isoformat()}-{b["id"][:8]}'
        (out_dir / f"{stem}.html").write_text(email["html"], encoding="utf-8")
        (out_dir / f"{stem}.txt").write_text(email["text"], encoding="utf-8")
        (out_dir / f"{stem}.json").write_text(json.dumps(
            {"to": b["email"], "subject": email["subject"], "list_unsubscribe": email["list_unsubscribe"],
             "business_id": b["id"], "match_ids": match_ids}), encoding="utf-8")
        written.append(out_dir / f"{stem}.html")
    return written


def send_welcome(con, b, today, on_sent=None, match=True):
    """Match a new signup against everything open now and send the welcome email at once.

    Returns "sent", "failed" or "held" (sending off, or the address not allowed yet: tried again next run).
    """
    if not can_send_to(b["email"]):
        return "held"
    if match:
        matcher.run_for_business(con, b["id"], today)
    email, match_ids = build_for_business(con, b, today, kind="welcome")
    status, resend_id = "sent", None
    try:
        resp = resend_send(b["email"], email["subject"], email["html"], email["text"], email["list_unsubscribe"])
        resend_id = (resp or {}).get("id")
    except Exception as e:  # recorded as failed; the run log shows it
        status = "failed"
        print(f"Welcome failed for {b['id'][:8]}: {e}")
    cur = con.execute(
        "insert into sends (business_id, kind, send_date, subject, match_count, status, sent_at, created_at) "
        "values (?,?,?,?,?,?,?,?)",
        (b["id"], "welcome", today.isoformat(), email["subject"], len(match_ids), status,
         db.now() if status == "sent" else None, db.now()))
    if status == "sent" and match_ids:
        con.execute(f"update matches set send_id=? where id in ({','.join('?' * len(match_ids))})",
                    [cur.lastrowid, *match_ids])
    con.commit()
    if on_sent:
        on_sent(b, today, email["subject"], len(match_ids), resend_id, status)
    return status


def six_am_eastern(d):
    """6 a.m. Eastern time on date d, as a UTC timestamp Resend accepts ("2026-12-21T11:00:00Z").

    Canada's Eastern time is UTC-4 from the second Sunday of March to the first Sunday of
    November (it changes at 2 a.m., so 6 a.m. on either Sunday is already the new time), else UTC-5.
    """
    def nth_sunday(month, n):
        first = date(d.year, month, 1)
        return first + timedelta(days=(6 - first.weekday()) % 7 + 7 * (n - 1))
    summer = nth_sunday(3, 2) <= d < nth_sunday(11, 1)
    return f"{d.isoformat()}T{10 if summer else 11:02d}:00:00Z"


def resend_send(to, subject, html_body, text_body, list_unsubscribe, scheduled_at=None):
    key = os.environ.get("RESEND_API_KEY")
    if not key:
        raise RuntimeError("RESEND_API_KEY is not set")
    payload = {"from": os.environ.get("FROM_EMAIL", "Bidro <alerts@bidro.ca>"), "to": [to], "subject": subject,
               "html": html_body, "text": text_body,
               "headers": {"List-Unsubscribe": f"<{list_unsubscribe}>",
                           "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}}
    if scheduled_at:  # Resend holds it until then; it can be cancelled in the Resend dashboard
        payload["scheduled_at"] = scheduled_at
    req = urllib.request.Request("https://api.resend.com/emails", data=json.dumps(payload).encode(),
                                 headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                          # Resend's firewall refuses the default Python user agent (error 1010)
                                          "User-Agent": "Bidro/0.1 (hello@bidro.ca)"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read())


def send_latest_preview(preview_dir):
    preview_dir = Path(preview_dir)
    metas = sorted(preview_dir.glob("*.json"))
    if not metas:
        print("No previews. Run email-preview first.")
        return 1
    meta = json.loads(metas[-1].read_text())
    test = os.environ.get("TEST_EMAIL", "")
    if not can_send_to(test):
        print("Sending is off or TEST_EMAIL is missing. Set SENDING_ENABLED=true and TEST_EMAIL in .env.")
        return 1
    stem = metas[-1].with_suffix("")
    resend_send(test, "[TEST] " + meta["subject"], stem.with_suffix(".html").read_text(),
                stem.with_suffix(".txt").read_text(), meta["list_unsubscribe"])
    print(f"Sent the preview to {test} (the real recipient would be {meta['to']}).")
    return 0


def send_previews(con, today, preview_dir, on_sent=None, scheduled_at=None):
    """Send today's alert emails. Each address must pass can_send_to; others are skipped and counted.

    With scheduled_at, Resend delivers them at that time instead of right away.

    Returns (sent, skipped). One alert per business per day: a second run the same day sends nothing new.
    """
    preview_dir = Path(preview_dir)
    sent = skipped = 0
    for meta_path in sorted(preview_dir.glob(f"{today.isoformat()}-*.json")):
        meta = json.loads(meta_path.read_text())
        if con.execute("select 1 from sends where business_id=? and send_date=? and kind='alert'",
                       (meta["business_id"], today.isoformat())).fetchone():
            continue
        if not can_send_to(meta["to"]):
            skipped += 1
            continue
        stem = meta_path.with_suffix("")
        status, resend_id = "sent", None
        try:
            resp = resend_send(meta["to"], meta["subject"], stem.with_suffix(".html").read_text(),
                               stem.with_suffix(".txt").read_text(), meta["list_unsubscribe"],
                               scheduled_at=scheduled_at)
            resend_id = (resp or {}).get("id")
        except Exception as e:  # keep going for the other businesses; the run log shows it
            status = "failed"
            print(f"Send failed for {meta['business_id'][:8]}: {e}")
        cur = con.execute(
            "insert into sends (business_id, kind, send_date, subject, match_count, status, sent_at, created_at) "
            "values (?,?,?,?,?,?,?,?)",
            (meta["business_id"], "alert", today.isoformat(), meta["subject"], len(meta["match_ids"]),
             status, db.now() if status == "sent" else None, db.now()))
        if status == "sent":
            con.execute(f"update matches set send_id=? where id in ({','.join('?' * len(meta['match_ids']))})",
                        [cur.lastrowid, *meta["match_ids"]])
            sent += 1
        con.commit()
        if on_sent:
            on_sent(meta, today, resend_id, status)
    return sent, skipped
