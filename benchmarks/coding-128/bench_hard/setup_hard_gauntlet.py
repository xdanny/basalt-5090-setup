#!/usr/bin/env python3
"""Stage 2 Hard Coding Gauntlet (4 frontier-difficulty tasks, 48 hidden tests)
designed to separate NemoChonk Nano 95B, Qwen4-35B-A3B, and Muse Glimmer 1.5 (30B dense)."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
MODELS = ["muse", "qwen4", "nemochonk"]

# =============================================================================
# HARD 1: RGA Text CRDT with Causal Delivery Buffering & SEC Fuzzing
# =============================================================================

HARD1_README = """# Hard Task 1: RGA Text CRDT with Causal Delivery & Tombstones

Implement a Replicated Growable Array (RGA) collaborative text CRDT in `crdt.py` satisfying
Strong Eventual Consistency (SEC) under arbitrary message reordering, duplication, concurrent
insertions at the same position, and concurrent delete-before-insert arrivals.

## Required Public API (`crdt.py`)

```python
@dataclass(frozen=True)
class OpId:
    lamport: int   # strictly positive monotonic Lamport timestamp (1, 2, ...)
    replica: str   # replica identifier

@dataclass(frozen=True)
class InsertOp:
    op_id: OpId
    after: OpId | None  # ID of the visible or tombstone element immediately to the left, or None for head
    char: str           # single character

@dataclass(frozen=True)
class DeleteOp:
    op_id: OpId         # Lamport timestamp of the delete operation itself
    target: OpId        # ID of the character to delete

Op = InsertOp | DeleteOp

class RGADocument:
    def __init__(self, replica_id: str) -> None: ...

    def local_insert(self, visible_index: int, char: str) -> InsertOp:
        \"\"\"Insert single character `char` at 0-based `visible_index` (0 <= visible_index <= len(text())).
        Raise IndexError if out of bounds, ValueError if len(char) != 1.
        Increments local Lamport clock, applies locally, and returns InsertOp to broadcast.\"\"\"

    def local_delete(self, visible_index: int) -> DeleteOp:
        \"\"\"Delete visible character at 0-based `visible_index` (0 <= visible_index < len(text())).
        Raise IndexError if out of bounds.
        Increments local Lamport clock, marks tombstone locally, and returns DeleteOp to broadcast.\"\"\"

    def apply_remote(self, op: Op) -> bool:
        \"\"\"Apply (or buffer if causally unready) a remote InsertOp or DeleteOp.
        - Must update local Lamport clock: clock = max(clock, op.op_id.lamport) on valid receipt.
        - Idempotent: applying the exact same OpId twice is a no-op returning False.
        - Causal buffering:
          * If InsertOp.after is not None and `after` has not yet been inserted into this replica's
            RGA sequence, buffer the op and return False; automatically drain and apply buffered ops
            as soon as their causal dependencies arrive!
          * If DeleteOp.target has not yet been inserted into this replica's RGA sequence, buffer
            (or record pending tombstone) so that when `target` arrives later it is immediately marked
            deleted and never appears in `text()`!
        - Returns True if the op was applied immediately (and triggers draining any newly-ready ops).\"\"\"

    def text(self) -> str:
        \"\"\"Return current visible document string (excluding tombstones).\"\"\"

    def pending_count(self) -> int:
        \"\"\"Return number of buffered ops still waiting on missing causal dependencies.\"\"\"
```

## Critical RGA Ordering Rule (Deterministic Convergence)
When inserting a new element `X` with `after = A` (where `A` is `None` for document start or an
existing `OpId`):
- Start right after `A` (or at index 0 if `A is None`).
- Scan right past any already-present siblings/subtrees whose `op_id` is **greater than** `X.op_id`
  under total order `(op_id.lamport, op_id.replica)`!
- Specifically, standard RGA insertion: scan right from `pos` while `seq[pos].op_id > X.op_id`
  (stopping as soon as we hit an element with `op_id < X.op_id` or end of list).
  Wait — verify carefully! Consider sequential typing `"ab"` by replica R1:
  - `'a'` has `(1, "R1")`, `after=None` -> `[a(1,R1)]`
  - `'b'` has `(2, "R1")`, `after=(1,R1)` -> starts after `a` -> `[a(1,R1), b(2,R1)]`
  - Now R2 concurrently inserts `'x'` with `(1, "R2")`, `after=None`:
    Since `(1, "R2") > (1, "R1")`, `'x'` goes BEFORE `'a'` -> `[x(1,R2), a(1,R1), b(2,R1)]`!
  - Now R2 types `'y'` with `(2, "R2")`, `after=(1,R2)`:
    Starts right after `x`, sees `a(1,R1) < (2,R2)` -> stops immediately -> `[x, y, a, b]`!
  - Now what if R1's `'b'` arrives AFTER `'x'`? `b` has `after=a`, starts right after `a`, list end -> `[x, y, a, b]`!
  - What if R3 concurrently inserts `'z'` with `(1, "R3")`, `after=None` AFTER `x, y, a, b`?
    Starts at 0, `x(1,R2) < (1,R3)` -> stops immediately -> `[z, x, y, a, b]`!
  - What if R0 concurrently inserts `'w'` with `(1, "R0")`, `after=None` AFTER `x(1,R2), y(2,R2), a(1,R1), b(2,R1)`?
    Starts at 0: `x(1,R2) > w(1,R0)` -> skip `x`; `y(2,R2) > w(1,R0)` -> skip `y`; `a(1,R1) > w(1,R0)` -> skip `a`; `b(2,R1) > w(1,R0)` -> skip `b` -> `[x, y, a, b, w]`!
  - Check reverse order (if `w` arrives first, then `x`, then `y`, then `a`, then `b`):
    `[w]` -> `x(1,R2) > w` so `[x, w]` -> `y(2,R2)` after `x`, `w < y` so `[x, y, w]` -> `a(1,R1)` after None: `x > a`, `y > a`, `w < a` -> `[x, y, a, w]` -> `b(2,R1)` after `a`, `w < b` -> `[x, y, a, b, w]`!
    **IDENTICAL!** That's the beauty of standard RGA (Roh et al. 2011): because every descendant of a node has a strictly larger Lamport timestamp than its ancestor, skipping while `cur.op_id > new.op_id` automatically skips entire subtrees of higher-ID siblings!

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

