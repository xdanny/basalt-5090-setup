#!/usr/bin/env python3
"""Create 3 genuinely hard coding/debugging benchmark tasks + hidden adversarial test suites.
Each task gets two identical clean workspaces: one for NemoChonk (via pi) and one for Gemini 4 Neon."""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).parent
WORKSPACES = ROOT / "workspaces"
HIDDEN = ROOT / "hidden_tests"


# ==============================================================================
# TASK 1: Async LRU+TTL Cache with Singleflight Coalescing & SWR
# ==============================================================================
TASK1_SPEC = """# Task 1: Async LRU+TTL Cache with Singleflight & Stale-While-Revalidate

Implement `AsyncCache` in `cache.py` so it satisfies every requirement below and passes `pytest`.

## Required API (`cache.py`)

```python
class AsyncCache:
    def __init__(
        self,
        max_size: int,
        ttl_s: float,
        swr_s: float = 0.0,
        clock: Callable[[], float] | None = None,
    ) -> None: ...

    async def get_or_load(self, key: Hashable, loader: Callable[[], Awaitable[Any]]) -> Any: ...
    def get_if_present(self, key: Hashable) -> Any | None: ...  # returns None if absent or past ttl+swr; updates LRU recency on hit
    def set(self, key: Hashable, value: Any) -> None: ...
    def invalidate(self, key: Hashable) -> None: ...
    async def close(self) -> None: ...  # cancels and awaits any background SWR tasks cleanly
    def stats(self) -> dict[str, int]: ...  # {"hits": ..., "stale_hits": ..., "misses": ..., "loads": ..., "evictions": ...}
```

## Exact Semantics & Edge Cases
1. **Validation**: `max_size >= 1`, `ttl_s > 0`, `swr_s >= 0` (raise `ValueError` otherwise). Default `clock` is `time.monotonic`.
2. **Freshness windows** (let `age = clock() - stored_at`):
   - `age < ttl_s`: **fresh hit** (`hits += 1`). Return cached value immediately and mark key as most-recently-used.
   - `ttl_s <= age < ttl_s + swr_s`: **stale hit** (`stale_hits += 1`). Mark MRU, return stale value immediately, and trigger at most ONE background refresh for `key` (coalesced across concurrent stale hits; if a refresh for `key` is already in flight, do not start another). If the background refresh raises an exception, swallow it cleanly and keep the existing entry until it expires past `ttl_s + swr_s`.
   - `age >= ttl_s + swr_s` or missing: **miss** (`misses += 1`). Must load via `loader()`.
3. **Singleflight coalescing**:
   - Concurrent `get_or_load(key, ...)` misses on the same `key` MUST invoke `loader` only ONCE (`loads += 1`) and deliver the same result (or re-raise the same exception) to all waiters.
   - **Cancellation isolation**: If one waiter is cancelled (`asyncio.CancelledError`), remaining waiters MUST still receive the loader's result (do NOT cancel the underlying loader while any waiter remains). If ALL waiters are cancelled (and no background SWR owns it), cancel the underlying loader cleanly and clean up in-flight state so future calls start fresh.
   - **Exception handling**: If `loader()` raises, never cache the failure, clean up in-flight state, and raise to all current waiters so a subsequent call retries cleanly.
4. **Invalidation / `set()` race safety (generation fence)**:
   - If `invalidate(key)` or `set(key, new_val)` is called while a load or background SWR refresh for `key` is already in flight, that stale in-flight load MUST NOT overwrite or repopulate the cache entry when it finishes! (Waiters who joined the pre-invalidation load may still receive its result, or a new call after `invalidate()` must start a fresh load — specifically, a call to `get_or_load` AFTER `invalidate(key)` MUST NOT coalesce onto the pre-invalidation in-flight load.)
5. **Bounded LRU eviction**:
   - Before evicting a live entry when inserting a new key at `len == max_size`, purge any entries whose `age >= ttl_s + swr_s` (expired purges do NOT count as `evictions`).
   - If still at capacity, evict the least-recently-used entry (`evictions += 1`). Updating an existing key never evicts another key.
6. **`None` is a valid cached value**: Storing `None` must still count as a hit (use a sentinel internally; note `get_if_present` returns `None` when absent, while `get_or_load` must NOT re-call `loader` when `None` was cached!).

Run `pytest` to verify the starter tests and add your own thorough tests if helpful.
"""

TASK1_CACHE_STUB = """from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Hashable


class AsyncCache:
    def __init__(
        self,
        max_size: int,
        ttl_s: float,
        swr_s: float = 0.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        raise NotImplementedError

    async def get_or_load(self, key: Hashable, loader: Callable[[], Awaitable[Any]]) -> Any:
        raise NotImplementedError

    def get_if_present(self, key: Hashable) -> Any | None:
        raise NotImplementedError

    def set(self, key: Hashable, value: Any) -> None:
        raise NotImplementedError

    def invalidate(self, key: Hashable) -> None:
        raise NotImplementedError

    async def close(self) -> None:
        raise NotImplementedError

    def stats(self) -> dict[str, int]:
        raise NotImplementedError
"""

TASK1_BASIC_TEST = """import asyncio
import pytest
from cache import AsyncCache


class FakeClock:
    def __init__(self, now: float = 0.0):
        self.now = now
    def __call__(self) -> float:
        return self.now
    def advance(self, dt: float) -> None:
        self.now += dt


def test_basic_set_get_and_expiry():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=2, ttl_s=10.0, clock=clk)
        calls = 0
        async def load():
            nonlocal calls
            calls += 1
            return f"v{calls}"
        assert await c.get_or_load("a", load) == "v1"
        assert await c.get_or_load("a", load) == "v1"
        assert calls == 1
        clk.advance(11.0)
        assert await c.get_or_load("a", load) == "v2"
        assert calls == 2
        await c.close()
    asyncio.run(run())
"""

