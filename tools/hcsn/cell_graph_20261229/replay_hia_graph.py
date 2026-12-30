"""Execute the frozen comparison graphs with the previously qualified HIA ELF.

Python owns scheduling, history and validation. Each updated coordinate comes
from a real HIA call. This is finite synthetic replay, not seven-role learning.
"""

import argparse
import ctypes
from fractions import Fraction
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import random
import struct
import sys
import tempfile
import time
import zipfile

from gain_bounds import GainBound, GainMode, check_trace


EVIDENCE = Path("research/cell_system_review_20261229/continuation_7ecbb")
NATIVE = EVIDENCE / "graph_gain/hia_fixed_gain_cmov"
PINNED = {
    "native.so": "525ac3d5a98e3c8ff55d4c02379f943cfd33766f5b62f811b876707756030c31",
    "canonical.core.json": "1cedc468b4b2fc84b263b7d6c78429e74f5fc071c1690e0a1718701a1bf3cf83",
    "NATIVE_EVIDENCE.json": "0c7b042bd2c4d17d7144d42522bf175aa307c2c66c86675041d31a70576150c8",
    "CMOV_REVIEW.json": "31f80df4c1a533444c7e674fbaea42b691920a86564aad1f14a0a011dbe51b4c",
}
ARCHIVE_SHA = "8f9ce84c8a815fbed943225ddab1471c6e615686b2ae677d750896366f058654"
STATE_MAX, NOISE_MAX = (1 << 32) - 1, (1 << 30) - 1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       allow_nan=False) + "\n").encode()


def verified_native_bytes(root):
    documents = {}
    for name, digest in PINNED.items():
        data = (root / NATIVE / name).read_bytes()
        require(hashlib.sha256(data).hexdigest() == digest, "native evidence identity: " + name)
        documents[name] = data
    proof = json.loads(documents["NATIVE_EVIDENCE.json"])
    review = json.loads(documents["CMOV_REVIEW.json"])
    require(proof["outcome"] == proof["proof_binding"]["status"] == "proved",
            "native refinement is not proved")
    require(proof["artifact_binding"]["final_image_sha256"] == PINNED["native.so"],
            "native proof subject mismatch")
    require(review["all_four_original_required_claims_retained_and_proved"] is True,
            "incomplete frozen qualification")
    return documents["native.so"]


