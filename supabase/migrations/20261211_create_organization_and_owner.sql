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
  v_organization_id uuid;
begin
  if caller_id is null then
    raise exception 'Authentication required' using errcode = '28000';
  end if;

  if normalized_name is null or char_length(normalized_name) < 2 or char_length(normalized_name) > 120 then
    raise exception 'Organization name must contain 2 to 120 characters' using errcode = '22023';
  end if;

  -- Reuse an organization already created by this caller, including an orphan
  -- whose membership insert failed. Never recover another user's organization.
  select o.id
    into v_organization_id
    from public.organizations o
   where o.created_by = caller_id
     and lower(o.name) = lower(normalized_name)
   order by o.created_at desc
   limit 1
   for update;

  if v_organization_id is null then
    insert into public.organizations (name, created_by)
    values (normalized_name, caller_id)
    returning id into v_organization_id;
  end if;

  insert into public.organization_members (organization_id, user_id, role)
  values (v_organization_id, caller_id, 'owner')
  on conflict (organization_id, user_id) do nothing;

  return v_organization_id;
end;
$$;

revoke all on function public.create_organization_and_owner(text) from public, anon;
grant execute on function public.create_organization_and_owner(text) to authenticated;