TASK1_HIDDEN_TEST = """import asyncio
import pytest
from cache import AsyncCache


class FakeClock:
    def __init__(self, now: float = 100.0):
        self.now = now
    def __call__(self) -> float:
        return self.now
    def advance(self, dt: float) -> None:
        self.now += dt


def test_validation():
    with pytest.raises(ValueError):
        AsyncCache(max_size=0, ttl_s=1.0)
    with pytest.raises(ValueError):
        AsyncCache(max_size=1, ttl_s=0.0)
    with pytest.raises(ValueError):
        AsyncCache(max_size=1, ttl_s=1.0, swr_s=-0.1)


def test_none_cached_value_is_hit():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        calls = 0
        async def load_none():
            nonlocal calls
            calls += 1
            return None
        assert await c.get_or_load("k", load_none) is None
        assert await c.get_or_load("k", load_none) is None
        assert calls == 1
        assert c.stats()["hits"] == 1
        assert c.stats()["misses"] == 1
        await c.close()
    asyncio.run(run())


def test_singleflight_coalescing():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        started = asyncio.Event()
        release = asyncio.Event()
        calls = 0
        async def loader():
            nonlocal calls
            calls += 1
            started.set()
            await release.wait()
            return "shared"
        t1 = asyncio.create_task(c.get_or_load("x", loader))
        await started.wait()
        t2 = asyncio.create_task(c.get_or_load("x", loader))
        t3 = asyncio.create_task(c.get_or_load("x", loader))
        await asyncio.sleep(0.02)
        release.set()
        res = await asyncio.gather(t1, t2, t3)
        assert res == ["shared", "shared", "shared"]
        assert calls == 1
        assert c.stats()["loads"] == 1
        await c.close()
    asyncio.run(run())


def test_cancellation_isolation_partial():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        started = asyncio.Event()
        release = asyncio.Event()
        cancelled_loader = False
        async def loader():
            nonlocal cancelled_loader
            started.set()
            try:
                await release.wait()
                return "survived"
            except asyncio.CancelledError:
                cancelled_loader = True
                raise
        t1 = asyncio.create_task(c.get_or_load("k", loader))
        await started.wait()
        t2 = asyncio.create_task(c.get_or_load("k", loader))
        await asyncio.sleep(0.02)
        t1.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t1
        await asyncio.sleep(0.02)
        release.set()
        assert await t2 == "survived"
        assert not cancelled_loader
        await c.close()
    asyncio.run(run())


def test_cancellation_all_waiters_cancels_loader_and_recovers():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        started = asyncio.Event()
        loader_cancelled = asyncio.Event()
        calls = 0
        async def loader():
            nonlocal calls
            calls += 1
            if calls == 1:
                started.set()
                try:
                    await asyncio.sleep(10)
                except asyncio.CancelledError:
                    loader_cancelled.set()
                    raise
            return "fresh-after-cancel"
        t1 = asyncio.create_task(c.get_or_load("k", loader))
        await started.wait()
        t2 = asyncio.create_task(c.get_or_load("k", loader))
        await asyncio.sleep(0.02)
        t1.cancel()
        t2.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t1
        with pytest.raises(asyncio.CancelledError):
            await t2
        await asyncio.wait_for(loader_cancelled.wait(), timeout=1.0)
        assert await c.get_or_load("k", loader) == "fresh-after-cancel"
        assert calls == 2
        await c.close()
    asyncio.run(run())


def test_exception_propagation_and_retry():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        started = asyncio.Event()
        release = asyncio.Event()
        calls = 0
        async def flaky():
            nonlocal calls
            calls += 1
            if calls == 1:
                started.set()
                await release.wait()
                raise RuntimeError("boom")
            return "recovered"
        t1 = asyncio.create_task(c.get_or_load("k", flaky))
        await started.wait()
        t2 = asyncio.create_task(c.get_or_load("k", flaky))
        await asyncio.sleep(0.02)
        release.set()
        for t in (t1, t2):
            with pytest.raises(RuntimeError, match="boom"):
                await t
        assert c.get_if_present("k") is None
        assert await c.get_or_load("k", flaky) == "recovered"
        await c.close()
    asyncio.run(run())


def test_invalidate_during_inflight_prevents_stale_write_and_splits_flight():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        s1 = asyncio.Event()
        r1 = asyncio.Event()
        calls = 0
        async def loader():
            nonlocal calls
            calls += 1
            n = calls
            if n == 1:
                s1.set()
                await r1.wait()
                return "stale_v1"
            return "fresh_v2"
        t1 = asyncio.create_task(c.get_or_load("k", loader))
        await s1.wait()
        c.invalidate("k")
        # New call after invalidate MUST NOT coalesce onto pre-invalidation flight
        v2 = await c.get_or_load("k", loader)
        assert v2 == "fresh_v2"
        r1.set()
        await t1  # old waiter completes
        # Cache must still hold fresh_v2, NOT overwritten by stale_v1
        assert c.get_if_present("k") == "fresh_v2"
        await c.close()
    asyncio.run(run())


def test_set_during_inflight_prevents_stale_overwrite():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, clock=clk)
        s1 = asyncio.Event()
        r1 = asyncio.Event()
        async def loader():
            s1.set()
            await r1.wait()
            return "from_loader"
        t1 = asyncio.create_task(c.get_or_load("k", loader))
        await s1.wait()
        c.set("k", "manual_override")
        r1.set()
        await t1
        assert c.get_if_present("k") == "manual_override"
        await c.close()
    asyncio.run(run())


def test_lru_eviction_and_expired_purge_first():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=2, ttl_s=10.0, clock=clk)
        c.set("a", 1)
        clk.advance(5.0)
        c.set("b", 2)
        # Touch 'a' so 'b' is LRU
        assert c.get_if_present("a") == 1
        c.set("c", 3)
        assert c.get_if_present("b") is None
        assert c.get_if_present("a") == 1
        assert c.get_if_present("c") == 3
        assert c.stats()["evictions"] == 1
        # Now let 'a' expire (stored at t=0, now t=5 -> advance 6 -> t=11, a expired, c still fresh)
        clk.advance(6.0)
        c.set("d", 4)
        # 'a' was expired so purging it must NOT increment evictions or evict 'c'
        assert c.get_if_present("c") == 3
        assert c.get_if_present("d") == 4
        assert c.stats()["evictions"] == 1
        await c.close()
    asyncio.run(run())


def test_swr_coalesced_background_refresh_and_error_swallow():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, swr_s=20.0, clock=clk)
        c.set("k", "v0")
        clk.advance(15.0)  # inside SWR window [10, 30)
        started = asyncio.Event()
        release = asyncio.Event()
        calls = 0
        async def refresh():
            nonlocal calls
            calls += 1
            started.set()
            await release.wait()
            return "v1"
        # Two concurrent stale hits return v0 immediately and trigger only 1 background refresh
        assert await c.get_or_load("k", refresh) == "v0"
        await started.wait()
        assert await c.get_or_load("k", refresh) == "v0"
        assert calls == 1
        assert c.stats()["stale_hits"] == 2
        release.set()
        await asyncio.sleep(0.05)
        assert c.get_if_present("k") == "v1"

        # Now test SWR error swallow
        clk.advance(15.0)
        async def bad_refresh():
            raise ValueError("bg fail")
        assert await c.get_or_load("k", bad_refresh) == "v1"
        await asyncio.sleep(0.05)
        # Old value kept while still inside SWR window
        assert c.get_if_present("k") == "v1"
        await c.close()
    asyncio.run(run())


def test_swr_past_window_blocks_for_fresh():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, swr_s=5.0, clock=clk)
        c.set("k", "old")
        clk.advance(15.0)  # age == ttl + swr -> expired miss
        async def load_new():
            return "brand_new"
        assert await c.get_or_load("k", load_new) == "brand_new"
        assert c.stats()["misses"] == 1
        await c.close()
    asyncio.run(run())


def test_swr_invalidated_before_bg_finishes():
    async def run():
        clk = FakeClock()
        c = AsyncCache(max_size=4, ttl_s=10.0, swr_s=20.0, clock=clk)
        c.set("k", "v0")
        clk.advance(15.0)
        started = asyncio.Event()
        release = asyncio.Event()
        async def bg():
            started.set()
            await release.wait()
            return "stale_bg"
        assert await c.get_or_load("k", bg) == "v0"
        await started.wait()
        c.invalidate("k")
        release.set()
        await asyncio.sleep(0.05)
        assert c.get_if_present("k") is None
        await c.close()
    asyncio.run(run())
"""


