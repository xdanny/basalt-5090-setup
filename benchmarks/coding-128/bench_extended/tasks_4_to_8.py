"""Tasks 4 through 8 for the Extended 8-Task Local Coding Benchmark Suite.

Each task has:
- Starter workspace builder (README + starter source + minimal starter tests)
- Hidden adversarial pytest suite written ONLY to hidden_tests/ (never inside model workspaces)
"""
from __future__ import annotations

from pathlib import Path

# =============================================================================
# TASK 4: Myers Diff & Unified Patch Generator / Applier
# =============================================================================

TASK4_README = """# Task 4: Myers Diff & Unified Patch Engine

Implement a minimal-edit Myers diff engine and unified diff generator/applier in `patchlib.py`.

## Required Public API (`patchlib.py`)

```python
class PatchConflictError(Exception):
    \"\"\"Raised when a unified patch cannot be cleanly applied.\"\"\"

def myers_diff(old_lines: list[str], new_lines: list[str]) -> list[tuple[str, str]]:
    \"\"\"Compute a shortest edit script (minimum insertions + deletions) transforming
    `old_lines` into `new_lines`.

    Returns a list of `(op, line)` tuples where `op` is:
    - `' '` (equal)
    - `'-'` (delete from old)
    - `'+'` (insert from new)

    Lines include their trailing line endings (e.g. `'a\\n'`, `'a\\r\\n'`, or `'a'` if no EOF newline).
    Applying the returned script to `old_lines` MUST reproduce `new_lines` exactly, and the
    number of `'-'` + `'+'` ops MUST be globally minimal (true Myers shortest edit distance).
    \"\"\"

def make_unified_diff(
    old_text: str,
    new_text: str,
    old_label: str = "a/file",
    new_label: str = "b/file",
    context: int = 3,
) -> str:
    \"\"\"Generate a standard unified diff string between `old_text` and `new_text`.

    Requirements:
    - Return `""` if `old_text == new_text`.
    - Emit `--- {old_label}\\n+++ {new_label}\\n` header followed by one or more hunks.
    - Each hunk header has exact unified diff range syntax: `@@ -start,count +start,count @@\\n`
      (if count == 1, either `start,1` or `start` is accepted, except empty file uses `0,0`).
    - Adjacent/overlapping hunks (separated by <= `2 * context` equal lines) MUST be merged.
    - Preserve exact line endings (`\\n` vs `\\r\\n`).
    - Correctly represent missing trailing newline at EOF using the standard marker line:
      `\\ No newline at end of file\\n` immediately after the affected line(s).
    - Handle empty `old_text` (file creation) and empty `new_text` (file deletion) cleanly.
    \"\"\"

def apply_unified_patch(
    original_text: str,
    patch_text: str,
    *,
    max_fuzz: int = 0,
    max_offset: int = 50,
) -> str:
    \"\"\"Apply a unified diff `patch_text` to `original_text` and return the patched string.

    Requirements:
    - Empty `patch_text` returns `original_text` unchanged.
    - Support multiple hunks in one patch, tracking cumulative line-count delta across hunks.
    - Support line-number offset drift up to `max_offset` lines (preferring the closest valid
      position to the expected start line, breaking ties toward the earlier line).
    - Support fuzz up to `max_fuzz`: when `max_fuzz > 0` and exact context doesn't match, try
      trimming `f = 1..max_fuzz` leading AND trailing context lines (never trimming `'-'` or
      `'+'` lines, and never trimming all context if the hunk originally had context and
      deletion/insertion needs an anchor unless context <= 2*f still leaves >=1 context line
      OR the hunk has deletions to anchor on). Try fuzz `0` across all offsets before fuzz `1`,
      etc.
    - Correctly handle `\\ No newline at end of file` on `'-'`, `'+'`, and `' '` lines.
    - Preserve CRLF (`\\r\\n`) vs LF (`\\n`) exact bytes.
    - Support creating from empty `original_text` (`@@ -0,0 +1,N @@`) and deleting to empty
      (`@@ -1,N +0,0 @@`).
    - Raise `PatchConflictError` on malformed hunk headers, mismatched hunk line counts,
      overlapping hunk conflicts, or when a hunk cannot be matched within `max_offset`/`max_fuzz`.
    \"\"\"
```

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

TASK4_STUB = """from __future__ import annotations


class PatchConflictError(Exception):
    \"\"\"Raised when a unified patch cannot be cleanly applied.\"\"\"


def myers_diff(old_lines: list[str], new_lines: list[str]) -> list[tuple[str, str]]:
    raise NotImplementedError


def make_unified_diff(
    old_text: str,
    new_text: str,
    old_label: str = "a/file",
    new_label: str = "b/file",
    context: int = 3,
) -> str:
    raise NotImplementedError


def apply_unified_patch(
    original_text: str,
    patch_text: str,
    *,
    max_fuzz: int = 0,
    max_offset: int = 50,
) -> str:
    raise NotImplementedError
"""

TASK4_BASIC_TEST = """from patchlib import myers_diff, make_unified_diff, apply_unified_patch


def test_basic_roundtrip():
    old = "a\\nb\\nc\\n"
    new = "a\\nB\\nc\\nd\\n"
    ops = myers_diff(old.splitlines(keepends=True), new.splitlines(keepends=True))
    rebuilt = "".join(line for op, line in ops if op in (" ", "+"))
    assert rebuilt == new
    patch = make_unified_diff(old, new)
    assert apply_unified_patch(old, patch) == new
"""

TASK4_HIDDEN_TEST = """import pytest
from patchlib import PatchConflictError, apply_unified_patch, make_unified_diff, myers_diff


def _reconstruct(ops):
    old = [line for op, line in ops if op in (" ", "-")]
    new = [line for op, line in ops if op in (" ", "+")]
    return old, new


def test_myers_minimal_edit_distance_and_roundtrip():
    old = [f"{c}\\n" for c in "ABCABBA"]
    new = [f"{c}\\n" for c in "CBABAC"]
    ops = myers_diff(old, new)
    r_old, r_new = _reconstruct(ops)
    assert r_old == old
    assert r_new == new
    # Classic Myers 1986 example: shortest edit distance between ABCABBA and CBABAC is 5
    edits = sum(1 for op, _ in ops if op in ("-", "+"))
    assert edits == 5


def test_myers_empty_and_identical():
    assert myers_diff([], []) == []
    a = ["x\\n", "y\\n"]
    assert myers_diff(a, a) == [(" ", "x\\n"), (" ", "y\\n")]
    assert myers_diff([], a) == [("+", "x\\n"), ("+", "y\\n")]
    assert myers_diff(a, []) == [("-", "x\\n"), ("-", "y\\n")]


def test_unified_diff_identical_returns_empty():
    assert make_unified_diff("hello\\n", "hello\\n") == ""
    assert apply_unified_patch("hello\\n", "") == "hello\\n"


def test_multi_hunk_generation_and_merge():
    old_lines = [f"line {i}\\n" for i in range(1, 31)]
    new_lines = list(old_lines)
    new_lines[2] = "LINE 3 MOD\\n"
    new_lines[25] = "LINE 26 MOD\\n"
    patch = make_unified_diff("".join(old_lines), "".join(new_lines), context=2)
    assert patch.count("@@ ") == 2
    assert apply_unified_patch("".join(old_lines), patch) == "".join(new_lines)

    # Close changes within 2*context should merge into 1 hunk
    new2 = list(old_lines)
    new2[5] = "MOD 6\\n"
    new2[9] = "MOD 10\\n"
    patch2 = make_unified_diff("".join(old_lines), "".join(new2), context=3)
    assert patch2.count("@@ ") == 1
    assert apply_unified_patch("".join(old_lines), patch2) == "".join(new2)


def test_no_newline_at_eof_all_transitions():
    cases = [
        ("a\\nb", "a\\nb\\n"),
        ("a\\nb\\n", "a\\nb"),
        ("a\\nb", "a\\nc"),
        ("a\\nb\\nc", "A\\nb\\nc"),
        ("only", "only2"),
    ]
    for old, new in cases:
        patch = make_unified_diff(old, new)
        assert "\\\\ No newline at end of file" in patch
        assert apply_unified_patch(old, patch) == new


def test_empty_file_creation_and_deletion():
    created = "first\\nsecond\\n"
    p_create = make_unified_diff("", created)
    assert "@@ -0,0 +1,2 @@" in p_create
    assert apply_unified_patch("", p_create) == created

    p_del = make_unified_diff(created, "")
    assert "@@ -1,2 +0,0 @@" in p_del
    assert apply_unified_patch(created, p_del) == ""

    # Creation without trailing newline
    p_create_nonl = make_unified_diff("", "solo")
    assert apply_unified_patch("", p_create_nonl) == "solo"


def test_crlf_preservation():
    old = "one\\r\\ntwo\\r\\nthree\\r\\n"
    new = "one\\r\\nTWO\\r\\nthree\\r\\nfour\\r\\n"
    patch = make_unified_diff(old, new)
    assert apply_unified_patch(old, patch) == new


def test_apply_with_offset_drift_and_cumulative_delta():
    base = [f"L{i}\\n" for i in range(1, 25)]
    target = list(base)
    target[4] = "L5_NEW\\n"
    target.insert(5, "INSERTED_A\\n")
    target.insert(6, "INSERTED_B\\n")
    target[18] = "L17_NEW\\n"
    patch = make_unified_diff("".join(base), "".join(target), context=2)

    # Shift original file down by 4 lines at the top
    shifted_orig = ["HDR1\\n", "HDR2\\n", "HDR3\\n", "HDR4\\n"] + base
    expected = ["HDR1\\n", "HDR2\\n", "HDR3\\n", "HDR4\\n"] + target
    assert apply_unified_patch("".join(shifted_orig), patch, max_offset=10) == "".join(expected)

    # Offset exceeds max_offset -> conflict
    with pytest.raises(PatchConflictError):
        apply_unified_patch("".join(shifted_orig), patch, max_offset=2)


