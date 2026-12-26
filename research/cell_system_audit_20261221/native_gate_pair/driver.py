"""Observational driver for the frozen continuous HIA gate/pair experiment.

The original exact-type pair and CellOwner execute every state transition.
Instrumentation surrounds their real FFI call without replacing its result.
"""

import ctypes
import hashlib
import importlib
import json
import os
from pathlib import Path
import struct
import sys
import time

import numpy as np

SOURCE_COMMIT = "cbae9bf26407225452148539dc1cacf6b4ceea1c"
BASE = Path("research/cell_biomimetic_20261221/continuation_v2")
QUAL = BASE / "learned_gate/hia_qualification_v1/run"
FAMILIES = ("hold_suffix_iid", "hold_suffix_shared", "mixed_iid", "mixed_shared",
            "noise_shift_iid", "noise_shift_shared")
POLICIES = ("learned_q24", "learned_margin_hold_q24")
Q = 1 << 24
LOG_NS = 0


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read(path):
    return json.loads(Path(path).read_bytes())


def write(path, value):
    global LOG_NS
    started = time.perf_counter_ns()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    LOG_NS += time.perf_counter_ns() - started


def append(path, value):
    global LOG_NS
    started = time.perf_counter_ns()
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    require(len(raw) < 65536, "bounded observation record")
    with path.open("a") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    require(path.stat().st_size < 480000, "bounded evidence shard")
    LOG_NS += time.perf_counter_ns() - started


def chunk(index):
    return f"{index // 16 * 16:04d}"


def source_files(root):
    materialized = read(root / "MATERIALIZATION.json")
    files = {}
    for row in materialized:
        path = root / row["path"]
        require(path.is_file() and not path.is_symlink() and sha(path) == row["sha256"]
                and path.stat().st_size == row["bytes"], "unchanged materialized Git blob")
        files[row["path"]] = {key: row[key] for key in ("bytes", "sha256", "git_blob")}
    for path in sorted((root / BASE / "persistent_memory/original_artifact").rglob("*")):
        if path.is_file():
            require(not path.is_symlink(), "regular extracted original artifact")
            files[str(path.relative_to(root))] = dict(bytes=path.stat().st_size, sha256=sha(path))
    return files


def freeze(root, output):
    files = source_files(root)
    drivers = {p.name: dict(bytes=p.stat().st_size, sha256=sha(p))
               for p in sorted(Path(__file__).parent.glob("*.py"))}
    require("verify.py" in drivers and "run.py" in drivers, "freeze independent verifier before execution")
    protocol = BASE / "learned_gate/hia_qualification_v1/next_pair_plan_v1/PROTOCOL_ZH.md"
    require(sha(root / protocol) == "97e42b6bebdc684bd613fe011a73c481b9f309b0c10190899fd7db2029ee2b87",
            "unchanged preregistered continuous plan")
    value = dict(schema="hepta.hia-gate-pair.execution-freeze.v1", source_commit=SOURCE_COMMIT,
                 source_files=files, driver_files=drivers, protocol=str(protocol), seed_index=0,
                 episode_index=0, events=512, cold_boundary=32, families=list(FAMILIES),
                 policies=list(POLICIES), head_calls=3072, owner_macros=6144,
                 decision_inputs=["obs_q24"], payload_to_memory_only=True, new_fits=0,
                 new_hia_builds=0, production_owner=False,
                 instrumentation="original _native_proposal called exactly once; before/after observations only")
    write(output / "SOURCE_FREEZE.json", value)
    return value


def check_freeze(root, output):
    value = read(output / "SOURCE_FREEZE.json")
    require(value["source_commit"] == SOURCE_COMMIT, "pinned original commit")
    for base, rows in ((root, value["source_files"]), (Path(__file__).parent, value["driver_files"])):
        for name, row in rows.items():
            path = base / name
            require(path.is_file() and not path.is_symlink() and sha(path) == row["sha256"]
                    and path.stat().st_size == row["bytes"], "source freeze changed: " + name)


def load_components(root):
    sys.path[:0] = [str(root), str(root / "scripts"), str(root / BASE / "persistent_memory_pair"),
                   str(root / QUAL / "source")]
    fixture = importlib.import_module("pair_fixture")
    common = importlib.import_module("common")
    lifecycle = importlib.import_module("scripts.hepta_cells.lifecycle")
    pair = importlib.import_module("scripts.hepta_cells.native_persistent_pair")
    previous = read(root / QUAL / "verification_v1/VERIFICATION.json")
    executed = read(root / QUAL / "native_v1/NATIVE_RESULT.json")
    require(previous["status"] == "PASS_SAVED_NATIVE_QUALIFICATION" and previous["error"] is None
            and previous["original_observations_checked"] == executed["actual_native_calls"] == 1536
            and executed["calls_with_unresolved_outcome"] == 0 and executed["error"] is None
            and executed["library_sha256"] == common.LIBRARY
            and previous["qualification_source_freeze_sha256"] == executed["qualification_source_freeze_sha256"]
            == "4fdbbb2b34e1902e84822637f49d905e086f6f416755187bccc5d39fcf8829ef",
            "original fixed-observation execution and independent verification are prerequisites")
    artifact = root / BASE / "persistent_memory/original_artifact"
    runtime = fixture.load_native(artifact / "build", artifact / "qualification")
    head_admission = common.admit_native(root / QUAL / "build")
    head = common.heads(root / QUAL / "source")[0]
    return fixture, common, lifecycle.CellOwner, pair, runtime, head_admission, head