HARD1_STUB = """from __future__ import annotations

from dataclasses import dataclass
from typing import Union


@dataclass(frozen=True)
class OpId:
    lamport: int
    replica: str


@dataclass(frozen=True)
class InsertOp:
    op_id: OpId
    after: OpId | None
    char: str


@dataclass(frozen=True)
class DeleteOp:
    op_id: OpId
    target: OpId


Op = Union[InsertOp, DeleteOp]


class RGADocument:
    def __init__(self, replica_id: str) -> None:
        raise NotImplementedError

    def local_insert(self, visible_index: int, char: str) -> InsertOp:
        raise NotImplementedError

    def local_delete(self, visible_index: int) -> DeleteOp:
        raise NotImplementedError

    def apply_remote(self, op: Op) -> bool:
        raise NotImplementedError

    def text(self) -> str:
        raise NotImplementedError

    def pending_count(self) -> int:
        raise NotImplementedError
"""

HARD1_BASIC = """from crdt import RGADocument


def test_basic_two_replicas():
    a = RGADocument("A")
    b = RGADocument("B")
    op1 = a.local_insert(0, "h")
    op2 = a.local_insert(1, "i")
    b.apply_remote(op1)
    b.apply_remote(op2)
    assert a.text() == "hi"
    assert b.text() == "hi"
"""

HARD1_HIDDEN = """import random
import pytest
from crdt import DeleteOp, InsertOp, OpId, RGADocument


def test_validation_errors():
    doc = RGADocument("R1")
    with pytest.raises(ValueError):
        doc.local_insert(0, "")
    with pytest.raises(ValueError):
        doc.local_insert(0, "ab")
    with pytest.raises(IndexError):
        doc.local_insert(1, "a")
    with pytest.raises(IndexError):
        doc.local_insert(-1, "a")
    with pytest.raises(IndexError):
        doc.local_delete(0)


def test_concurrent_inserts_at_head_converge_regardless_of_order():
    a, b, c = RGADocument("A"), RGADocument("B"), RGADocument("C")
    ops_a = [a.local_insert(0, "a"), a.local_insert(1, "1")]
    ops_b = [b.local_insert(0, "b"), b.local_insert(1, "2")]
    ops_c = [c.local_insert(0, "c"), c.local_insert(1, "3")]

    all_ops = ops_a + ops_b + ops_c
    # Deliver in 3 completely different permutations
    for doc, perm in [
        (a, ops_b + ops_c),
        (b, list(reversed(ops_c)) + list(reversed(ops_a))),
        (c, [ops_a[1], ops_b[1], ops_a[0], ops_b[0]]),
    ]:
        for op in perm:
            doc.apply_remote(op)

    assert a.text() == b.text() == c.text() == "c3b2a1"
    assert a.pending_count() == b.pending_count() == c.pending_count() == 0


def test_out_of_order_causal_chain_buffering():
    a = RGADocument("A")
    ops = [a.local_insert(i, ch) for i, ch in enumerate("hello")]
    b = RGADocument("B")
    # Deliver completely backwards!
    for op in reversed(ops[1:]):
        assert b.apply_remote(op) is False
    assert b.pending_count() == 4
    assert b.text() == ""
    assert b.apply_remote(ops[0]) is True
    assert b.pending_count() == 0
    assert b.text() == "hello"


def test_delete_arrives_before_insert():
    a = RGADocument("A")
    ins = a.local_insert(0, "X")
    d = a.local_delete(0)
    b = RGADocument("B")
    b.apply_remote(d)
    assert b.text() == ""
    b.apply_remote(ins)
    assert b.text() == ""
    assert b.pending_count() == 0


def test_insert_after_deleted_tombstone():
    a = RGADocument("A")
    b = RGADocument("B")
    o1 = a.local_insert(0, "a")
    o2 = a.local_insert(1, "b")
    b.apply_remote(o1)
    b.apply_remote(o2)
    # A deletes 'a', concurrently B inserts 'X' after 'a'
    da = a.local_delete(0)
    ib = b.local_insert(1, "X")
    a.apply_remote(ib)
    b.apply_remote(da)
    assert a.text() == b.text() == "Xb"


def test_duplicate_ops_are_idempotent():
    a = RGADocument("A")
    b = RGADocument("B")
    o1 = a.local_insert(0, "z")
    d1 = a.local_delete(0)
    assert b.apply_remote(o1) is True
    assert b.apply_remote(o1) is False
    assert b.text() == "z"
    assert b.apply_remote(d1) is True
    assert b.apply_remote(d1) is False
    assert b.text() == ""


def test_lamport_clock_advances_on_remote_receive():
    a = RGADocument("A")
    b = RGADocument("B")
    ops = [a.local_insert(i, ch) for i, ch in enumerate("abcde")]  # lamport 1..5
    for op in ops:
        b.apply_remote(op)
    ob = b.local_insert(5, "!")
    assert ob.op_id.lamport == 6


def test_concurrent_deletes_of_same_char():
    a, b = RGADocument("A"), RGADocument("B")
    o = a.local_insert(0, "k")
    b.apply_remote(o)
    da = a.local_delete(0)
    db = b.local_delete(0)
    a.apply_remote(db)
    b.apply_remote(da)
    assert a.text() == b.text() == ""


def test_split_brain_5_replica_random_delivery_fuzz_seed1():
    _run_fuzz(seed=101, n_replicas=5, n_rounds=80)


def test_split_brain_5_replica_random_delivery_fuzz_seed2():
    _run_fuzz(seed=202, n_replicas=5, n_rounds=100)


def test_deep_interleaved_edits_and_deletes_fuzz_seed3():
    _run_fuzz(seed=303, n_replicas=4, n_rounds=120)


def test_heavy_duplicate_and_reverse_delivery_fuzz_seed4():
    _run_fuzz(seed=404, n_replicas=5, n_rounds=90, duplicate_prob=0.35)


def _run_fuzz(seed: int, n_replicas: int, n_rounds: int, duplicate_prob: float = 0.15):
    rng = random.Random(seed)
    docs = [RGADocument(f"R{i}") for i in range(n_replicas)]
    # In-flight network queues per destination replica
    inboxes: list[list] = [[] for _ in range(n_replicas)]

    for step in range(n_rounds):
        r = rng.randrange(n_replicas)
        doc = docs[r]
        cur_len = len(doc.text())
        if cur_len == 0 or rng.random() < 0.72:
            pos = rng.randint(0, cur_len)
            ch = chr(ord("a") + (step % 26))
            op = doc.local_insert(pos, ch)
        else:
            pos = rng.randrange(cur_len)
            op = doc.local_delete(pos)
        for dst in range(n_replicas):
            if dst != r:
                inboxes[dst].append(op)
                if rng.random() < duplicate_prob:
                    inboxes[dst].append(op)

        # Partially deliver random out-of-order messages from inboxes
        for dst in range(n_replicas):
            if inboxes[dst] and rng.random() < 0.45:
                idx = rng.randrange(len(inboxes[dst]))
                msg = inboxes[dst].pop(idx)
                docs[dst].apply_remote(msg)

    # Drain all remaining messages in shuffled order
    for dst in range(n_replicas):
        rng.shuffle(inboxes[dst])
        for msg in inboxes[dst]:
            docs[dst].apply_remote(msg)

    texts = [d.text() for d in docs]
    assert len(set(texts)) == 1, f"Divergence: {texts}"
    assert all(d.pending_count() == 0 for d in docs)
"""