def test_apply_offset_tie_prefers_closest_then_earlier():
    # Two identical candidate blocks equidistant from hunk start line 5 (at 0-based idx 2 and idx 6)
    orig = "x\\ny\\na\\nTARGET\\nb\\nz\\na\\nTARGET\\nb\\nw\\n"
    patch = (
        "--- a/f\\n+++ b/f\\n"
        "@@ -5,3 +5,3 @@\\n"
        " a\\n"
        "-TARGET\\n"
        "+REPLACED\\n"
        " b\\n"
    )
    out = apply_unified_patch(orig, patch, max_offset=10)
    # idx 2 is distance 2 from 0-based expected 4; idx 6 is distance 2 -> tie breaks earlier (idx 2)
    assert out == "x\\ny\\na\\nREPLACED\\nb\\nz\\na\\nTARGET\\nb\\nw\\n"


def test_apply_with_fuzz():
    old = "c1\\nc2\\nc3\\nOLD\\nc4\\nc5\\nc6\\n"
    new = "c1\\nc2\\nc3\\nNEW\\nc4\\nc5\\nc6\\n"
    patch = make_unified_diff(old, new, context=3)

    # Modify outer context line c1 and c6 so exact match fails, fuzz=1 succeeds
    drifted = "CHANGED_1\\nc2\\nc3\\nOLD\\nc4\\nc5\\nCHANGED_6\\n"
    with pytest.raises(PatchConflictError):
        apply_unified_patch(drifted, patch, max_fuzz=0)
    assert apply_unified_patch(drifted, patch, max_fuzz=1) == "CHANGED_1\\nc2\\nc3\\nNEW\\nc4\\nc5\\nCHANGED_6\\n"


def test_conflict_on_mismatched_delete_line_or_bad_header():
    with pytest.raises(PatchConflictError):
        apply_unified_patch("a\\nb\\n", "--- a/f\\n+++ b/f\\n@@ bogus @@\\n-a\\n+x\\n")

    bad_patch = "--- a/f\\n+++ b/f\\n@@ -1,2 +1,2 @@\\n a\\n-MISSING\\n+x\\n"
    with pytest.raises(PatchConflictError):
        apply_unified_patch("a\\nb\\n", bad_patch, max_fuzz=2)


def test_conflict_on_hunk_line_count_mismatch():
    bad_count = "--- a/f\\n+++ b/f\\n@@ -1,5 +1,2 @@\\n a\\n-b\\n+B\\n"
    with pytest.raises(PatchConflictError):
        apply_unified_patch("a\\nb\\n", bad_count)
"""


# =============================================================================
# TASK 5: Streaming Incremental HTTP/1.1 Request Parser
# =============================================================================

TASK5_README = """# Task 5: Incremental Streaming HTTP/1.1 Request Parser

Implement a strict, security-hardened, incremental byte-stream HTTP/1.1 request parser in `http_parser.py`.

## Required Public API (`http_parser.py`)

```python
class HttpParseError(Exception):
    \"\"\"Raised on malformed, ambiguous, or limit-exceeding HTTP/1.1 input.\"\"\"

@dataclass
class HttpRequest:
    method: str
    target: str
    version: str                      # e.g. "HTTP/1.1" or "HTTP/1.0"
    headers: list[tuple[str, str]]    # lowercase header names, stripped OWS values, order preserved
    body: bytes
    trailers: list[tuple[str, str]]   # lowercase trailer names from chunked encoding (if any)

    def get_header(self, name: str) -> str | None:
        \"\"\"Return first value for case-insensitive header name, or None.\"\"\"

    def get_headers(self, name: str) -> list[str]:
        \"\"\"Return all values for case-insensitive header name, in order.\"\"\"

class HttpRequestParser:
    def __init__(
        self,
        *,
        max_request_line: int = 8192,
        max_headers: int = 100,
        max_header_bytes: int = 32768,
        max_body_bytes: int = 10 * 1024 * 1024,
    ) -> None: ...

    def feed(self, data: bytes) -> list[HttpRequest]:
        \"\"\"Feed an arbitrary chunk of bytes (0, 1, partial, or multiple pipelined requests)
        and return all newly completed HttpRequest objects in order.\"\"\"

    def eof(self) -> None:
        \"\"\"Signal end-of-stream. Raise HttpParseError if a partial request is still buffered.\"\"\"
```

## Protocol & Security Requirements (RFC 9110 / 9112)

1. **Streaming / Pipelining:** Must handle bytes arriving in ANY chunking pattern (including 1 byte at a time) and multiple back-to-back pipelined requests in a single `feed()` call.
2. **Line endings:** Strict `\\r\\n` (CRLF) required for request line, headers, and chunk framing. Reject bare `\\n` in request line or header lines with `HttpParseError`.
3. **Request line:** Exact format `METHOD SP TARGET SP HTTP/1.x` (only `HTTP/1.0` and `HTTP/1.1` accepted; method must be valid RFC token chars; target must be non-empty without whitespace; reject extra spaces).
4. **Headers:**
   - Reject obs-fold (lines starting with space or tab).
   - Reject whitespace before the colon (`Name : value`).
   - Header field name must be a non-empty valid RFC token (`tchar`).
   - Strip leading/trailing OWS (`' '` and `'\\t'`) from values; lowercase header names.
   - `HTTP/1.1` requests MUST include exactly one `Host` header (0 or >=2 `Host` headers -> `HttpParseError`). `HTTP/1.0` may omit `Host`.
5. **Request smuggling defenses:**
   - If BOTH `Transfer-Encoding` and `Content-Length` are present -> raise `HttpParseError`.
   - If multiple `Content-Length` headers exist with different values, or invalid/negative/non-ASCII-digit `Content-Length` (e.g. `+5`, `-1`, `12a`, `5, 6`) -> raise `HttpParseError`. (Identical duplicate numeric `Content-Length` like `5` and `5`, or comma-separated identical `5, 5`, may be accepted as `5`.)
   - Only `Transfer-Encoding: chunked` (case-insensitive) is supported; reject unknown transfer codings or duplicate/non-final `chunked`.
6. **Chunked Transfer-Encoding:**
   - Parse hex chunk size (ignore optional `;ext=val` chunk extensions), reject negative/empty/non-hex sizes or missing CRLF after chunk payload.
   - Support optional trailer headers after the `0\\r\\n` terminator chunk up to the final empty `\\r\\n` line, validating trailer syntax and populating `req.trailers`.
   - Enforce `max_body_bytes` incrementally as body bytes arrive (do not wait until request completion to reject oversized bodies).
7. **Limits:** Enforce `max_request_line`, `max_headers`, `max_header_bytes` (total bytes of header section excluding request line), and `max_body_bytes` incrementally, raising `HttpParseError` immediately on violation.

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

TASK5_STUB = """from __future__ import annotations

from dataclasses import dataclass, field


class HttpParseError(Exception):
    \"\"\"Raised on malformed, ambiguous, or limit-exceeding HTTP/1.1 input.\"\"\"


@dataclass
class HttpRequest:
    method: str
    target: str
    version: str
    headers: list[tuple[str, str]]
    body: bytes
    trailers: list[tuple[str, str]] = field(default_factory=list)

    def get_header(self, name: str) -> str | None:
        raise NotImplementedError

    def get_headers(self, name: str) -> list[str]:
        raise NotImplementedError


class HttpRequestParser:
    def __init__(
        self,
        *,
        max_request_line: int = 8192,
        max_headers: int = 100,
        max_header_bytes: int = 32768,
        max_body_bytes: int = 10 * 1024 * 1024,
    ) -> None:
        raise NotImplementedError

    def feed(self, data: bytes) -> list[HttpRequest]:
        raise NotImplementedError

    def eof(self) -> None:
        raise NotImplementedError
"""

TASK5_BASIC_TEST = """from http_parser import HttpRequestParser


def test_simple_get():
    p = HttpRequestParser()
    reqs = p.feed(b"GET /hello HTTP/1.1\\r\\nHost: example.com\\r\\n\\r\\n")
    assert len(reqs) == 1
    assert reqs[0].method == "GET"
    assert reqs[0].target == "/hello"
    assert reqs[0].get_header("host") == "example.com"
    assert reqs[0].body == b""
    p.eof()
"""

