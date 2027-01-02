"""Four original forwards for two nontrivial stored-mixture witnesses."""
import argparse
from dataclasses import replace
from fractions import Fraction
import hashlib
import importlib
import importlib.util
import json
from pathlib import Path
import sys
import traceback

sys.dont_write_bytecode = True


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")


def main():
    parser = argparse.ArgumentParser()
    for name in ("runtime", "parent", "original-qualifier", "source-lock", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--expected-freeze", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    output = args.output.resolve()
    output.mkdir()
    paths = {"qualify_mixture.py": Path(__file__).resolve(),
             "PROTOCOL.json": root / "PROTOCOL.json",
             "original_qualify.py": args.original_qualifier.resolve(strict=True),
             "SOURCE_LOCK.json": args.source_lock.resolve(strict=True),
             "panel_parent.model.npz": args.parent.resolve(strict=True)}
    raw_freeze = (root / "FREEZE.json").read_bytes()
    if sha(raw_freeze) != args.expected_freeze:
        raise ValueError("external freeze identity differs")
    freeze = json.loads(raw_freeze)
    def identities():
        return {name: {"bytes": len(path.read_bytes()), "sha256": sha(path.read_bytes())}
                for name, path in paths.items()}
    before = identities()
    if before != freeze["files"]:
        raise ValueError("declared inputs differ")
    protocol = json.loads(paths["PROTOCOL.json"].read_bytes())
    lock = json.loads(paths["SOURCE_LOCK.json"].read_bytes())
    spec = importlib.util.spec_from_file_location("original_spectral_records", paths["original_qualify.py"])
    q = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(q)
    runtime = args.runtime.resolve(strict=True)
    sources_before = q.snapshot(runtime, lock)
    write(output / "INPUTS_BEFORE.json", {"files": before, "runtime": sources_before})
    import numpy as np
    if np.__version__ != lock["numpy"]:
        raise ValueError("NumPy identity differs")
    q.np = np
    sys.path.insert(0, str(runtime))
    module = importlib.import_module("tools.hcsn.leased_stem_20261230.model")
    for name, loaded in tuple(sys.modules.items()):
        if (name == "tools" or name.startswith("tools.")) and getattr(loaded, "__file__", None):
            path = Path(loaded.__file__).resolve(strict=True)
            if not path.is_relative_to(runtime) or path.relative_to(runtime).as_posix() not in sources_before:
                raise ValueError("project import outside fixed source closure")
    records = q.Records(output)
    result = {"schema": "hepta.spectral-mixture-witness.v1", "cases": []}
    try:
        parent = module.Stem.loads(paths["panel_parent.model.npz"].read_bytes())
        if parent.identity != protocol["parent_identity"]:
            raise ValueError("parent semantic identity differs")
        for case in protocol["cases"]:
            weights = parent.memory_weights.copy()
            increment = Fraction(1, 2 ** case["negative_power"])
            if case["name"] == "balanced_transfer":
                weights[0] += float(increment)
                weights[-1] -= float(increment)
            elif case["name"] == "normalization_residual":
                weights[-1] += float(increment)
            else:
                raise ValueError("undeclared witness")
            child = q.clone_profile(module.Stem, parent, parent.rates, weights)
            records.model(case["name"], child)
            delta = [Fraction(float(b)) - Fraction(float(a))
                     for a, b in zip(parent.memory_weights, child.memory_weights, strict=True)]
            total, l1 = sum(delta, Fraction(0)), sum(map(abs, delta), Fraction(0))
            memory = np.ones((4, len(weights))) if case["name"] == "normalization_residual" else np.zeros((4, len(weights)))
            if case["name"] == "balanced_transfer":
                memory[:, 0] = 1.
                records.check(case["name"] + ":exact_stored_transfer",
                              delta[0] == increment and delta[-1] == -increment and total == 0 and l1 == 2 * increment)
            else:
                records.check(case["name"] + ":exact_stored_residual",
                              total == l1 == increment and delta[-1] == increment)
            exact_mean = sum((d * Fraction(float(v)) for d, v in zip(delta, memory[0], strict=True)), Fraction(0))
            full_bound = (l1 + abs(total)) / 2
            omitted_bound = l1 / 2
            records.check(case["name"] + ":exact_unit_box_attainment", exact_mean == full_bound == increment)
            if case["name"] == "normalization_residual":
                records.check(case["name"] + ":residual_term_necessary", exact_mean > omitted_bound)
            states = [replace(model.initial(), memory=module.immutable(memory)) for model in (parent, child)]
            values = [records.forward(case["name"] + ":" + label, model, np.zeros(32), state, 0.)
                      for label, model, state in zip(("parent", "child"), (parent, child), states, strict=True)]
            (y0, s0, f0), (y1, s1, f1) = values
            width = parent.config.width
            records.check(case["name"] + ":memory_exact", s0.memory.tobytes() == s1.memory.tobytes() == memory.tobytes())
            records.check(case["name"] + ":renewal_exact", s0.boundary.tobytes() == s1.boundary.tobytes()
                          and s0.ready.tobytes() == s1.ready.tobytes())
            signed_mean = (f1[width:width+4] - f0[width:width+4]) / 2.
            exact_outputs = [float(sum((Fraction(float(w)) * 2 * exact_mean for w in row[width:width+4]), Fraction(0)))
                             for row in parent.readout]
            tolerance = protocol["float_tolerance"]
            records.check(case["name"] + ":mean_matches_exact", np.max(abs(signed_mean-float(exact_mean))) <= tolerance)
            records.check(case["name"] + ":all_output_matches_exact", np.max(abs((y1-y0)-exact_outputs)) <= tolerance)
            if case["name"] == "normalization_residual":
                records.check(case["name"] + ":observed_difference_resolves_omission",
                              np.min(signed_mean) > float(omitted_bound) + tolerance)
            row = {"name": case["name"], "parent_identity": parent.identity, "child_identity": child.identity,
                   "weights_parent": q.array_record(parent.memory_weights), "weights_child": q.array_record(child.memory_weights),
                   "exact_delta_sum": str(total), "exact_delta_l1": str(l1), "exact_mean_difference": str(exact_mean),
                   "exact_full_unit_box_bound": str(full_bound), "bound_without_mass_residual": str(omitted_bound),
                   "actual_mean_difference": signed_mean.tolist(), "actual_output_difference": (y1-y0).tolist(),
                   "exact_output_difference": exact_outputs, "float_tolerance": tolerance}
            result["cases"].append(row)
            records.emit("witness", **row)
        records.check("exact_forward_count", records.started == records.completed == protocol["expected_forward_calls"])
    except Exception as error:
        result["exception"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        records.emit("exception", **result["exception"])
    finally:
        try:
            after, sources_after = identities(), q.snapshot(runtime, lock)
            write(output / "INPUTS_AFTER.json", {"files": after, "runtime": sources_after})
            records.check("unchanged_inputs", after == before and sources_after == sources_before
                          and sha((root / "FREEZE.json").read_bytes()) == args.expected_freeze)
        except Exception as error:
            result["after_error"] = {"type": type(error).__name__, "message": str(error)}
        result.update(checks=records.checks, models=records.models,
                      original_forwards_started=records.started, original_forwards_completed=records.completed,
                      prior_128_forward_run_repeated=False, owner_adoption=False, native_execution=False,
                      gpu_execution=False, certified_floating_point_bound=False)
        result["passed"] = not result.get("exception") and not result.get("after_error") and all(c["passed"] for c in records.checks)
        write(output / "RESULT.json", result)
        records.trace.close()
    print(json.dumps({"passed": result["passed"], "original_forwards": records.completed}))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