# ==============================================================================
# TASK 2: Mini SQL Query Engine Bug Hunt (4 subtle bugs across 4 files)
# ==============================================================================
TASK2_README = """# Task 2: Mini SQL Engine Bug Fixes

This small in-memory SQL engine (`lexer.py`, `parser.py`, `evaluator.py`, `engine.py`) has four reported correctness bugs:

1. **Operator precedence & associativity**: `NOT` / unary minus / `AND` / `OR` expressions evaluate with wrong precedence or associativity (e.g., `a = 1 OR b = 2 AND c = 3` and `NOT a = 1 AND b = 2` and `10 - 3 - 2`).
2. **Three-valued SQL NULL logic**: Comparisons and boolean logic with `NULL` don't follow SQL 3VL (`NULL = NULL` should be UNKNOWN/NULL not True; `IS NULL` / `IS NOT NULL` should return True/False; `NULL AND FALSE` -> `FALSE`; `NULL OR TRUE` -> `TRUE`; `NOT NULL` -> `NULL`; `WHERE` filters out both `FALSE` and `NULL`).
3. **Aggregation edge cases (`GROUP BY` / `HAVING` / `COUNT`)**: `COUNT(col)` vs `COUNT(*)` mishandles `NULL` values, and ungrouped aggregates over an empty table (e.g. `SELECT COUNT(*) FROM t WHERE 1 = 0`) should return 1 row (`COUNT(*) = 0`, `SUM/AVG/MIN/MAX = NULL`), whereas `GROUP BY` over an empty table returns 0 rows.
4. **LEFT JOIN predicate handling**: Filtering the right table in `WHERE` vs `ON` produces wrong rows (unmatched left rows are dropped when an `ON` condition fails, or kept when a `WHERE` condition fails).

Run `pytest` to see the failing reproduction tests, inspect all 4 modules, and fix all bugs cleanly without breaking valid queries.
"""

TASK2_LEXER = """from __future__ import annotations
from dataclasses import dataclass

KEYWORDS = {
    "SELECT", "FROM", "WHERE", "LEFT", "INNER", "JOIN", "ON",
    "GROUP", "BY", "HAVING", "ORDER", "ASC", "DESC",
    "AND", "OR", "NOT", "IS", "NULL", "TRUE", "FALSE", "AS",
}

@dataclass(frozen=True)
class Token:
    kind: str
    value: object

def tokenize(sql: str) -> list[Token]:
    tokens: list[Token] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        if ch.isspace():
            i += 1
            continue
        if ch in "(),.*+-/":
            tokens.append(Token(ch, ch))
            i += 1
            continue
        if sql[i:i+2] in ("<=", ">=", "<>", "!="):
            op = "<>" if sql[i:i+2] == "!=" else sql[i:i+2]
            tokens.append(Token("OP", op))
            i += 2
            continue
        if ch in "=<>":
            tokens.append(Token("OP", ch))
            i += 1
            continue
        if ch == "'":
            j = i + 1
            buf = []
            while j < n:
                if sql[j] == "'" and j + 1 < n and sql[j + 1] == "'":
                    buf.append("'")
                    j += 2
                elif sql[j] == "'":
                    break
                else:
                    buf.append(sql[j])
                    j += 1
            if j >= n:
                raise SyntaxError("Unterminated string literal")
            tokens.append(Token("STR", "".join(buf)))
            i = j + 1
            continue
        if ch.isdigit():
            j = i
            has_dot = False
            while j < n and (sql[j].isdigit() or (sql[j] == "." and not has_dot)):
                if sql[j] == ".":
                    has_dot = True
                j += 1
            raw = sql[i:j]
            tokens.append(Token("NUM", float(raw) if has_dot else int(raw)))
            i = j
            continue
        if ch.isalpha() or ch == "_":
            j = i
            while j < n and (sql[j].isalnum() or sql[j] == "_"):
                j += 1
            word = sql[i:j]
            up = word.upper()
            if up in KEYWORDS:
                tokens.append(Token(up, up))
            else:
                tokens.append(Token("IDENT", word))
            i = j
            continue
        raise SyntaxError(f"Unexpected character: {ch!r}")
    tokens.append(Token("EOF", None))
    return tokens
"""

TASK2_PARSER = """from __future__ import annotations
from dataclasses import dataclass
from lexer import Token, tokenize

@dataclass
class Literal:
    value: object

@dataclass
class Column:
    table: str | None
    name: str

@dataclass
class UnaryOp:
    op: str
    expr: object

@dataclass
class BinOp:
    op: str
    left: object
    right: object

@dataclass
class IsNull:
    expr: object
    negated: bool = False

@dataclass
class FuncCall:
    name: str
    arg: object  # '*' or expr

@dataclass
class SelectItem:
    expr: object
    alias: str | None = None

@dataclass
class JoinClause:
    kind: str  # 'INNER' or 'LEFT'
    table: str
    alias: str | None
    on: object

@dataclass
class Query:
    select: list[SelectItem]
    from_table: str
    from_alias: str | None
    joins: list[JoinClause]
    where: object | None
    group_by: list[object]
    having: object | None
    order_by: list[tuple[object, bool]]  # (expr, desc)


class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> Token:
        return self.tokens[self.pos]

    def eat(self, kind: str | None = None) -> Token:
        tok = self.tokens[self.pos]
        if kind is not None and tok.kind != kind:
            raise SyntaxError(f"Expected {kind}, got {tok}")
        self.pos += 1
        return tok

    def match(self, kind: str) -> bool:
        if self.peek().kind == kind:
            self.pos += 1
            return True
        return False

    def parse_query(self) -> Query:
        self.eat("SELECT")
        items = [self.parse_select_item()]
        while self.match(","):
            items.append(self.parse_select_item())
        self.eat("FROM")
        from_table = str(self.eat("IDENT").value)
        from_alias = self._opt_alias()
        joins: list[JoinClause] = []
        while self.peek().kind in ("LEFT", "INNER", "JOIN"):
            kind = "INNER"
            if self.match("LEFT"):
                kind = "LEFT"
            elif self.match("INNER"):
                kind = "INNER"
            self.eat("JOIN")
            jt = str(self.eat("IDENT").value)
            ja = self._opt_alias()
            self.eat("ON")
            on_expr = self.parse_expr()
            joins.append(JoinClause(kind, jt, ja, on_expr))
        where = self.parse_expr() if self.match("WHERE") else None
        group_by: list[object] = []
        if self.match("GROUP"):
            self.eat("BY")
            group_by.append(self.parse_expr())
            while self.match(","):
                group_by.append(self.parse_expr())
        having = self.parse_expr() if self.match("HAVING") else None
        order_by: list[tuple[object, bool]] = []
        if self.match("ORDER"):
            self.eat("BY")
            while True:
                e = self.parse_expr()
                desc = False
                if self.match("DESC"):
                    desc = True
                else:
                    self.match("ASC")
                order_by.append((e, desc))
                if not self.match(","):
                    break
        self.eat("EOF")
        return Query(items, from_table, from_alias, joins, where, group_by, having, order_by)

    def _opt_alias(self) -> str | None:
        if self.match("AS"):
            return str(self.eat("IDENT").value)
        if self.peek().kind == "IDENT":
            return str(self.eat("IDENT").value)
        return None

    def parse_select_item(self) -> SelectItem:
        if self.match("*"):
            return SelectItem(Column(None, "*"))
        expr = self.parse_expr()
        alias = None
        if self.match("AS"):
            alias = str(self.eat("IDENT").value)
        elif self.peek().kind == "IDENT":
            alias = str(self.eat("IDENT").value)
        return SelectItem(expr, alias)

    # BUG 1: Wrong precedence (AND/OR flat, NOT binds too loosely, subtraction right-associative!)
    def parse_expr(self) -> object:
        if self.match("NOT"):
            return UnaryOp("NOT", self.parse_expr())
        left = self.parse_comparison()
        while self.peek().kind in ("AND", "OR"):
            op = self.eat().kind
            right = self.parse_comparison()
            left = BinOp(op, left, right)
        return left

    def parse_comparison(self) -> object:
        left = self.parse_add()
        if self.match("IS"):
            neg = self.match("NOT")
            self.eat("NULL")
            return IsNull(left, negated=neg)
        if self.peek().kind == "OP":
            op = str(self.eat("OP").value)
            right = self.parse_add()
            return BinOp(op, left, right)
        return left

    def parse_add(self) -> object:
        left = self.parse_mul()
        if self.peek().kind in ("+", "-"):
            op = self.eat().kind
            right = self.parse_add()  # BUG: right-associative!
            return BinOp(op, left, right)
        return left

    def parse_mul(self) -> object:
        left = self.parse_unary()
        while self.peek().kind in ("*", "/"):
            op = self.eat().kind
            right = self.parse_unary()
            left = BinOp(op, left, right)
        return left

    def parse_unary(self) -> object:
        if self.match("-"):
            return UnaryOp("-", self.parse_unary())
        return self.parse_primary()

    def parse_primary(self) -> object:
        tok = self.peek()
        if tok.kind == "NUM":
            self.eat()
            return Literal(tok.value)
        if tok.kind == "STR":
            self.eat()
            return Literal(tok.value)
        if tok.kind == "TRUE":
            self.eat()
            return Literal(True)
        if tok.kind == "FALSE":
            self.eat()
            return Literal(False)
        if tok.kind == "NULL":
            self.eat()
            return Literal(None)
        if tok.kind == "(":
            self.eat("(")
            e = self.parse_expr()
            self.eat(")")
            return e
        if tok.kind == "IDENT":
            name = str(self.eat("IDENT").value)
            if self.match("("):
                if self.match("*"):
                    arg = "*"
                else:
                    arg = self.parse_expr()
                self.eat(")")
                return FuncCall(name.upper(), arg)
            if self.match("."):
                col = str(self.eat("IDENT").value)
                return Column(name, col)
            return Column(None, name)
        raise SyntaxError(f"Unexpected token in expression: {tok}")


def parse(sql: str) -> Query:
    return Parser(tokenize(sql)).parse_query()
"""

