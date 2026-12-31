"""Complete raw ABI qualification for the resumable joint action-table owner."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import threading
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "hia"))
from joint_action_table_inputs import historical_inputs
MODULE = "joint_action_table_owner"
PREFIX = b"hepta.bellman-operator.joint-entropic-action-table.v1"
GUARD = b"\x7b" * 31
INVALID = 0xFFFFFFFF
ORIGINAL = "2a7da342bbae88232cc798973aa039947ced5567"


def require(ok, message):
    if not ok:
        raise AssertionError(message)


def words(*values):
    return struct.pack("<" + "Q" * len(values), *values)


def request(event=0, argument=0, digest=b"\0" * 32):
    return words(1, event, argument, 0) + digest + b"\xa5" * 87


def source(keys, count=None):
    count = len(keys) if count is None else count
    return words(1, count) + b"".join(
        words(len(key), 0) + key.ljust(128, b"\0") for key in keys
    )


class Native:
    def __init__(self, library, symbol):
        self.library = ctypes.CDLL(str(library))
        self.entry = getattr(self.library, symbol)
        self.entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        self.entry.restype = ctypes.c_uint64
        self.calls = 0
        self.lock = threading.Lock()

    def call(self, data, frame, state):
        originals = [bytes(data), bytes(frame), bytes(state)]
        regions = [bytearray(GUARD + raw + GUARD) for raw in originals]
        arrays = [(ctypes.c_ubyte * len(raw)).from_buffer(raw) for raw in regions]
        pointers = [ctypes.cast(ctypes.byref(raw, len(GUARD)), ctypes.c_void_p) for raw in arrays]
        result = self.entry(pointers[0], len(data), pointers[1], len(frame), pointers[2], len(state))
        with self.lock:
            self.calls += 1
        for raw in regions:
            require(raw[:len(GUARD)] == raw[-len(GUARD):] == GUARD, "native guard changed")
        after = [bytes(raw[len(GUARD):-len(GUARD)]) for raw in regions]
        require(after[0] == originals[0], "source changed")
        require(after[1][:64] == originals[1][:64], "request prefix changed")
        require(after[1][128:] == originals[1][128:], "output tail changed")
        if result == INVALID:
            require(after == originals, "rejected input changed a complete buffer")
        return result, after[1], after[2]


def complete(native, keys, counts):
    n = len(keys)
    data, state, frame = source(keys), bytes(16384), request()
    digests = [hashlib.sha256(b"estimate:" + key).digest() for key in keys]
    work = sum(3 * count for count in counts)
    preimage = PREFIX + struct.pack(">QQ", n, work) + b"".join(digests)
    digest = hashlib.sha256(preimage).digest()
    expected = [(1, 0, 0, 0, n)]
    cumulative = 0
    for i, count in enumerate(counts):
        expected += [(2, i, cumulative, 0, n), (1, i, 0, 0, n)]
        cumulative += 3 * count
        expected += [(1, i + 1, 0 if i + 1 < n else work, 0, n)]
    expected += [(1, 0, work, 0, n)]
    for i in range(n):
        expected += [(3, i, work, 0, n), (1, i, work, 0, n)]
        if i + 1 < n:
            expected += [(1, i + 1, work, 0, n)]
    expected += [(4, 9296, work, len(preimage), n), (1, n, work, 0, n), (5, n, work, 0, n)]
    trace = []
    for wanted in expected:
        returned, output, state = native.call(data, frame, state)
        require(returned == 128, "complete session rejected")
        row = struct.unpack("<8Q", output[64:128])
        require(row[0] == 1 and row[6] == struct.unpack("<Q", frame[8:16])[0] and row[7] == 0,
                "reply envelope differs")
        actual = tuple(row[1:6])
        require(actual == wanted, f"ordered directive differs: {actual} != {wanted}")
        trace.append(actual)
        command, index = row[1:3]
        if command == 1:
            frame = request(1)
        elif command == 2:
            frame = request(2, counts[index])
        elif command == 3:
            frame = request(3, digest=digests[index])
        elif command == 4:
            require(state[9296:9296 + len(preimage)] == preimage, "complete ordered preimage differs")
            frame = request(4, digest=digest)
        elif command == 5:
            require(state[11416:11448] == digest, "final digest differs")
    require(len(trace) == 6 * n + 4, "session did not cover the original complete schedule")
    returned, _, _ = native.call(data, request(1), state)
    require(returned == INVALID, "terminal session replay accepted")
    return {"actions": n, "work": work, "digest": digest.hex(), "directives": trace}

def domain_errors(native):
    cases = [(source([], 0), 1, 0, 0), (source([], 65), 2, 0, 65),
             (source([b"a", b"a"]), 3, 1, 2),
             (source([b"b", b"a", b"b", b"a"]), 3, 2, 4)]
    for data, detail, index, count in cases:
        code, output, state = native.call(data, request(), bytes(16384))
        require(code == 128 and state == bytes(16384), "domain rejection mutated state")
        require(struct.unpack("<8Q", output[64:128]) == (1, 6, index, 0, detail, count, 0, 0),
                "domain error precedence or first duplicate differs")
    for counts in [[(1 << 64) // 3 + 1], [((1 << 64) - 1) // 3, 1]]:
        data, state, frame = source([bytes([65 + i]) for i in range(len(counts))]), bytes(16384), request()
        for _ in range(12):
            before = state
            code, output, state = native.call(data, frame, state)
            require(code == 128, "overflow request rejected as malformed")
            row = struct.unpack("<8Q", output[64:128])
            if row[1] == 6:
                require(row[4] == 4 and state == before, "overflow changed state or error")
                break
            require(row[1] in (1, 2), "overflow reached evaluation")
            frame = request(1) if row[1] == 1 else request(2, counts[row[2]])
        else:
            raise AssertionError("overflow was not rejected")
    return len(cases) + 2


def malformed(native):
    data, frame, state = source([b"a"]), request(), bytes(16384)
    cases = [(data[:n], frame, state) for n in range(16)]
    cases += [(data, frame[:n], state) for n in [0, 1, 63, 64, 127]]
    cases += [(data, frame, bytes(n)) for n in [0, 16383, 16385]]
    cases += [
        (words(2, 1) + data[16:], frame, state),
        (words(1, 65) + data[16:], frame, state),
        (words(1, 0) + data[16:], frame, state),
        (data[:16] + words(0, 0) + data[32:], frame, state),
        (data[:16] + words(129, 0) + data[32:], frame, state),
        (data[:24] + words(1) + data[32:], frame, state),
        (data, words(2) + frame[8:], state),
        (data, request(5), state),
        (data, request(0, 1), state),
        (data, frame[:24] + words(1) + frame[32:], state),
        (data, request(0, digest=b"x" * 32), state),
        (data, frame, words(1) + state[8:]),
    ]
    _, _, live = native.call(data, frame, state)
    cases += [(data, request(2, 1), live),
              (data[:32] + b"b" + data[33:], request(1), live),
              (data, request(1), live[:24] + words(1) + live[32:]),
              (data, request(1), live[:8] + words(10) + live[16:]),
              (data, request(1), live[:16] + words(2) + live[24:]),
              (data, request(1), live[:40] + words(1) + live[48:])]
    for malformed_data, malformed_frame, malformed_state in cases:
        code, _, _ = native.call(malformed_data, malformed_frame, malformed_state)
        require(code == INVALID, "malformed envelope or continuation was accepted")
    return len(cases)


def body(text, marker):
    require(text.count(marker) == 1, "one original owner body required")
    start = text.index(b"{", text.index(marker))
    depth, end = 1, start + 1
    while depth:
        require(end < len(text), "unterminated owner body")
        depth += (text[end] == ord("{")) - (text[end] == ord("}"))
        end += 1
    return text[start:end]


def bind_sources(report):
    bindings = report["retained_inputs"] = {}
    report["historical_inputs"] = historical_inputs(ROOT)
    require(len(report["historical_inputs"]) == 1, "one complete historical owner required")
    contract_path = ROOT / "hia/joint_action_table_owner.buffer_contract.json"
    contract = json.loads(contract_path.read_bytes())
    for row in contract["qualification_sources"]:
        path = ROOT / row["path"]
        raw = path.read_bytes()
        actual = hashlib.sha256(raw).hexdigest()
        require(len(raw) == row["bytes"] and actual == row["sha256"], "current qualification source changed")
        bindings[str(path)] = actual
    bindings[str(contract_path)] = hashlib.sha256(contract_path.read_bytes()).hexdigest()
    original_path = "codex-rs/hepta-bellman-operator/src/joint_action_table.rs"
    env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="")
    raw = subprocess.check_output(["git", "-c", "protocol.allow=never", "show",
                                   ORIGINAL + ":" + original_path], cwd=ROOT, env=env)
    require(hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
            == "17acd6a685cb78b9a304fcee34b5c446b8e9de1c", "frozen original Git object differs")
    original_body = body(raw, b"pub fn evaluate_joint_action_table_controlled_v1(")
    current_body = body((ROOT / original_path).read_bytes(), b"fn evaluate_joint_action_table_rust(")
    require(current_body == original_body, "Rust differential oracle body changed")
    report["original_owner_body_sha256"] = hashlib.sha256(original_body).hexdigest()
    report["original_body_bound_but_rust_execution_is_separate"] = True

def run(args):
    require(not args.report.exists(), "new report path required")
    report = {"schema": "hepta.joint-action-table-owner.raw-abi.v1", "passed": False,
              "skipped": 0, "retries": 0, "native_calls": 0, "product_qualified": False,
              "full_crate_executed": False, "original_rust_reference_executed": False}
    natives = []
    try:
        bind_sources(report)
        from test_network_host_abi import native_inputs
        native_inputs(args.library_dir / "network_host.so", ROOT / "hia/network_host.hepta",
                      args.build_profile, report)
        require(report["native_build"]["current_manifest_verified"], "complete current build required")
        profiles = []
        for library, symbol in [(MODULE + ".so", "f0"),
                                ("libcodex_hia_" + MODULE + ".so", "codex_hia_" + MODULE)]:
            native = Native(args.library_dir / library, symbol)
            natives.append(native)
            sessions = [complete(native, [f"key-{i}".encode() for i in range(n)],
                                 [(i % 7) + 1 for i in range(n)]) for n in range(1, 65)]
            original = complete(native, [b"a", b"ab"], [1, 2])
            reversed_result = complete(native, [b"ab", b"a"], [2, 1])
            require(original["digest"] != reversed_result["digest"], "caller order lost")
            for length in range(1, 129):
                complete(native, [bytes([length % 256]) * length], [1])
            with ThreadPoolExecutor(max_workers=8) as pool:
                concurrent = list(pool.map(
                    lambda i: complete(native, [f"session-{i}-{k}".encode() for k in range(3)], [1, 2, 3]),
                    range(32)))
            profiles.append({"library": library, "symbol": symbol,
                             "action_count_sessions": sessions, "key_length_sessions": 128,
                             "concurrent_sessions": len(concurrent), "concurrent_workers": 8,
                             "domain_error_cases": domain_errors(native),
                             "malformed_cases": malformed(native), "native_calls": native.calls})
        report.update(passed=True, profiles=profiles)
    except BaseException:
        report["error"] = traceback.format_exc()
    finally:
        report["native_calls"] = sum(native.calls for native in natives)
        try:
            from test_network_host_abi import recheck_inputs
            report["inputs_unchanged"] = recheck_inputs(report) and all(
                hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected
                for path, expected in report["retained_inputs"].items())
        except BaseException:
            report["inputs_unchanged"] = False
            report["postflight_error"] = traceback.format_exc()
        report["passed"] = report["passed"] and report["inputs_unchanged"]
        args.report.parent.mkdir(parents=True, exist_ok=True)
        with args.report.open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        print(json.dumps({"passed": report["passed"], "native_calls": report["native_calls"],
                          "report": str(args.report), "error": report.get("error")}))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=("current-locked",), default="current-locked")
    parser.add_argument("--report", type=Path, required=True)
    raise SystemExit(run(parser.parse_args()))