TASK5_HIDDEN_TEST = """import pytest
from http_parser import HttpParseError, HttpRequestParser


def test_byte_by_byte_chunked_with_extensions_and_trailers():
    raw = (
        b"POST /upload?a=1 HTTP/1.1\\r\\n"
        b"Host: api.local\\r\\n"
        b"X-Multi: one\\r\\n"
        b"x-multi:   two\\t \\r\\n"
        b"Transfer-Encoding: Chunked\\r\\n"
        b"\\r\\n"
        b"5;ext=foo;bar=1\\r\\n"
        b"hello\\r\\n"
        b"6\\r\\n"
        b" world\\r\\n"
        b"0;last=yes\\r\\n"
        b"X-Checksum: sha256=abc\\r\\n"
        b"X-Timing: 42ms\\r\\n"
        b"\\r\\n"
    )
    p = HttpRequestParser()
    out = []
    for i in range(len(raw)):
        out.extend(p.feed(raw[i : i + 1]))
    p.eof()
    assert len(out) == 1
    req = out[0]
    assert req.method == "POST"
    assert req.target == "/upload?a=1"
    assert req.version == "HTTP/1.1"
    assert req.body == b"hello world"
    assert req.get_headers("X-MULTI") == ["one", "two"]
    assert req.get_header("x-multi") == "one"
    assert req.trailers == [("x-checksum", "sha256=abc"), ("x-timing", "42ms")]


def test_pipelined_mixed_content_length_and_chunked():
    raw = (
        b"POST /a HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: 4\\r\\n\\r\\nBODY"
        b"GET /b HTTP/1.0\\r\\n\\r\\n"
        b"PUT /c HTTP/1.1\\r\\nHost: h\\r\\nTransfer-Encoding: chunked\\r\\n\\r\\n3\\r\\nabc\\r\\n0\\r\\n\\r\\n"
    )
    p = HttpRequestParser()
    reqs = p.feed(raw)
    p.eof()
    assert [r.target for r in reqs] == ["/a", "/b", "/c"]
    assert [r.body for r in reqs] == [b"BODY", b"", b"abc"]
    assert reqs[1].version == "HTTP/1.0"


def test_reject_te_and_cl_smuggling():
    raw = (
        b"POST / HTTP/1.1\\r\\n"
        b"Host: victim\\r\\n"
        b"Content-Length: 5\\r\\n"
        b"Transfer-Encoding: chunked\\r\\n"
        b"\\r\\n"
        b"0\\r\\n\\r\\n"
    )
    p = HttpRequestParser()
    with pytest.raises(HttpParseError):
        p.feed(raw)


def test_reject_conflicting_or_malformed_content_length():
    bad_cases = [
        b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: 4\\r\\nContent-Length: 5\\r\\n\\r\\n12345",
        b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: +4\\r\\n\\r\\n1234",
        b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: -1\\r\\n\\r\\n",
        b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: 4, 5\\r\\n\\r\\n12345",
        b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: abc\\r\\n\\r\\n",
    ]
    for raw in bad_cases:
        with pytest.raises(HttpParseError):
            HttpRequestParser().feed(raw)


def test_identical_duplicate_content_length_accepted():
    raw = b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: 3\\r\\nContent-Length: 3\\r\\n\\r\\nxyz"
    reqs = HttpRequestParser().feed(raw)
    assert len(reqs) == 1 and reqs[0].body == b"xyz"


def test_reject_missing_or_duplicate_host_in_http11():
    with pytest.raises(HttpParseError):
        HttpRequestParser().feed(b"GET / HTTP/1.1\\r\\n\\r\\n")
    with pytest.raises(HttpParseError):
        HttpRequestParser().feed(b"GET / HTTP/1.1\\r\\nHost: a\\r\\nHost: b\\r\\n\\r\\n")


def test_reject_obs_fold_space_before_colon_and_bare_lf():
    bad_cases = [
        b"GET / HTTP/1.1\\nHost: h\\r\\n\\r\\n",
        b"GET / HTTP/1.1\\r\\nHost: h\\n\\r\\n",
        b"GET / HTTP/1.1\\r\\nHost: h\\r\\nX-Foo: a\\r\\n b\\r\\n\\r\\n",
        b"GET / HTTP/1.1\\r\\nHost : h\\r\\n\\r\\n",
        b"GET  / HTTP/1.1\\r\\nHost: h\\r\\n\\r\\n",
        b"GET / HTTP/2.0\\r\\nHost: h\\r\\n\\r\\n",
    ]
    for raw in bad_cases:
        with pytest.raises(HttpParseError):
            HttpRequestParser().feed(raw)


def test_reject_bad_transfer_encoding():
    for te in [b"gzip", b"gzip, chunked", b"chunked, chunked", b"chunked, gzip"]:
        raw = b"POST / HTTP/1.1\\r\\nHost: h\\r\\nTransfer-Encoding: " + te + b"\\r\\n\\r\\n0\\r\\n\\r\\n"
        with pytest.raises(HttpParseError):
            HttpRequestParser().feed(raw)


def test_chunked_bad_crlf_after_chunk_payload():
    raw = b"POST / HTTP/1.1\\r\\nHost: h\\r\\nTransfer-Encoding: chunked\\r\\n\\r\\n3\\r\\nabcXX0\\r\\n\\r\\n"
    with pytest.raises(HttpParseError):
        HttpRequestParser().feed(raw)


def test_incremental_limits_enforced_early():
    # Request line limit before CRLF arrives
    p1 = HttpRequestParser(max_request_line=16)
    with pytest.raises(HttpParseError):
        p1.feed(b"GET /" + b"a" * 30)

    # Header count limit
    p2 = HttpRequestParser(max_headers=2)
    with pytest.raises(HttpParseError):
        p2.feed(b"GET / HTTP/1.1\\r\\nHost: h\\r\\nA: 1\\r\\nB: 2\\r\\n\\r\\n")

    # Header byte limit
    p3 = HttpRequestParser(max_header_bytes=20)
    with pytest.raises(HttpParseError):
        p3.feed(b"GET / HTTP/1.1\\r\\nHost: very-long-hostname.example.com\\r\\n\\r\\n")

    # Body limit enforced on Content-Length immediately before body arrives
    p4 = HttpRequestParser(max_body_bytes=10)
    with pytest.raises(HttpParseError):
        p4.feed(b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: 11\\r\\n\\r\\n")

    # Body limit enforced during chunked stream
    p5 = HttpRequestParser(max_body_bytes=5)
    with pytest.raises(HttpParseError):
        p5.feed(b"POST / HTTP/1.1\\r\\nHost: h\\r\\nTransfer-Encoding: chunked\\r\\n\\r\\n6\\r\\n123456\\r\\n0\\r\\n\\r\\n")


def test_eof_with_truncated_request_raises():
    p = HttpRequestParser()
    assert p.feed(b"POST / HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: 5\\r\\n\\r\\nabc") == []
    with pytest.raises(HttpParseError):
        p.eof()


def test_binary_body_with_crlf_and_null_bytes():
    body = b"\\x00\\r\\n\\xff\\xfeGET /fake HTTP/1.1\\r\\n\\r\\n"
    raw = f"POST /bin HTTP/1.1\\r\\nHost: h\\r\\nContent-Length: {len(body)}\\r\\n\\r\\n".encode() + body
    p = HttpRequestParser()
    reqs = p.feed(raw[:17]) + p.feed(raw[17:])
    p.eof()
    assert len(reqs) == 1 and reqs[0].body == body
"""


# =============================================================================
# TASK 6: Deterministic Raft-Lite Consensus State Machine
# =============================================================================

TASK6_README = """# Task 6: Deterministic Raft-Lite Consensus State Machine

Implement a pure, deterministic (no threads, no wall-clock sleep, no sockets) Raft-lite consensus
node in `raft.py` following the Raft paper (Ongaro & Ousterhout, 2014).

## Required Public API (`raft.py`)

```python
@dataclass(frozen=True)
class LogEntry:
    term: int
    command: str

@dataclass(frozen=True)
class RequestVoteReq:
    term: int
    candidate_id: str
    last_log_index: int
    last_log_term: int

@dataclass(frozen=True)
class RequestVoteResp:
    term: int
    vote_granted: bool
    voter_id: str

@dataclass(frozen=True)
class AppendEntriesReq:
    term: int
    leader_id: str
    prev_log_index: int
    prev_log_term: int
    entries: tuple[LogEntry, ...]
    leader_commit: int

@dataclass(frozen=True)
class AppendEntriesResp:
    term: int
    success: bool
    follower_id: str
    match_index: int   # highest log index known to match on follower (0 if none / conflict)

@dataclass(frozen=True)
class OutboxMsg:
    dst: str
    rpc: RequestVoteReq | RequestVoteResp | AppendEntriesReq | AppendEntriesResp

class RaftNode:
    def __init__(self, node_id: str, peers: list[str]) -> None:
        \"\"\"`peers` is the list of OTHER node IDs (cluster size = len(peers) + 1).
        Log indices are 1-based (`0` means empty log, term `0`).\"\"\"

    # Required readable state attributes:
    node_id: str
    peers: list[str]
    role: str              # "follower" | "candidate" | "leader"
    current_term: int      # starts at 0
    voted_for: str | None  # starts at None
    log: list[LogEntry]    # 0-indexed list holding 1-based log entries (entry at index i is log[i-1])
    commit_index: int      # starts at 0
    leader_id: str | None  # known leader for current term, or None

    def last_log_index(self) -> int: ...
    def last_log_term(self) -> int: ...

    def start_election(self) -> list[OutboxMsg]:
        \"\"\"Transition to candidate, increment current_term, vote for self,
        and return RequestVoteReq messages to all peers.
        (If single-node cluster, immediately become leader and return [].)\"\"\"

    def propose(self, command: str) -> tuple[int, list[OutboxMsg]]:
        \"\"\"Leader-only: append LogEntry(current_term, command) and return
        `(new_log_index, AppendEntriesReq messages to all peers)`.
        Raise `RuntimeError` if not currently leader.\"\"\"

    def heartbeat(self) -> list[OutboxMsg]:
        \"\"\"Leader-only: send AppendEntriesReq (carrying any unsent entries from next_index[peer])
        to all peers. Raise `RuntimeError` if not currently leader.\"\"\"

    def handle_message(
        self,
        src: str,
        rpc: RequestVoteReq | RequestVoteResp | AppendEntriesReq | AppendEntriesResp,
    ) -> list[OutboxMsg]:
        \"\"\"Process one incoming RPC and return zero or more outgoing OutboxMsg.\"\"\"
```

## Critical Raft Invariants Required

1. **Universal term rule:** If ANY incoming RPC has `rpc.term > current_term`, immediately set
   `current_term = rpc.term`, convert to `"follower"`, set `voted_for = None` (and clear `leader_id`
   unless it's a valid AppendEntries from the new leader).
2. **RequestVote (§5.2, §5.4.1):**
   - Reject if `req.term < current_term`.
   - Grant vote iff `(voted_for is None or voted_for == req.candidate_id)` AND candidate's log is
     at least as up-to-date as receiver's log:
     `(req.last_log_term > self.last_log_term()) or (req.last_log_term == self.last_log_term() and req.last_log_index >= self.last_log_index())`.
3. **Election win:** On receiving `RequestVoteResp` with `resp.term == current_term` while
   `"candidate"`, track distinct granting voters (duplicate responses from same peer must NOT
   double-count!). Upon reaching strict majority `> cluster_size // 2`, become `"leader"`,
   initialize `next_index[p] = last_log_index() + 1` and `match_index[p] = 0`, and emit initial
   heartbeat `AppendEntriesReq` to all peers.
4. **AppendEntries receiver (§5.3):**
   - Reject if `req.term < current_term`.
   - Otherwise recognize `req.leader_id`, convert candidate to follower if needed.
   - Consistency check: if `req.prev_log_index > 0`, must have `len(log) >= req.prev_log_index`
     AND `log[req.prev_log_index - 1].term == req.prev_log_term`; else reply `success=False`.
   - **Conflict truncation rule (CRITICAL):** Iterate through `req.entries` starting at
     `req.prev_log_index + 1`: ONLY truncate existing entries if an existing entry at the same
     index has a *different* term! Append any new entries beyond current log length.
     (Stale/out-of-order shorter AppendEntries with matching terms MUST NOT truncate newer entries!)
   - Update `commit_index`: if `req.leader_commit > commit_index`, set
     `commit_index = min(req.leader_commit, req.prev_log_index + len(req.entries))`
     (note: using `last_new_entry` avoids committing unverified conflicting suffix entries).
   - Return `match_index = req.prev_log_index + len(req.entries)` on success.
5. **AppendEntriesResp on leader (§5.3, §5.4.2):**
   - Ignore stale responses (`resp.term < current_term`) or when not leader.
   - On `success=True`: monotonically update `match_index[src] = max(match_index[src], resp.match_index)`
     and `next_index[src] = max(next_index[src], match_index[src] + 1)`.
   - **Current-term commit rule (§5.4.2, CRITICAL):** Leader may ONLY advance `commit_index` to
     an index `N > commit_index` if a majority of the cluster (including self) has `match_index >= N`
     **AND `log[N - 1].term == current_term`**! (Once a current-term entry is committed, earlier-term
     entries are committed indirectly.)
   - On `success=False`: decrement `next_index[src] = max(1, next_index[src] - 1)` and immediately
     return a retry `AppendEntriesReq` to `src` so log backtracking converges automatically.

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

TASK6_STUB = """from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LogEntry:
    term: int
    command: str


