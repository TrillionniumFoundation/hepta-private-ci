#!/usr/bin/env python3
"""Selected continuation wire/branch gate; full writer equivalence is separate."""
import argparse
from collections import Counter
import ctypes
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE
MAX = (1 << 64) - 1
GUARD = bytes(range(1, 34))
SQL = {5:1, 7:2, 8:3, 10:4, 11:5, 12:6, 13:7, 14:8, 15:9, 17:10}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def base(phase):
    w = [0] * 64
    for i, value in {0:2, 1:phase, 2:1 if phase else 0, 4:73, 5:2,
                     6:1, 8:2, 22:1, 23:2, 24:1, 25:2, 26:1, 27:1, 28:2}.items():
        w[i] = value
    p = [b"00000000-0000-4000-8000-000000000001"] * 2
    p += [b"same-complete-fencing-token"] * 5
    p += [b"0123456789abcdef" * 4] * 2
    p += [b""]
    return w, p


def encode(frame):
    words, spans = frame
    w = list(words)
    body = bytearray()
    for i, span in enumerate(spans):
        logical = len(span)
        if 4 <= i <= 6:
            w[31 + i] = logical
            span = span[:256]
        elif i == 9:
            w[38] = logical
            span = span[:11]
        w[40 + 2 * i], w[41 + 2 * i] = 512 + len(body), len(span)
        body.extend(span)
    return struct.pack("<64Q", *w) + body


def good(label, frame, action, error=0, sequence=0, mode=0):
    w, _ = frame
    state = (2, 3, 1)[w[3]]
    expected = struct.pack("<12Q", 2, action, SQL.get(action, 0), error, sequence,
                           mode, state, w[34], w[4], 0, w[1], 0)
    return label, bytes(encode(frame)), 112, 96, expected


def cases():
    # Literal expected branch destinations, independent of Core instruction IR.
    for phase, action in [(0,1),(1,2),(2,3),(3,4),(4,5),(9,10),(15,16),(16,17),(17,18)]:
        yield good("linear-original-effect-order", base(phase), action)
    for phase in range(1, 20):
        f = base(phase); w, _ = f
        w[2], w[34], w[6], w[26] = 2, 911, 0, 2
        yield good("original-error-before-domain-result", f, 0, 1)
    f = base(5); w, p = f
    yield good("active-unbound-lease", f, 7)
    w[6], w[7], p[1] = 0, 1, b"other"
    yield good("lease-presence-before-state-owner", f, 0, 2)
    w[6] = 1; yield good("state-before-owner", f, 0, 3)
    w[7] = 0; yield good("owner-before-fence", f, 0, 4)
    p[1], w[8] = p[0], 1; yield good("generation-before-binding", f, 0, 5)
    w[8], p[3] = 2, b"same-complete-fencing-tokem"
    yield good("complete-fence-equality", f, 0, 5)
    f = base(5); w, _ = f; w[9], w[10] = 1, 1
    yield good("none-distinct-from-some", f, 0, 6)
    w[15], w[16] = 1, 1; yield good("matching-option-binding", f, 7)
    w[13], w[14], w[19], w[20] = 1, 99, 1, 99
    yield good("clock-only-after-binding", f, 6)
    w[1], w[21] = 6, 98; yield good("before-expiry", f, 7)
    w[21] = 99; yield good("exact-expiry", f, 0, 8)
    w[21] = MAX; yield good("negative-clock-before-expiry", f, 0, 7)
    for phase, present, missing, next_action in [(7,22,9,8),(8,24,10,9)]:
        f = base(phase); f[0][present] = 0
        yield good("missing-original-row", f, 0, missing)
        f[0][present] = 1; yield good("present-original-row", f, next_action)
    for state in range(5):
        f = base(10); f[0][26] = state
        yield good("current-outcome-before-latest-replay", f, 11 if state == 1 else 0, 0 if state == 1 else 11)
    f = base(11); f[0][27] = 0; yield good("missing-latest", f, 0, 12)
    f = base(11); w, p = f; w[28], p[6], p[9] = 99, b"other-latest", b"invalid-state"
    yield good("admission-or-bypasses-predecessor-query", f, 13)
    p[4] = b"other-admission"; yield good("newer-fence-refusal", f, 0, 13)
    w[28] = 1; yield good("only-strict-older-queries-predecessor", f, 12)
    f = base(11); f[0][23] = 99; f[1][4] = f[1][5] = b"other"
    yield good("current-fence-or", f, 13)
    f = base(12); yield good("missing-predecessor", f, 0, 13)
    f[0][29] = 1
    for state, action, error in [(b"active",0,13),(b"released",13,0),(b"rolled_back",13,0),(b"active ",0,18),(b"",0,18)]:
        f[1][9] = state; yield good("exact-state-literal", f, action, error)
    f = base(13); yield good("new-transition", f, 14)
    f[0][30] = 1; yield good("exact-replay", f, 19)
    f[1][8] = b"0123456789abcdef" * 3 + b"0123456789abcdee"
    yield good("complete-payload-sha-CAS", f, 0, 14)
    f = base(14); yield good("null-max-is-zero", f, 15, 0, 1)
    f[0][31] = 1; yield good("some-zero-max", f, 15, 0, 1)
    for maximum, action, error, seq in [(399999,15,0,400000),(400000,0,16,0),
            ((1<<63)-1,0,16,0),(MAX,0,15,0),(1<<63,0,15,0)]:
        f[0][32] = maximum; yield good("signed-capacity-before-increment", f, action, error, seq)
    for outcome in range(3):
        for phase in (18,19):
            f = base(phase); f[0][3], f[0][33] = outcome, 42
            yield good("only-completed-commit-yields-receipt", f, 20, 0, 42, 1 if phase == 18 else 2)
            f[0][2], f[0][34] = 3, 900
            yield good("unknown-commit-never-yields-receipt", f, 21, 17, 42)
    raw = encode(base(5))
    for size in range(512):
        yield "short-input-untouched-output", bytes(raw[:size]), 112, INVALID, b""
    for slot, value in [(0,1),(1,20),(2,4),(3,3),(4,0),(7,3),(9,2),(26,5),
                        (35,1),(60,1),(40,MAX),(41,MAX)]:
        broken = bytearray(raw); struct.pack_into("<Q", broken, slot*8, value)
        yield "malformed-before-capacity", bytes(broken), 112, INVALID, b""
    for cap in range(96):
        yield "short-output-untouched", bytes(raw), cap, SHORT, b""
    f = base(11); f[1][2] = b"f"*256
    f[1][4] = f[1][5] = f[1][6] = b"f"*257
    yield good("equal-prefix-not-full-fence", f, 0, 13)
    f[0][28] = 1; yield good("long-historical-fence-predecessor", f, 12)
    f[1][6], f[0][28] = b"f"*256, 2; yield good("valid-current-or-long-history", f, 13)
    f = base(12); f[0][29] = 1; f[1][9] = b"rolled_back-extra"
    yield good("state-full-length-before-prefix", f, 0, 18)
    f[1][9] = b"rolled_back"; yield good("complete-state-witness", f, 13)
    f = base(11); f[1][2] = b"f"*256; f[1][4] = f[1][5] = f[1][6] = b"f"*257
    label, raw, cap, ret, expected = good("logical-u64-max", f, 0, 13)
    raw = bytearray(raw)
    for slot in (35,36,37): struct.pack_into("<Q", raw, slot*8, MAX)
    yield label, bytes(raw), cap, ret, expected
    struct.pack_into("<Q", raw, 35*8, 255)
    yield "witness-length-mismatch", bytes(raw), 112, INVALID, b""