# =============================================================================
# HARD 2: Lexical-Closure Bytecode Compiler & TCO Stack VM with Exceptions
# =============================================================================

HARD2_README = """# Hard Task 2: Scripting Language Compiler & Bytecode VM (Closures, TCO, Exceptions)

Implement a lexer, recursive-descent parser, bytecode compiler, and stack-based virtual machine
in `vm.py` for a compact dynamically-typed expression/statement language.

## Required Public API (`vm.py`)

```python
class VMError(Exception):
    \"\"\"Raised on syntax errors, compile errors, or uncaught runtime errors.\"\"\"

def run_source(source: str):
    \"\"\"Compile `source` to bytecode and execute it in the VM.
    Returns the value of the last evaluated statement/expression (or None if none / no return).\"\"\"
```

## Language Specification

### Types & Literals
- Integers (`42`, `-7`), booleans (`true`, `false`), `null` (Python `None`), double-quoted strings
  (`"hello"`, supporting `\\n`, `\\t`, `\\"`, `\\\\`), lists (`[1, 2, 3]`, indexing `xs[i]`,
  `len(xs)`, `push(xs, v)` returning the list), functions/closures.

### Expressions & Precedence (lowest to highest)
1. Assignment: `ident = expr` (assigns to existing lexical local/upvalue/global, else VMError)
2. Logical OR: `a or b` (short-circuiting, returns truthy/falsy operand value or bool)
3. Logical AND: `a and b` (short-circuiting)
4. Equality: `==`, `!=`
5. Comparison: `<`, `<=`, `>`, `>=`
6. Additive: `+` (int addition OR string concatenation), `-`
7. Multiplicative: `*`, `/` (integer floor division, division by zero throws runtime exception `"div_by_zero"` catchable by `try`/`catch`!), `%`
8. Unary: `-x`, `not x`
9. Call & Index: `fn(a, b)`, `xs[i]` (out-of-bounds throws catchable runtime exception `"index_error"`)
10. Primary: literals, identifiers, `(expr)`, list literal `[e1, e2, ...]`, anonymous function
    `fn(p1, p2) { ... }`

### Statements
- `let x = expr;` (declares new variable in the current lexical block scope)
- `x = expr;` (updates existing binding in nearest enclosing scope)
- `fn name(p1, p2) { body }` (declares function in current scope — supports recursion!)
- `if (cond) { ... } else if (cond2) { ... } else { ... }` (else/else-if optional)
- `while (cond) { ... }`
- `return expr;` or `return;` (returns `None`)
- `throw expr;` (raises a catchable value; if uncaught at top level, raises `VMError(str(val))`)
- `try { ... } catch (e) { ... }` (binds thrown value to `e` inside catch block; MUST properly
  unwind multiple nested call frames AND close open upvalues when unwinding!)
- Bare expression statement: `expr;` (last top-level statement's value is returned by `run_source`
  if top-level finishes normally).
- Single-line comments: `// ...`

### Builtins
- `len(x)` (string or list length)
- `push(xs, v)` (appends `v` to list `xs` in-place and returns `xs`)
- `str(x)` (converts int/bool/null/str to string: `true`, `false`, `null`, digits)

### CRITICAL VM Requirements (Tested Directly!)
1. **True lexical closures with mutable upvalues:**
   - Inner functions capture outer variables by reference (shared cell/upvalue), so mutations
     inside one closure are visible to sibling closures sharing that scope, AND each iteration
     of a `while` loop that declares `let i = ...` inside the loop body creates a FRESH lexical
     binding per iteration (classic loop-closure capture test!).
2. **Proper Tail-Call Optimization (TCO):**
   - A `return f(args...);` in tail position (both self-recursion AND mutual recursion `even(n)` /
     `odd(n)`) MUST reuse the current VM call frame so calling `sum_to(50000, 0)` or
     `is_even(40000)` executes in O(1) stack space without hitting Python's recursion limit!
   - Note: `return f(x);` inside a `try` block must NOT break exception handling (either don't
     TCO out of an active `try` handler, or preserve the handler frame!).
3. **Bytecode VM loop (iterative, NOT tree-walking recursion):**
   - Must execute compiled bytecode iteratively so deep loops/TCO never blow Python's call stack.
4. **Cross-frame exception unwinding:**
   - `throw "boom";` thrown 5 call frames deep inside a `try { ... } catch (e) { ... }` unwinds
     all intermediate frames, restores the operand stack cleanly, and runs the `catch` handler!

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

HARD2_STUB = """from __future__ import annotations


class VMError(Exception):
    \"\"\"Raised on syntax errors, compile errors, or uncaught runtime errors.\"\"\"


def run_source(source: str):
    raise NotImplementedError
"""

HARD2_BASIC = """from vm import run_source


def test_basic_arithmetic_and_fn():
    src = '''
    fn add(a, b) {
        return a + b;
    }
    add(20, 22);
    '''
    assert run_source(src) == 42
"""

HARD2_HIDDEN = """import pytest
from vm import VMError, run_source


def test_shared_mutable_upvalues_across_sibling_closures():
    src = '''
    fn make_bank(initial) {
        let bal = initial;
        fn deposit(n) { bal = bal + n; return bal; }
        fn withdraw(n) { bal = bal - n; return bal; }
        fn get() { return bal; }
        return [deposit, withdraw, get];
    }
    let acct = make_bank(100);
    acct[0](50);
    acct[1](30);
    acct[2]();
    '''
    assert run_source(src) == 120


def test_loop_body_let_creates_fresh_closure_binding_per_iteration():
    src = '''
    let fns = [];
    let i = 0;
    while (i < 5) {
        let captured = i * 10;
        push(fns, fn() { return captured; });
        i = i + 1;
    }
    fns[0]() + fns[1]() + fns[2]() + fns[3]() + fns[4]();
    '''
    assert run_source(src) == 100


def test_deep_self_tail_recursion_50000_no_stack_overflow():
    src = '''
    fn sum_acc(n, acc) {
        if (n == 0) { return acc; }
        return sum_acc(n - 1, acc + n);
    }
    sum_acc(50000, 0);
    '''
    assert run_source(src) == 50000 * 50001 // 2


def test_deep_mutual_tail_recursion_40000():
    src = '''
    let is_odd = null;
    fn is_even(n) {
        if (n == 0) { return true; }
        return is_odd(n - 1);
    }
    is_odd = fn(n) {
        if (n == 0) { return false; }
        return is_even(n - 1);
    };
    is_even(40000);
    '''
    assert run_source(src) is True


