-- IPBOY Ad Intelligence: initial multi-tenant schema for Supabase PostgreSQL.
-- Review before running in the Supabase SQL Editor. Never expose a service-role key.

create extension if not exists pgcrypto;

create table if not exists public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null check (char_length(trim(name)) between 2 and 120),
  created_by uuid not null references auth.users(id) on delete restrict,
  created_at timestamptz not null default now()
);

create table if not exists public.organization_members (
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('owner', 'admin', 'analyst', 'viewer')),
  created_at timestamptz not null default now(),
  primary key (organization_id, user_id)
);

create table if not exists public.campaign_daily_metrics (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  uploaded_by uuid not null references auth.users(id) on delete restrict,
  source_filename text not null default 'import',
  date date not null,
  campaign text not null check (char_length(trim(campaign)) between 1 and 240),
  spend numeric(18,2) not null check (spend >= 0),
  impressions bigint not null check (impressions >= 0),
  clicks bigint not null check (clicks >= 0),
  conversions numeric(18,2) not null check (conversions >= 0),
  revenue numeric(18,2) not null check (revenue >= 0),
  created_at timestamptz not null default now()
);

create index if not exists idx_org_members_user on public.organization_members(user_id);
create index if not exists idx_campaign_metrics_org_date on public.campaign_daily_metrics(organization_id, date);
create index if not exists idx_campaign_metrics_org_campaign on public.campaign_daily_metrics(organization_id, campaign);

create or replace function public.is_org_member(target_org uuid)
returns boolean language sql stable security definer set search_path = ''
as $$
  select exists (
    select 1 from public.organization_members m
    where m.organization_id = target_org and m.user_id = auth.uid()
  );
$$;

create or replace function public.has_org_role(target_org uuid, allowed_roles text[])
returns boolean language sql stable security definer set search_path = public
as $$
  select exists (
    select 1 from public.organization_members m
    where m.organization_id = target_org and m.user_id = auth.uid()
      and m.role = any(allowed_roles)
  );
$$;

revoke all on function public.is_org_member(uuid) from public;
revoke all on function public.has_org_role(uuid, text[]) from public;
grant execute on function public.is_org_member(uuid) to authenticated;
grant execute on function public.has_org_role(uuid, text[]) to authenticated;

alter table public.organizations enable row level security;
alter table public.organization_members enable row level security;
alter table public.campaign_daily_metrics enable row level security;

drop policy if exists "members or creator can read organizations" on public.organizations;
create policy "members or creator can read organizations"
on public.organizations for select to authenticated
using (created_by = auth.uid() or public.is_org_member(id));

drop policy if exists "authenticated users can create organizations" on public.organizations;
create policy "authenticated users can create organizations"
on public.organizations for insert to authenticated
with check (created_by = auth.uid());

drop policy if exists "owners can update organizations" on public.organizations;
create policy "owners can update organizations"
on public.organizations for update to authenticated
using (public.has_org_role(id, array['owner','admin']))
with check (public.has_org_role(id, array['owner','admin']));

drop policy if exists "members can read memberships in their org" on public.organization_members;
create policy "members can read memberships in their org"
on public.organization_members for select to authenticated
using (public.is_org_member(organization_id));

drop policy if exists "creator can add self as owner" on public.organization_members;
create policy "creator can add self as owner"
on public.organization_members for insert to authenticated
with check (
  user_id = auth.uid() and role = 'owner'
  and exists (
    select 1 from public.organizations o
    where o.id = organization_id and o.created_by = auth.uid()
  )
);

drop policy if exists "owners and admins can add members" on public.organization_members;
create policy "owners and admins can add members"
on public.organization_members for insert to authenticated
with check (public.has_org_role(organization_id, array['owner','admin']));

drop policy if exists "owners and admins can update memberships" on public.organization_members;
create policy "owners and admins can update memberships"
on public.organization_members for update to authenticated
using (public.has_org_role(organization_id, array['owner','admin']))
with check (public.has_org_role(organization_id, array['owner','admin']));

drop policy if exists "owners and admins can remove memberships" on public.organization_members;
create policy "owners and admins can remove memberships"
on public.organization_members for delete to authenticated
using (public.has_org_role(organization_id, array['owner','admin']));

drop policy if exists "members can read campaign metrics in their org" on public.campaign_daily_metrics;
create policy "members can read campaign metrics in their org"
on public.campaign_daily_metrics for select to authenticated
using (public.is_org_member(organization_id));

drop policy if exists "editors can add campaign metrics" on public.campaign_daily_metrics;
create policy "editors can add campaign metrics"
on public.campaign_daily_metrics for insert to authenticated
with check (
  uploaded_by = auth.uid()
  and public.has_org_role(organization_id, array['owner','admin','analyst'])
);

drop policy if exists "owners and admins can update campaign metrics" on public.campaign_daily_metrics;
create policy "owners and admins can update campaign metrics"
on public.campaign_daily_metrics for update to authenticated
using (public.has_org_role(organization_id, array['owner','admin']))
with check (public.has_org_role(organization_id, array['owner','admin']));

drop policy if exists "owners and admins can delete campaign metrics" on public.campaign_daily_metrics;
create policy "owners and admins can delete campaign metrics"
on public.campaign_daily_metrics for delete to authenticated
using (public.has_org_role(organization_id, array['owner','admin']));

grant usage on schema public to authenticated;
grant select, insert, update on public.organizations to authenticated;
grant select, insert, update, delete on public.organization_members to authenticated;
grant select, insert, update, delete on public.campaign_daily_metrics to authenticated;


-- SECURITY HARDENING (2026-12-11)
-- Keep this bootstrap schema aligned with the member-management migrations.
-- Re-running this file must not restore direct membership writes or broad grants.

DROP POLICY IF EXISTS "creator can add self as owner" ON public.organization_members;
DROP POLICY IF EXISTS "owners and admins can add members" ON public.organization_members;
DROP POLICY IF EXISTS "owners and admins can update memberships" ON public.organization_members;
DROP POLICY IF EXISTS "owners and admins can remove memberships" ON public.organization_members;

REVOKE ALL ON TABLE public.organizations FROM PUBLIC, anon;
REVOKE ALL ON TABLE public.organization_members FROM PUBLIC, anon, authenticated;
REVOKE ALL ON TABLE public.campaign_daily_metrics FROM PUBLIC, anon;
GRANT SELECT ON TABLE public.organizations TO authenticated;
GRANT SELECT ON TABLE public.organization_members TO authenticated;

-- Organization creation must use create_organization_and_owner(), which
-- atomically creates the organization and its owner membership.
REVOKE INSERT, DELETE ON TABLE public.organizations FROM PUBLIC, anon, authenticated;
REVOKE UPDATE ON TABLE public.organizations FROM PUBLIC, anon, authenticated;
GRANT UPDATE (name) ON TABLE public.organizations TO authenticated;

-- Authenticated campaign access remains governed by the table's RLS policies.
REVOKE ALL ON TABLE public.campaign_daily_metrics FROM PUBLIC, anon;
GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE public.campaign_daily_metrics TO authenticated;

-- Functions used by RLS must not inherit a caller-controlled search_path.
ALTER FUNCTION public.is_org_member(uuid) SET search_path = '';
ALTER FUNCTION public.has_org_role(uuid, text[]) SET search_path = '';
REVOKE ALL ON FUNCTION public.is_org_member(uuid) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.has_org_role(uuid, text[]) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.is_org_member(uuid) TO authenticated;
GRANT EXECUTE ON FUNCTION public.has_org_role(uuid, text[]) TO authenticated;