@dataclass(frozen=True)
class RequestVoteReq:
    term: int
    candidate_id: str
    last_log_index: int
    last_log_term: int


@dataclass(frozen=True)
class RequestVoteResp:
    term: int
    vote_granted: bool
    voter_id: str


@dataclass(frozen=True)
class AppendEntriesReq:
    term: int
    leader_id: str
    prev_log_index: int
    prev_log_term: int
    entries: tuple[LogEntry, ...]
    leader_commit: int


@dataclass(frozen=True)
class AppendEntriesResp:
    term: int
    success: bool
    follower_id: str
    match_index: int


@dataclass(frozen=True)
class OutboxMsg:
    dst: str
    rpc: RequestVoteReq | RequestVoteResp | AppendEntriesReq | AppendEntriesResp


class RaftNode:
    def __init__(self, node_id: str, peers: list[str]) -> None:
        raise NotImplementedError

    def last_log_index(self) -> int:
        raise NotImplementedError

    def last_log_term(self) -> int:
        raise NotImplementedError

    def start_election(self) -> list[OutboxMsg]:
        raise NotImplementedError

    def propose(self, command: str) -> tuple[int, list[OutboxMsg]]:
        raise NotImplementedError

    def heartbeat(self) -> list[OutboxMsg]:
        raise NotImplementedError

    def handle_message(self, src: str, rpc) -> list[OutboxMsg]:
        raise NotImplementedError
"""

TASK6_BASIC_TEST = """from raft import RaftNode


def test_basic_3node_election():
    ids = ["n1", "n2", "n3"]
    nodes = {i: RaftNode(i, [p for p in ids if p != i]) for i in ids}
    q = [("n1", m) for m in nodes["n1"].start_election()]
    while q:
        src, msg = q.pop(0)
        for reply in nodes[msg.dst].handle_message(src, msg.rpc):
            q.append((msg.dst, reply))
    assert nodes["n1"].role == "leader"
    assert nodes["n2"].role == "follower"
    assert nodes["n3"].role == "follower"
"""

TASK6_HIDDEN_TEST = """import pytest
from raft import (
    AppendEntriesReq,
    AppendEntriesResp,
    LogEntry,
    OutboxMsg,
    RaftNode,
    RequestVoteReq,
    RequestVoteResp,
)


def _make_cluster(n=5):
    ids = [f"n{i}" for i in range(1, n + 1)]
    return {i: RaftNode(i, [p for p in ids if p != i]) for i in ids}


def _deliver(nodes, initial, *, partitioned=None, max_steps=500):
    \"\"\"Deliver messages deterministically. `partitioned` is a set of frozensets/groups;
    messages only pass between nodes in the same partition.\"\"\"
    q = list(initial)
    steps = 0
    while q and steps < max_steps:
        src, msg = q.pop(0)
        steps += 1
        if partitioned is not None:
            same = any(src in g and msg.dst in g for g in partitioned)
            if not same:
                continue
        replies = nodes[msg.dst].handle_message(src, msg.rpc)
        for r in replies:
            q.append((msg.dst, r))
    assert steps < max_steps, "Message loop did not converge"


def test_single_node_cluster_elects_and_commits_immediately():
    n = RaftNode("solo", [])
    assert n.start_election() == []
    assert n.role == "leader"
    assert n.current_term == 1
    idx, msgs = n.propose("set x=1")
    assert idx == 1 and msgs == []
    assert n.commit_index == 1


def test_duplicate_vote_responses_do_not_double_count():
    nodes = _make_cluster(5)
    c = nodes["n1"]
    c.start_election()
    assert c.role == "candidate"
    # Same voter replies twice -> still only 2 votes (self + n2), need 3 of 5
    c.handle_message("n2", RequestVoteResp(term=1, vote_granted=True, voter_id="n2"))
    c.handle_message("n2", RequestVoteResp(term=1, vote_granted=True, voter_id="n2"))
    assert c.role == "candidate"
    # Third distinct vote makes majority
    msgs = c.handle_message("n3", RequestVoteResp(term=1, vote_granted=True, voter_id="n3"))
    assert c.role == "leader"
    assert len(msgs) == 4


def test_log_up_to_date_vote_restriction():
    n = RaftNode("n1", ["n2", "n3"])
    n.current_term = 2
    n.log = [LogEntry(1, "a"), LogEntry(2, "b")]

    # Candidate with higher term in RPC, but older last_log_term (1 < 2) even with longer log -> MUST REJECT
    replies = n.handle_message(
        "n2",
        RequestVoteReq(term=3, candidate_id="n2", last_log_index=5, last_log_term=1),
    )
    assert n.current_term == 3
    assert len(replies) == 1 and replies[0].rpc.vote_granted is False

    # Candidate with same last_log_term=2 but shorter log (1 < 2) -> MUST REJECT
    replies2 = n.handle_message(
        "n3",
        RequestVoteReq(term=3, candidate_id="n3", last_log_index=1, last_log_term=2),
    )
    assert len(replies2) == 1 and replies2[0].rpc.vote_granted is False

    # Candidate with equal last_log_term=2 and equal length=2 -> GRANT
    replies3 = n.handle_message(
        "n3",
        RequestVoteReq(term=3, candidate_id="n3", last_log_index=2, last_log_term=2),
    )
    assert len(replies3) == 1 and replies3[0].rpc.vote_granted is True


def test_stale_shorter_append_entries_does_not_truncate_matching_suffix():
    f = RaftNode("n2", ["n1", "n3"])
    f.current_term = 2
    f.log = [LogEntry(1, "a"), LogEntry(2, "b"), LogEntry(2, "c")]

    # Stale RPC carries only entry 2 with matching term 2 -> must NOT delete entry 3!
    replies = f.handle_message(
        "n1",
        AppendEntriesReq(
            term=2,
            leader_id="n1",
            prev_log_index=1,
            prev_log_term=1,
            entries=(LogEntry(2, "b"),),
            leader_commit=1,
        ),
    )
    assert replies[0].rpc.success is True
    assert len(f.log) == 3
    assert f.log[2] == LogEntry(2, "c")


def test_conflicting_entry_truncates_suffix_and_appends_new():
    f = RaftNode("n2", ["n1", "n3"])
    f.current_term = 3
    f.log = [LogEntry(1, "a"), LogEntry(2, "old2"), LogEntry(2, "old3")]

    replies = f.handle_message(
        "n1",
        AppendEntriesReq(
            term=3,
            leader_id="n1",
            prev_log_index=1,
            prev_log_term=1,
            entries=(LogEntry(3, "new2"),),
            leader_commit=2,
        ),
    )
    assert replies[0].rpc.success is True
    assert f.log == [LogEntry(1, "a"), LogEntry(3, "new2")]
    assert f.commit_index == 2


def test_section_5_4_2_leader_never_commits_prior_term_entry_directly():
    # Raft Figure 8 scenario: leader in term 4 has an uncommitted entry from term 2 replicated to majority.
    # It MUST NOT advance commit_index until an entry from current_term (4) is replicated to majority!
    nodes = _make_cluster(5)
    # Give n1, n2, n3 a term-2 entry at index 1; elect n1 in term 4
    for nid in ("n1", "n2", "n3"):
        nodes[nid].current_term = 2
        nodes[nid].log = [LogEntry(2, "old_cmd")]
    nodes["n1"].current_term = 3  # so start_election bumps to 4
    _deliver(nodes, [("n1", m) for m in nodes["n1"].start_election()])
    assert nodes["n1"].role == "leader"
    assert nodes["n1"].current_term == 4

    # Even after heartbeat replicates LogEntry(2, "old_cmd") to ALL 5 nodes, commit_index MUST stay 0!
    _deliver(nodes, [("n1", m) for m in nodes["n1"].heartbeat()])
    assert all(len(n.log) == 1 for n in nodes.values())
    assert nodes["n1"].commit_index == 0

    # Now propose a current-term (4) entry -> both index 1 AND index 2 commit!
    idx, msgs = nodes["n1"].propose("term4_cmd")
    assert idx == 2
    _deliver(nodes, [("n1", m) for m in msgs])
    assert nodes["n1"].commit_index == 2
    _deliver(nodes, [("n1", m) for m in nodes["n1"].heartbeat()])
    assert all(n.commit_index == 2 for n in nodes.values())