def test_nested_multi_level_closures_and_shadowing():
    src = '''
    let x = 1;
    fn outer(a) {
        let y = a + x;
        fn mid(b) {
            let x = 100;
            fn inner(c) {
                y = y + 1;
                return x + y + b + c;
            }
            return inner;
        }
        return mid;
    }
    let f = outer(5)(10);
    let r1 = f(2);
    let r2 = f(3);
    r1 + r2 + x;
    '''
    # outer: y = 6. inner(2): y->7, returns 100+7+10+2=119. inner(3): y->8, returns 100+8+10+3=121. + outer x(1) = 241
    assert run_source(src) == 241


def test_cross_frame_exception_unwinding():
    src = '''
    let trace = "";
    fn level3(x) {
        trace = trace + "3";
        if (x < 0) { throw "neg:" + str(x); }
        return x * 2;
    }
    fn level2(x) {
        trace = trace + "2";
        let r = level3(x);
        trace = trace + "X";
        return r + 1;
    }
    fn level1(x) {
        trace = trace + "1";
        return level2(x);
    }
    let out = null;
    try {
        out = level1(-5);
    } catch (err) {
        out = trace + "|" + err;
    }
    out;
    '''
    assert run_source(src) == "123|neg:-5"


def test_exception_inside_tail_call_within_try_still_caught():
    src = '''
    fn boom(n) {
        if (n == 0) { throw "caught_me"; }
        return boom(n - 1);
    }
    fn wrapper() {
        try {
            return boom(10);
        } catch (e) {
            return "ok:" + e;
        }
    }
    wrapper();
    '''
    assert run_source(src) == "ok:caught_me"


def test_nested_try_catch_and_rethrow():
    src = '''
    let res = "";
    try {
        try {
            let x = 10 / 0;
        } catch (e1) {
            res = res + e1 + ">";
            throw "rethrown";
        }
    } catch (e2) {
        res = res + e2;
    }
    res;
    '''
    assert run_source(src) == "div_by_zero>rethrown"


def test_short_circuit_and_or_skip_side_effects():
    src = '''
    let calls = 0;
    fn bump(val) {
        calls = calls + 1;
        return val;
    }
    let a = false and bump(true);
    let b = true or bump(false);
    let c = true and bump(7);
    let d = false or bump(9);
    [calls, c, d];
    '''
    assert run_source(src) == [2, 7, 9]


def test_higher_order_quicksort_on_lists():
    src = '''
    fn filter(xs, pred) {
        let out = [];
        let i = 0;
        while (i < len(xs)) {
            if (pred(xs[i])) { push(out, xs[i]); }
            i = i + 1;
        }
        return out;
    }
    fn concat(a, b) {
        let out = [];
        let i = 0;
        while (i < len(a)) { push(out, a[i]); i = i + 1; }
        i = 0;
        while (i < len(b)) { push(out, b[i]); i = i + 1; }
        return out;
    }
    fn qsort(xs) {
        if (len(xs) <= 1) { return xs; }
        let p = xs[0];
        let rest = [];
        let i = 1;
        while (i < len(xs)) { push(rest, xs[i]); i = i + 1; }
        let lo = qsort(filter(rest, fn(v) { return v < p; }));
        let hi = qsort(filter(rest, fn(v) { return v >= p; }));
        return concat(concat(lo, [p]), hi);
    }
    qsort([9, 3, 7, 1, 8, 2, 5, 4, 6]);
    '''
    assert run_source(src) == [1, 2, 3, 4, 5, 6, 7, 8, 9]


def test_uncaught_throw_and_undefined_var_raise_vm_error():
    with pytest.raises(VMError):
        run_source('throw "fatal";')
    with pytest.raises(VMError):
        run_source('unknown_var = 5;')


def test_closure_captures_exception_variable_and_index_error():
    src = '''
    let getter = null;
    try {
        let xs = [1, 2];
        let bad = xs[99];
    } catch (err) {
        getter = fn() { return err; };
    }
    getter();
    '''
    assert run_source(src) == "index_error"
"""


# =============================================================================
# HARD 3: MVCC Transactional KV Store with Snapshot Isolation & SSI Write-Skew Detection
# =============================================================================

HARD3_README = """# Hard Task 3: MVCC Transactional KV Store with Snapshot Isolation & SSI

Implement an in-memory multi-version concurrency control (MVCC) transactional key-value database
in `mvcc_db.py` supporting:
- **Snapshot Isolation (SI)** (`serializable=False`)
- **Serializable Snapshot Isolation (SSI)** (`serializable=True`) that detects write-skew anomalies
  (including predicate/range-scan phantoms!)
- **Nested savepoints** (`savepoint` / `rollback_to`)
- **Version garbage collection** (`gc()`)

## Required Public API (`mvcc_db.py`)

```python
class ConflictError(Exception):
    \"\"\"Raised on commit when a write-write conflict or SSI serialization failure occurs.\"\"\"

class TxClosedError(Exception):
    \"\"\"Raised when using a transaction that has already committed or aborted.\"\"\"

class MVCCDatabase:
    def __init__(self) -> None: ...

    def begin(self, *, serializable: bool = False) -> Transaction:
        \"\"\"Start a new transaction at a fresh snapshot timestamp.\"\"\"

    def gc(self) -> int:
        \"\"\"Garbage-collect committed versions that are strictly shadowed by a newer committed
        version visible to ALL currently active transactions (or all future transactions if none
        are active). Returns the number of obsolete version entries reclaimed.\"\"\"

    def version_count(self, key: str) -> int:
        \"\"\"Return how many historical committed versions currently exist for `key` (for GC tests).\"\"\"

class Transaction:
    def get(self, key: str) -> str | None:
        \"\"\"Read `key` as of this transaction's snapshot, reflecting own uncommitted writes/deletes.\"\"\"

    def put(self, key: str, value: str) -> None:
        \"\"\"Buffer a write to `key` inside this transaction.\"\"\"

    def delete(self, key: str) -> None:
        \"\"\"Buffer a deletion (tombstone) of `key` inside this transaction.\"\"\"

    def scan(self, lo: str, hi: str) -> list[tuple[str, str]]:
        \"\"\"Return all live `(key, value)` pairs with `lo <= key <= hi`, sorted by key,
        as of this transaction's snapshot overlaid with its own uncommitted writes/deletes.\"\"\"

    def savepoint(self, name: str) -> None:
        \"\"\"Create (or overwrite) a named savepoint capturing the transaction's current write buffer.\"\"\"

    def rollback_to(self, name: str) -> None:
        \"\"\"Restore the transaction's uncommitted write buffer to `name` (and discard any newer
        savepoints created after `name`). Raise KeyError if `name` does not exist.\"\"\"

    def commit(self) -> None:
        \"\"\"Attempt to commit. On failure, abort the transaction (marking it closed) and raise ConflictError.\"\"\"

    def abort(self) -> None:
        \"\"\"Discard all uncommitted writes and mark the transaction closed.\"\"\"
```