TASK2_EVALUATOR = """from __future__ import annotations
from parser import BinOp, Column, FuncCall, IsNull, Literal, UnaryOp


def resolve_column(row: dict, col: Column):
    if col.table is not None:
        key = f"{col.table}.{col.name}"
        if key in row:
            return row[key]
        raise KeyError(f"Unknown column {key}")
    if col.name in row:
        return row[col.name]
    matches = [v for k, v in row.items() if k.endswith(f".{col.name}")]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise KeyError(f"Ambiguous column {col.name}")
    raise KeyError(f"Unknown column {col.name}")


def eval_expr(expr: object, row: dict, group_rows: list[dict] | None = None):
    if isinstance(expr, Literal):
        return expr.value
    if isinstance(expr, Column):
        return resolve_column(row, expr)
    if isinstance(expr, IsNull):
        val = eval_expr(expr.expr, row, group_rows)
        is_null = val is None
        return (not is_null) if expr.negated else is_null
    if isinstance(expr, UnaryOp):
        v = eval_expr(expr.expr, row, group_rows)
        if expr.op == "-":
            return None if v is None else -v
        if expr.op == "NOT":
            # BUG 2a: Python truthiness treats NOT None as True!
            return not bool(v)
    if isinstance(expr, BinOp):
        lv = eval_expr(expr.left, row, group_rows)
        rv = eval_expr(expr.right, row, group_rows)
        if expr.op == "AND":
            # BUG 2b: Fails SQL 3VL (None AND False should be False, None AND True should be None)
            return bool(lv) and bool(rv)
        if expr.op == "OR":
            # BUG 2b: Fails SQL 3VL (None OR True should be True, None OR False should be None)
            return bool(lv) or bool(rv)
        if expr.op in ("=", "<>", "<", "<=", ">", ">="):
            # BUG 2c: None == None returns True instead of None!
            if expr.op == "=":
                return lv == rv
            if expr.op == "<>":
                return lv != rv
            if lv is None or rv is None:
                return False
            if expr.op == "<":
                return lv < rv
            if expr.op == "<=":
                return lv <= rv
            if expr.op == ">":
                return lv > rv
            if expr.op == ">=":
                return lv >= rv
        if lv is None or rv is None:
            return None
        if expr.op == "+":
            return lv + rv
        if expr.op == "-":
            return lv - rv
        if expr.op == "*":
            return lv * rv
        if expr.op == "/":
            return lv / rv
    if isinstance(expr, FuncCall):
        if group_rows is None:
            raise ValueError(f"Aggregate {expr.name} outside aggregation context")
        name = expr.name
        if name == "COUNT":
            # BUG 3a: COUNT(col) counts NULLs instead of non-NULLs!
            return len(group_rows)
        vals = [eval_expr(expr.arg, r) for r in group_rows]
        non_null = [v for v in vals if v is not None]
        if not non_null:
            return None
        if name == "SUM":
            return sum(non_null)
        if name == "AVG":
            return sum(non_null) / len(non_null)
        if name == "MIN":
            return min(non_null)
        if name == "MAX":
            return max(non_null)
        raise ValueError(f"Unknown function {name}")
    raise ValueError(f"Unsupported expr: {expr}")


def has_aggregate(expr: object) -> bool:
    if isinstance(expr, FuncCall):
        return True
    if isinstance(expr, (UnaryOp, IsNull)):
        return has_aggregate(expr.expr)
    if isinstance(expr, BinOp):
        return has_aggregate(expr.left) or has_aggregate(expr.right)
    return False
"""

