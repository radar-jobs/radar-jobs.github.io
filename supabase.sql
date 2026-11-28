-- رادار: جدول المسجلين + عدّاد علني بدون كشف الإيميلات
-- انسخ الكود ده كله في Supabase > SQL Editor > Run

create table if not exists public.subscribers (
  id         bigint generated always as identity primary key,
  name       text not null check (char_length(name) between 1 and 80),
  email      text not null unique check (char_length(email) <= 160 and email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  country    text check (char_length(country) <= 10),
  interest   text check (char_length(interest) <= 20),
  lang       text check (lang in ('ar','en')),
  created_at timestamptz not null default now()
);

alter table public.subscribers enable row level security;

-- الزوار يقدروا "يضيفوا" بس، ومحدش يقدر يقرا أو يعدّل أو يمسح من الموقع
drop policy if exists "anon can insert" on public.subscribers;
create policy "anon can insert" on public.subscribers
  for insert to anon with check (true);

-- العدّاد: بيرجّع الرقم بس
create or replace function public.subscriber_count()
returns bigint
language sql
security definer
set search_path = public
as $$ select count(*) from public.subscribers $$;

revoke all on function public.subscriber_count() from public;
grant execute on function public.subscriber_count() to anon;