class FixedGainNative:
    """Bounded SysV caller for the exact previously qualified scalar image."""

    def __init__(self, root):
        require(sys.platform == "linux" and platform.machine() in ("x86_64", "AMD64")
                and sys.byteorder == "little", "Linux x86_64 SysV host required")
        data = verified_native_bytes(root)
        # Load our checked byte snapshot, not a potentially changing source path.
        self._directory = tempfile.TemporaryDirectory(prefix="hepta-fixed-gain-")
        image = Path(self._directory.name) / "native.so"
        image.write_bytes(data)
        self._library = ctypes.CDLL(str(image), mode=os.RTLD_LOCAL | os.RTLD_NOW)
        self._function = self._library.cell_fixed_gain_step
        self._function.argtypes = [ctypes.c_uint64] * 6
        self._function.restype = ctypes.c_uint64
        self.calls = 0
        self.call_wall_ns = 0

    def close(self):
        self._directory.cleanup()

    def step(self, x, y, mode, noise):
        require(all(type(v) is int for v in (x, y, mode, noise))
                and 0 <= x <= STATE_MAX and 0 <= y <= STATE_MAX
                and mode in (0, 1) and 0 <= noise <= NOISE_MAX,
                "native input outside fixed-gain domain")
        before = time.perf_counter_ns()
        result = self._function(x, y, x // 8, y // 8, mode, noise)
        self.call_wall_ns += time.perf_counter_ns() - before
        self.calls += 1
        require(0 <= result <= STATE_MAX, "native output left the closed state box")
        return result


def replay_trace(native, trace, *, seed, delay, schedule, observations):
    """Replay using native-derived history and one immutable snapshot per event."""
    require(schedule in ("synchronous", "round_robin"), "unknown schedule")
    require(type(delay) is int and delay in (0, 1, 3, 9), "unsupported frozen delay")
    require(type(seed) is int and seed in (0, 1, 17, 97), "unsupported frozen seed")
    initial, events = trace["initial_history"], trace["events"]
    require(initial == [[(i + 1) * (1 << 24) + past * 97 for i in range(7)]
                        for past in range(delay + 1)], "initial history differs from protocol")
    require(1 <= len(events) <= 420, "bounded nonempty frozen trace required")
    matrices = []
    for a, b, offset in ((4, 2, 1), (5, 1, -1)):
        matrix = [[Fraction(0)] * 7 for _ in range(7)]
        for i in range(7):
            matrix[i][i], matrix[i][(i + offset) % 7] = Fraction(a, 8), Fraction(b, 8)
        matrices.append(GainMode(matrix, [9] * 7))
    bound = GainBound([1] * 7, matrices, "3/4", max_delay=delay,
                      sweep_steps=1 if schedule == "synchronous" else 7)
    checked = check_trace(bound, initial, events)
    rng = random.Random(20261229 + seed * 101 + delay * 1009
                        + (1 if schedule == "round_robin" else 0))
    noises = []
    # Validate the complete supplied schedule before making any native call.
    for t, (mode, active, delays, _) in enumerate(events):
        require(mode == rng.randrange(2), "mode differs from frozen protocol")
        expected = list(range(7)) if schedule == "synchronous" else [(t + seed) % 7]
        require(active == expected, "schedule differs from frozen protocol")
        require(delays == [[rng.randrange(delay + 1) for _ in range(7)] for _ in range(7)],
                "delays differ from frozen protocol")
        noises.append([rng.randrange(9) for _ in active])
    history = [tuple(row) for row in initial]
    replayed = []
    digest = hashlib.sha256()
    calls = 0
    for (mode, active, delays, expected), noise_row in zip(events, noises):
        nxt = list(history[-1])
        for i, noise in zip(active, noise_row):
            j = (i + (1 if mode == 0 else -1)) % 7
            x, y = history[-1 - delays[i][i]][i], history[-1 - delays[i][j]][j]
            value = native.step(x, y, mode, noise)
            calls += 1
            record = struct.pack("<7Q", x, y, x // 8, y // 8, mode, noise, value)
            observations.write(record)
            digest.update(record)
            require(value == ((4 + mode) * x + (2 - mode) * y + 7) // 8 + noise,
                    "native result differs from independent integer formula")
            nxt[i] = value
        require(nxt == expected, "native state differs from frozen trace")
        # The saved expected state is never used as the next event's input.
        history = (history + [tuple(nxt)])[-delay - 1:]
        replayed.append([mode, active, delays, nxt])
    payload = encoded({"initial_history": initial, "events": replayed})
    return {"native_calls": calls, "call_records_sha256": digest.hexdigest(),
            "native_state_sha256": hashlib.sha256(payload).hexdigest(),
            "check": checked}


def qualify(root, output):
    start = time.perf_counter_ns()
    cloud = root / EVIDENCE / "cloud_graph"
    archive = (cloud / "graph_result.zip").read_bytes()
    require(hashlib.sha256(archive).hexdigest() == ARCHIVE_SHA, "frozen archive identity mismatch")
    summary = json.loads((cloud / "RESULT.json").read_bytes())
    freeze = json.loads((cloud / "SOURCE_FREEZE.json").read_bytes())["files"]
    for name, identity in freeze.items():
        data = Path(__file__).with_name(name).read_bytes()
        require(len(data) == identity["bytes"]
                and hashlib.sha256(data).hexdigest() == identity["sha256"],
                "frozen graph source changed: " + name)
    prepared, seen = [], set()
    with zipfile.ZipFile(io.BytesIO(archive)) as package:
        require(json.loads(package.read("graph_result/RESULT.json")) == summary,
                "archive summary mismatch")
        require(json.loads(package.read("graph_result/SOURCE_MANIFEST.json")) == freeze,
                "archive source manifest mismatch")
        for row in summary["results"]:
            key = row["seed"], row["max_delay"], row["schedule"]
            require(key not in seen, "duplicate frozen trace")
            seen.add(key)
            packed = package.read("graph_result/" + row["trace"])
            require(hashlib.sha256(packed).hexdigest() == row["packed_sha256"],
                    "packed trace identity mismatch")
            payload = gzip.decompress(packed)
            require(len(payload) == row["trace_bytes"]
                    and hashlib.sha256(payload).hexdigest() == row["trace_sha256"],
                    "trace identity mismatch")
            trace = json.loads(payload)
            require(len(trace["events"]) == 420, "incomplete frozen trace")
            prepared.append((row, trace))
    require(seen == {(s, d, a) for s in (0, 1, 17, 97) for d in (0, 1, 3, 9)
                     for a in ("synchronous", "round_robin")}, "incomplete trace matrix")
    output.mkdir(parents=True, exist_ok=False)
    native = FixedGainNative(root)
    results = []
    log = output / "NATIVE_CALLS.bin.gz"
    with log.open("wb") as raw, gzip.GzipFile(fileobj=raw, mode="wb", mtime=0, filename="") as recorded:
        for row, trace in prepared:
            result = replay_trace(native, trace, seed=row["seed"], delay=row["max_delay"],
                                  schedule=row["schedule"], observations=recorded)
            require(result["native_state_sha256"] == row["trace_sha256"],
                    "native replay trace digest mismatch")
            require(result["check"] == row["check"], "native replay gain check mismatch")
            results.append({"trace": row["trace"], "seed": row["seed"],
                            "max_delay": row["max_delay"], "schedule": row["schedule"], **result})
    require(native.calls == sum(r["native_calls"] for r in results) == 53760,
            "native call accounting mismatch")
    packed = log.read_bytes()
    raw_records = gzip.decompress(packed)
    require(len(raw_records) == native.calls * 56, "incomplete native observations")
    native.close()
    report = {
        "schema": "hepta.cell.frozen-native-graph-replay.v1", "status": "passed",
        "host": {"system": sys.platform, "machine": platform.machine(),
                 "python": platform.python_version()},
        "native_execution": True, "graph_runs": len(results), "transitions": 13440,
        "new_native_graph_calls": native.calls, "new_native_abort_probes": 0,
        "pinned_inputs": PINNED, "frozen_archive_sha256": ARCHIVE_SHA,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "graph_sources": freeze, "native_trace_digests_match": True,
        "native_history_consumed": True, "event_snapshot_atomic": True,
        "observation_format": "little-endian x,y,qx,qy,mode,noise,result; seven uint64 per call",
        "observation_bytes": len(raw_records),
        "observation_sha256": hashlib.sha256(raw_records).hexdigest(),
        "observation_gzip_sha256": hashlib.sha256(packed).hexdigest(),
        "native_call_wall_ns_including_ffi": native.call_wall_ns,
        "qualification_wall_ns": time.perf_counter_ns() - start,
        "new_independent_native_refinement": False,
        "rsi_improvement_established": False, "performance_advantage_established": False,
        "scope": "frozen synthetic comparison graph; Python host and qualified HIA scalar updates",
        "results": results,
    }
    (output / "RESULT.json").write_text(json.dumps(report, indent=2) + "\n")
    return {k: v for k, v in report.items() if k not in ("results", "graph_sources")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.root.resolve(), args.output), indent=2))
