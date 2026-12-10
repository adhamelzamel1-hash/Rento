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