def exercise(library, report):
    loaded = ctypes.CDLL(str(library))
    fn = getattr(loaded, "codex_hia_sqlite_reconcile_transaction")
    fn.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
    fn.restype = ctypes.c_uint64
    counts = Counter()
    for label, source, capacity, expected_status, payload in cases():
        buffers = [bytearray(GUARD + body + GUARD) for body in (source, b"\xa5"*capacity, b"\0")]
        before = [bytes(b) for b in buffers]
        arrays = [(ctypes.c_ubyte*len(b)).from_buffer(b) for b in buffers]
        pointers = [ctypes.cast(ctypes.byref(a,len(GUARD)),ctypes.c_void_p) for a in arrays]
        status = fn(pointers[0],len(source),pointers[1],capacity,pointers[2],1)
        expected = bytearray(before[1]); expected[len(GUARD):len(GUARD)+len(payload)] = payload
        require(status == expected_status and buffers[0] == before[0]
                and buffers[1] == expected and buffers[2] == before[2],
                f"native continuation mismatch: {label}; actual={status}; expected={expected_status}")
        counts[label] += 1
        report["native_calls"] += 1
    report["case_groups"] = dict(counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    args.report = args.report.resolve()
    require(ROOT not in args.report.parents and not args.report.exists(), "fresh output outside source required")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = {"schema":"codex.hia.sqlite-reconcile-transaction-abi.v2", "passed":False,
              "skipped":0,"native_calls":0,"native_abi_passed":False,
              "whole_writer_qualified":False,"sqlx_host_exited":False,
              "scope":"Selected literal control-flow/wire regressions; real transaction differential owner gate is separately required."}
    try:
        from test_network_host_abi import native_inputs, recheck_inputs
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory/"network_host.so", ROOT/"hia/network_host.hepta", args.build_profile, report)
        library = directory/"libcodex_hia_sqlite_reconcile_transaction.so"
        require(str(library) in report["inputs"], "current full build did not admit the continuation library")
        contract_path = ROOT/"hia/sqlite_reconcile_transaction.buffer_contract.json"
        contract = json.loads(contract_path.read_bytes())
        require(contract["schema"] == "codex.hia.sqlite-reconcile-transaction-buffer-contract.v2", "wrong source contract")
        source = ROOT/"hia/sqlite_reconcile_transaction.hepta"
        require(digest(source) == contract["source_sha256"] and source.stat().st_size == contract["source_bytes"], "source contract differs")
        for item in contract["qualification_sources"]:
            path = ROOT/item["path"]
            require(path.stat().st_size == item["bytes"] and digest(path) == item["sha256"], "current qualification input differs: "+item["path"])
            report["inputs"][str(path)] = item["sha256"]
        report["inputs"][str(contract_path)] = digest(contract_path)
        require(recheck_inputs(report), "inputs changed before continuation invocation")
        exercise(library, report)
        require(recheck_inputs(report), "inputs changed during continuation invocation")
        report.update(passed=True,native_abi_passed=True,source_and_native_inputs_unchanged=True)
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        with args.report.open("x") as f:json.dump(report,f,indent=2);f.write("\n")
    print(json.dumps({k:report[k] for k in ("passed","skipped","native_calls")}))


if __name__ == "__main__":main()
