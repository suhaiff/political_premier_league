# Secure Server-Only Admin Bootstrap Procedure

PPL does **not** grant `admin` privileges automatically on user registration or first login. Ordinary users cannot self-assign or modify roles through any FastAPI endpoint (`GET /api/v1/auth/me` or `PATCH /api/v1/auth/me`).

To assign the first global administrator, execute the following steps **server-side only** using privileged PostgreSQL access (for example, the Supabase SQL Editor or `psql` via a privileged server connection). Never embed database or service-role credentials in client code or repository files.

## 1. Prerequisites

1. Database migrations have been applied (`alembic upgrade head`), so `public.profiles`, `public.roles`, and `public.profile_roles` exist.
2. The designated administrator user already exists in Supabase Auth (`auth.users`) — either created in the Supabase Auth dashboard or via first sign-in.

## 2. Ensure the `roles` catalog is seeded

Run inside a transaction on the PostgreSQL database:

```sql
INSERT INTO public.roles (name, scope, description)
VALUES
    ('admin', 'GLOBAL', 'Global league administrator'),
    ('viewer', 'GLOBAL', 'Global read-only viewer'),
    ('owner', 'SEASON', 'Season team owner'),
    ('player', 'SEASON', 'Season registered player')
ON CONFLICT (name) DO NOTHING;
```

## 3. Ensure the target user's `profiles` row exists

If the user has not yet called `GET /api/v1/auth/me` (which synchronizes their `public.profiles` row), create their profile row from `auth.users`:

```sql
INSERT INTO public.profiles (id, display_name)
SELECT
    u.id,
    COALESCE(
        NULLIF(btrim(u.raw_user_meta_data ->> 'full_name'), ''),
        NULLIF(btrim(u.raw_user_meta_data ->> 'name'), ''),
        split_part(u.email, '@', 1)
    )
FROM auth.users u
WHERE u.id = '<FIRST_ADMIN_AUTH_USER_UUID>'::uuid
ON CONFLICT (id) DO NOTHING;
```

## 4. Assign the global `admin` role in `public.profile_roles`

Insert an active (`ends_at IS NULL`), global (`season_id IS NULL`) role assignment referencing `public.roles` (`name = 'admin'`, `scope = 'GLOBAL'`). The partial unique index `uq_profile_global_role` prevents duplicate active global role assignments:

```sql
INSERT INTO public.profile_roles (profile_id, role_id, season_id, assigned_by)
SELECT
    p.id,
    r.id,
    NULL,
    NULL
FROM public.profiles p
JOIN public.roles r ON r.name = 'admin' AND r.scope = 'GLOBAL'
WHERE p.id = '<FIRST_ADMIN_AUTH_USER_UUID>'::uuid
ON CONFLICT (profile_id, role_id)
WHERE season_id IS NULL AND ends_at IS NULL
DO NOTHING;
```

## 5. Verify assignment

Confirm the role is active in PostgreSQL:

```sql
SELECT
    pr.profile_id,
    r.name AS role_name,
    r.scope,
    pr.season_id,
    pr.starts_at,
    pr.ends_at
FROM public.profile_roles pr
JOIN public.roles r ON r.id = pr.role_id
WHERE pr.profile_id = '<FIRST_ADMIN_AUTH_USER_UUID>'::uuid
  AND pr.ends_at IS NULL;
```

Then sign in as that user in the application and verify `GET /api/v1/auth/me` returns `{"name": "admin", "scope": "GLOBAL", "season_id": null}` inside `roles`.

## 6. Security notes

- Keep Row Level Security (RLS) enabled on `public.profiles`, `public.roles`, and `public.profile_roles` in Supabase so authenticated clients using the Supabase `anon` key cannot read/write `profile_roles` directly via PostgREST.
- To revoke an admin role, set `ends_at = now()` on the corresponding `public.profile_roles` row rather than deleting historical audit rows.
