#!/usr/bin/env python3
"""Qualify the WebSocket lifecycle ABI against an immutable original owner.

Reference mode validates the semantic corpus, never a native artifact. Native
mode requires a complete full-native43 or full-native44 manifest and performs checked-buffer,
classification, sequence, and concurrent calls without skipped cases.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import random
import struct
import threading

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "06bc68e8dd4e472840ebe5daab92cb7506bfebb0"
OWNER = "codex-rs/codex-api/src/endpoint/responses_websocket.rs"
OWNER_BLOB = "013541c473beb98af951ed6ee852d43f8406a226"
OWNER_SHA = "f8b8364529d1fdd0d70c22958ab47cf5fcb6b821d51a37303061459ea00bcc4b"
OWNER_BYTES = 53465
FIXTURE = "hia/tests/fixtures/responses_websocket_state_original.rs.gz"
FIXTURE_SHA = "4ac1bdf57cc43490c5b8a22ff050596d9b0ae7fc47a63da4ae4dc9b70f0b5585"
FIXTURE_BYTES = 10725
SOURCE_BYTES, RESULT_BYTES = 192, 224
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
GUARD = bytes(range(1, 34))
LIMIT = b"websocket_connection_limit_reached"
PREVIOUS = b"previous_response_not_found"
PAYLOAD_OPS = frozenset((0, 2, 3, 4, 6, 7, 8, 9, 10, 11, 12, 14, 16, 17, 19, 20, 21, 25))
PENDING = frozenset((1, 6, 7, 8, 9))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(phase, opcode, *, evidence=None, kind=b"response.created", status=None,
          code=None, error=None, kind_length=None, code_length=None):
    if evidence is None:
        evidence = int(opcode in PAYLOAD_OPS) | (2 if phase in PENDING else 0)
    flags = status_word = kind_len = code_len = 0
    kind_prefix = code_prefix = bytes(48)
    if opcode == 12:
        error = code is not None if error is None else error
        flags = int(status is not None) | (int(error) << 1) | (int(code is not None) << 2)
        status_word = 0 if status is None else status
        kind_len = len(kind) if kind_length is None else kind_length
        code_len = (0 if code is None else len(code)) if code_length is None else code_length
        kind_prefix = kind[:48].ljust(48, b"\0")
        code_prefix = (b"" if code is None else code)[:48].ljust(48, b"\0")
    return (struct.pack("<8Q", 1, phase, opcode, evidence, flags, status_word, kind_len, code_len)
            + kind_prefix + code_prefix + bytes(32))


def wrapped_action(kind, status, code):
    # The original Rust mapper chooses special codes before looking at status.
    if kind != b"error":
        return 3
    if code == LIMIT:
        return 9
    if code == PREVIOUS:
        return 10
    if status is not None and 100 <= status <= 999 and not 200 <= status <= 299:
        return 11
    return 3


def reference_step(phase, opcode, fields=None):
    # Literal translation of the old request/loop/outer-result behavior.
    # No generated transition table, new Rust bridge or HIA source is read.
    if opcode == 26 and phase in (1, 2, 6, 7, 8, 9):
        return 20, 13, 0
    if phase == 0 and opcode == 0:
        return 0, 1, 1
    if phase == 1:
        if opcode == 1:
            return 1, 2, 0
        if opcode == 2:
            return 5, 10, 0
    if phase == 2:
        if opcode == 3:
            return 2, 3, 0
        if opcode in (4, 6):
            return 5, 10, 0
        if opcode == 5:
            return 6, 10, 0
        if opcode in (7, 8):
            return opcode, 10, 0
        if opcode in (9, 10, 11):
            return 1, 2, 0
    if phase == 3:
        if opcode == 13:
            return 3, 4, 0
        if opcode == 12:
            action = wrapped_action(*fields)
            return action, 4 if action == 3 else 10, 0
    if phase == 4:
        if opcode == 14:
            return 4, 5, 0
        if opcode == 15:
            return 1, 2, 0
    if phase == 5:
        if opcode == 16:
            return 12, 6, 1
        if opcode == 17:
            return 13, 7, 1
        if opcode == 18:
            return 1, 2, 0
        if opcode == 19:
            return 15, 8, 1
        if opcode == 20:
            return 16, 9, 1
        if opcode == 21:
            return 5, 10, 0
    if phase == 6 and opcode in (22, 23):
        return 14, 5, 0
    if phase == 7:
        if opcode == 22:
            return 14, 5, 0
        if opcode == 23:
            return 17, 10, 0
    if phase == 8 and opcode in (22, 23):
        return 1, 2, 0
    if phase == 9 and opcode in (22, 23):
        return 18, 11, 0
    if phase == 10 and opcode == 25:
        return 20, 13, 0
    if phase == 11 and opcode == 24:
        return 19, 12, 0
    return None


def expected(raw, capacity):
    if len(raw) != SOURCE_BYTES:
        return INVALID, b""
    version, phase, opcode, evidence, flags, status, kind_len, code_len = struct.unpack_from("<8Q", raw)
    if version != 1 or phase > 13 or opcode > 26 or any(raw[160:]):
        return INVALID, b""
    required = int(opcode in PAYLOAD_OPS) | (2 if phase in PENDING else 0)
    if evidence != required:
        return INVALID, b""
    fields = None
    if opcode != 12:
        if any(raw[32:160]):
            return INVALID, b""
    else:
        if (flags > 7 or status > 65535 or (not flags & 1 and status)
                or (flags & 4 and not flags & 2) or (not flags & 4 and code_len)
                or any(raw[64 + min(kind_len, 48):112])
                or any(raw[112 + min(code_len, 48):160])):
            return INVALID, b""
        # Length > 48 cannot equal any compared literal. Preserve the full
        # u64 domain; these observations remain valid unknown strings.
        kind = raw[64:64 + kind_len] if kind_len <= 48 else b"<long-kind>"
        code = (raw[112:112 + code_len] if code_len <= 48 else b"<long-code>") if flags & 4 else None
        fields = kind, status if flags & 1 else None, code
    reply = reference_step(phase, opcode, fields)
    if reply is None:
        return INVALID, b""
    if capacity < RESULT_BYTES:
        return SHORT, b""
    return RESULT_BYTES, raw + struct.pack("<4Q", *reply, 0)


class ReferenceProbe:
    def __init__(self):
        self.counts = Counter()

    def step(self, phase, opcode, label, **fields):
        self.counts["reference_transitions"] += 1
        returned, output = expected(frame(phase, opcode, **fields), RESULT_BYTES)
        require(returned == RESULT_BYTES, "invalid reference sequence: " + label)
        return struct.unpack_from("<3Q", output, SOURCE_BYTES)


class NativeProbe:
    def __init__(self, path):
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.codex_hia_responses_websocket_state
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.function.restype = ctypes.c_uint64
        self.counts = Counter()
        self.lock = threading.Lock()

    def call(self, raw, label, *, capacity=RESULT_BYTES, workspace=b""):
        wanted, payload = expected(raw, capacity)
        source = bytearray(GUARD + raw + GUARD)
        output = bytearray(GUARD + b"\xa5" * capacity + GUARD)
        scratch = bytearray(GUARD + workspace + GUARD)
        before = tuple(bytes(value) for value in (source, output, scratch))
        arrays = [(ctypes.c_ubyte * len(value)).from_buffer(value)
                  for value in (source, output, scratch)]
        ptrs = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p) for value in arrays]
        result = self.function(ptrs[0], len(raw), ptrs[1], capacity, ptrs[2], len(workspace))
        wanted_output = bytearray(before[1])
        wanted_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label.split("/")[0]] += 1
            self.counts["success" if result == RESULT_BYTES else "refusal"] += 1
        require(result == wanted and source == before[0] and output == wanted_output
                and scratch == before[2], json.dumps({
                    "label": label, "source_hex": raw.hex(), "capacity": capacity,
                    "expected_return": wanted, "actual_return": result,
                    "source_unchanged": source == before[0], "output_correct": output == wanted_output,
                    "workspace_unchanged": scratch == before[2]}))
        return bytes(output[len(GUARD):len(GUARD) + len(payload)])

    def step(self, phase, opcode, label, **fields):
        output = self.call(frame(phase, opcode, **fields), label)
        require(len(output) == RESULT_BYTES, "native sequence refused")
        return struct.unpack_from("<3Q", output, SOURCE_BYTES)


def wire_cases(probe):
    for phase, opcode, evidence in itertools.product(range(14), range(27), range(4)):
        probe.call(frame(phase, opcode, evidence=evidence), f"domain/{phase}/{opcode}/{evidence}")
    good = frame(0, 0)
    for size in (*range(193), 193, 256):
        probe.call((good + bytes(256))[:size], f"extent/{size}")
    for capacity in (*range(225), 225, 237, 512):
        probe.call(good, f"capacity/{capacity}", capacity=capacity, workspace=b"workspace\0\xff")
    for offset in (0, 8, 16, 24):
        for value in (0, 1, 14, 27, 255, 1 << 32, 1 << 63, MAX):
            changed = bytearray(good)
            struct.pack_into("<Q", changed, offset, value)
            probe.call(changed, f"header/{offset}/{value}")
    for offset in range(32, 192):
        changed = bytearray(good)
        changed[offset] = 1
        probe.call(changed, f"unused/{offset}", capacity=0)
        probe.call(changed, f"unused/{offset}/full")
    for phase in (12, 13, 14, 1 << 32, 1 << 63, MAX):
        for opcode in range(27):
            probe.call(frame(phase, opcode), f"terminal/{phase}/{opcode}", capacity=0)
    codes = (None, b"", LIMIT, PREVIOUS, b"unknown", LIMIT + b"x", PREVIOUS + b"x",
             LIMIT.upper(), PREVIOUS.upper(), b"x" * 49, b"\xff", b"\xe9\x94\x99")
    statuses = (None, 0, 99, 100, 199, 200, 204, 299, 300, 429, 500, 503, 599, 600, 999, 1000, 65535)
    for kind, code, status in itertools.product((b"error", b"Error", b"", b"response.failed", b"error" + b"x" * 64), codes, statuses):
        probe.call(frame(3, 12, kind=kind, status=status, code=code), "wrapped/combinations")
    for status in range(65536):
        probe.call(frame(3, 12, kind=b"error", status=status, code=b"unknown"), "status/u16")
    for error in (False, True):
        for code in (None, b""):
            probe.call(frame(3, 12, kind=b"error", error=error, code=code), "presence/empty")
    for length in (0, 1, 4, 5, 26, 27, 33, 34, 47, 48, 49, 1 << 32, 1 << 63, MAX):
        probe.call(frame(3, 12, kind=b"error", kind_length=length, code=LIMIT, status=503), "length/kind")
        probe.call(frame(3, 12, kind=b"error", code=LIMIT, code_length=length, status=503), "length/code")
    for length in range(49):
        raw = frame(3, 12, kind=b"x" * length, code=b"x" * length)
        probe.call(raw, "prefix/valid")
        for start in (64, 112):
            for index in range(length, 48):
                changed = bytearray(raw)
                changed[start + index] = 1
                probe.call(changed, "prefix/padding", capacity=0)
    for offset, value in ((32, 8), (32, 4), (40, 65536), (40, MAX), (48, MAX), (56, MAX)):
        changed = bytearray(frame(3, 12, kind=b"error", code=LIMIT))
        struct.pack_into("<Q", changed, offset, value)
        probe.call(changed, f"wrapped/word/{offset}/{value}", capacity=0)
        probe.call(changed, f"wrapped/word/{offset}/{value}/full")
    cases = [frame(3, 12, kind=b"error", status=503, code=LIMIT if i % 2 else b"unknown")
             if i % 3 else frame(13, 0) for i in range(512)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda pair: probe.call(pair[1], f"concurrent/{pair[0]}"), enumerate(cases)))


def original_loop(script, request_ok):
    reads = 0
    attempted, delivered = [], []
    if not request_ok:
        return reads, attempted, delivered, "retire", "request-send"
    for kind, value, success, metadata in script:
        if kind == "cancel":
            return reads, attempted, delivered, "retire", "consumer-dropped"
        reads += 1
        if kind in ("transport", "timeout", "eof", "binary", "close"):
            return reads, attempted, delivered, "retire", kind
        if kind in ("frame", "ping", "pong", "bad_json"):
            continue
        for checked, meta_value, meta_ok in metadata:
            attempted.append((meta_value, meta_ok))
            if meta_ok:
                delivered.append(meta_value)
            elif checked:
                return reads, attempted, delivered, "retire", "consumer-dropped"
        if kind == "skip":
            continue
        if kind == "error":
            return reads, attempted, delivered, "retire", value
        attempted.append((value, success))
        if success:
            delivered.append(value)
        if kind == "completed":
            return reads, attempted, delivered, "keep", None
    raise AssertionError("reference script did not terminate")


def native_loop(probe, script, request_ok, label):
    phase = 0
    reads = 0
    attempted, delivered = [], []

    def step(opcode, **fields):
        nonlocal phase
        action, phase, pending = probe.step(phase, opcode, label, **fields)
        require(pending == int(phase in PENDING), "pending ticket drift")
        return action

    def retire(value):
        require(step(25) == 20 and phase == 13, "error did not retire")
        return reads, attempted, delivered, "retire", value

    step(0)
    step(1 if request_ok else 2)
    if not request_ok:
        return retire("request-send")
    for kind, value, success, metadata in script:
        require(phase == 2, "next poll was not admitted")
        if kind == "cancel":
            require(step(26) == 20 and phase == 13, "cancellation did not retire")
            return reads, attempted, delivered, "retire", "consumer-dropped"
        reads += 1
        if kind in ("transport", "timeout", "eof", "binary", "close"):
            step({"transport": 4, "timeout": 6, "eof": 5, "binary": 7, "close": 8}[kind])
            return retire(kind)
        if kind in ("frame", "ping", "pong"):
            step({"frame": 9, "ping": 10, "pong": 11}[kind])
            continue
        step(3)
        if kind == "bad_json":
            step(13)
            step(15)
            continue
        step(12)
        step(14)
        for checked, meta_value, meta_ok in metadata:
            step(17 if checked else 16)
            attempted.append((meta_value, meta_ok))
            if meta_ok:
                delivered.append(meta_value)
            action = step(22 if meta_ok else 23)
            if action == 17:
                return retire("consumer-dropped")
            require(action == 14, "metadata did not resume its frame")
        if kind == "skip":
            step(18)
            continue
        if kind == "error":
            step(21)
            return retire(value)
        step(20 if kind == "completed" else 19)
        attempted.append((value, success))
        if success:
            delivered.append(value)
        action = step(22 if success else 23)
        if action == 18:
            require(step(24) == 19 and phase == 12, "completed did not preserve connection")
            return reads, attempted, delivered, "keep", None
        require(action == 1, "ordinary event did not resume polling")
    raise AssertionError("native script did not terminate")


def sequence_cases(probe):
    eof = ("eof", "", True, ())
    done = ("completed", "done", True, ())
    event = ("event", "visible", True, ())
    error = ("error", "business-error", True, ())
    scripts = [
        [eof], [done, error], [error, done], [("event", "lost", False, ()), done],
        [("completed", "lost", False, ()), error], [("bad_json", "", True, ()), done],
        [("event", "visible", True, ((False, "ignored-lost", False),)), done],
        [("event", "visible", True, ((True, "checked-lost", False),)), done],
        [("completed", "done", False, ((False, "ignored-lost", False),)), eof],
        [("completed", "done", True, ((True, "checked-lost", False),)), eof],
        [("cancel", "", True, ()), done],
    ]
    kinds = ("skip", "bad_json", "error", "event", "completed", "timeout", "eof")
    for size in range(4):
        for prefix in itertools.product(kinds, repeat=size):
            scripts.append([(kind, f"payload-{i}", True, ()) for i, kind in enumerate(prefix)] + [eof])
    rng = random.Random(8045)
    for index in range(256):
        script = []
        for number in range(rng.randrange(1, 24)):
            kind = rng.choice(kinds + ("transport", "binary", "close", "frame", "ping", "pong", "cancel"))
            metadata = tuple((bool(rng.randrange(2)), f"meta-{number}-{m}", rng.randrange(4) != 0)
                             for m in range(rng.randrange(4))) if kind in ("event", "completed", "error", "skip") else ()
            script.append((kind, f"{index}:{number}:\0:error", rng.randrange(4) != 0, metadata))
        scripts.append(script + [eof])
    count = 0
    for request_ok, script in [(False, [done]), *[(True, script) for script in scripts]]:
        wanted = original_loop(script, request_ok)
        actual = native_loop(probe, script, request_ok, f"sequence/{count}")
        require(actual == wanted, json.dumps({"case": count, "script": script, "expected": wanted, "actual": actual}))
        count += 1
    return count


def verify(args, report):
    packed = (ROOT / FIXTURE).read_bytes()
    require(len(packed) == FIXTURE_BYTES and digest(packed) == FIXTURE_SHA, "pinned original fixture differs")
    original = gzip.decompress(packed)
    blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
    require(blob == OWNER_BLOB and len(original) == OWNER_BYTES and digest(original) == OWNER_SHA,
            "complete original WebSocket owner differs")
    report["original_owner"] = dict(revision=ORIGINAL, path=OWNER, blob=blob, sha256=digest(original),
                                    bytes=len(original), fixture=FIXTURE, loaded_from="pinned_fixture")
    source = ROOT / "hia/responses_websocket_state.hepta"
    contract_path = ROOT / "hia/responses_websocket_state.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    require(contract["schema"] == "codex.hia.responses-websocket-state-buffer-contract.v1"
            and contract["source_sha256"] == digest(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size, "native source/contract differs")
    authority = contract["source_authority"]
    require((authority["revision"], authority["path"], authority["blob"], authority["sha256"], authority["bytes"])
            == (ORIGINAL, OWNER, OWNER_BLOB, OWNER_SHA, OWNER_BYTES), "original authority changed")
    probe = ReferenceProbe()
    if args.mode == "native":
        from test_network_host_abi import native_inputs, recheck_inputs, profile_module_count
        require(args.library_dir is not None, "--library-dir is required")
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta", args.build_profile, report)
        expected_count = profile_module_count(ROOT / "hia/network_host.hepta", args.build_profile)
        require(report["native_build"]["module_count"] == expected_count,
                f"complete {args.build_profile} build required")
        library = directory / "libcodex_hia_responses_websocket_state.so"
        require(str(library) in report["inputs"], "new native library not admitted")
        probe = NativeProbe(library)
    report.setdefault("inputs", {})
    for path in (Path(__file__).resolve(), contract_path, source, ROOT / FIXTURE):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()), "input changed before calls")
    try:
        if args.mode == "native":
            wire_cases(probe)
        report["sequence_cases"] = sequence_cases(probe)
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()), "input changed during calls")
    if args.mode == "native":
        require(recheck_inputs(report), "native build changed")
        report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("reference", "native"), default="native")
    parser.add_argument("--library-dir", type=Path)
    parser.add_argument("--build-profile", choices=("full-native43", "full-native44", "current-locked",), default="full-native43")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.responses-websocket-state-abi.v1", mode=args.mode, passed=False,
                  skipped=0, native_calls=0, native_abi_passed=False,
                  scope="Lifecycle/classification decisions and byte ABI. Real serde, scheduling and channel effects require ordinary Rust entry tests.")
    try:
        verify(args, report)
        report["passed"] = True
    except BaseException as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in
                      ("mode", "passed", "sequence_cases", "native_calls", "native_abi_passed", "skipped")}))


if __name__ == "__main__":
    main()