## Exact Isolation Semantics

1. **Snapshot Isolation (`serializable=False`):**
   - Each transaction reads a consistent snapshot as of `begin()`: it sees all transactions that
     committed BEFORE `begin()`, plus its own writes; it NEVER sees uncommitted writes or writes
     committed after `begin()`.
   - **First-Committer-Wins (write-write conflict):** If transaction `T` wrote (put or deleted) any
     key `k` that was ALSO written by another transaction `U` that committed AFTER `T.start_ts`,
     then `T.commit()` MUST abort `T` and raise `ConflictError`.
   - Read-only transactions NEVER fail with `ConflictError` under SI.
   - Write skew (e.g. `T1` reads `a`, writes `b`; `T2` reads `b`, writes `a`) IS ALLOWED under
     `serializable=False`!

2. **Serializable Snapshot Isolation (`serializable=True`):**
   - Enforces all SI rules PLUS prevents serialization anomalies (including 2-tx write skew,
     3-tx read-write cycle, AND range-scan phantom write skew!).
   - Specifically: track each transaction's point read set (`get(k)`) AND scanned key ranges
     (`scan(lo, hi)`).
   - A `rw-antidependency` edge `T1 --rw--> T2` exists when `T1` read key `k` (or scanned a range
     `[lo, hi]` containing `k`) from a snapshot BEFORE `T2` committed, AND `T2` writes `k`.
   - Under `serializable=True`, `T.commit()` MUST reject (abort + raise `ConflictError`) whenever
     committing `T` would participate in a dangerous structure / serialization cycle (or, cleanly and
     sufficiently, whenever a committed concurrent transaction `U` wrote a key in `T`'s read set /
     scan range AND `T` wrote a key, OR `T` wrote a key in `U`'s read set / scan range where `U`
     already had an incoming/outgoing concurrent rw-edge — or exact cycle detection on the
     dependency graph of concurrent transactions, ensuring zero false negatives on write skew,
     3-way cycles, and range phantoms, while NOT spuriously aborting non-conflicting concurrent
     transactions on disjoint keys OR read-only transactions that have no cycle!).
   - **Important:** Do NOT over-abort! Two concurrent `serializable=True` transactions on DISJOINT
     keys (e.g. `T1` reads/writes `x`, `T2` reads/writes `y`), or two concurrent read-only
     transactions, or `T1` read-only + `T2` writing `x` (single rw-edge `T1 -> T2` with no cycle!),
     MUST BOTH COMMIT cleanly!

3. **Garbage Collection (`gc()`):**
   - Never drop the latest committed version visible to any active transaction (so active
     snapshots continue reading their exact historical values after `gc()`!).
   - When no active transaction can ever read an older superseded version, `gc()` reclaims it
     (so if key `k` was updated 10 times with no open transactions, `gc()` leaves only 1 version
     and returns 9).

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

HARD3_STUB = """from __future__ import annotations


class ConflictError(Exception):
    \"\"\"Raised on commit when a write-write conflict or SSI serialization failure occurs.\"\"\"


class TxClosedError(Exception):
    \"\"\"Raised when using a transaction that has already committed or aborted.\"\"\"


class Transaction:
    def get(self, key: str) -> str | None:
        raise NotImplementedError

    def put(self, key: str, value: str) -> None:
        raise NotImplementedError

    def delete(self, key: str) -> None:
        raise NotImplementedError

    def scan(self, lo: str, hi: str) -> list[tuple[str, str]]:
        raise NotImplementedError

    def savepoint(self, name: str) -> None:
        raise NotImplementedError

    def rollback_to(self, name: str) -> None:
        raise NotImplementedError

    def commit(self) -> None:
        raise NotImplementedError

    def abort(self) -> None:
        raise NotImplementedError


class MVCCDatabase:
    def __init__(self) -> None:
        raise NotImplementedError

    def begin(self, *, serializable: bool = False) -> Transaction:
        raise NotImplementedError

    def gc(self) -> int:
        raise NotImplementedError

    def version_count(self, key: str) -> int:
        raise NotImplementedError
"""

HARD3_BASIC = """from mvcc_db import MVCCDatabase


def test_basic_snapshot_read():
    db = MVCCDatabase()
    t1 = db.begin()
    t1.put("a", "1")
    t1.commit()
    t2 = db.begin()
    assert t2.get("a") == "1"
    t2.commit()
"""

