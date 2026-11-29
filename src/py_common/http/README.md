# `py_common.http`

Problem Details handlers, the response envelope, pagination, health checks and the httpx client factory.

Part of [py-common](../../../README.md).

## Pagination

`Page` / `PageMeta` and the cursor codec live in `py_common.http.pagination`; the
two helpers that turn a `Select` into a `Page` live in
`py_common.persistence.pagination`, because they take a session rather than a
request and are just as useful from a worker or a CLI job.

```python
from py_common.persistence import paginate_cursor, paginate_offset

page = await paginate_offset(session, select(User), limit=20, offset=40)
page = await paginate_cursor(session, select(User), key_column=User.id, limit=20, cursor=cursor)
```

Which to use:

| | `paginate_offset` | `paginate_cursor` |
|---|---|---|
| Jump to page N | yes | no |
| Total count | optional (`with_total`) | no |
| Stable under concurrent inserts | **no** | yes |
| Cost at high offsets | grows | flat |

Offset pagination shifts under the reader: a row inserted before the current
offset moves everything down, so items get skipped or repeated between pages.
For a feed that changes while it is being read, use the cursor.

`key_column` must be **unique and sortable** — a UUIDv7 or bigint primary key.
A non-unique column such as `created_at` silently drops or repeats rows sharing
a value at a page boundary. `limit` is clamped to `max_limit` (default 100),
since it usually comes straight from a query string and an unbounded one asks
the database for the whole table.

`with_total=False` skips the count query. The count scans the whole filtered
set, which is free on a small table and the most expensive thing on the page
once it is not.