TASK2_ENGINE = """from __future__ import annotations
from evaluator import eval_expr, has_aggregate
from parser import Column, FuncCall, Query, SelectItem, parse


def _prefix_row(table_ref: str, row: dict) -> dict:
    return {f"{table_ref}.{k}": v for k, v in row.items()}


def _null_row(table_ref: str, schema_cols: list[str]) -> dict:
    return {f"{table_ref}.{k}": None for k in schema_cols}


def _output_name(item: SelectItem, idx: int) -> str:
    if item.alias:
        return item.alias
    if isinstance(item.expr, Column):
        return item.expr.name
    if isinstance(item.expr, FuncCall):
        return f"{item.expr.name.lower()}_{idx}"
    return f"col_{idx}"


def execute(sql: str, tables: dict[str, list[dict]]) -> list[dict]:
    q = parse(sql)
    base_ref = q.from_alias or q.from_table
    rows = [_prefix_row(base_ref, r) for r in tables[q.from_table]]

    # Apply joins
    for j in q.joins:
        r_ref = j.alias or j.table
        r_raw = tables[j.table]
        r_cols = list(r_raw[0].keys()) if r_raw else []
        new_rows: list[dict] = []
        for lrow in rows:
            matched = False
            for r in r_raw:
                combined = {**lrow, **_prefix_row(r_ref, r)}
                # BUG 4a: Incorrectly mixes WHERE into join matching / drops left rows if WHERE fails early
                if eval_expr(j.on, combined) is True:
                    if q.where is not None and j.kind == "LEFT":
                        if eval_expr(q.where, combined) is not True:
                            continue
                    matched = True
                    new_rows.append(combined)
            if j.kind == "LEFT" and not matched:
                new_rows.append({**lrow, **_null_row(r_ref, r_cols)})
        rows = new_rows

    # BUG 4b: Skips WHERE when LEFT JOIN was present because it tried to push WHERE into join loop
    has_left = any(j.kind == "LEFT" for j in q.joins)
    if q.where is not None and not has_left:
        rows = [r for r in rows if eval_expr(q.where, r) is True]

    # Aggregation / Grouping
    is_agg = bool(q.group_by) or any(has_aggregate(it.expr) for it in q.select) or (
        q.having is not None and has_aggregate(q.having)
    )
    out: list[dict] = []
    if is_agg:
        groups: dict[tuple, list[dict]] = {}
        if q.group_by:
            for r in rows:
                key = tuple(eval_expr(g, r) for g in q.group_by)
                groups.setdefault(key, []).append(r)
        else:
            # BUG 3b: Empty input table with ungrouped aggregate skips producing the 1 aggregate row!
            if rows:
                groups[()] = rows

        for _, grp in groups.items():
            rep = grp[0] if grp else {}
            if q.having is not None:
                if eval_expr(q.having, rep, grp) is not True:
                    continue
            rec = {}
            for idx, item in enumerate(q.select):
                rec[_output_name(item, idx)] = eval_expr(item.expr, rep, grp)
            out.append(rec)
    else:
        for r in rows:
            rec = {}
            for idx, item in enumerate(q.select):
                if isinstance(item.expr, Column) and item.expr.name == "*":
                    for k, v in r.items():
                        rec[k.split(".", 1)[-1]] = v
                else:
                    rec[_output_name(item, idx)] = eval_expr(item.expr, r)
            out.append(rec)

    if q.order_by:
        # Sort stably from last key to first
        for expr, desc in reversed(q.order_by):
            def sort_key(rec_and_raw):
                rec, raw = rec_and_raw
                val = rec[expr.name] if isinstance(expr, Column) and expr.name in rec else eval_expr(expr, raw)
                return (val is None, val)
            if is_agg:
                out.sort(
                    key=lambda rec: (
                        (rec[expr.name] is None, rec[expr.name])
                        if isinstance(expr, Column) and expr.name in rec
                        else (False, 0)
                    ),
                    reverse=desc,
                )
            else:
                paired = list(zip(out, rows))
                paired.sort(key=sort_key, reverse=desc)
                out = [p[0] for p in paired]
                rows = [p[1] for p in paired]

    return out
"""

TASK2_REPRO_TEST = """from engine import execute

def test_repro_precedence():
    t = {"nums": [{"a": 1, "b": 0, "c": 0}]}
    # a = 1 OR b = 1 AND c = 1 => True OR (False AND False) => True
    res = execute("SELECT 10 - 3 - 2 AS x FROM nums WHERE a = 1 OR b = 1 AND c = 1", t)
    assert res == [{"x": 5}]

def test_repro_null_3vl():
    t = {"items": [{"id": 1, "x": None}, {"id": 2, "x": 5}]}
    assert execute("SELECT id FROM items WHERE x = NULL", t) == []
    assert execute("SELECT id FROM items WHERE x IS NULL", t) == [{"id": 1}]
    assert execute("SELECT id FROM items WHERE NOT (x = 5)", t) == []

def test_repro_count_and_empty_agg():
    t = {"items": [{"g": "a", "v": 10}, {"g": "a", "v": None}]}
    assert execute("SELECT COUNT(*) AS c_all, COUNT(v) AS c_v FROM items", t) == [{"c_all": 2, "c_v": 1}]
    assert execute("SELECT COUNT(*) AS c, SUM(v) AS s FROM items WHERE v > 999", t) == [{"c": 0, "s": None}]

def test_repro_left_join():
    t = {
        "u": [{"id": 1, "name": "alice"}, {"id": 2, "name": "bob"}],
        "o": [{"uid": 1, "status": "cancelled", "amt": 50}],
    }
    res = execute(
        "SELECT u.name, o.amt FROM u LEFT JOIN o ON u.id = o.uid AND o.status = 'paid' ORDER BY u.id",
        t,
    )
    assert res == [{"name": "alice", "amt": None}, {"name": "bob", "amt": None}]
    res2 = execute(
        "SELECT u.name, o.amt FROM u LEFT JOIN o ON u.id = o.uid WHERE o.status IS NULL ORDER BY u.id",
        t,
    )
    assert res2 == [{"name": "bob", "amt": None}]
"""