HARD3_HIDDEN = """import pytest
from mvcc_db import ConflictError, MVCCDatabase, TxClosedError


def test_snapshot_repeatable_read_and_no_dirty_reads():
    db = MVCCDatabase()
    t0 = db.begin()
    t0.put("k", "v0")
    t0.commit()

    reader = db.begin()
    writer = db.begin()
    writer.put("k", "v1")
    assert reader.get("k") == "v0"
    writer.commit()
    # Reader still sees v0!
    assert reader.get("k") == "v0"
    reader.commit()

    fresh = db.begin()
    assert fresh.get("k") == "v1"
    fresh.commit()


def test_first_committer_wins_write_write_conflict():
    db = MVCCDatabase()
    t0 = db.begin()
    t0.put("x", "0")
    t0.commit()

    t1 = db.begin()
    t2 = db.begin()
    t1.put("x", "1")
    t2.put("x", "2")
    t1.commit()
    with pytest.raises(ConflictError):
        t2.commit()
    # t2 is now closed
    with pytest.raises(TxClosedError):
        t2.get("x")

    check = db.begin()
    assert check.get("x") == "1"


def test_write_skew_allowed_in_si_but_blocked_in_ssi():
    # Classic doctors-on-call anomaly
    for serializable in (False, True):
        db = MVCCDatabase()
        init = db.begin()
        init.put("doc_a", "on")
        init.put("doc_b", "on")
        init.commit()

        t1 = db.begin(serializable=serializable)
        t2 = db.begin(serializable=serializable)
        assert t1.get("doc_a") == "on" and t1.get("doc_b") == "on"
        assert t2.get("doc_a") == "on" and t2.get("doc_b") == "on"
        t1.put("doc_a", "off")
        t2.put("doc_b", "off")

        t1.commit()
        if serializable:
            with pytest.raises(ConflictError):
                t2.commit()
        else:
            t2.commit()
            chk = db.begin()
            assert chk.get("doc_a") == "off" and chk.get("doc_b") == "off"


def test_ssi_range_scan_phantom_write_skew_blocked():
    db = MVCCDatabase()
    init = db.begin()
    init.put("shift:1", "alice")
    init.commit()

    t1 = db.begin(serializable=True)
    t2 = db.begin(serializable=True)
    # Both scan [shift:0, shift:9] and see 1 person, then insert a competing record or delete
    assert t1.scan("shift:0", "shift:9") == [("shift:1", "alice")]
    assert t2.scan("shift:0", "shift:9") == [("shift:1", "alice")]
    t1.put("shift:2", "bob")
    t2.put("shift:3", "carol")

    t1.commit()
    with pytest.raises(ConflictError):
        t2.commit()


def test_ssi_3_transaction_rw_cycle_blocked():
    db = MVCCDatabase()
    init = db.begin()
    for k in ("a", "b", "c"):
        init.put(k, "0")
    init.commit()

    t1 = db.begin(serializable=True)
    t2 = db.begin(serializable=True)
    t3 = db.begin(serializable=True)
    _ = t1.get("a"); t1.put("b", "1")
    _ = t2.get("b"); t2.put("c", "1")
    _ = t3.get("c"); t3.put("a", "1")

    t1.commit()
    t2.commit()
    with pytest.raises(ConflictError):
        t3.commit()


def test_ssi_disjoint_keys_and_single_rw_edge_commit_cleanly():
    db = MVCCDatabase()
    init = db.begin()
    init.put("x", "1")
    init.put("y", "1")
    init.commit()

    # Disjoint read-write transactions must both succeed
    t1 = db.begin(serializable=True)
    t2 = db.begin(serializable=True)
    assert t1.get("x") == "1"
    assert t2.get("y") == "1"
    t1.put("x", "2")
    t2.put("y", "2")
    t1.commit()
    t2.commit()

    # Read-only + concurrent writer (single rw edge, NO cycle) must both succeed!
    ro = db.begin(serializable=True)
    wr = db.begin(serializable=True)
    assert ro.get("x") == "2"
    wr.put("x", "3")
    wr.commit()
    ro.commit()


def test_ssi_read_only_anomaly_3tx_blocked_or_safe():
    # Classic SSI read-only anomaly (Fekete et al.):
    # T1 reads x(0), y(0) -> writes y=1 -> commits
    # T2 reads x(0), y(0) -> writes x=1 (concurrent with T1)
    # Wait: T1 and T2 already form a 2-tx cycle if T2 reads y; test standard read-only anomaly:
    # T1 reads y(0), writes y=1 (no read of x)
    # T2 reads x(0), y(0), writes x=1 (after T1 started, before T1 commits -> T2 --rw--> T1)
    # T3 (read-only) starts after T1 commits, before T2 commits: reads x(0), y(1) (T3 --rw--> T2)
    # Wait: T1 wrote y, T3 read y (T1 --wr--> T3), T3 read x before T2 wrote x (T3 --rw--> T2), T2 read y before T1 wrote y (T2 --rw--> T1) -> cycle T1 -> T3 -> T2 -> T1!
    db = MVCCDatabase()
    init = db.begin()
    init.put("x", "0")
    init.put("y", "0")
    init.commit()

    t1 = db.begin(serializable=True)
    t2 = db.begin(serializable=True)
    assert t1.get("y") == "0"
    assert t2.get("x") == "0" and t2.get("y") == "0"
    t1.put("y", "1")
    t1.commit()

    t3 = db.begin(serializable=True)
    assert t3.get("x") == "0" and t3.get("y") == "1"

    t2.put("x", "1")
    # Either t2 or t3 must abort to prevent the read-only cycle!
    aborted = False
    try:
        t2.commit()
    except ConflictError:
        aborted = True
    if not aborted:
        with pytest.raises(ConflictError):
            t3.commit()
    else:
        t3.commit()


def test_scan_overlays_own_puts_and_deletes():
    db = MVCCDatabase()
    t0 = db.begin()
    for k, v in [("a", "1"), ("b", "2"), ("c", "3"), ("d", "4")]:
        t0.put(k, v)
    t0.commit()

    t = db.begin()
    t.delete("b")
    t.put("c", "30")
    t.put("bb", "22")
    assert t.scan("a", "c") == [("a", "1"), ("bb", "22"), ("c", "30")]
    assert t.get("b") is None
    t.commit()

    chk = db.begin()
    assert chk.scan("a", "z") == [("a", "1"), ("bb", "22"), ("c", "30"), ("d", "4")]


def test_nested_savepoints_and_rollback_to():
    db = MVCCDatabase()
    t = db.begin()
    t.put("a", "1")
    t.savepoint("sp1")
    t.put("a", "2")
    t.put("b", "2")
    t.savepoint("sp2")
    t.delete("a")
    t.put("c", "3")
    assert t.get("a") is None and t.get("c") == "3"

    t.rollback_to("sp1")
    assert t.get("a") == "1"
    assert t.get("b") is None
    assert t.get("c") is None
    # sp2 was created after sp1 and must have been discarded
    with pytest.raises(KeyError):
        t.rollback_to("sp2")
    t.commit()

    chk = db.begin()
    assert chk.scan("a", "z") == [("a", "1")]


def test_gc_preserves_active_snapshot_and_reclaims_obsolete():
    db = MVCCDatabase()
    for i in range(5):
        t = db.begin()
        t.put("k", f"v{i}")
        t.commit()
    assert db.version_count("k") == 5

    # Open snapshot at v4
    snap = db.begin()
    assert snap.get("k") == "v4"

    # Write v5, v6, v7 while snap is active
    for i in range(5, 8):
        t = db.begin()
        t.put("k", f"v{i}")
        t.commit()
    assert db.version_count("k") == 8

    # GC can reclaim v0..v3 (4 versions strictly older than snap's v4) AND v5..v6 (shadowed by v7 for all future tx? Wait: at least v0..v3!)
    reclaimed = db.gc()
    assert reclaimed >= 4
    assert snap.get("k") == "v4"
    snap.commit()

    # Now no active tx -> GC must leave exactly 1 version (v7)
    db.gc()
    assert db.version_count("k") == 1
    assert db.begin().get("k") == "v7"


def test_delete_write_write_conflict():
    db = MVCCDatabase()
    t0 = db.begin()
    t0.put("k", "v")
    t0.commit()

    t1 = db.begin()
    t2 = db.begin()
    t1.delete("k")
    t2.put("k", "v2")
    t1.commit()
    with pytest.raises(ConflictError):
        t2.commit()


def test_closed_tx_operations_raise():
    db = MVCCDatabase()
    t = db.begin()
    t.abort()
    for fn in [
        lambda: t.get("a"),
        lambda: t.put("a", "1"),
        lambda: t.delete("a"),
        lambda: t.scan("a", "z"),
        lambda: t.commit(),
    ]:
        with pytest.raises(TxClosedError):
            fn()
"""


