"""Execute authored models, HIA parity and fresh-process crash/replay checks."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import numpy as np

from .hia_kernel import NativeAffineStep
from .model import Stem, digest_arrays
from .owner import Owner
from .task import (authored_seed, candidate_from_knowledge, candidate_with_exact_memory,
                   evaluate, panel)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def fixed_stream():
    rng = np.random.default_rng(8301004)
    values = rng.uniform(-.1, .1, (24, 32))
    values[:, 0] = 0.
    values[0, 0], values[12, 0] = 1., -1.
    values[-1] = 0.
    return values, rng.uniform(.05, 1.5, len(values))


def lifecycle(database, phase, native):
    backend = "numpy" if native is None else "hia-f64"
    parent = authored_seed(backend)
    edited = candidate_from_knowledge(parent)
    exact = candidate_with_exact_memory(edited)
    values, elapsed = fixed_stream()
    owner = Owner(database, native=native)
    sessions = ("old", "edited", "sibling", "exact")
    if phase in ("full", "prefix"):
        owner.register("stem", "shared", parent)
        owner.begin("stem", "old")
        for i in range(4):
            owner.step("old", i, values[i], elapsed=elapsed[i])
        first_cases = panel(728100, 12, [4, 16])
        owner.adopt("stem", edited, 0, lambda p, c: evaluate(p, c, first_cases, native=native)[1])
        owner.continue_with_active("old", "edited")
        owner.divide("old", "child", "sibling", "independent-role-state")
        for i in range(4, 8):
            for name in sessions[:3]:
                owner.step(name, i, values[i], elapsed=elapsed[i])
        second_cases = panel(912820, 12, [32, 64])
        owner.adopt("stem", exact, 1, lambda p, c: evaluate(p, c, second_cases, native=native)[1])
        try:
            owner.continue_with_active("edited", "must-reject")
        except ValueError:
            pass
        else:
            raise AssertionError("incompatible core resumed without replay")
        migration = owner.replay_with_active("edited", "exact")
        if migration["replayed_events"] != 8:
            raise AssertionError("full ancestral prefix was not replayed")
        if phase == "prefix":
            # Controlled test failure between event insertion and state update.
            # The owning test driver kills this worker before COMMIT; no app I/O.
            owner.db.execute("BEGIN IMMEDIATE")
            owner.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?)",
                             ("old", 8, "uncommitted-fault", "{}", values[8].tobytes(), elapsed[8]))
            print("UNCOMMITTED_EVENT_INSERTED", flush=True)
            sys.stdin.readline()
            raise RuntimeError("fault worker was not terminated")
    result = {"models": {}, "final": {}, "outputs": {name: [] for name in sessions}}
    for i in range(8, len(values)):
        for name in sessions:
            receipt = owner.step(name, i, values[i], elapsed=elapsed[i])
            result["models"][name] = receipt["model"]
            result["outputs"][name].append(receipt["values"])
    for name in sessions:
        meta, state = owner.snapshot(name)
        result["final"][name] = dict(meta, physical_time=state.physical_time,
            core_id=state.core_id,
            receipt=state.receipt, receipt_cursor=state.receipt_cursor,
            state_digest=digest_arrays(dict(core=state.core_id, cursor=state.cursor),
                                      {"boundary": state.boundary, "ready": state.ready, "memory": state.memory}))
    if result["final"]["exact"]["receipt"] != -1:
        raise AssertionError("restored factual state was not consumed")
    result["rollback_epoch"] = owner.rollback("stem", 2, parent.identity)
    owner.begin("stem", "rollback-fresh")
    result["rollback_model"] = owner.step("rollback-fresh", 0, values[0], elapsed=elapsed[0])["model"]
    if result["rollback_model"] != parent.identity:
        raise AssertionError("rollback next-use differs")
    owner.close()
    return result


def subprocess_check(output, native_build):
    args = [sys.executable, "-m", __spec__.name]
    if native_build:
        args += ["--native-build", str(native_build)]
    normal, resumed = output/"continuous.json", output/"resumed.json"
    subprocess.run(args+["--worker", "full", "--database", str(output/"continuous.sqlite3"),
                         "--result", str(normal)], check=True, capture_output=True, text=True)
    worker = subprocess.Popen(args+["--worker", "prefix", "--database", str(output/"crash.sqlite3")],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    marker = worker.stdout.readline().strip()
    if marker != "UNCOMMITTED_EVENT_INSERTED":
        worker.kill()
        _, errors = worker.communicate()
        raise RuntimeError("fault point unavailable: "+marker+" "+errors)
    worker.kill()
    worker.wait(timeout=10)
    subprocess.run(args+["--worker", "resume", "--database", str(output/"crash.sqlite3"),
                         "--result", str(resumed)], check=True, capture_output=True, text=True)
    a, b = json.loads(normal.read_text()), json.loads(resumed.read_text())
    if a != b:
        raise AssertionError("cold restart differs from continuous multi-version execution")
    return dict(exact_match=True, killed_worker_returncode=worker.returncode,
                failure_point="uncommitted event insertion before state update and COMMIT",
                restored_sessions=4, continuation_events=64, rollback_epoch=a["rollback_epoch"],
                source_and_target_cores_differ=a["final"]["edited"]["core_id"] != a["final"]["exact"]["core_id"])


def native_parity(native):
    cpu = candidate_with_exact_memory(candidate_from_knowledge(authored_seed()))
    hia = candidate_with_exact_memory(candidate_from_knowledge(authored_seed("hia-f64")))
    a, b = None, None
    inputs, elapsed = fixed_stream()
    before = native.calls
    for x, dt in zip(inputs, elapsed):
        ya, a, ka = cpu.step(x, a, elapsed=dt)
        yb, b, kb = hia.step(x, b, elapsed=dt, native=native)
        for left, right in ((ya, yb), (ka, kb), (a.boundary, b.boundary),
                            (a.ready, b.ready), (a.memory, b.memory)):
            if not np.array_equal(left.view(np.uint64), right.view(np.uint64)):
                raise AssertionError("complete HIA/NumPy trace differs at the bit level")
        if (a.receipt, a.receipt_cursor) != (b.receipt, b.receipt_cursor):
            raise AssertionError("exact memory differs between backends")
    return dict(events=len(inputs), native_function_calls=native.calls-before,
                continuous_state_scalars=a.boundary.size+a.ready.size+a.memory.size,
                bitwise_equal=True, shared_host_projection_and_gate_math=True)


def consume_artifact(artifact, native):
    model = Stem.loads(Path(artifact).read_bytes())
    owner = Owner(":memory:", native=native)
    owner.register("artifact", "stem", model)
    owner.begin("artifact", "episode")
    values, elapsed = fixed_stream()
    outputs = [owner.step("episode", i, x, elapsed=dt)["values"]
               for i, (x, dt) in enumerate(zip(values, elapsed))]
    _, state = owner.snapshot("episode")
    result = dict(model=model.identity, core=model.core_id, events=len(outputs),
                  outputs_digest=digest_arrays({}, {"outputs": np.asarray(outputs)}),
                  final_state_digest=digest_arrays({}, {"b": state.boundary,
                     "a": state.ready, "memory": state.memory}),
                  receipt=state.receipt, receipt_cursor=state.receipt_cursor)
    owner.close()
    return result


def qualify(output, native_build):
    started = time.monotonic()
    output.mkdir(parents=True, exist_ok=False)
    p = authored_seed()
    q = candidate_from_knowledge(p)
    r = candidate_with_exact_memory(q)
    cases = {
        "development": panel(721004, 60, [0, 1, 2, 4]),
        "initial_heldout": panel(582913, 120, [1, 4, 8, 16]),
        "long_delay": panel(996023, 60, [32, 64, 128, 256]),
        "conflicting_receipts": panel(451267, 60, [0, 1, 4, 8], conflict=True),
        "fresh_confirmatory": panel(67123031, 90, [3, 13, 47, 129])
                              + panel(98123031, 90, [3, 13, 47, 129], conflict=True),
    }
    result = dict(schema="hepta.hcsn.leased-stem-qualification.v1",
        task="explicit typed receipt memory; terminal inputs identical across labels",
        construction="direct authored coefficients and exact-state program; no optimizer",
        selection_note="first four panel families informed exact-memory revision; fresh confirmatory seeds use the same task family",
        panels={}, optimizer_steps=0, gpu_calls=0,
        scope="local research stem and finite numeric task; not a general multimodal foundation model or autonomous RSI")
    for name, values in cases.items():
        result["panels"][name] = dict(threshold_edit=evaluate(p, q, values)[0],
                                    exact_memory_edit=evaluate(q, r, values)[0])
        print(json.dumps({"panel": name, "result": result["panels"][name]}), flush=True)
    native = NativeAffineStep(native_build) if native_build else None
    result["native_full_trace"] = native_parity(native) if native else None
    result["cold_process_crash"] = subprocess_check(output, native_build)
    final = candidate_with_exact_memory(candidate_from_knowledge(
                authored_seed("hia-f64" if native else "numpy")))
    artifact = output/"hepta_hcsn_leased_stem_v1.npz"
    artifact.write_bytes(final.dumps())
    args = [sys.executable, "-m", __spec__.name, "--worker", "artifact",
            "--artifact", str(artifact), "--result", str(output/"artifact_consumer.json")]
    if native_build:
        args += ["--native-build", str(native_build)]
    subprocess.run(args, check=True, capture_output=True, text=True)
    consumed = json.loads((output/"artifact_consumer.json").read_text())
    if consumed != consume_artifact(artifact, native):
        raise AssertionError("saved artifact cold consumer differs")
    result["saved_artifact_cold_consumer"] = dict(consumed, exact_match=True)
    result["artifact"] = dict(filename=artifact.name, bytes=artifact.stat().st_size,
        sha256=hashlib.sha256(artifact.read_bytes()).hexdigest(), model=final.identity,
        core=final.core_id, runtime=final.runtime,
        float32_parameters=sum(v.size for v in final.core.values())+final.readout.size,
        float64_memory_parameters=final.rates.size+final.memory_weights.size,
        backend=final.backend, exact_memory_is_authored_state_machine=True)
    result["wall_seconds"] = time.monotonic()-started
    write_json(output/"RESULTS.json", result)
    print(json.dumps(result, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--native-build", type=Path)
    parser.add_argument("--worker", choices=("full", "prefix", "resume", "artifact"))
    parser.add_argument("--database", type=Path)
    parser.add_argument("--artifact", type=Path)
    parser.add_argument("--result", type=Path)
    args = parser.parse_args()
    if args.worker:
        native = NativeAffineStep(args.native_build) if args.native_build else None
        result = (consume_artifact(args.artifact, native) if args.worker == "artifact"
                  else lifecycle(args.database, args.worker, native))
        write_json(args.result, result)
    elif args.output:
        qualify(args.output, args.native_build)
    else:
        parser.error("--output or --worker is required")


if __name__ == "__main__":
    main()
