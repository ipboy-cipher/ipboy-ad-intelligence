-- Atomic organization creation and recovery of an organization whose owner-membership insert failed.
-- Run this migration in the Supabase SQL Editor before deploying the matching app code.
-- SECURITY DEFINER is narrowly scoped; callers can only create/repair organizations for auth.uid().

create or replace function public.create_organization_and_owner(organization_name text)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  caller_id uuid := auth.uid();
  normalized_name text := trim(organization_name);
  organization_id uuid;
begin
  if caller_id is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;

  if normalized_name is null or char_length(normalized_name) < 2 or char_length(normalized_name) > 120 then
    raise exception 'Organization name must contain 2 to 120 characters' using errcode = '22023';
  end if;

  -- Recover a prior organization created by this same user if its owner membership
  -- was not inserted because the previous two-step client flow failed.
  select o.id
    into organization_id
    from public.organizations o
   where o.created_by = caller_id
     and lower(o.name) = lower(normalized_name)
     and not exists (
       select 1 from public.organization_members m
        where m.organization_id = o.id
          and m.user_id = caller_id
     )
   order by o.created_at desc
   limit 1
   for update;

  if organization_id is null then
    insert into public.organizations (name, created_by)
    values (normalized_name, caller_id)
    returning id into organization_id;
  end if;

  insert into public.organization_members (organization_id, user_id, role)
  values (organization_id, caller_id, 'owner')
  on conflict (organization_id, user_id) do nothing;

  return organization_id;
end;
$$;

revoke all on function public.create_organization_and_owner(text) from public, anon;
grant execute on function public.create_organization_and_owner(text) to authenticated;
