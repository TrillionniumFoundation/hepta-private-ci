#!/usr/bin/env python3
"""Verify the native SSE control ABI against the original Rust loop semantics.

Reference-only runs qualify the behavioral corpus, never a native artifact.
Full-native42, full-native43 and full-native44 runs additionally bind the complete build and check memory guards.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import gzip
import itertools
import json
from pathlib import Path
import random
import struct
import threading

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "918b8065094a87d18cab06ebe080d551caa8ed96"
OWNER = "codex-rs/codex-api/src/sse/responses.rs"
OWNER_BLOB = "301e98005658abe75e43ea499881319aae368cf8"
OWNER_SHA = "848a53239e9ad8c5325d6792238c62367c1020645c5dd1de0f343448419a3c35"
OWNER_BYTES = 69206
FIXTURE = "hia/tests/fixtures/responses_stream_state_original.rs.gz"
FIXTURE_SHA = "77924755b6f3731f9eced3ab14ac526c946340de86262b0ca4d2e58f1c470cdb"
FIXTURE_BYTES = 11397
INVALID, SHORT, MAX = 0xFFFFFFFF, 0xFFFFFFFE, (1 << 64) - 1
SOURCE_BYTES, RESULT_BYTES = 64, 96
GUARD = bytes(range(1, 34))
PAYLOAD_OPS = frozenset((0, 1, 5, 6, 7, 8))


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def frame(phase, retained, opcode, evidence=None):
    if evidence is None:
        evidence = retained | (2 if opcode in PAYLOAD_OPS else 0) | (4 if 2 <= phase <= 5 else 0)
    return struct.pack("<8Q", 1, phase, retained, opcode, evidence, 0, 0, 0)


def reference_step(phase, retained, opcode):
    """Literal old-loop decisions; no generated table or HIA source is consulted."""
    if phase == 0:
        if opcode == 0:
            return 0, 1, retained
        if opcode == 1:
            return 1, 5, 0
        if opcode == 2:
            return (2 if retained else 3), 5, 0
        if opcode == 3:
            return 4, 5, 0
    elif phase == 1:
        if opcode == 4:
            return 5, 0, retained
        if opcode == 5:
            return 6, 0, 1
        if opcode in (6, 7):
            return opcode + 1, opcode - 4, retained
        if opcode == 8:
            return 9, 4, 0
    elif phase in (2, 3, 4, 5):
        if opcode == 10:
            return 11, 6, 0
        if opcode == 9:
            if phase == 2:
                return 10, 1, retained
            if phase == 3:
                return 5, 0, retained
            return 11, 6, 0
    return None


def expected(raw, capacity):
    if len(raw) != SOURCE_BYTES:
        return INVALID, b""
    version, phase, retained, opcode, evidence, r0, r1, r2 = struct.unpack("<8Q", raw)
    if (version != 1 or phase > 6 or retained > 1 or opcode > 10 or r0 or r1 or r2
            or (phase >= 4 and retained)):
        return INVALID, b""
    required = retained | (2 if opcode in PAYLOAD_OPS else 0) | (4 if 2 <= phase <= 5 else 0)
    if evidence != required:
        return INVALID, b""
    transition = reference_step(phase, retained, opcode)
    if transition is None:
        return INVALID, b""
    if capacity < RESULT_BYTES:
        return SHORT, b""
    return RESULT_BYTES, raw + struct.pack("<4Q", *transition, 0)


class ReferenceProbe:
    def __init__(self):
        self.counts = Counter()

    def step(self, phase, retained, opcode, label):
        self.counts["reference_transitions"] += 1
        returned, output = expected(frame(phase, retained, opcode), RESULT_BYTES)
        require(returned == RESULT_BYTES, "invalid reference sequence: " + label)
        return struct.unpack_from("<3Q", output, SOURCE_BYTES)


class NativeProbe:
    def __init__(self, path):
        self.library = ctypes.CDLL(str(path))
        self.function = self.library.codex_hia_responses_stream_state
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
        ptrs = [ctypes.cast(ctypes.byref(value, len(GUARD)), ctypes.c_void_p)
                for value in arrays]
        result = self.function(ptrs[0], len(raw), ptrs[1], capacity, ptrs[2], len(workspace))
        expected_output = bytearray(before[1])
        expected_output[len(GUARD):len(GUARD) + len(payload)] = payload
        with self.lock:
            self.counts["native_calls"] += 1
            self.counts[label.split("/")[0]] += 1
            self.counts["success" if result == RESULT_BYTES else "refusal"] += 1
        require(result == wanted and source == before[0] and output == expected_output
                and scratch == before[2], json.dumps({
                    "label": label, "source_hex": raw.hex(), "capacity": capacity,
                    "expected_return": wanted, "actual_return": result,
                    "expected_output_hex": bytes(expected_output).hex(),
                    "actual_output_hex": bytes(output).hex(),
                    "source_unchanged": source == before[0],
                    "workspace_unchanged": scratch == before[2],
                }))
        return bytes(output[len(GUARD):len(GUARD) + len(payload)])

    def step(self, phase, retained, opcode, label):
        output = self.call(frame(phase, retained, opcode), label)
        require(len(output) == RESULT_BYTES, "invalid native sequence: " + label)
        return struct.unpack_from("<3Q", output, SOURCE_BYTES)


def wire_cases(probe):
    for phase, retained, opcode, evidence in itertools.product(range(7), range(2), range(11), range(8)):
        raw = frame(phase, retained, opcode, evidence)
        for capacity in (0, RESULT_BYTES - 1, RESULT_BYTES):
            probe.call(raw, f"matrix/{phase}/{retained}/{opcode}/{evidence}/{capacity}",
                       capacity=capacity)
    good = frame(0, 0, 0)
    invalid = []
    for size in (*range(SOURCE_BYTES), *range(SOURCE_BYTES + 1, SOURCE_BYTES + 17)):
        invalid.append(((good + b"\0" * 17)[:size], f"source-extent/{size}"))
    for offset, values in ((0, (0, 2, MAX)), (8, (7, 8, 1 << 32, MAX)),
                           (16, (2, 255, 1 << 32, MAX)), (24, (11, 12, 1 << 32, MAX))):
        for value in values:
            raw = bytearray(good)
            struct.pack_into("<Q", raw, offset, value)
            invalid.append((bytes(raw), f"word-domain/{offset}/{value}"))
    for bit in range(3, 64):
        invalid.append((frame(0, 0, 0, 2 | (1 << bit)), f"evidence-high-bit/{bit}"))
    for offset in range(40, 64):
        for value in (1, 0x80, 0xFF):
            raw = bytearray(good)
            raw[offset] = value
            invalid.append((bytes(raw), f"reserved/{offset}/{value}"))
    for raw, label in invalid:
        require(expected(raw, RESULT_BYTES)[0] == INVALID, "non-invalid refusal fixture")
        for capacity in (0, RESULT_BYTES - 1, RESULT_BYTES, RESULT_BYTES + 1):
            probe.call(raw, label + "/" + str(capacity), capacity=capacity)
    for capacity in range(RESULT_BYTES):
        probe.call(good, f"short-output/{capacity}", capacity=capacity)
    valid = [frame(phase, retained, opcode)
             for phase, retained, opcode in itertools.product(range(6), range(2), range(11))
             if expected(frame(phase, retained, opcode), RESULT_BYTES)[0] == RESULT_BYTES]
    require(len(valid) == 30, "reference transition coverage changed")
    for index, raw in enumerate(valid):
        for capacity, size in itertools.product((96, 97, 257), (0, 1, 7, 64, 257)):
            scratch = bytes((n * 37 + 19) % 256 for n in range(size))
            probe.call(raw, f"guards/{index}/{capacity}/{size}", capacity=capacity, workspace=scratch)
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(lambda n: probe.call(valid[n % len(valid)], f"concurrent/{n}"), range(512)))


def original_loop(script):
    """High-level oracle follows the old async loop, without wire phases/actions."""
    retained = None
    attempts, delivered = [], []
    reads = 0

    def send(value, success):
        attempts.append((value, success))
        if success:
            delivered.append(value)
        return success

    for kind, value, success, metadata in script:
        reads += 1
        if kind in ("transport", "timeout", "eof"):
            error = (retained if retained is not None else "missing-completed") if kind == "eof" else value
            send("error:" + error, success)
            break
        for meta_value, meta_success in metadata:
            if not send("metadata:" + meta_value, meta_success):
                return reads, attempts, delivered
        if kind == "skip":
            continue
        if kind == "error":
            retained = value
            continue
        if not send(kind + ":" + value, success) or kind == "completed":
            break
    else:
        raise AssertionError("sequence fixture lacks a terminal input")
    return reads, attempts, delivered


def native_loop(probe, script, label):
    phase, retained = 0, 0
    saved_error = None
    reads = 0
    attempts, delivered = [], []

    def transition(opcode):
        nonlocal phase, retained
        action, phase, retained = probe.step(phase, retained, opcode, label)
        return action

    def send(value, success):
        attempts.append((value, success))
        if success:
            delivered.append(value)
        transition(9 if success else 10)
        return phase != 6

    for kind, value, success, metadata in script:
        reads += 1
        require(phase == 0 and retained == int(saved_error is not None), "poll ownership drift")
        if kind in ("transport", "timeout", "eof"):
            opcode = {"transport": 1, "eof": 2, "timeout": 3}[kind]
            action = transition(opcode)
            selected = saved_error if action == 2 else "missing-completed" if action == 3 else value
            saved_error = None
            send("error:" + selected, success)
            require(phase == 6, "terminal send did not stop")
            break
        transition(0)
        for meta_value, meta_success in metadata:
            transition(6)
            if not send("metadata:" + meta_value, meta_success):
                return reads, attempts, delivered
        if kind == "skip":
            transition(4)
            continue
        if kind == "error":
            transition(5)
            saved_error = value
            continue
        transition(8 if kind == "completed" else 7)
        if kind == "completed":
            saved_error = None
        if not send(kind + ":" + value, success):
            break
    else:
        raise AssertionError("native sequence failed to stop")
    return reads, attempts, delivered


def sequence_cases(probe):
    eof = ("eof", "", True, ())
    event = ("event", "visible", True, ())
    error1, error2 = ("error", "first", True, ()), ("error", "last", True, ())
    done = ("completed", "done", True, ())
    skip = ("skip", "", True, ())
    targeted = [
        [eof], [skip, event, eof], [error1, eof],
        [error1, skip, event, error2, skip, eof],
        [error1, ("timeout", "idle-timeout", True, ()), event],
        [error1, ("transport", "current-transport", True, ()), event],
        [error1, error2, done, eof],
        [error1, ("event", "closed", False, ()), done],
        [("completed", "closed", False, ()), event],
        [error1, ("event", "payload", True, (("model", True), ("policy", True))), eof],
        [error1, ("event", "payload", True, (("model", False),)), done],
        [error1, ("eof", "", False, ()), done],
        [error1, ("error", "", True, ()), eof],
    ]
    scripts = list(targeted)
    kinds = ("skip", "error", "event", "completed", "timeout", "transport", "eof")
    for size in range(4):
        for prefix in itertools.product(kinds, repeat=size):
            scripts.append([(kind, f"payload-{i}", True, ()) for i, kind in enumerate(prefix)] + [eof])
    rng = random.Random(8044)
    for index in range(256):
        script = []
        for number in range(rng.randrange(1, 33)):
            kind = rng.choice(kinds)
            meta = tuple((f"meta-{number}-{m}", rng.randrange(8) != 0)
                         for m in range(rng.randrange(4))) if kind not in ("eof", "timeout", "transport") else ()
            script.append((kind, f"{index}:{number}:\0:错误", rng.randrange(8) != 0, meta))
        scripts.append(script + [eof])
    for index, script in enumerate(scripts):
        want = original_loop(script)
        actual = native_loop(probe, script, f"sequence/{index}")
        require(actual == want, json.dumps({"index": index, "script": script, "expected": want, "actual": actual}))
    return len(scripts)


def verify(args, report):
    fixture_path = ROOT / FIXTURE
    packed = fixture_path.read_bytes()
    require(len(packed) == FIXTURE_BYTES and digest(packed) == FIXTURE_SHA,
            "pinned original-owner fixture differs")
    original = gzip.decompress(packed)
    blob = hashlib.sha1(b"blob " + str(len(original)).encode() + b"\0" + original).hexdigest()
    require(blob == OWNER_BLOB and len(original) == OWNER_BYTES and digest(original) == OWNER_SHA,
            "original SSE owner differs from behavioral authority")
    report["original_owner"] = dict(revision=ORIGINAL, path=OWNER, blob=blob,
                                    bytes=len(original), sha256=digest(original),
                                    loaded_from="pinned_fixture", fixture=FIXTURE,
                                    local_revision_checked=False)
    source = ROOT / "hia/responses_stream_state.hepta"
    contract_path = ROOT / "hia/responses_stream_state.buffer_contract.json"
    contract_raw = contract_path.read_bytes()
    contract = json.loads(contract_raw)
    require(contract["schema"] == "codex.hia.responses-stream-state-buffer-contract.v1"
            and contract["source_sha256"] == digest(source.read_bytes())
            and contract["source_bytes"] == source.stat().st_size, "native contract/source differs")
    authority = contract["source_authority"]
    require((authority["revision"], authority["path"], authority["blob"],
             authority["sha256"], authority["bytes"])
            == (ORIGINAL, OWNER, OWNER_BLOB, OWNER_SHA, OWNER_BYTES),
            "contract behavioral authority changed")
    probe = ReferenceProbe()
    if args.mode == "native":
        from test_network_host_abi import native_inputs, recheck_inputs, profile_module_count
        require(args.library_dir is not None, "--library-dir is required for native qualification")
        directory = args.library_dir.resolve(strict=True)
        native_inputs(directory / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        expected_count = profile_module_count(ROOT / "hia/network_host.hepta", args.build_profile)
        require(report["native_build"]["module_count"] == expected_count,
                f"complete {args.build_profile} build required")
        library = directory / "libcodex_hia_responses_stream_state.so"
        require(str(library) in report["inputs"], "native library not admitted")
        probe = NativeProbe(library)
    report.setdefault("inputs", {})
    for path in (Path(__file__).resolve(), contract_path, source, fixture_path):
        report["inputs"][str(path)] = digest(path.read_bytes())
    before = dict(report["inputs"])
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed before invocation")
    try:
        if args.mode == "native":
            wire_cases(probe)
        report["sequence_cases"] = sequence_cases(probe)
    finally:
        report["counts"] = dict(sorted(probe.counts.items()))
        report["native_calls"] = probe.counts["native_calls"]
    require(all(digest(Path(path).read_bytes()) == sha for path, sha in before.items()),
            "qualification input changed during invocation")
    if args.mode == "native":
        require(recheck_inputs(report), "native build inputs changed")
        report["native_abi_passed"] = True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("reference", "native"), default="native")
    parser.add_argument("--library-dir", type=Path)
    parser.add_argument("--build-profile", choices=("full-native42", "full-native43", "full-native44", "current-locked",), default="full-native42")
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    require(not args.report.exists(), "use a fresh report path")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    report = dict(schema="codex.hia.responses-stream-state-abi.v1", passed=False, skipped=0,
                  mode=args.mode, native_calls=0, native_abi_passed=False,
                  scope="Stream-control transitions and byte ABI; ordinary SSE payload/async effects require Rust entry tests.")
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
