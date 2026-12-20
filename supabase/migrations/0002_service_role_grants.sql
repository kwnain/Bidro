-- The server-side key (service_role) is used only by the home-PC collector and the
-- website's server functions, never in a browser. New Supabase projects created with
-- "Grant API access to new tables automatically" turned off give service_role no table
-- rights, so grant them here. anon and authenticated stay as 0001_init.sql left them.
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
grant execute on function create_signup, unsubscribe to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
