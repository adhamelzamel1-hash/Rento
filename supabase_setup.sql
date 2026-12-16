-- Rento cloud sync — run once in Supabase Studio → SQL Editor → Run.
-- Creates the single sync table the app pushes to and pulls from.

create table if not exists public.sync_records (
  owner      uuid        not null default auth.uid() references auth.users (id) on delete cascade,
  tbl        text        not null,
  uid        text        not null,
  data       jsonb       not null default '{}'::jsonb,
  updated_at timestamptz not null default now(),
  deleted    boolean     not null default false,
  primary key (owner, tbl, uid)
);

alter table public.sync_records enable row level security;

drop policy if exists "rento owner select" on public.sync_records;
drop policy if exists "rento owner insert" on public.sync_records;
drop policy if exists "rento owner update" on public.sync_records;
drop policy if exists "rento owner delete" on public.sync_records;

create policy "rento owner select" on public.sync_records
  for select using (owner = auth.uid());
create policy "rento owner insert" on public.sync_records
  for insert with check (owner = auth.uid());
create policy "rento owner update" on public.sync_records
  for update using (owner = auth.uid()) with check (owner = auth.uid());
create policy "rento owner delete" on public.sync_records
  for delete using (owner = auth.uid());

grant select, insert, update, delete on public.sync_records to authenticated;

create index if not exists sync_records_owner_updated
  on public.sync_records (owner, updated_at);

-- Atomic newest-wins push. The app calls this RPC; a record only replaces
-- the stored copy when its updated_at is strictly newer, so a stale device
-- cannot roll the server back even if another device writes in between.
-- Returns how many records were inserted/updated. Safe to re-run this file
-- on an existing project to add the function.
create or replace function public.rento_sync_push(records jsonb)
returns integer
language plpgsql
security invoker
set search_path = public
as $$
declare
  applied integer;
begin
  insert into public.sync_records (owner, tbl, uid, data, updated_at, deleted)
  select auth.uid(),
         r ->> 'tbl',
         r ->> 'uid',
         coalesce(r -> 'data', '{}'::jsonb),
         (r ->> 'updated_at')::timestamptz,
         coalesce((r ->> 'deleted')::boolean, false)
  from jsonb_array_elements(records) as r
  on conflict (owner, tbl, uid) do update
    set data = excluded.data,
        updated_at = excluded.updated_at,
        deleted = excluded.deleted
    where excluded.updated_at > public.sync_records.updated_at;
  get diagnostics applied = row_count;
  return applied;
end;
$$;

grant execute on function public.rento_sync_push(jsonb) to authenticated;
