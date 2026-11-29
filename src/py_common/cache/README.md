# `py_common.cache`

Redis: a value cache, a distributed lock and rate limiters.

Part of [py-common](../../../README.md).

## Caching

Cache-aside for **values**, not HTTP responses — it takes no `Request`, so the same code works in a route, a gRPC servicer, a Celery worker or a CLI job.

```python
from py_common.cache import Cache, cached, pydantic_serializer


@cached(redis, namespace="products", ttl_seconds=300)
async def get_product(product_id: str) -> dict:
    return await repository.get(product_id)


await get_product.invalidate("abc-123")  # after a write

# or explicitly
cache = Cache(redis, namespace="products", ttl_seconds=300)
product = await cache.get_or_set(product_id, lambda: repository.get(product_id))
await cache.delete(product_id)
await cache.clear()  # whole namespace
```

- **Stampede protection is on by default.** When a popular key expires under load, only one caller computes it; the rest wait briefly and read what it stored. Without it every concurrent request goes to the database at once.
- **`ttl_seconds` is required**, not defaulted. An entry with no expiry is a leak plus permanently stale data if an invalidation is ever missed — pass `None` explicitly for entries you always invalidate by hand.
- **Fails open.** If Redis is unreachable the factory runs and its value is returned uncached. So does a poisoned entry: it counts as a miss instead of failing every request until the TTL expires.
- **Serialization** defaults to JSON (dict / list / scalars). For models use `serializer=pydantic_serializer(Product)`, which returns the model, not a dict.
- Keys are `cache:{namespace}:key` — the braces are a Redis Cluster hash tag, keeping a namespace on one slot so `clear()` scans a single node.