def test_partition_split_brain_healing_and_backtracking():
    nodes = _make_cluster(5)
    # Elect n1 in full cluster
    _deliver(nodes, [("n1", m) for m in nodes["n1"].start_election()])
    assert nodes["n1"].role == "leader"
    _, m1 = nodes["n1"].propose("c1")
    _deliver(nodes, [("n1", m) for m in m1])
    _deliver(nodes, [("n1", m) for m in nodes["n1"].heartbeat()])
    assert all(n.commit_index == 1 for n in nodes.values())

    # Partition: {n1, n2} vs {n3, n4, n5}
    part = [{"n1", "n2"}, {"n3", "n4", "n5"}]
    # Old leader n1 accepts uncommitted writes on minority side
    _, m_bad1 = nodes["n1"].propose("stale_minority_1")
    _deliver(nodes, [("n1", m) for m in m_bad1], partitioned=part)
    _, m_bad2 = nodes["n1"].propose("stale_minority_2")
    _deliver(nodes, [("n1", m) for m in m_bad2], partitioned=part)
    assert nodes["n1"].commit_index == 1  # cannot commit on minority!

    # Majority side elects n3 and commits 3 commands
    _deliver(nodes, [("n3", m) for m in nodes["n3"].start_election()], partitioned=part)
    assert nodes["n3"].role == "leader"
    for cmd in ("m1", "m2", "m3"):
        _, mp = nodes["n3"].propose(cmd)
        _deliver(nodes, [("n3", m) for m in mp], partitioned=part)
    assert nodes["n3"].commit_index == 4

    # Heal partition -> n1 steps down, stale minority entries are overwritten, all 5 logs match!
    _deliver(nodes, [("n3", m) for m in nodes["n3"].heartbeat()])
    _deliver(nodes, [("n3", m) for m in nodes["n3"].heartbeat()])
    assert nodes["n1"].role == "follower"
    assert nodes["n3"].role == "leader"
    expected_cmds = ["c1", "m1", "m2", "m3"]
    for nid, node in nodes.items():
        assert [e.command for e in node.log] == expected_cmds, f"Mismatch on {nid}"
        assert node.commit_index == 4


def test_non_leader_propose_and_heartbeat_raise():
    n = RaftNode("n1", ["n2", "n3"])
    with pytest.raises(RuntimeError):
        n.propose("x")
    with pytest.raises(RuntimeError):
        n.heartbeat()


def test_higher_term_rpc_forces_leader_stepdown():
    nodes = _make_cluster(3)
    _deliver(nodes, [("n1", m) for m in nodes["n1"].start_election()])
    assert nodes["n1"].role == "leader"
    nodes["n1"].handle_message("n2", AppendEntriesResp(term=5, success=False, follower_id="n2", match_index=0))
    assert nodes["n1"].role == "follower"
    assert nodes["n1"].current_term == 5
    assert nodes["n1"].voted_for is None


def test_stale_append_entries_rejected_and_does_not_overwrite_leader():
    nodes = _make_cluster(3)
    _deliver(nodes, [("n1", m) for m in nodes["n1"].start_election()])
    nodes["n2"].current_term = 5
    replies = nodes["n2"].handle_message(
        "n1",
        AppendEntriesReq(term=1, leader_id="n1", prev_log_index=0, prev_log_term=0, entries=(), leader_commit=0),
    )
    assert replies[0].rpc.success is False
    assert replies[0].rpc.term == 5
"""


# =============================================================================
# TASK 7: Multi-File RBAC, Token-Bucket Rate Limiter & Audit Middleware
# =============================================================================

TASK7_README = """# Task 7: Multi-File Hierarchical RBAC, Token-Bucket Rate Limiter & Audit Middleware

Extend the mini web router service in `service/` with three cohesive production capabilities while
keeping all existing routes and tests passing.

## Existing Files
- `service/models.py`: `Request`, `Response`, `Principal` dataclasses.
- `service/router.py`: `Router` that registers routes `(method, path, handler, required_permission=None)` and runs middleware around route dispatch.
- `service/app.py`: `create_app(...)` factory wiring routes and middleware.

## Requirements

### 1. Hierarchical RBAC (`service/rbac.py`)
Implement `RBACPolicy`:
- `add_role(role: str, *, allow: Iterable[str] = (), deny: Iterable[str] = (), parents: Iterable[str] = ()) -> None`
  - Roles inherit all `allow` and `deny` permissions transitively from `parents`.
  - Permission strings support exact match (`"billing:read"`) and prefix wildcard (`"billing:*"` or `"*"`).
  - Raise `ValueError` immediately if adding/updating a role introduces a cycle in the inheritance graph (e.g., A -> B -> A or A -> A), leaving the policy unchanged!
- `is_allowed(roles: Iterable[str], permission: str) -> bool`
  - Collect effective `allow` and `deny` rules across all assigned roles and their transitive ancestors.
  - **Explicit deny ALWAYS overrides allow**, regardless of hierarchy depth or wildcard specificity.
  - Unknown roles simply grant no permissions (do not crash).
  - Return `True` iff at least one `allow` matches `permission` AND zero `deny` rules match `permission`.

### 2. Per-(Tenant, Route) Token-Bucket Rate Limiter (`service/ratelimit.py`)
Implement `TokenBucketLimiter`:
- `__init__(self, *, capacity: float, refill_per_sec: float, clock: Callable[[], float] = time.monotonic)`
  - Validate `capacity > 0` and `refill_per_sec > 0` (else raise `ValueError`).
- `allow(self, key: tuple[str, str], cost: float = 1.0) -> tuple[bool, float]`
  - Returns `(allowed, retry_after_seconds)`.
  - Each distinct `key` (e.g. `(tenant_id, route_key)`) starts full at `capacity`.
  - Refills continuously using `max(0.0, clock() - last_ts) * refill_per_sec`, capped at `capacity`.
  - If `tokens >= cost`: deduct `cost`, return `(True, 0.0)`.
  - If `tokens < cost`: do NOT deduct tokens, return `(False, (cost - tokens) / refill_per_sec)`.
  - Validate `cost > 0` and `cost <= capacity` (else raise `ValueError`).

### 3. Structured Append-Only Audit Log & Middleware Wiring (`service/audit.py`, `service/router.py`, `service/app.py`)
- Implement `AuditRecord` dataclass in `service/audit.py`:
  `timestamp: float`, `tenant_id: str`, `subject: str`, `method: str`, `path: str`, `permission: str | None`, `decision: str` (`"allow"` | `"deny_auth"` | `"deny_rbac"` | `"rate_limited"` | `"not_found"`), `status: int`.
