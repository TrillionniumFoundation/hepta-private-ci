#!/usr/bin/env python3
"""Four original Stem steps for a predeclared finite-precision clock boundary."""
import argparse
from dataclasses import replace
from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import platform
import sys
import time
import traceback


def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                git_blob=hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest())


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    root, out = args.source_root.resolve(), args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    controls = Path(__file__).resolve().parent
    protocol = json.loads((controls / "PROTOCOL.json").read_bytes())
    lock = json.loads((controls / "SOURCE_LOCK.json").read_bytes())
    before = {p: identity(root / p) for p in lock["sources"]}
    control_before = {p: identity(controls / p) for p in
                      ("qualify.py", "PROTOCOL.json", "SOURCE_LOCK.json", "THEORY_ZH.md")}
    write_json(out / "SOURCE_BEFORE.json", before)
    write_json(out / "CONTROL_BEFORE.json", control_before)
    attempted = completed = checks = 0
    rows, outcomes = [], {}
    start = time.time_ns()
    trace = (out / "TRACE.jsonl").open("x", buffering=1)
    result = dict(schema="hepta.hcsn.effective-clock.result.v1", status="running",
                  native_calls=0, gpu_calls=0, owner_adoptions=0)

    def check(condition, label):
        nonlocal checks
        if not condition:
            raise AssertionError(label)
        checks += 1

    try:
        check(sys.flags.optimize == 0, "active assertions")
        check(protocol["source_commit"] == lock["source_commit"], "same fixed source")
        check(before == lock["sources"], "complete source identity")
        check(protocol["expected_step_attempts"] == protocol["expected_step_returns"] == 4,
              "frozen four-call protocol")
        import numpy as np
        import scipy
        check(".".join(map(str, sys.version_info[:2])) == lock["environment"]["python_major_minor"],
              "Python major/minor")
        check(np.__version__ == lock["environment"]["numpy"], "NumPy version")
        check(scipy.__version__ == lock["environment"]["scipy"], "SciPy version")
        sys.path.insert(0, str(root))
        from tools.hcsn.leased_stem_20261230.model import Stem, immutable
        from tools.hcsn.direct_stem_20261227.upstream.config import HCSNConfig, parameter_manifest
        check("torch" not in sys.modules, "no Torch import")
        config = HCSNConfig(width=4, layers=1, input_dim=32)
        core = {row["name"]: np.zeros(row["shape"], dtype="<f4")
                for row in parameter_manifest(config)}
        readout = np.zeros((28, 11), dtype="<f4")
        readout[4:8, 4:8] = np.eye(4, dtype="<f4")
        stem = Stem(config, core, readout, np.array([1.]), np.array([1.]),
                    backend="numpy", contract="effective-clock-boundary-v1", exact_receipt=False)
        parameters = lambda: {k: v.tobytes() for k, v in
                             dict(stem.core, readout=stem.readout, rates=stem.rates,
                                  memory_weights=stem.memory_weights).items()}
        parameters_before = parameters()
        (out / "AUTHORED_STEM.model.npz").write_bytes(stem.dumps())
        write_json(out / "RUNTIME.json", {
            "python": sys.version, "executable": str(Path(sys.executable).resolve()),
            "executable_identity": identity(Path(sys.executable).resolve()),
            "numpy": np.__version__, "scipy": scipy.__version__,
            "platform": platform.platform(), "machine": platform.machine(),
            "byteorder": sys.byteorder, "runtime_id": stem.runtime,
            "model_identity": stem.identity, "core_id": stem.core_id,
            "snapshot_scope": lock["snapshot_scope"]})
        x = np.zeros(32, dtype="<f8")
        for case in protocol["cases"]:
            name = case["name"]
            elapsed, initial = float.fromhex(case["elapsed_hex"]), float.fromhex(case["memory_hex"])
            state = replace(stem.initial(), physical_time=1.,
                            memory=immutable(np.full((4, 1), initial)))
            stem.validate_state(state)
            np.savez(out / (name + ".input.npz"), inputs=x, boundary=state.boundary,
                     ready=state.ready, memory=state.memory, elapsed=np.array(elapsed),
                     cursor=np.array(state.cursor), physical_time=np.array(state.physical_time))
            decay, gain = np.exp(-stem.rates * elapsed), -np.expm1(-stem.rates * elapsed)
            attempted += 1
            trace.write(json.dumps(dict(event="step-start", ordinal=attempted, case=name,
                                        elapsed_hex=elapsed.hex())) + "\n")
            outputs, next_state, features = stem.step(x, state, elapsed=elapsed)
            completed += 1
            trace.write(json.dumps(dict(event="step-return", ordinal=completed,
                                        case=name, cursor=next_state.cursor)) + "\n")
            np.savez(out / (name + ".output.npz"), outputs=outputs, features=features,
                     boundary=next_state.boundary, ready=next_state.ready,
                     memory=next_state.memory, cursor=np.array(next_state.cursor),
                     physical_time=np.array(next_state.physical_time))
            check(next_state.cursor == state.cursor + 1, name + " cursor")
            check(np.array_equal(state.memory, np.full((4, 1), initial)), name + " input preserved")
            check(next_state.receipt == 0 and next_state.receipt_cursor == -1, name + " receipt")
            row = dict(case=name, elapsed_hex=elapsed.hex(), decay_hex=float(decay[0]).hex(),
                       gain_hex=float(gain[0]).hex(), before_clock_hex=state.physical_time.hex(),
                       after_clock_hex=next_state.physical_time.hex(), before_memory_hex=initial.hex(),
                       after_memory_hex=[float(v).hex() for v in next_state.memory.flat],
                       memory_bytes_unchanged=next_state.memory.tobytes() == state.memory.tobytes(),
                       memory_outputs_hex=[float(v).hex() for v in outputs[4:8]])
            rows.append(row)
            outcomes[name] = next_state
            if name.startswith("tiny_"):
                check(elapsed > 0 and float(gain[0]) > 0, name + " positive time and gain")
                check(float(decay[0]) == 1., name + " unit stored decay")
                check(float(gain[0]) < 2. ** -59, name + " small stored gain")
                check(row["memory_bytes_unchanged"], name + " memory stagnation")
                check(next_state.physical_time == state.physical_time, name + " clock stagnation")
            else:
                check(0. < float(decay[0]) < 1., name + " effective decay")
                check(next_state.physical_time == 2., name + " clock advances")
        low, high = outcomes["normal_low"], outcomes["normal_high"]
        check(np.array_equal(low.boundary, high.boundary), "normal common boundary")
        check(np.array_equal(low.ready, high.ready), "normal common ready")
        with localcontext() as context:
            context.prec = 100
            target = Decimal(-1).exp() / 2
            errors = [abs(Decimal.from_float(float(b)) - Decimal.from_float(float(a)) - target)
                      for a, b in zip(low.memory.flat, high.memory.flat)]
            check(max(errors) <= Decimal(2) ** -50, "independent normal separation oracle")
            result["normal_exact_real_separation_100_digits"] = str(target)
            result["normal_max_decimal_error"] = str(max(errors))
        check(attempted == completed == 4, "exact four original step calls")
        check(parameters() == parameters_before, "authored parameters unchanged")
        imported = {}
        for module in tuple(sys.modules.values()):
            filename = getattr(module, "__file__", None)
            if filename is None or not Path(filename).resolve().is_relative_to(root):
                continue
            path = Path(filename).resolve()
            relative = path.relative_to(root).as_posix()
            check(relative in lock["sources"], "declared import " + relative)
            imported[relative] = identity(path)
        write_json(out / "IMPORTED_SOURCE.json", imported)
        result["status"] = "passed"
    except BaseException:
        result["status"], result["error"] = "failed", traceback.format_exc()
    finally:
        trace.close()
        after = {p: identity(root / p) for p in lock["sources"]}
        control_after = {p: identity(controls / p) for p in control_before}
        write_json(out / "SOURCE_AFTER.json", after)
        write_json(out / "CONTROL_AFTER.json", control_after)
        if after != before or control_after != control_before:
            result["status"], result["source_or_control_mutation"] = "failed", True
        result.update(step_attempts=attempted, step_returns=completed, checks=checks,
                      started_unix_ns=start, finished_unix_ns=time.time_ns(), cases=rows,
                      sources_unchanged=after == before, controls_unchanged=control_after == control_before,
                      scope=protocol["diagnostic_scope"])
        write_json(out / "RESULT.json", result)
        print(json.dumps({key: result[key] for key in
                          ("status", "step_attempts", "step_returns", "checks",
                           "sources_unchanged", "controls_unchanged")}))
    return 0 if result["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