# =============================================================================
# HARD 4: Pure-Python CDCL SAT Solver (2-Watched Literals + First-UIP + VSIDS)
# =============================================================================

HARD4_README = """# Hard Task 4: Fast Pure-Python CDCL SAT Solver

Implement a fast Conflict-Driven Clause Learning (CDCL) Boolean satisfiability solver in `sat.py`
using DIMACS-style integer literals (`1..N` for positive, `-1..-N` for negative).

## Required Public API (`sat.py`)

```python
def solve(num_vars: int, clauses: list[list[int]]) -> dict[int, bool] | None:
    \"\"\"Solve the CNF formula given `num_vars` (>= 0) and `clauses` (list of clauses, each a list
    of non-zero int literals in `[-num_vars, num_vars]`).

    Returns:
    - A dict mapping every variable `1..num_vars` to `bool` (`True` or `False`) that satisfies
      EVERY clause in `clauses`, if the formula is satisfiable.
    - `None` if the formula is unsatisfiable.

    Edge cases:
    - Empty clause `[]` in `clauses` -> immediately UNSAT (`None`).
    - Empty `clauses` list `[]` -> SAT (return `{v: False for v in range(1, num_vars + 1)}`).
    - Tautological clauses (containing both `x` and `-x`) and duplicate literals in a clause must
      be handled cleanly.
    - Pure unit clauses `[x]` and conflicting unit clauses `[x], [-x]` must be handled cleanly.
    \"\"\"
```

## Performance & Algorithmic Requirements
Your solver will be tested on **non-trivial SAT & UNSAT benchmarks** with strict time budgets
(< 2 seconds each in pure Python!), including:
- Pigeonhole principle `PHP(6, 5)` (30 vars, UNSAT — naive DPLL without clause learning is slow,
  CDCL with First-UIP clause learning solves it quickly!)
- Graph 3-coloring of non-3-colorable (Mycielski M4 / K4-containing) and 3-colorable (Petersen)
  graphs
- 12-Queens CNF encoding (144 vars, SAT)
- Random 3-SAT instances near the phase transition (60–75 variables, both SAT and UNSAT)
- Tseitin parity / XOR-chain UNSAT benchmarks (where clause learning shines)

To meet these time bounds in pure Python, implement real **CDCL**:
1. **Two-watched literals** unit propagation (avoiding scanning all clauses on every assignment)
2. **Implication graph + First-UIP conflict analysis** (1-UIP clause learning)
3. **Non-chronological backjumping** to the second-highest decision level in the learned clause
4. **VSIDS** (variable activity bumping on conflict + periodic decay) + **phase saving**
5. **Luby / geometric restarts** (preserving learned clauses and activities)

Only Python standard library is allowed (no external SAT libraries).

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

HARD4_STUB = """from __future__ import annotations


def solve(num_vars: int, clauses: list[list[int]]) -> dict[int, bool] | None:
    raise NotImplementedError
"""

HARD4_BASIC = """from sat import solve


def test_basic_sat_and_unsat():
    m = solve(2, [[1, 2], [-1, 2], [-2]])
    assert m is None
    m2 = solve(3, [[1, -2], [2, 3], [-1, -3]])
    assert m2 is not None
    for cl in [[1, -2], [2, 3], [-1, -3]]:
        assert any((m2[abs(l)] if l > 0 else not m2[abs(l)]) for l in cl)
"""

HARD4_HIDDEN = """import random
import time
from sat import solve


def _verify_model(num_vars: int, clauses: list[list[int]], model: dict[int, bool]):
    assert isinstance(model, dict)
    assert set(model.keys()) == set(range(1, num_vars + 1))
    assert all(isinstance(v, bool) for v in model.values())
    for cl in clauses:
        assert any((model[abs(lit)] if lit > 0 else not model[abs(lit)]) for lit in cl), f"Failed clause {cl}"


def _pigeonhole(pigeons: int, holes: int):
    # Variable (p, h) -> p * holes + h + 1
    def var(p, h):
        return p * holes + h + 1
    clauses = []
    # Every pigeon in at least one hole
    for p in range(pigeons):
        clauses.append([var(p, h) for h in range(holes)])
    # No two pigeons in same hole
    for h in range(holes):
        for p1 in range(pigeons):
            for p2 in range(p1 + 1, pigeons):
                clauses.append([-var(p1, h), -var(p2, h)])
    return pigeons * holes, clauses


def _n_queens(n: int):
    def var(r, c):
        return r * n + c + 1
    clauses = []
    for r in range(n):
        clauses.append([var(r, c) for c in range(n)])
        for c1 in range(n):
            for c2 in range(c1 + 1, n):
                clauses.append([-var(r, c1), -var(r, c2)])
    for c in range(n):
        for r1 in range(n):
            for r2 in range(r1 + 1, n):
                clauses.append([-var(r1, c), -var(r2, c)])
    for r1 in range(n):
        for c1 in range(n):
            for r2 in range(r1 + 1, n):
                d = r2 - r1
                if c1 + d < n:
                    clauses.append([-var(r1, c1), -var(r2, c1 + d)])
                if c1 - d >= 0:
                    clauses.append([-var(r1, c1), -var(r2, c1 - d)])
    return n * n, clauses


def _graph_k_coloring(n_nodes: int, edges: list[tuple[int, int]], k: int):
    def var(u, c):
        return u * k + c + 1
    clauses = []
    for u in range(n_nodes):
        clauses.append([var(u, c) for c in range(k)])
        for c1 in range(k):
            for c2 in range(c1 + 1, k):
                clauses.append([-var(u, c1), -var(u, c2)])
    for u, v in edges:
        for c in range(k):
            clauses.append([-var(u, c), -var(v, c)])
    return n_nodes * k, clauses


def test_edge_cases_empty_tautology_duplicates():
    assert solve(0, []) == {}
    assert solve(3, []) is not None and len(solve(3, [])) == 3
    assert solve(2, [[]]) is None
    assert solve(2, [[1, -1], [2, 2]]) is not None
    m = solve(2, [[1, -1], [2, 2]])
    _verify_model(2, [[1, -1], [2, 2]], m)
    assert solve(1, [[1], [-1]]) is None


def test_pigeonhole_5_4_unsat_fast():
    n, cls = _pigeonhole(5, 4)
    t0 = time.perf_counter()
    assert solve(n, cls) is None
    assert time.perf_counter() - t0 < 2.0


def test_pigeonhole_6_5_unsat_fast():
    n, cls = _pigeonhole(6, 5)
    t0 = time.perf_counter()
    assert solve(n, cls) is None
    assert time.perf_counter() - t0 < 3.0


def test_pigeonhole_5_5_sat():
    n, cls = _pigeonhole(5, 5)
    m = solve(n, cls)
    assert m is not None
    _verify_model(n, cls, m)