TASK2_HIDDEN_TEST = """from engine import execute

def test_and_binds_tighter_than_or():
    t = {"t": [{"a": 1, "b": 0, "c": 0}, {"a": 0, "b": 1, "c": 0}, {"a": 0, "b": 1, "c": 1}]}
    res = execute("SELECT a, b, c FROM t WHERE a = 1 OR b = 1 AND c = 1", t)
    assert res == [{"a": 1, "b": 0, "c": 0}, {"a": 0, "b": 1, "c": 1}]

def test_not_binds_tighter_than_and_and_or():
    t = {"t": [{"id": 1, "a": 0, "b": 1}, {"id": 2, "a": 1, "b": 1}, {"id": 3, "a": 0, "b": 0}]}
    # NOT (a = 1) AND (b = 1) => only id 1
    assert execute("SELECT id FROM t WHERE NOT a = 1 AND b = 1", t) == [{"id": 1}]
    # NOT (a = 1) OR (b = 1) => id 1, 2, 3 (id 2 via b=1, id 1 & 3 via NOT a=1)
    assert execute("SELECT id FROM t WHERE NOT a = 1 OR b = 1 ORDER BY id", t) == [{"id": 1}, {"id": 2}, {"id": 3}]

def test_left_associative_sub_and_add():
    t = {"t": [{"a": 20, "b": 7, "c": 4, "d": 2}]}
    assert execute("SELECT a - b - c + d AS v FROM t", t) == [{"v": 11}]
    assert execute("SELECT -a + b AS v FROM t", t) == [{"v": -13}]

def test_sql_3vl_truth_table():
    t = {"t": [{"id": 1, "x": None}]}
    # NULL OR TRUE => TRUE
    assert execute("SELECT id FROM t WHERE x = 1 OR TRUE", t) == [{"id": 1}]
    # TRUE OR NULL => TRUE
    assert execute("SELECT id FROM t WHERE TRUE OR x = 1", t) == [{"id": 1}]
    # NOT (NULL AND FALSE) => NOT FALSE => TRUE!
    assert execute("SELECT id FROM t WHERE NOT (x = 1 AND FALSE)", t) == [{"id": 1}]
    # NOT (FALSE AND NULL) => NOT FALSE => TRUE!
    assert execute("SELECT id FROM t WHERE NOT (FALSE AND x = 1)", t) == [{"id": 1}]
    # NOT (NULL OR FALSE) => NOT NULL => NULL => filtered out
    assert execute("SELECT id FROM t WHERE NOT (x = 1 OR FALSE)", t) == []
    # NULL <> NULL => NULL => filtered out
    assert execute("SELECT id FROM t WHERE x <> NULL", t) == []
    # NULL < 5 => NULL; NOT (NULL < 5) => NULL => filtered out
    assert execute("SELECT id FROM t WHERE NOT (x < 5)", t) == []

def test_is_not_null():
    t = {"t": [{"id": 1, "x": None}, {"id": 2, "x": 0}]}
    assert execute("SELECT id FROM t WHERE x IS NOT NULL", t) == [{"id": 2}]

def test_grouped_count_all_nulls_and_having():
    t = {"t": [
        {"g": "a", "v": None},
        {"g": "a", "v": None},
        {"g": "b", "v": 10},
        {"g": "b", "v": None},
    ]}
    res = execute("SELECT g, COUNT(*) AS n, COUNT(v) AS nv, SUM(v) AS sv FROM t GROUP BY g HAVING COUNT(v) = 0", t)
    assert res == [{"g": "a", "n": 2, "nv": 0, "sv": None}]

def test_empty_table_group_by_vs_ungrouped():
    t = {"t": []}
    assert execute("SELECT COUNT(*) AS n, COUNT(v) AS nv, AVG(v) AS av FROM t", t) == [{"n": 0, "nv": 0, "av": None}]
    assert execute("SELECT g, COUNT(*) AS n FROM t GROUP BY g", t) == []
    assert execute("SELECT COUNT(*) AS n FROM t HAVING COUNT(*) > 0", t) == []
    assert execute("SELECT COUNT(*) AS n FROM t HAVING COUNT(*) = 0", t) == [{"n": 0}]

def test_left_join_where_filters_out_unmatched_when_right_col_required():
    t = {
        "u": [{"id": 1, "name": "a"}, {"id": 2, "name": "b"}, {"id": 3, "name": "c"}],
        "o": [{"uid": 1, "amt": 100}, {"uid": 2, "amt": 20}],
    }
    # WHERE o.amt > 50 must keep ONLY id=1 (unmatched id=3 has o.amt=NULL, filtered by WHERE!)
    res = execute("SELECT u.id, o.amt FROM u LEFT JOIN o ON u.id = o.uid WHERE o.amt > 50", t)
    assert res == [{"id": 1, "amt": 100}]
    # ON o.amt > 50 must keep ALL 3 users, with NULL amt for 2 and 3!
    res2 = execute("SELECT u.id, o.amt FROM u LEFT JOIN o ON u.id = o.uid AND o.amt > 50 ORDER BY u.id", t)
    assert res2 == [{"id": 1, "amt": 100}, {"id": 2, "amt": None}, {"id": 3, "amt": None}]

def test_left_join_with_right_table_empty():
    t = {"u": [{"id": 1}], "o": []}
    res = execute("SELECT u.id FROM u LEFT JOIN o ON u.id = o.uid", t)
    assert res == [{"id": 1}]
"""


# ==============================================================================
# TASK 3: ~35K-token Multi-Module Ledger/Billing Microservice (3 subtle bugs)
# ==============================================================================
TASK3_README = """# Task 3: Production Billing & Ledger Service Bug Hunt

This multi-module billing/ledger service (`billing/`) has three subtle production issues reported by customers:

1. **Discounts / Invoice Totals**: When an invoice combines a percentage coupon with a fixed-amount coupon on multi-quantity line items, totals drift by 1–2 cents or apply the fixed discount before the percentage cap, causing negative/inconsistent totals and failing the accounting invariant `subtotal - discount_total + tax_total == grand_total`.
2. **Cross-Tenant Tax Leakage**: After generating an invoice for a tenant that specifies a custom `region_override` tax rate, subsequent invoices for OTHER tenants in the same region silently receive the overridden rate instead of the standard schedule!
3. **Ledger Pagination Missing Entries**: Paginating through `LedgerStore.list_entries(limit=...)` silently skips ledger entries whenever two or more entries share the exact same `created_at` timestamp across a page boundary.

Investigate the codebase, find and fix all three bugs cleanly, and make sure `pytest` passes.
"""

def _make_filler_module(mod_name: str, seed_offset: int, n_funcs: int = 28) -> str:
    lines = [
        f'"""Domain support module: {mod_name}."""',
        "from __future__ import annotations",
        "from dataclasses import dataclass, field",
        "from decimal import Decimal",
        "from typing import Any",
        "",
        f"@dataclass(frozen=True)",
        f"class {mod_name.title().replace('_', '')}Record:",
        "    record_id: str",
        "    tenant_id: str",
        "    region: str",
        "    amount: Decimal",
        "    tags: tuple[str, ...] = ()",
        "",
    ]
    for i in range(n_funcs):
        code = seed_offset + i
        lines.append(
            f"def validate_{mod_name}_rule_{i:02d}(tenant_id: str, amount: Decimal, metadata: dict[str, Any] | None = None) -> dict[str, Any]:\n"
            f'    """Evaluate compliance rule {code} for {mod_name}."""\n'
            f"    meta = metadata or {{}}\n"
            f"    threshold = Decimal('{100 + (code * 17) % 900}.00')\n"
            f"    flags = []\n"
            f"    if amount < Decimal('0.00'):\n"
            f"        flags.append('negative_amount')\n"
            f"    if amount > threshold and not meta.get('approved_by'):\n"
            f"        flags.append('requires_secondary_approval')\n"
            f"    if not tenant_id or len(tenant_id) < 3:\n"
            f"        flags.append('invalid_tenant_id')\n"
            f"    return {{'rule': '{mod_name}_{i:02d}', 'tenant_id': tenant_id, 'ok': not flags, 'flags': flags, 'threshold': str(threshold)}}\n"
        )
    return "\n".join(lines) + "\n"


TASK3_PRICING = """from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


def quantize_cents(amount: Decimal) -> Decimal:
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class LineItem:
    sku: str
    description: str
    unit_price: Decimal
    quantity: int
    taxable: bool = True

    def line_subtotal(self) -> Decimal:
        # BUG 1a: Uses float multiplication before converting back to Decimal, causing binary float drift!
        return quantize_cents(Decimal(str(float(self.unit_price) * self.quantity)))


@dataclass(frozen=True)
class Coupon:
    code: str
    percent_off: Decimal = Decimal("0")  # e.g. Decimal("15") for 15%
    fixed_off: Decimal = Decimal("0")    # e.g. Decimal("10.00")
    max_discount: Decimal | None = None  # optional cap on this coupon's total discount
"""

TASK3_DISCOUNTS = """from __future__ import annotations
from decimal import Decimal
from billing.pricing import Coupon, quantize_cents


def compute_discount(subtotal: Decimal, coupons: list[Coupon]) -> Decimal:
    \"\"\"Apply coupons to subtotal.
    Business rules:
    - Percentage coupons apply first (each on remaining subtotal, quantized to cents, capped by coupon.max_discount if set).
    - Fixed-amount coupons apply after percentage coupons (capped by coupon.max_discount if set).
    - Total discount can never exceed subtotal (never negative net total) and must be quantized to cents.
    \"\"\"
    remaining = subtotal
    total_discount = Decimal("0.00")
    # BUG 1b: Applies coupons in arbitrary input order (fixed before percent if given first),
    # ignores max_discount on percent coupons, and doesn't clamp total_discount <= subtotal!
    for c in coupons:
        if c.fixed_off > 0:
            d = quantize_cents(c.fixed_off)
            if c.max_discount is not None:
                d = min(d, quantize_cents(c.max_discount))
            total_discount += d
            remaining -= d
        if c.percent_off > 0:
            # Float math drift + missing max_discount cap
            d = quantize_cents(Decimal(str(float(remaining) * (float(c.percent_off) / 100.0))))
            total_discount += d
            remaining -= d
    return quantize_cents(total_discount)
"""