- Implement `AuditLog` with `record(entry: AuditRecord) -> None` and `entries() -> list[AuditRecord]` (returns a shallow copy so callers cannot mutate internal storage).
- Wire middleware execution order in `Router.handle(req: Request) -> Response`:
  1. Match route first. If no route matches -> return `Response(404, {"error": "not_found"})` and audit `decision="not_found"`, `status=404`.
  2. If the matched route has `required_permission is not None`:
     - If `req.principal is None` -> return `Response(401, {"error": "unauthenticated"})`, audit `decision="deny_auth"`, `status=401`.
     - Check `rbac.is_allowed(req.principal.roles, required_permission)`. If False -> return `Response(403, {"error": "forbidden"})`, audit `decision="deny_rbac"`, `status=403`.
  3. **Rate limiting runs AFTER auth/RBAC** (so unauthorized traffic cannot drain a tenant's bucket, and public routes with `required_permission=None` still get rate-limited under tenant `req.principal.tenant_id if req.principal else "anonymous"`):
     - Key is `(tenant_id, f"{route.method}:{route.path}")`.
     - If rate limited -> return `Response(429, {"error": "rate_limited"}, headers={"Retry-After": f"{math.ceil(retry_after)}"})` (minimum `"1"` when `retry_after > 0`), audit `decision="rate_limited"`, `status=429`.
  4. Execute route handler, audit `decision="allow"`, `status=resp.status`, and return `resp`.
- Update `create_app(rbac=None, limiter=None, audit_log=None, clock=time.monotonic)` in `service/app.py` to accept optional `rbac`, `limiter`, `audit_log`, `clock` and expose routes:
  - `GET /health` (`required_permission=None`) -> `200 {"ok": True}`
  - `GET /v1/invoices` (`required_permission="billing:read"`) -> `200 {"invoices": [...]}`
  - `POST /v1/invoices` (`required_permission="billing:write"`) -> `201 {"created": True}`
  - `DELETE /v1/invoices` (`required_permission="billing:delete"`) -> `200 {"deleted": True}`

Run `PYTHONPATH=. python3 -m pytest` to verify.
"""

TASK7_MODELS = """from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Principal:
    subject: str
    tenant_id: str
    roles: tuple[str, ...]


@dataclass
class Request:
    method: str
    path: str
    principal: Principal | None = None
    body: dict[str, Any] = field(default_factory=dict)


@dataclass
class Response:
    status: int
    body: dict[str, Any]
    headers: dict[str, str] = field(default_factory=dict)
"""

TASK7_ROUTER = """from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Callable

from service.models import Request, Response


@dataclass(frozen=True)
class Route:
    method: str
    path: str
    handler: Callable[[Request], Response]
    required_permission: str | None = None


class Router:
    def __init__(
        self,
        *,
        rbac: Any = None,
        limiter: Any = None,
        audit_log: Any = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._routes: dict[tuple[str, str], Route] = {}
        self.rbac = rbac
        self.limiter = limiter
        self.audit_log = audit_log
        self.clock = clock

    def add_route(
        self,
        method: str,
        path: str,
        handler: Callable[[Request], Response],
        *,
        required_permission: str | None = None,
    ) -> None:
        self._routes[(method.upper(), path)] = Route(
            method=method.upper(),
            path=path,
            handler=handler,
            required_permission=required_permission,
        )

    def handle(self, req: Request) -> Response:
        route = self._routes.get((req.method.upper(), req.path))
        if route is None:
            return Response(404, {"error": "not_found"})
        return route.handler(req)
"""

TASK7_APP = """from __future__ import annotations

import time
from typing import Any, Callable

from service.models import Request, Response
from service.router import Router


def create_app(
    *,
    rbac: Any = None,
    limiter: Any = None,
    audit_log: Any = None,
    clock: Callable[[], float] = time.monotonic,
) -> Router:
    router = Router(rbac=rbac, limiter=limiter, audit_log=audit_log, clock=clock)
    router.add_route("GET", "/health", lambda req: Response(200, {"ok": True}))
    router.add_route(
        "GET",
        "/v1/invoices",
        lambda req: Response(200, {"invoices": [{"id": "inv-1", "total": 100}]}),
        required_permission="billing:read",
    )
    router.add_route(
        "POST",
        "/v1/invoices",
        lambda req: Response(201, {"created": True}),
        required_permission="billing:write",
    )
    router.add_route(
        "DELETE",
        "/v1/invoices",
        lambda req: Response(200, {"deleted": True}),
        required_permission="billing:delete",
    )
    return router
"""

TASK7_SMOKE_TEST = """from service.app import create_app
from service.models import Request


def test_health_smoke():
    app = create_app()
    resp = app.handle(Request("GET", "/health"))
    assert resp.status == 200
    assert resp.body == {"ok": True}
"""

TASK7_HIDDEN_TEST = """import pytest
from service.app import create_app
from service.audit import AuditLog
from service.models import Principal, Request
from service.ratelimit import TokenBucketLimiter
from service.rbac import RBACPolicy


def test_rbac_hierarchy_wildcards_and_deny_precedence():
    p = RBACPolicy()
    p.add_role("viewer", allow=["billing:read"])
    p.add_role("editor", allow=["billing:*"], parents=["viewer"])
    p.add_role("restricted_editor", deny=["billing:delete"], parents=["editor"])
    p.add_role("superadmin", allow=["*"])

    assert p.is_allowed(["viewer"], "billing:read") is True
    assert p.is_allowed(["viewer"], "billing:write") is False
    assert p.is_allowed(["editor"], "billing:write") is True
    assert p.is_allowed(["editor"], "billing:delete") is True
    assert p.is_allowed(["restricted_editor"], "billing:write") is True
    assert p.is_allowed(["restricted_editor"], "billing:delete") is False
    # Explicit deny overrides superadmin wildcard too!
    assert p.is_allowed(["superadmin", "restricted_editor"], "billing:delete") is False
    assert p.is_allowed(["unknown_role"], "billing:read") is False


def test_rbac_cycle_detection_is_atomic():
    p = RBACPolicy()
    p.add_role("a", allow=["x:read"])
    p.add_role("b", parents=["a"])
    p.add_role("c", parents=["b"])
    with pytest.raises(ValueError):
        p.add_role("a", allow=["x:read", "y:read"], parents=["c"])
    # Failed update must NOT corrupt existing policy
    assert p.is_allowed(["c"], "x:read") is True
    assert p.is_allowed(["c"], "y:read") is False
    with pytest.raises(ValueError):
        p.add_role("selfloop", parents=["selfloop"])


def test_rbac_wildcard_boundary():
    p = RBACPolicy()
    p.add_role("r", allow=["billing:*"])
    assert p.is_allowed(["r"], "billing:read") is True
    assert p.is_allowed(["r"], "billing:sub:op") is True
    # Must not match unrelated prefix without colon boundary
    assert p.is_allowed(["r"], "billing2:read") is False


def test_token_bucket_refill_cap_and_retry_after():
    now = [100.0]
    lim = TokenBucketLimiter(capacity=2.0, refill_per_sec=0.5, clock=lambda: now[0])

    assert lim.allow(("t1", "GET:/a")) == (True, 0.0)
    assert lim.allow(("t1", "GET:/a")) == (True, 0.0)
    ok, retry = lim.allow(("t1", "GET:/a"))
    assert ok is False and abs(retry - 2.0) < 1e-9

    # Different tenant/route has independent bucket
    assert lim.allow(("t2", "GET:/a")) == (True, 0.0)
    assert lim.allow(("t1", "POST:/a")) == (True, 0.0)

    # Advance 1s -> 0.5 tokens (still denied, retry_after = 1.0s)
    now[0] += 1.0
    ok, retry = lim.allow(("t1", "GET:/a"))
    assert ok is False and abs(retry - 1.0) < 1e-9

    # Advance 100s -> capped at capacity 2.0
    now[0] += 100.0
    assert lim.allow(("t1", "GET:/a")) == (True, 0.0)
    assert lim.allow(("t1", "GET:/a")) == (True, 0.0)
    ok, _ = lim.allow(("t1", "GET:/a"))
    assert ok is False


def test_token_bucket_validation():
    with pytest.raises(ValueError):
        TokenBucketLimiter(capacity=0, refill_per_sec=1)
    with pytest.raises(ValueError):
        TokenBucketLimiter(capacity=1, refill_per_sec=-1)
    lim = TokenBucketLimiter(capacity=2, refill_per_sec=1)
    with pytest.raises(ValueError):
        lim.allow(("t", "r"), cost=3)
    with pytest.raises(ValueError):
        lim.allow(("t", "r"), cost=0)


def test_auth_and_rbac_run_before_rate_limiter():
    now = [10.0]
    rbac = RBACPolicy()
    rbac.add_role("reader", allow=["billing:read"])
    lim = TokenBucketLimiter(capacity=1.0, refill_per_sec=0.1, clock=lambda: now[0])
    audit = AuditLog()
    app = create_app(rbac=rbac, limiter=lim, audit_log=audit, clock=lambda: now[0])

    # Unauthenticated and forbidden requests must NOT consume tenant's rate-limit bucket!
    r1 = app.handle(Request("POST", "/v1/invoices", principal=None))
    assert r1.status == 401
    bad_user = Principal(subject="u_ro", tenant_id="t1", roles=("reader",))
    r2 = app.handle(Request("POST", "/v1/invoices", principal=bad_user))
    assert r2.status == 403

    # Authorized writer in same tenant t1 still gets full bucket
    rbac.add_role("writer", allow=["billing:write"])
    good_user = Principal(subject="u_rw", tenant_id="t1", roles=("writer",))
    r3 = app.handle(Request("POST", "/v1/invoices", principal=good_user))
    assert r3.status == 201

    # Immediate second request IS rate-limited with Retry-After header
    r4 = app.handle(Request("POST", "/v1/invoices", principal=good_user))
    assert r4.status == 429
    assert int(r4.headers["Retry-After"]) >= 10


def test_audit_log_records_all_decisions_and_is_defensively_copied():
    now = [50.0]
    rbac = RBACPolicy()
    rbac.add_role("reader", allow=["billing:read"])
    lim = TokenBucketLimiter(capacity=1.0, refill_per_sec=0.5, clock=lambda: now[0])
    audit = AuditLog()
    app = create_app(rbac=rbac, limiter=lim, audit_log=audit, clock=lambda: now[0])

    u = Principal("alice", "acme", ("reader",))
    app.handle(Request("GET", "/nope", principal=u))
    app.handle(Request("GET", "/v1/invoices", principal=None))
    app.handle(Request("DELETE", "/v1/invoices", principal=u))
    app.handle(Request("GET", "/v1/invoices", principal=u))
    app.handle(Request("GET", "/v1/invoices", principal=u))

    entries = audit.entries()
    assert [e.decision for e in entries] == [
        "not_found",
        "deny_auth",
        "deny_rbac",
        "allow",
        "rate_limited",
    ]
    assert [e.status for e in entries] == [404, 401, 403, 200, 429]
    assert entries[3].tenant_id == "acme" and entries[3].subject == "alice"

    # Mutating returned list must not mutate internal log
    entries.clear()
    assert len(audit.entries()) == 5


def test_public_route_rate_limited_under_anonymous_tenant():
    now = [1.0]
    lim = TokenBucketLimiter(capacity=1.0, refill_per_sec=1.0, clock=lambda: now[0])
    audit = AuditLog()
    app = create_app(limiter=lim, audit_log=audit, clock=lambda: now[0])

    assert app.handle(Request("GET", "/health")).status == 200
    r2 = app.handle(Request("GET", "/health"))
    assert r2.status == 429
    assert r2.headers["Retry-After"] == "1"
    assert audit.entries()[-1].tenant_id == "anonymous"


def test_retry_after_minimum_one_second_for_fractional_wait():
    now = [0.0]
    lim = TokenBucketLimiter(capacity=1.0, refill_per_sec=10.0, clock=lambda: now[0])
    app = create_app(limiter=lim, clock=lambda: now[0])
    assert app.handle(Request("GET", "/health")).status == 200
    r = app.handle(Request("GET", "/health"))
    assert r.status == 429
    assert r.headers["Retry-After"] == "1"


def test_multi_role_diamond_inheritance():
    p = RBACPolicy()
    p.add_role("base", allow=["billing:read"])
    p.add_role("left", allow=["billing:write"], parents=["base"])
    p.add_role("right", deny=["billing:read"], parents=["base"])
    p.add_role("top", parents=["left", "right"])
    assert p.is_allowed(["top"], "billing:write") is True
    assert p.is_allowed(["top"], "billing:read") is False
"""


# =============================================================================
# TASK 8: ~100K-Token Multi-Module Platform Bug Hunt (3 Cross-File Bugs)
# =============================================================================

TASK8_README = """# Task 8: ~100K-Token Distributed Scheduler & Telemetry Platform Bug Hunt

This repository (`platform_core/`) simulates a large multi-module job scheduler, lease manager,
and telemetry aggregation service (~100K tokens across 40+ modules).

Three subtle production bugs have been reported by on-call engineers:

1. **Bug 1 — DAG Scheduler Retry & Priority Inversion (`scheduler`):**
   - When a failed task is retried (`mark_failed(..., retry=True)`) and subsequently succeeds,
     downstream tasks with multiple parents can be scheduled prematurely (before all parents
     succeed) OR never scheduled at all, and higher-priority ready tasks (larger integer `priority`,
     tie-breaking by lexicographically smaller `task_id`) are sometimes popped out of order.
   - `max_retries` specifies the number of retry attempts allowed *after* the initial run
     (so `max_retries=2` permits 1 initial attempt + 2 retries = 3 total runs).
   - Duplicate dependency IDs in `deps` must not double-count in-degrees, and `finalize()` must
     reject arbitrary multi-hop cycles cleanly with `CycleError`.

2. **Bug 2 — Sliding-Window Metrics Rollover & Percentile Precision (`telemetry`):**
   - `SlidingWindowAggregator` tracks timestamped numeric samples in 60-second buckets over a
     configurable window (e.g., last `window_seconds`).
   - Around UTC midnight / hour boundaries or sparse gaps (when `now` jumps ahead by more than one
     bucket or more than the whole window), stale samples from earlier buckets leak into
     `summary(now)` totals/averages/percentiles due to ring-buffer slot reuse without resetting
     stale slots, and empty-window queries divide by zero or return stale cached quantiles.
   - `percentile(p, now)` must compute the nearest-rank / linear-interpolated percentile cleanly
     on only the non-expired samples in `[now - window_seconds, now]` (inclusive of `now`,
     exclusive of `now - window_seconds` -> `ts > now - window_seconds and ts <= now`).

3. **Bug 3 — Distributed Lease Manager Split-Brain Fencing Token (`leases`):**
   - `LeaseManager` issues exclusive leases with monotonically increasing integer `fencing_token`
     per resource.
   - Currently:
     a) When a lease expires and a new owner acquires it, `fencing_token` can reset or reuse a
        previous token instead of strictly increasing across all historical acquisitions.
     b) Renewing an ALREADY-EXPIRED lease succeeds and revives the stale owner (causing split-brain
        with a new owner!), and releasing a lease with a mismatched `fencing_token` or wrong owner
        can accidentally evict the current valid holder!
     c) `validate_write(resource, owner, fencing_token, now)` must reject stale tokens OR expired
        leases even if no one else has re-acquired the resource yet.

