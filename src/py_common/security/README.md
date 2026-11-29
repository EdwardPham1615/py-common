# `py_common.security`

Keycloak token validation, route protection and authorization requirements.

Part of [py-common](../../../README.md).

## Route protection

Two layers, attached at two different places, because they fail in two different
ways.

**Authentication goes on the router.** Every endpoint under `/api/v1` wants a
valid JWT; there is no interesting per-route decision, and the only realistic
mistake is forgetting one — which publishes an endpoint with nothing failing to
say so. Putting it on the router means routes inherit it structurally, nested
routers included.

**Authorization goes on the route.** There is no correct default for "who may
delete this", so it is written where it applies and read in review. Folding it
into a router would breed a router per combination of rights and turn a decision
into something inherited without being reread.

```python
from fastapi import APIRouter, Depends
from py_common.security import (
    Auth,
    HasRole,
    HasScope,
    KeycloakTokenValidator,
    TokenClaims,
    internal_router,
    protected_router,
)

auth = Auth(KeycloakTokenValidator(settings.keycloak))

api = protected_router(auth, prefix="/api/v1", tags=["api"])
internal = internal_router(settings, prefix="/internal", tags=["internal"])
public = APIRouter(prefix="/api/public/v1", tags=["public"])


@api.get("/me")  # authentication only
async def me(user: TokenClaims = Depends(auth.current_user)):
    return {"sub": user.sub}


@api.delete("/users/{uid}", dependencies=[Depends(auth.require_roles("admin"))])
async def delete_user(uid: str): ...


@api.post(
    "/orders", dependencies=[Depends(auth.requires(HasRole("admin") | HasScope("orders:write")))]
)
async def create_order(): ...
```

A public router is a plain `APIRouter` — there is nothing for this library to
add, and a wrapper would only be a name.

### Requirements

| | |
|---|---|
| `HasRole("a", "b")` | holds any one of these roles (realm or client) |
| `HasScope("x", "y")` | token carries any one of these OAuth2 scopes |
| `Custom(fn, "why")` | any predicate over the claims, including `claims.raw` |
| `a \| b` / `a & b` | combine them; nest freely |

Each primitive takes several values meaning *any of these*; the operators join
different kinds. That composition is the point — `require_roles` and a
hypothetical `require_scopes` could never between them express `role OR scope`,
and one more function per axis never fixes that.

A failed check answers 403 naming the rule
(`Insufficient permissions; requires: role:admin OR scope:orders:write`). That
does tell an authenticated caller what the policy is: a deliberate trade, on the
grounds that a 403 nobody can debug costs more here than the rule being known to
someone who already holds a token.

There is no negation. "Anyone except …" is a denial list, and denial lists fail
open the moment someone adds a role nobody thought about.

**Role and scope are not interchangeable.** A role says *who* the caller is — it
belongs to the user, or to a service account, which Keycloak gives client roles
just like a person. A scope says *what the client application* may do on their
behalf. A delegated token is correctly checked against both. Fine-grained rights
are usually modelled as client roles in Keycloak, so `HasRole("orders:write")`
is ordinary rather than a misuse — and there is deliberately no `HasPermission`,
because Keycloak emits no permission claim of its own and a deployment that maps
one has `Custom` to read it.

### Internal routes

`internal_router` installs an `X-API-Key` check when `HTTP__INTERNAL_API_KEY` is
set, and installs nothing when it is not — reasonable when the network already
keeps those routes unreachable, but a decision rather than an accident, so it is
logged at construction and reported by the audit below.

### Proving it

Forgetting is the failure this design is shaped around, so check it in the
service's own suite:

```python
from py_common.testing.routes import PYCOMMON_PUBLIC_PREFIXES, assert_routes_protected


def test_no_route_is_accidentally_public():
    assert_routes_protected(
        build_app(),
        public_prefixes=("/api/public/v1", *PYCOMMON_PUBLIC_PREFIXES),
    )
```

It reads the OpenAPI document and fails naming every operation that declares no
security scheme. Two things it does not do: it says nothing about
*authorization* (a route that authenticates but forgets its `requires` passes —
there is no default rule to compare against), and it only sees protection that
declares a scheme, so a route guarded by a plain dependency has to be listed.

**Optional authentication counts as open.** A route depending on
`auth.optional_user` lets an anonymous caller through, so it must appear in the
allowlist like any other public route. That works because `optional_user`
declares its own scheme name (`OPTIONAL_AUTH_SCHEME`) rather than the
required-auth one — both read the same `Authorization` header, and the scheme is
the only place the document can tell them apart. Put such a route on a
`protected_router` as well and it is protected again: the router's own guard
demands a token, and the check asks whether *any* declared requirement does.

### Why this is not middleware