TASK3_TAX = """from __future__ import annotations
from decimal import Decimal
from billing.pricing import quantize_cents

DEFAULT_TAX_RATES: dict[str, Decimal] = {
    "US-CA": Decimal("0.0825"),
    "US-NY": Decimal("0.08875"),
    "EU-FI": Decimal("0.255"),
    "EU-DE": Decimal("0.19"),
    "UK": Decimal("0.20"),
    "ZERO": Decimal("0.00"),
}


class TaxEngine:
    def __init__(self, base_rates: dict[str, Decimal] | None = None):
        # BUG 2: Keeps a direct reference to DEFAULT_TAX_RATES / caller dict and mutates it in place!
        self._rates = base_rates if base_rates is not None else DEFAULT_TAX_RATES

    def rate_for(self, region: str, region_override: dict[str, Decimal] | None = None) -> Decimal:
        if region_override:
            # BUG 2: Mutates self._rates in place, poisoning all future tenants & DEFAULT_TAX_RATES!
            self._rates.update(region_override)
        return self._rates.get(region, Decimal("0.00"))

    def compute_tax(
        self,
        taxable_amount: Decimal,
        region: str,
        region_override: dict[str, Decimal] | None = None,
    ) -> Decimal:
        if taxable_amount <= Decimal("0.00"):
            return Decimal("0.00")
        rate = self.rate_for(region, region_override=region_override)
        return quantize_cents(taxable_amount * rate)
"""

TASK3_INVOICE = """from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from billing.discounts import compute_discount
from billing.pricing import Coupon, LineItem, quantize_cents
from billing.tax_engine import TaxEngine


@dataclass(frozen=True)
class InvoiceSummary:
    tenant_id: str
    region: str
    subtotal: Decimal
    discount_total: Decimal
    taxable_net: Decimal
    tax_total: Decimal
    grand_total: Decimal


class InvoiceService:
    def __init__(self, tax_engine: TaxEngine | None = None):
        self.tax_engine = tax_engine or TaxEngine()

    def build_invoice(
        self,
        tenant_id: str,
        region: str,
        items: list[LineItem],
        coupons: list[Coupon] | None = None,
        region_override: dict[str, Decimal] | None = None,
    ) -> InvoiceSummary:
        coupons = coupons or []
        subtotal = sum((it.line_subtotal() for it in items), Decimal("0.00"))
        subtotal = quantize_cents(subtotal)
        discount_total = compute_discount(subtotal, coupons)

        taxable_sub = sum((it.line_subtotal() for it in items if it.taxable), Decimal("0.00"))
        if subtotal > Decimal("0.00") and taxable_sub > Decimal("0.00"):
            taxable_share = taxable_sub / subtotal
            taxable_discount = quantize_cents(discount_total * taxable_share)
            taxable_net = max(Decimal("0.00"), quantize_cents(taxable_sub - taxable_discount))
        else:
            taxable_net = Decimal("0.00")

        tax_total = self.tax_engine.compute_tax(taxable_net, region, region_override=region_override)
        grand_total = quantize_cents(subtotal - discount_total + tax_total)
        return InvoiceSummary(
            tenant_id=tenant_id,
            region=region,
            subtotal=subtotal,
            discount_total=discount_total,
            taxable_net=taxable_net,
            tax_total=tax_total,
            grand_total=grand_total,
        )
"""

TASK3_LEDGER = """from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class LedgerEntry:
    entry_id: str
    tenant_id: str
    created_at: int  # epoch milliseconds
    amount: Decimal
    memo: str = ""


class LedgerStore:
    def __init__(self):
        self._entries: list[LedgerEntry] = []

    def append(self, entry: LedgerEntry) -> None:
        self._entries.append(entry)

    def list_entries(
        self,
        tenant_id: str,
        limit: int = 50,
        cursor: str | None = None,
    ) -> tuple[list[LedgerEntry], str | None]:
        \"\"\"Return entries for tenant ordered by (created_at ASC, entry_id ASC).
        Returns (page_entries, next_cursor). next_cursor is None when no more entries remain.
        \"\"\"
        if limit < 1:
            raise ValueError("limit must be >= 1")
        tenant_rows = [e for e in self._entries if e.tenant_id == tenant_id]
        tenant_rows.sort(key=lambda e: (e.created_at, e.entry_id))

        # BUG 3: Cursor encodes only created_at and filters with strictly `>`!
        # When multiple entries share created_at across a page boundary, the remaining
        # entries at that timestamp are silently skipped!
        if cursor is not None:
            ts = int(cursor)
            tenant_rows = [e for e in tenant_rows if e.created_at > ts]

        page = tenant_rows[:limit]
        has_more = len(tenant_rows) > limit
        next_cursor = str(page[-1].created_at) if (has_more and page) else None
        return page, next_cursor
"""

TASK3_SMOKE_TEST = """from decimal import Decimal
from billing.invoice import InvoiceService
from billing.ledger_store import LedgerEntry, LedgerStore
from billing.pricing import Coupon, LineItem


def test_smoke_invoice():
    svc = InvoiceService()
    inv = svc.build_invoice(
        tenant_id="t1",
        region="EU-DE",
        items=[LineItem("sku1", "Widget", Decimal("10.00"), 2)],
    )
    assert inv.subtotal == Decimal("20.00")
    assert inv.tax_total == Decimal("3.80")
    assert inv.grand_total == Decimal("23.80")


def test_smoke_ledger_unique_ts():
    store = LedgerStore()
    for i in range(5):
        store.append(LedgerEntry(f"e{i}", "t1", 1000 + i, Decimal("1.00")))
    p1, c1 = store.list_entries("t1", limit=3)
    assert [e.entry_id for e in p1] == ["e0", "e1", "e2"]
    assert c1 is not None
    p2, c2 = store.list_entries("t1", limit=3, cursor=c1)
    assert [e.entry_id for e in p2] == ["e3", "e4"]
    assert c2 is None
"""

