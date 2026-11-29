# `py_common.testing`

Test doubles and assertions this library ships for *consumers* to test against.

Part of [py-common](../../../README.md).

Import the submodule, not the package, so a test suite only needs the extras it uses:

| Module | Needs | What |
|---|---|---|
| `py_common.testing.fakes` | core only | `InMemoryRepository` and `FakeUnitOfWork`: the `Repository` / `UnitOfWork` interfaces in memory, for service-layer tests with no database |
| `py_common.testing.tokens` | `security` | `generate_rsa_keypair()` and `issue_test_token(keypair, issuer=..., audience=..., realm_roles=..., client_roles=..., scopes=...)`: Keycloak-shaped RS256 tokens signed by a key the test controls |
| `py_common.testing.routes` | `http` | `assert_routes_protected(app, public_prefixes=..., public_paths=...)`: fails unless every operation declares a security scheme or is listed as public (see [Route protection](../security/README.md#proving-it)) |

The fakes follow the real interfaces: when one gains a method, its fake gains it in the same
change, so a consumer's tests do not lose coverage without anything failing. They differ
where a fake has to — `InMemoryRepository.get_list(order_by=...)` takes attribute names, not
column expressions (see [Persistence notes](../persistence/README.md#persistence-notes)).