Middleware is the obvious first idea and it is wrong four times over. It runs
*before* routing, so exemptions can only be path patterns — the classic bypass
surface. An `HTTPException` raised in middleware never reaches FastAPI's
handlers, which live inside the router, so its 401 would not be `problem+json`,
would carry no request ID, and would miss the access log; raised from a
dependency it does all three. Middleware is invisible to OpenAPI, so Swagger's
Authorize button and the documented 401 both disappear. And it cannot inject
`TokenClaims` into a handler signature — claims would travel through
`request.state`, untyped.

## Working on the Keycloak fixture

The realm lives in `tests/integration/keycloak-realm.json` and is imported when
the container starts, so there is no setup step — `make infra-up` is all of it.
Admin console at <http://localhost:8080>, `admin` / `admin`; realm
`pycommon-test`; test user `alice` / `alice-password`.

It holds two clients that differ by exactly one thing — a dedicated audience
mapper — because that difference is what the audience tests are built on. It is
hand-written and minimal rather than a Keycloak export: an export of this same
realm is over 2700 lines of defaults, and the file's job is to let a reviewer
*see* that one difference.

After editing it:

```bash
make infra-down && make infra-up
```

`--import-realm` **skips a realm that already exists**, so `docker compose
restart` would quietly keep testing the old one. `make infra-down` uses
`down -v`, which is what clears it.

`make keycloak-export` dumps the *running* realm to `/tmp` — for answering
"what did Keycloak make of what I wrote" when a claim does not come out as
expected. It never touches the fixture.

## Scoping a service token

`HasScope` reads the standard OAuth2 `scope` claim, and out of the box a
Keycloak token carries only its client's default scopes — `profile email`. So a
rule like `HasScope("orders:write")` denies everyone until two things are true:

**1. The scope exists in the realm and is optional on the client.** Create a
client scope named `orders:write`, then assign it to the client under *Optional*
— not *Default*. Optional means it is granted only when asked for, which is what
makes the scope narrow anything at all. Keycloak answers `invalid_scope` for a
scope no client scope defines, so this step cannot be skipped.

**2. The caller asks for it.** For service-to-service calls that is
`KEYCLOAK__TOKEN_SCOPE`, which `ClientCredentialsTokenProvider` sends with the
grant:

```bash
KEYCLOAK__TOKEN_SCOPE="orders:write orders:read"
```

Unset, no `scope` parameter is sent and the request is byte-identical to what it
was before the setting existed. Asking for one scope does not narrow away the
defaults — `profile` and `email` still arrive.

> **If you script the realm:** declaring `clientScopes` in a realm-import JSON
> **replaces Keycloak's entire built-in set** rather than adding to it. Doing
> that drops `profile`, `email` and `roles`, and tokens then come back with no
> `realm_access` at all — valid, and authorising nothing. Add client scopes
> through the admin console or the Admin API instead, or carry every built-in
> scope in the file.

For user-facing flows the front end requests the scope in its authorization
request; py-common is not involved.

## What `verify_aud` actually checks

Worth knowing before you rely on it, and pinned by
`tests/integration/test_keycloak_integration.py`:

Keycloak fills `aud` from the clients the **subject holds roles on**, not from
the client that requested the token — that one is `azp`, which py-common does not
check. So `KEYCLOAK__VERIFY_AUD=true` does **not** establish that a token was
issued to your client: any other client in the realm can obtain one your API
will accept, for any user holding a role on your API.

What it does reject is a subject with no role on your client at all. Keycloak
emits `aud: "account"` for them, and the token fails as "Invalid or expired
token" with nothing in the message pointing at the audience — the confusing
day-one 401 against an untuned realm. A dedicated audience mapper on your client
puts your `clientId` in `aud` regardless of roles, which is worth adding.

**To pin which client obtained the token, use `KEYCLOAK__ALLOWED_AZP`.** `azp`
is the claim that names the requesting client — the one people expect `aud` to
be:

```bash
KEYCLOAK__ALLOWED_AZP='["web-spa","mobile-app"]'
```

Empty, the default, accepts any, so nothing changes until you set it. Once set, a
token from a client not on the list is rejected with *"Token was not issued to a
client this service accepts"*, and so is a token carrying no `azp` at all:
having declared which clients you trust, one that will not say where it came
from is not among them.

It is a setting on the validator rather than a `Requirement` because it is
uniform for the whole service — which clients may reach it at all is a trust
boundary, not a per-endpoint decision — so it applies to every token, including
the ones `internal_router` and `optional_user` see.

Weigh it before switching it on. With a single client in the realm it buys
nothing; `azp` is a claim OIDC defines for ID tokens that Keycloak also puts on
access tokens; and every legitimate front end has to be listed and kept listed.