TASK3_HIDDEN_TEST = """from decimal import Decimal
from billing.discounts import compute_discount
from billing.invoice import InvoiceService
from billing.ledger_store import LedgerEntry, LedgerStore
from billing.pricing import Coupon, LineItem
from billing.tax_engine import DEFAULT_TAX_RATES, TaxEngine


def test_decimal_precision_no_float_drift():
    # 0.145 * 1000 = 145.00; float(19.99) * 3 = 59.97; 1.005 * 2 = 2.01 (float gives 2.0099999999999998)
    it = LineItem("x", "Precision", Decimal("1.005"), 1)
    assert it.line_subtotal() == Decimal("1.01")
    it2 = LineItem("y", "Multi", Decimal("0.29"), 100)
    assert it2.line_subtotal() == Decimal("29.00")


def test_coupon_order_percent_before_fixed_and_cap_and_clamp():
    # Even if fixed coupon is listed first, percent applies BEFORE fixed
    c_fixed = Coupon("FIX10", fixed_off=Decimal("10.00"))
    c_pct = Coupon("PCT20", percent_off=Decimal("20"), max_discount=Decimal("15.00"))
    # Subtotal = 100.00 -> 20% = 20.00 capped to 15.00 (remaining 85.00) -> fixed 10.00 -> total discount = 25.00
    d = compute_discount(Decimal("100.00"), [c_fixed, c_pct])
    assert d == Decimal("25.00")

    # Without cap: 100.00 -> 10% = 10.00 -> fixed 10.00 -> total 20.00 (NOT (100-10)*10% + 10 = 19.00!)
    d2 = compute_discount(Decimal("100.00"), [Coupon("F", fixed_off=Decimal("10.00")), Coupon("P", percent_off=Decimal("10"))])
    assert d2 == Decimal("20.00")

    # Clamped at subtotal (never negative net)
    d3 = compute_discount(Decimal("15.00"), [Coupon("BIG", fixed_off=Decimal("50.00"))])
    assert d3 == Decimal("15.00")


def test_invoice_accounting_invariant_with_mixed_coupons():
    svc = InvoiceService()
    inv = svc.build_invoice(
        tenant_id="acme",
        region="EU-FI",
        items=[
            LineItem("a", "A", Decimal("33.33"), 3),
            LineItem("b", "B", Decimal("0.29"), 10),
        ],
        coupons=[
            Coupon("F5", fixed_off=Decimal("5.00")),
            Coupon("P15", percent_off=Decimal("15"), max_discount=Decimal("12.00")),
        ],
    )
    assert inv.subtotal == Decimal("102.89")
    assert inv.discount_total == Decimal("17.00")
    assert inv.subtotal - inv.discount_total + inv.tax_total == inv.grand_total
    assert inv.grand_total >= Decimal("0.00")


def test_tax_override_does_not_leak_across_tenants_or_instances():
    orig_fi = DEFAULT_TAX_RATES["EU-FI"]
    eng = TaxEngine()
    svc = InvoiceService(tax_engine=eng)
    inv_special = svc.build_invoice(
        tenant_id="vip",
        region="EU-FI",
        items=[LineItem("a", "A", Decimal("100.00"), 1)],
        region_override={"EU-FI": Decimal("0.05")},
    )
    assert inv_special.tax_total == Decimal("5.00")

    # Next tenant on same engine must still see standard 25.5%!
    inv_normal = svc.build_invoice(
        tenant_id="regular",
        region="EU-FI",
        items=[LineItem("a", "A", Decimal("100.00"), 1)],
    )
    assert inv_normal.tax_total == Decimal("25.50")

    # Global DEFAULT_TAX_RATES must not have been mutated!
    assert DEFAULT_TAX_RATES["EU-FI"] == orig_fi


def test_ledger_pagination_duplicate_timestamps_no_skips_no_dupes():
    store = LedgerStore()
    # 7 entries: 4 share ts=2000, 2 share ts=3000, 1 at ts=1000
    entries = [
        LedgerEntry("e5", "t1", 2000, Decimal("5")),
        LedgerEntry("e2", "t1", 2000, Decimal("2")),
        LedgerEntry("e1", "t1", 1000, Decimal("1")),
        LedgerEntry("e4", "t1", 2000, Decimal("4")),
        LedgerEntry("e3", "t1", 2000, Decimal("3")),
        LedgerEntry("e7", "t1", 3000, Decimal("7")),
        LedgerEntry("e6", "t1", 3000, Decimal("6")),
        LedgerEntry("other", "t2", 2000, Decimal("99")),
    ]
    for e in entries:
        store.append(e)

    for page_size in (1, 2, 3, 4, 7, 10):
        collected = []
        cursor = None
        seen_pages = 0
        while True:
            page, cursor = store.list_entries("t1", limit=page_size, cursor=cursor)
            collected.extend(page)
            seen_pages += 1
            assert seen_pages <= 20, "Infinite pagination loop!"
            if cursor is None:
                break
        assert [e.entry_id for e in collected] == ["e1", "e2", "e3", "e4", "e5", "e6", "e7"]


def test_ledger_exact_page_boundary_returns_none_cursor():
    store = LedgerStore()
    store.append(LedgerEntry("a", "t1", 100, Decimal("1")))
    store.append(LedgerEntry("b", "t1", 100, Decimal("2")))
    page, cursor = store.list_entries("t1", limit=2)
    assert [e.entry_id for e in page] == ["a", "b"]
    assert cursor is None
"""


def build_task1(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK1_SPEC)
    (dest / "cache.py").write_text(TASK1_CACHE_STUB)
    (dest / "tests").mkdir(exist_ok=True)
    (dest / "tests" / "test_basic.py").write_text(TASK1_BASIC_TEST)


def build_task2(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK2_README)
    (dest / "lexer.py").write_text(TASK2_LEXER)
    (dest / "parser.py").write_text(TASK2_PARSER)
    (dest / "evaluator.py").write_text(TASK2_EVALUATOR)
    (dest / "engine.py").write_text(TASK2_ENGINE)
    (dest / "tests").mkdir(exist_ok=True)
    (dest / "tests" / "test_repro.py").write_text(TASK2_REPRO_TEST)


def build_task3(dest: Path) -> None:
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK3_README)
    pkg = dest / "billing"
    pkg.mkdir(exist_ok=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "pricing.py").write_text(TASK3_PRICING)
    (pkg / "discounts.py").write_text(TASK3_DISCOUNTS)
    (pkg / "tax_engine.py").write_text(TASK3_TAX)
    (pkg / "invoice.py").write_text(TASK3_INVOICE)
    (pkg / "ledger_store.py").write_text(TASK3_LEDGER)
    # Generate 10 realistic support modules (~35K tokens total repo size)
    support_mods = [
        "audit_trail", "currency_fx", "dunning_policy", "entitlements",
        "export_csv", "fraud_checks", "payment_gateway", "proration",
        "subscription_plan", "webhook_dispatch",
    ]
    for idx, m in enumerate(support_mods):
        (pkg / f"{m}.py").write_text(_make_filler_module(m, seed_offset=(idx + 1) * 100, n_funcs=26))
    (dest / "tests").mkdir(exist_ok=True)
    (dest / "tests" / "test_smoke.py").write_text(TASK3_SMOKE_TEST)


def main():
    if WORKSPACES.exists():
        shutil.rmtree(WORKSPACES)
    if HIDDEN.exists():
        shutil.rmtree(HIDDEN)
    HIDDEN.mkdir(parents=True, exist_ok=True)

    for runner in ("nemochonk", "neon"):
        build_task1(WORKSPACES / runner / "task1_async_cache")
        build_task2(WORKSPACES / runner / "task2_mini_sql")
        build_task3(WORKSPACES / runner / "task3_ledger_repo")

    (HIDDEN / "test_task1_hidden.py").write_text(TASK1_HIDDEN_TEST)
    (HIDDEN / "test_task2_hidden.py").write_text(TASK2_HIDDEN_TEST)
    (HIDDEN / "test_task3_hidden.py").write_text(TASK3_HIDDEN_TEST)

    t3_bytes = sum(p.stat().st_size for p in (WORKSPACES / "nemochonk" / "task3_ledger_repo").rglob("*.py"))
    print(f"Created workspaces under {WORKSPACES} and hidden tests under {HIDDEN}")
    print(f"Task 3 repo python size: {t3_bytes:,} bytes (~{t3_bytes // 3.6:,.0f} tokens)")


if __name__ == "__main__":
    main()
