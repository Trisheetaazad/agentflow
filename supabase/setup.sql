-- Run once in the SQL editor of the dedicated AgentFlow Supabase project.
-- Data is accessible only to the server's secret/service-role key.
create table if not exists public.agentflow_sessions (
  session_hash text primary key,
  hook_hash text unique,
  state jsonb not null,
  revision bigint not null default 0,
  expires_at timestamptz not null default (now() + interval '24 hours')
);
create table if not exists public.agentflow_limits (
  bucket text primary key,
  count bigint not null,
  expires_at timestamptz not null
);
create index if not exists agentflow_session_expiry on public.agentflow_sessions(expires_at);
create index if not exists agentflow_limit_expiry on public.agentflow_limits(expires_at);
alter table public.agentflow_sessions enable row level security;
alter table public.agentflow_limits enable row level security;
revoke all on table public.agentflow_sessions, public.agentflow_limits from public, anon, authenticated;
grant select, insert, update, delete on table public.agentflow_sessions, public.agentflow_limits to service_role;

create or replace function public.agentflow_take_limit(p_key text, p_seconds integer)
returns bigint language plpgsql security invoker set search_path = '' as $$
declare result bigint;
begin
  if p_seconds < 1 or p_seconds > 86400 or length(p_key) > 200 then raise exception 'invalid limit'; end if;
  insert into public.agentflow_limits as limits(bucket,count,expires_at)
  values (p_key,1,now()+make_interval(secs=>p_seconds))
  on conflict (bucket) do update set
    count=case when limits.expires_at <= now() then 1 else limits.count+1 end,
    expires_at=case when limits.expires_at <= now() then now()+make_interval(secs=>p_seconds) else limits.expires_at end
  returning count into result;
  return result;
end $$;
create or replace function public.agentflow_cleanup()
returns void language plpgsql security invoker set search_path = '' as $$
begin
  delete from public.agentflow_sessions where expires_at <= now();
  delete from public.agentflow_limits where expires_at <= now();
end $$;
revoke all on function public.agentflow_take_limit(text,integer) from public, anon, authenticated;
revoke all on function public.agentflow_cleanup() from public, anon, authenticated;
grant execute on function public.agentflow_take_limit(text,integer) to service_role;
grant execute on function public.agentflow_cleanup() to service_role;
