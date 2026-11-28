-- QASSIMZ FONTs — cloud schema
-- Run once in the Supabase SQL editor (Dashboard → SQL Editor → New query → paste → Run).
-- Safe to run twice: everything is guarded with "if not exists" / "drop policy if exists".

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- fonts table
create table if not exists public.fonts (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null references auth.users (id) on delete cascade,
  sha256        text not null check (sha256 ~ '^[a-f0-9]{64}$'),
  family        text not null default '',
  style         text not null default '',
  file_name     text not null default '',
  size_bytes    bigint not null default 0 check (size_bytes >= 0),
  language_tag  text not null default '',
  license       text not null default '',
  storage_path  text not null,
  created_at    timestamptz not null default now(),
  unique (user_id, sha256)
);

create index if not exists fonts_user_created_idx on public.fonts (user_id, created_at desc);

alter table public.fonts enable row level security;

drop policy if exists "fonts: read own"   on public.fonts;
drop policy if exists "fonts: insert own" on public.fonts;
drop policy if exists "fonts: update own" on public.fonts;
drop policy if exists "fonts: delete own" on public.fonts;

create policy "fonts: read own" on public.fonts
  for select to authenticated using (auth.uid() = user_id);

create policy "fonts: insert own" on public.fonts
  for insert to authenticated with check (auth.uid() = user_id);

create policy "fonts: update own" on public.fonts
  for update to authenticated using (auth.uid() = user_id) with check (auth.uid() = user_id);

create policy "fonts: delete own" on public.fonts
  for delete to authenticated using (auth.uid() = user_id);

grant select, insert, update, delete on public.fonts to authenticated;
revoke all on public.fonts from anon;

-- ------------------------------------------------------------ storage bucket
-- Files live at user-fonts/<user_id>/<sha256>.<ext>; the bucket is private and
-- every object is reachable only by the account whose id is the first folder.
insert into storage.buckets (id, name, public)
values ('user-fonts', 'user-fonts', false)
on conflict (id) do nothing;

drop policy if exists "user-fonts: read own"   on storage.objects;
drop policy if exists "user-fonts: write own"  on storage.objects;
drop policy if exists "user-fonts: update own" on storage.objects;
drop policy if exists "user-fonts: delete own" on storage.objects;

create policy "user-fonts: read own" on storage.objects
  for select to authenticated
  using (bucket_id = 'user-fonts' and (storage.foldername(name))[1] = auth.uid()::text);

create policy "user-fonts: write own" on storage.objects
  for insert to authenticated
  with check (bucket_id = 'user-fonts' and (storage.foldername(name))[1] = auth.uid()::text);

create policy "user-fonts: update own" on storage.objects
  for update to authenticated
  using (bucket_id = 'user-fonts' and (storage.foldername(name))[1] = auth.uid()::text)
  with check (bucket_id = 'user-fonts' and (storage.foldername(name))[1] = auth.uid()::text);

create policy "user-fonts: delete own" on storage.objects
  for delete to authenticated
  using (bucket_id = 'user-fonts' and (storage.foldername(name))[1] = auth.uid()::text);

-- ------------------------------------------------------------------- checks
-- Expect: fonts table exists with RLS on, one private bucket, four policies each.
select
  (select count(*) from public.fonts)                              as font_rows,
  (select relrowsecurity from pg_class where relname = 'fonts')    as fonts_rls,
  (select count(*) from storage.buckets where id = 'user-fonts')   as bucket,
  (select count(*) from pg_policies
     where schemaname = 'public' and tablename = 'fonts')          as fonts_policies,
  (select count(*) from pg_policies
     where schemaname = 'storage' and tablename = 'objects'
       and policyname like 'user-fonts:%')                         as storage_policies;