class NativeHead:
    def __init__(self, library, source):
        self.library = ctypes.CDLL(str(library))
        self.function = self.library.f0
        self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self.function.restype = ctypes.c_uint32
        self.source = bytes.fromhex(source)
        self.calls = 0
        self.native_ns = 0

    def evaluate(self, features, directory, family, index, phase):
        require(len(features) == 4 and all(type(v) is int and abs(v) <= 8 * Q for v in features),
                "four original bounded observed features only")
        workspace = struct.pack("<QQQq4i", 1, 4, 3, 0, *features)
        output = b"\x6d" * 48
        prefix, suffix = b"\xa7" * 16, b"\x7a" * 16
        # The retained f0 ABI is (source, output, workspace), each pointer/length.
        bodies = (self.source, output, workspace)
        before = [prefix + body + suffix for body in bodies]
        buffers = [ctypes.create_string_buffer(raw, len(raw)) for raw in before]
        path = directory / f"head-{chunk(index)}.jsonl"
        record = dict(id=f"s0:{family}:e0:t{index}", phase=phase, family=family, event_index=index,
                      source_hex=self.source.hex(), workspace_hex=workspace.hex(),
                      output_before_hex=output.hex(), prefix_hex=prefix.hex(), suffix_hex=suffix.hex(),
                      buffers_before_hex=[raw.hex() for raw in before], features_q24=features,
                      calls_before=self.calls)
        append(path, dict(record, event="before"))
        self.calls += 1
        started = time.perf_counter_ns()
        status = self.function(ctypes.addressof(buffers[0]) + 16, 100,
                               ctypes.addressof(buffers[1]) + 16, 48,
                               ctypes.addressof(buffers[2]) + 16, 48)
        elapsed = time.perf_counter_ns() - started
        self.native_ns += elapsed
        after = [bytes(buffer.raw) for buffer in buffers]
        scores_aux = struct.unpack("<5qQ", after[1][16:-16])
        scores, aux = list(scores_aux[:5]), scores_aux[5]
        winner = max(range(3), key=lambda i: scores[i])
        gap = scores[winner] - max(scores[i] for i in range(3) if i != winner)
        actions = dict(zip(POLICIES, (winner, 0 if gap <= Q // 8 else winner), strict=True))
        result = dict(record, event="after", buffers_after_hex=[raw.hex() for raw in after],
                      status=int(status), scores=scores, aux=aux, gap=gap, actions=actions,
                      calls_after=self.calls, native_ns=elapsed)
        append(path, result)
        require(status == 48 and after[0] == before[0] and after[2] == before[2]
                and all(raw[:16] == prefix and raw[-16:] == suffix for raw in after)
                and scores[3:] == [0, 0] and aux == 0, "actual native head frame or guard failure")
        return result


class PairObservation:
    def __init__(self, pair_module):
        self.original = pair_module.NativePersistentPairComponent._native_proposal
        self.current = None
        observer = self

        def observed(component, step, source):
            require(observer.current is not None, "native proposal outside observed macro")
            directory, index, phase, trace = observer.current
            path = directory / f"native-{chunk(index)}.jsonl"
            record = dict(phase=phase, event_index=index, native_index=len(trace), slot=step.slot,
                          operation=step.operation, stage=step.stage,
                          source_checkpoint_hex=source.hex(), command_hex=step.workspace.hex())
            append(path, dict(record, event="before"))
            status, output = observer.original(component, step, source)
            append(path, dict(record, event="after", status=status, output_hex=output.hex()))
            trace.append(dict(record, native_status=status, output_hex=output.hex()))
            return status, output

        pair_module.NativePersistentPairComponent._native_proposal = observed


def original_observations(root, common, family):
    evidence = root / QUAL / "upstream/evidence_v1"
    manifest = json.loads(common.read_pin(evidence / "MANIFEST.json", common.EVIDENCE_MANIFEST))
    pins = common.flat_pins(manifest)
    name = f"raw_s0_{family}_b0.npz"
    row = pins[name]
    common.read_pin(evidence / name, row["sha256"], row["bytes"])
    with np.load(evidence / name, allow_pickle=False) as data:
        observations, payloads = data["obs_q24"].copy(), data["payload_code"].copy()
    require(observations.shape == (8, 512, 4) and observations.dtype == np.dtype("int32")
            and payloads.shape == (8, 512) and payloads.dtype == np.dtype("int16"), "original observation schema")
    return observations[0], payloads[0]