def test_12_queens_sat_fast():
    n, cls = _n_queens(12)
    t0 = time.perf_counter()
    m = solve(n, cls)
    assert time.perf_counter() - t0 < 3.0
    assert m is not None
    _verify_model(n, cls, m)


def test_petersen_graph_3_colorable_sat():
    # Petersen graph: 10 vertices, chromatic number = 3
    edges = [
        (0, 1), (1, 2), (2, 3), (3, 4), (4, 0),
        (5, 7), (7, 9), (9, 6), (6, 8), (8, 5),
        (0, 5), (1, 6), (2, 7), (3, 8), (4, 9),
    ]
    n, cls = _graph_k_coloring(10, edges, 3)
    m = solve(n, cls)
    assert m is not None
    _verify_model(n, cls, m)


def test_mycielski_m4_grotzsch_3_coloring_unsat():
    # Grötzsch graph (Mycielski M4): 11 vertices, triangle-free, chromatic number = 4 -> 3-coloring UNSAT!
    # C5 on 0..4, shadow vertices 5..9, apex 10
    edges = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]
    for u, v in list(edges):
        edges.append((u, v + 5))
        edges.append((v, u + 5))
    for w in range(5, 10):
        edges.append((w, 10))
    n, cls = _graph_k_coloring(11, edges, 3)
    t0 = time.perf_counter()
    assert solve(n, cls) is None
    assert time.perf_counter() - t0 < 2.0
    # 4-coloring MUST be SAT
    n4, cls4 = _graph_k_coloring(11, edges, 4)
    m4 = solve(n4, cls4)
    assert m4 is not None
    _verify_model(n4, cls4, m4)


def test_random_planted_3sat_70_vars():
    rng = random.Random(777)
    n = 70
    truth = {v: rng.choice([True, False]) for v in range(1, n + 1)}
    clauses = []
    # ~290 clauses (~4.15 ratio, right near phase transition, guaranteed SAT via planted solution)
    while len(clauses) < 290:
        vs = rng.sample(range(1, n + 1), 3)
        cl = [v if rng.random() < 0.5 else -v for v in vs]
        if any((truth[abs(l)] if l > 0 else not truth[abs(l)]) for l in cl):
            clauses.append(cl)
    t0 = time.perf_counter()
    m = solve(n, clauses)
    assert time.perf_counter() - t0 < 3.0
    assert m is not None
    _verify_model(n, clauses, m)


def test_random_overconstrained_3sat_60_vars_unsat():
    rng = random.Random(888)
    n = 60
    # 330 clauses (ratio 5.5 -> overwhelmingly UNSAT)
    clauses = []
    for _ in range(330):
        vs = rng.sample(range(1, n + 1), 3)
        clauses.append([v if rng.random() < 0.5 else -v for v in vs])
    t0 = time.perf_counter()
    assert solve(n, clauses) is None
    assert time.perf_counter() - t0 < 3.0


def test_xor_equivalence_chain_unsat():
    # x1 = x2 = ... = x25 and x25 = -x1 -> UNSAT
    n = 25
    clauses = []
    for i in range(1, n):
        clauses.append([-i, i + 1])
        clauses.append([i, -(i + 1)])
    clauses.append([-n, -1])
    clauses.append([n, 1])
    assert solve(n, clauses) is None


def test_2sat_implication_chain_sat():
    n = 80
    clauses = []
    for i in range(1, n):
        clauses.append([-i, i + 1])
    clauses.append([1])
    m = solve(n, clauses)
    assert m is not None
    _verify_model(n, clauses, m)
    assert all(m[i] is True for i in range(1, n + 1))


def test_sudoku_4x4_encoded_sat():
    # 4x4 Sudoku with clues: (0,0)=1, (1,2)=2, (2,1)=3, (3,3)=4 -> 64 vars
    def v(r, c, d):
        return (r * 4 + c) * 4 + d + 1
    clauses = []
    for r in range(4):
        for c in range(4):
            clauses.append([v(r, c, d) for d in range(4)])
            for d1 in range(4):
                for d2 in range(d1 + 1, 4):
                    clauses.append([-v(r, c, d1), -v(r, c, d2)])
    for r in range(4):
        for d in range(4):
            clauses.append([v(r, c, d) for c in range(4)])
    for c in range(4):
        for d in range(4):
            clauses.append([v(r, c, d) for r in range(4)])
    for br in (0, 2):
        for bc in (0, 2):
            for d in range(4):
                cells = [(r, c) for r in range(br, br + 2) for c in range(bc, bc + 2)]
                clauses.append([v(r, c, d) for r, c in cells])
    for r, c, d in [(0, 0, 0), (1, 2, 1), (2, 1, 2), (3, 3, 3)]:
        clauses.append([v(r, c, d)])
    m = solve(64, clauses)
    assert m is not None
    _verify_model(64, clauses, m)
"""


def build_all(models=None, only_tasks=None):
    targets = models or MODELS
    ws_root = ROOT / "workspaces"
    hidden_root = ROOT / "hidden_tests"
    hidden_root.mkdir(parents=True, exist_ok=True)

    specs = [
        ("hard1_crdt_rga", HARD1_README, "crdt.py", HARD1_STUB, HARD1_BASIC, HARD1_HIDDEN),
        ("hard2_bytecode_vm", HARD2_README, "vm.py", HARD2_STUB, HARD2_BASIC, HARD2_HIDDEN),
        ("hard3_mvcc_txdb", HARD3_README, "mvcc_db.py", HARD3_STUB, HARD3_BASIC, HARD3_HIDDEN),
        ("hard4_sat_cdcl", HARD4_README, "sat.py", HARD4_STUB, HARD4_BASIC, HARD4_HIDDEN),
    ]

    for name, _, _, _, _, hcode in specs:
        (hidden_root / f"test_hidden_{name}.py").write_text(hcode)

    for model in targets:
        mdir = ws_root / model
        if only_tasks is None:
            if mdir.exists():
                shutil.rmtree(mdir)
            selected_specs = specs
        else:
            selected_specs = [s for s in specs if s[0] in only_tasks]
        for name, readme, fname, stub, btest, _ in selected_specs:
            td = mdir / name
            if td.exists():
                shutil.rmtree(td)
            (td / "tests").mkdir(parents=True, exist_ok=True)
            (td / "README.md").write_text(readme)
            (td / fname).write_text(stub)
            (td / "tests" / "test_basic.py").write_text(btest)

    if only_tasks is None:
        print(f"Created 4-task Hard Gauntlet (48 hidden tests) for {targets}")
    else:
        print(f"Reset {len(only_tasks)} Hard Gauntlet workspace(s) for {targets}")


if __name__ == "__main__":
    build_all(sys.argv[1:] or None)