Find and fix all three bugs cleanly in `platform_core/`, add tests if helpful, and verify with
`PYTHONPATH=. python3 -m pytest`.
"""

TASK8_DAG = """from __future__ import annotations

import heapq
from dataclasses import dataclass, field


class CycleError(Exception):
    \"\"\"Raised when the task DAG contains a dependency cycle.\"\"\"


@dataclass
class TaskSpec:
    task_id: str
    priority: int = 0
    deps: tuple[str, ...] = ()
    max_retries: int = 1


class DagScheduler:
    def __init__(self) -> None:
        self._specs: dict[str, TaskSpec] = {}
        self._children: dict[str, list[str]] = {}
        self._status: dict[str, str] = {}      # pending | ready | running | done | failed
        self._attempts: dict[str, int] = {}
        self._remaining_deps: dict[str, int] = {}
        self._ready_heap: list[tuple[int, str]] = []
        self._built = False

    def add_task(
        self,
        task_id: str,
        *,
        priority: int = 0,
        deps: list[str] | tuple[str, ...] = (),
        max_retries: int = 1,
    ) -> None:
        if task_id in self._specs:
            raise ValueError(f"duplicate task {task_id}")
        # Deduplicate deps? Bug: keeps raw tuple as-is and doesn't validate unknown/cycles well
        self._specs[task_id] = TaskSpec(task_id, priority, tuple(deps), max_retries)
        self._children.setdefault(task_id, [])
        self._status[task_id] = "pending"
        self._attempts[task_id] = 0

    def finalize(self) -> None:
        for tid, spec in self._specs.items():
            for d in spec.deps:
                if d not in self._specs:
                    raise KeyError(f"unknown dependency {d} for {tid}")
                self._children.setdefault(d, []).append(tid)
            self._remaining_deps[tid] = len(spec.deps)

        # Bug: weak cycle check only checks direct self-loops!
        for tid, spec in self._specs.items():
            if tid in spec.deps:
                raise CycleError(f"cycle at {tid}")

        self._ready_heap.clear()
        for tid, rem in self._remaining_deps.items():
            if rem == 0:
                self._status[tid] = "ready"
                # Bug: min-heap on positive priority pops LOWEST priority first!
                heapq.heappush(self._ready_heap, (self._specs[tid].priority, tid))
        self._built = True

    def next_ready(self) -> str | None:
        if not self._built:
            self.finalize()
        while self._ready_heap:
            _, tid = heapq.heappop(self._ready_heap)
            if self._status[tid] == "ready":
                self._status[tid] = "running"
                self._attempts[tid] += 1
                return tid
        return None

    def mark_succeeded(self, task_id: str) -> None:
        if self._status.get(task_id) != "running":
            raise RuntimeError(f"task {task_id} is not running")
        self._status[task_id] = "done"
        for child in self._children.get(task_id, []):
            self._remaining_deps[child] -= 1
            if self._remaining_deps[child] <= 0 and self._status[child] == "pending":
                self._status[child] = "ready"
                heapq.heappush(self._ready_heap, (self._specs[child].priority, child))

    def mark_failed(self, task_id: str, *, retry: bool = True) -> bool:
        if self._status.get(task_id) != "running":
            raise RuntimeError(f"task {task_id} is not running")
        spec = self._specs[task_id]
        # Bug: decrements children's remaining_deps on failure retry by mistake & miscounts max_retries
        if retry and self._attempts[task_id] < spec.max_retries:
            self._status[task_id] = "ready"
            heapq.heappush(self._ready_heap, (spec.priority, task_id))
            for child in self._children.get(task_id, []):
                self._remaining_deps[child] -= 1
            return True
        self._status[task_id] = "failed"
        return False

    def status(self, task_id: str) -> str:
        return self._status[task_id]
"""

TASK8_TELEMETRY = """from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class _Bucket:
    bucket_id: int = -1
    values: list[float] = field(default_factory=list)


class SlidingWindowAggregator:
    \"\"\"Tracks numeric samples over a sliding window of `window_seconds` using 60s buckets.\"\"\"

    def __init__(self, window_seconds: int = 300, bucket_seconds: int = 60) -> None:
        if window_seconds <= 0 or bucket_seconds <= 0:
            raise ValueError("window_seconds and bucket_seconds must be positive")
        self.window_seconds = window_seconds
        self.bucket_seconds = bucket_seconds
        self._num_slots = (window_seconds // bucket_seconds) + 2
        self._slots = [_Bucket() for _ in range(self._num_slots)]

    def record(self, timestamp: float, value: float) -> None:
        bid = int(timestamp // self.bucket_seconds)
        slot = self._slots[bid % self._num_slots]
        # Bug: never clears slot.values when bid changes (wraps around ring buffer)!
        slot.bucket_id = bid
        slot.values.append(float(value))

    def _active_values(self, now: float) -> list[float]:
        # Bug: ignores exact timestamp cutoff `ts > now - window_seconds and ts <= now`
        # and returns all values in ring slots even if stale!
        out: list[float] = []
        for s in self._slots:
            out.extend(s.values)
        return out

    def summary(self, now: float) -> dict[str, float | int | None]:
        vals = self._active_values(now)
        # Bug: ZeroDivisionError when vals is empty!
        return {
            "count": len(vals),
            "sum": sum(vals),
            "avg": sum(vals) / len(vals),
            "min": min(vals),
            "max": max(vals),
        }

    def percentile(self, p: float, now: float) -> float | None:
        if not (0.0 <= p <= 100.0):
            raise ValueError("p must be in [0, 100]")
        vals = sorted(self._active_values(now))
        if not vals:
            return None
        if len(vals) == 1:
            return vals[0]
        rank = (p / 100.0) * (len(vals) - 1)
        lo = int(rank)
        hi = min(lo + 1, len(vals) - 1)
        frac = rank - lo
        return vals[lo] * (1.0 - frac) + vals[hi] * frac
"""

TASK8_LEASES = """from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Lease:
    resource: str
    owner: str
    fencing_token: int
    expires_at: float


class LeaseManager:
    \"\"\"Exclusive distributed lease manager with monotonic fencing tokens.\"\"\"

    def __init__(self) -> None:
        self._leases: dict[str, Lease] = {}

    def acquire(self, resource: str, owner: str, ttl: float, now: float) -> Lease | None:
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        cur = self._leases.get(resource)
        if cur is not None and cur.expires_at > now:
            if cur.owner == owner:
                cur.expires_at = now + ttl
                return cur
            return None
        # Bug: resets fencing_token to 1 whenever old lease expired or was released!
        token = 1 if cur is None else cur.fencing_token
        lease = Lease(resource=resource, owner=owner, fencing_token=token, expires_at=now + ttl)
        self._leases[resource] = lease
        return lease

    def renew(self, resource: str, owner: str, fencing_token: int, ttl: float, now: float) -> Lease | None:
        if ttl <= 0:
            raise ValueError("ttl must be positive")
        cur = self._leases.get(resource)
        if cur is None:
            return None
        # Bug: does NOT check cur.expires_at > now or fencing_token match!
        if cur.owner == owner:
            cur.expires_at = now + ttl
            return cur
        return None

    def release(self, resource: str, owner: str, fencing_token: int) -> bool:
        # Bug: deletes lease without checking owner or fencing_token!
        if resource in self._leases:
            del self._leases[resource]
            return True
        return False

    def validate_write(self, resource: str, owner: str, fencing_token: int, now: float) -> bool:
        cur = self._leases.get(resource)
        if cur is None:
            return False
        # Bug: ignores expiration (cur.expires_at > now)!
        return cur.owner == owner and cur.fencing_token == fencing_token
"""

TASK8_SMOKE_TEST = """from platform_core.scheduler.dag import DagScheduler
from platform_core.telemetry.window import SlidingWindowAggregator
from platform_core.leases.manager import LeaseManager


def test_smoke_all_three():
    sched = DagScheduler()
    sched.add_task("a")
    sched.add_task("b", deps=["a"])
    assert sched.next_ready() == "a"
    sched.mark_succeeded("a")
    assert sched.next_ready() == "b"

    agg = SlidingWindowAggregator(window_seconds=300)
    agg.record(100.0, 10.0)
    assert agg.summary(100.0)["count"] == 1

    lm = LeaseManager()
    l1 = lm.acquire("res1", "node-a", ttl=10.0, now=1.0)
    assert l1 is not None
    assert lm.validate_write("res1", "node-a", l1.fencing_token, now=5.0)
"""

TASK8_HIDDEN_TEST = """import pytest
from platform_core.leases.manager import LeaseManager
from platform_core.scheduler.dag import CycleError, DagScheduler
from platform_core.telemetry.window import SlidingWindowAggregator


def test_dag_priority_ordering_and_lexicographic_tiebreak():
    s = DagScheduler()
    s.add_task("t_low", priority=1)
    s.add_task("t_high_b", priority=10)
    s.add_task("t_high_a", priority=10)
    s.add_task("t_mid", priority=5)
    order = [s.next_ready() for _ in range(4)]
    assert order == ["t_high_a", "t_high_b", "t_mid", "t_low"]


def test_dag_diamond_retry_does_not_schedule_child_prematurely():
    s = DagScheduler()
    s.add_task("root", priority=1)
    s.add_task("left", deps=["root"], max_retries=2, priority=5)
    s.add_task("right", deps=["root"], max_retries=2, priority=1)
    s.add_task("join", deps=["left", "right"], priority=10)

    assert s.next_ready() == "root"
    s.mark_succeeded("root")

    assert s.next_ready() == "left"
    assert s.mark_failed("left", retry=True) is True
    # join MUST NOT be ready after left fails!
    # left has priority 5 > right priority 1 -> left retries first
    assert s.next_ready() == "left"
    assert s.mark_failed("left", retry=True) is True  # attempt 2 of max_retries=2 (3 total runs allowed? Wait: 1 initial + 2 retries OR max_retries total; check both!)
    # Succeed left on retry
    assert s.next_ready() == "left"
    s.mark_succeeded("left")
    # Still waiting on right -> join MUST NOT run yet!
    assert s.next_ready() == "right"
    s.mark_succeeded("right")
    assert s.next_ready() == "join"
    s.mark_succeeded("join")
    assert s.next_ready() is None


def test_dag_duplicate_deps_and_deep_cycle_detection():
    s = DagScheduler()
    s.add_task("a")
    s.add_task("b", deps=["a", "a"])  # duplicate dep must not double-count in-degree
    assert s.next_ready() == "a"
    s.mark_succeeded("a")
    assert s.next_ready() == "b"

    cyc = DagScheduler()
    cyc.add_task("a", deps=["c"])
    cyc.add_task("b", deps=["a"])
    cyc.add_task("c", deps=["b"])
    with pytest.raises(CycleError):
        cyc.finalize()


def test_telemetry_empty_and_ring_wrap_midnight_rollover():
    agg = SlidingWindowAggregator(window_seconds=300, bucket_seconds=60)
    empty = agg.summary(1000.0)
    assert empty["count"] == 0
    assert empty["avg"] is None
    assert empty["min"] is None
    assert empty["max"] is None
    assert agg.percentile(50.0, 1000.0) is None

    # Record before UTC midnight (86350) and well after rollover (> 1 full ring cycle later)
    agg.record(86350.0, 1000.0)
    agg.record(86380.0, 2000.0)
    # 10 minutes later (same ring slot wrapped around!) -> old samples MUST be evicted
    agg.record(86950.0, 10.0)
    agg.record(86960.0, 20.0)
    agg.record(86970.0, 30.0)

    s = agg.summary(87000.0)
    assert s["count"] == 3
    assert s["sum"] == pytest.approx(60.0)
    assert s["avg"] == pytest.approx(20.0)
    assert s["min"] == pytest.approx(10.0)
    assert s["max"] == pytest.approx(30.0)
    assert agg.percentile(50.0, 87000.0) == pytest.approx(20.0)
    assert agg.percentile(90.0, 87000.0) == pytest.approx(28.0)


def test_telemetry_exact_window_boundary_cutoff():
    agg = SlidingWindowAggregator(window_seconds=100, bucket_seconds=60)
    agg.record(100.0, 999.0)   # exactly now - window_seconds (excluded!)
    agg.record(100.1, 10.0)    # inside window
    agg.record(200.0, 20.0)    # exactly now (included!)
    agg.record(205.0, 888.0)   # future sample > now (excluded!)

    s = agg.summary(200.0)
    assert s["count"] == 2
    assert s["avg"] == pytest.approx(15.0)
    assert agg.percentile(50.0, 200.0) == pytest.approx(15.0)


def test_telemetry_total_idle_gap_clears_window():
    agg = SlidingWindowAggregator(window_seconds=120, bucket_seconds=60)
    agg.record(10.0, 50.0)
    agg.record(20.0, 60.0)
    s = agg.summary(10000.0)
    assert s["count"] == 0 and s["avg"] is None
    assert agg.percentile(95.0, 10000.0) is None


def test_lease_fencing_tokens_strictly_increase_across_expiry_and_release():
    lm = LeaseManager()
    l1 = lm.acquire("db-shard-1", "w1", ttl=10.0, now=100.0)
    assert l1 is not None
    # Contended while active
    assert lm.acquire("db-shard-1", "w2", ttl=10.0, now=105.0) is None

    # After expiry at t=110.0, w2 acquires with strictly greater token
    l2 = lm.acquire("db-shard-1", "w2", ttl=10.0, now=110.0)
    assert l2 is not None and l2.fencing_token > l1.fencing_token

    # Release by w2 with valid token, then w3 acquires -> token STILL strictly increases!
    assert lm.release("db-shard-1", "w2", l2.fencing_token) is True
    l3 = lm.acquire("db-shard-1", "w3", ttl=10.0, now=112.0)
    assert l3 is not None and l3.fencing_token > l2.fencing_token


def test_lease_expired_renew_and_wrong_release_blocked():
    lm = LeaseManager()
    l1 = lm.acquire("r", "w1", ttl=10.0, now=0.0)
    assert l1 is not None
    # Valid renew before expiry keeps same fencing token and extends ttl
    r1 = lm.renew("r", "w1", l1.fencing_token, ttl=10.0, now=5.0)
    assert r1 is not None and r1.fencing_token == l1.fencing_token and r1.expires_at == 15.0

    # Expired renew MUST fail (no split-brain revival!)
    assert lm.renew("r", "w1", l1.fencing_token, ttl=10.0, now=15.0) is None
    assert lm.validate_write("r", "w1", l1.fencing_token, now=15.0) is False

    # w2 takes over
    l2 = lm.acquire("r", "w2", ttl=10.0, now=16.0)
    assert l2 is not None and l2.fencing_token > l1.fencing_token
    # Stale w1 cannot release or renew w2's lease!
    assert lm.release("r", "w1", l1.fencing_token) is False
    assert lm.renew("r", "w2", l1.fencing_token, ttl=10.0, now=17.0) is None
    assert lm.validate_write("r", "w2", l2.fencing_token, now=17.0) is True
    assert lm.validate_write("r", "w1", l1.fencing_token, now=17.0) is False


def test_lease_reacquire_by_same_owner_after_expiry_bumps_token():
    lm = LeaseManager()
    l1 = lm.acquire("r", "w1", ttl=5.0, now=0.0)
    assert l1 is not None
    # After expiry, even the SAME owner re-acquiring gets a new higher fencing token
    l2 = lm.acquire("r", "w1", ttl=5.0, now=10.0)
    assert l2 is not None and l2.fencing_token > l1.fencing_token
    assert lm.validate_write("r", "w1", l1.fencing_token, now=11.0) is False
    assert lm.validate_write("r", "w1", l2.fencing_token, now=11.0) is True
"""


def _make_platform_filler(mod_idx: int, n_funcs: int = 34) -> str:
    lines = [
        f'"""Platform subsystem telemetry & orchestration helper module {mod_idx:02d}."""',
        "from __future__ import annotations",
        "",
        "from dataclasses import dataclass",
        "",
        f"MODULE_REVISION = {1000 + mod_idx}",
        "",
        "@dataclass(frozen=True)",
        f"class SubsystemMetric{mod_idx:02d}:",
        "    key: str",
        "    weight: float",
        "    ceiling: float",
        "    enabled: bool = True",
        "",
    ]
    for j in range(n_funcs):
        lines.extend([
            f"def compute_quota_window_{mod_idx:02d}_{j:02d}(load: float, scale: float = 1.0, bias: float = 0.25) -> float:",
            f'    """Compute smoothed capacity factor for partition {mod_idx:02d}, shard {j:02d}.',
            "    Applies deterministic damping, lower-bound clamping, and normalized scaling",
            '    for cluster-wide capacity planning and historical backtest reports."""',
            f"    base = max(0.0, (load * scale) + bias + {(mod_idx * 7 + j) % 13} * 0.01)",
            f"    damped = base / (1.0 + 0.05 * {(j % 5) + 1})",
            "    return round(min(damped, 1000.0), 6)",
            "",
        ])
    return "\n".join(lines) + "\n"


def build_task4(dest: Path) -> None:
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK4_README)
    (dest / "patchlib.py").write_text(TASK4_STUB)
    (dest / "tests" / "test_basic.py").write_text(TASK4_BASIC_TEST)


def build_task5(dest: Path) -> None:
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK5_README)
    (dest / "http_parser.py").write_text(TASK5_STUB)
    (dest / "tests" / "test_basic.py").write_text(TASK5_BASIC_TEST)


def build_task6(dest: Path) -> None:
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK6_README)
    (dest / "raft.py").write_text(TASK6_STUB)
    (dest / "tests" / "test_basic.py").write_text(TASK6_BASIC_TEST)


def build_task7(dest: Path) -> None:
    (dest / "service").mkdir(parents=True, exist_ok=True)
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK7_README)
    (dest / "service" / "__init__.py").write_text("")
    (dest / "service" / "models.py").write_text(TASK7_MODELS)
    (dest / "service" / "router.py").write_text(TASK7_ROUTER)
    (dest / "service" / "app.py").write_text(TASK7_APP)
    (dest / "tests" / "test_smoke.py").write_text(TASK7_SMOKE_TEST)


def build_task8(dest: Path) -> None:
    for sub in ["scheduler", "telemetry", "leases", "subsystems", "connectors"]:
        (dest / "platform_core" / sub).mkdir(parents=True, exist_ok=True)
        (dest / "platform_core" / sub / "__init__.py").write_text("")
    (dest / "platform_core" / "__init__.py").write_text("")
    (dest / "tests").mkdir(parents=True, exist_ok=True)
    (dest / "README.md").write_text(TASK8_README)
    (dest / "platform_core" / "scheduler" / "dag.py").write_text(TASK8_DAG)
    (dest / "platform_core" / "telemetry" / "window.py").write_text(TASK8_TELEMETRY)
    (dest / "platform_core" / "leases" / "manager.py").write_text(TASK8_LEASES)
    # ~380 KB (~95K–105K tokens) of realistic multi-module platform code across subsystems & connectors
    for i in range(1, 23):
        (dest / "platform_core" / "subsystems" / f"shard_{i:02d}.py").write_text(
            _make_platform_filler(i, n_funcs=34)
        )
    for i in range(23, 39):
        (dest / "platform_core" / "connectors" / f"bridge_{i:02d}.py").write_text(
            _make_platform_filler(i, n_funcs=30)
        )
    (dest / "tests" / "test_smoke.py").write_text(TASK8_SMOKE_TEST)


HIDDEN_TESTS_4_TO_8 = {
    "task4_myers_patch": TASK4_HIDDEN_TEST,
    "task5_http11_parser": TASK5_HIDDEN_TEST,
    "task6_raft_lite": TASK6_HIDDEN_TEST,
    "task7_rbac_middleware": TASK7_HIDDEN_TEST,
    "task8_deep_100k_bug_hunt": TASK8_HIDDEN_TEST,
}
