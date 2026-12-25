"""Preserved development arithmetic checks; no HIA/native execution or speed claim."""

from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import random
import shutil
import sys
import time
import traceback

from build_core import write_bundle
from fixed_point import MAX_INPUT, Q, call_q28, risk_q28, exp_negative_q28, workload_inputs
from local_core import CoreTrap, check_emitted_shape, evaluate


def run(destination):
    started = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    snapshot = destination / "source_snapshot"
    snapshot.mkdir()
    source_paths = list(Path(__file__).parent.glob("*.py"))
    source_paths += [Path(__file__).parent / "WORKLOAD_PROTOCOL.json", Path(__file__).parent / "ARITHMETIC_PROOF_ZH.md"]
    for path in sorted(source_paths):
        shutil.copyfile(path, snapshot / path.name)
    result = {"schema": "hcsn.hia.q28.development.v1", "development_only": True,
              "native_execution": False, "hia_admission": False}
    try:
        manifest = write_bundle(destination / "generated")
        program = json.loads((destination / "generated/program.json").read_text())
        workload = json.loads((destination / "generated/workload.json").read_text())
        bounds = json.loads((destination / "generated/analytic_bounds.json").read_text())
        check_emitted_shape(program)
        conformance, stats = [], {}
        for case in workload["cases"]:
            try:
                observed = {"status": "returned", "values": evaluate(program, case["function"], case["arguments"], stats)}
            except CoreTrap:
                observed = {"status": "trapped"}
            conformance.append({"case": case, "observed": observed, "equal": observed == case["expected"]})
        (destination / "workload_conformance.json").write_text(json.dumps(conformance, indent=2) + "\n")
        if not all(row["equal"] for row in conformance):
            raise AssertionError("local JSON execution differs from integer reference")
        valid, _ = workload_inputs()
        rng = random.Random(2026121901)
        inputs = sorted(set(valid + [k * MAX_INPUT // 256 for k in range(257)] +
                            [rng.randrange(MAX_INPUT + 1) for _ in range(2048)]))
        maxima = {key: Decimal(0) for key in ("exponential", "call", "risk")}
        max_inputs, arithmetic = {}, {"operations": 0, "largest_absolute_value": 0}

        def observe(name, left, right, value):
            arithmetic["operations"] += 1
            arithmetic["largest_absolute_value"] = max(arithmetic["largest_absolute_value"], abs(left), abs(right), abs(value))

        with localcontext() as context, (destination / "arithmetic_observations.jsonl").open("w") as raw:
            context.prec = 80
            for encoded in inputs:
                s = Decimal(encoded) / Q
                e = (-s).exp()
                exact = {"exponential": e, "call": s + e - 1, "risk": (1 + s) * e}
                values = {"exponential": exp_negative_q28(encoded, observe),
                          "call": call_q28(encoded, observe), "risk": risk_q28(encoded, observe)}
                for name in ("call", "risk"):
                    if evaluate(program, name + "_q28", [encoded]) != [values[name]]:
                        raise AssertionError((name, encoded, "JSON mismatch"))
                errors = {name: abs(Decimal(value) / Q - exact[name]) for name, value in values.items()}
                for name, error in errors.items():
                    bound = bounds["error_bounds"]["encoded_" + name]
                    if error > Decimal(bound["numerator"]) / Decimal(bound["denominator"]):
                        raise AssertionError((name, encoded, "exceeds analytic bound"))
                    if error > maxima[name]:
                        maxima[name], max_inputs[name] = error, encoded
                if not (0 <= values["call"] <= encoded and 0 <= values["risk"] <= Q):
                    raise AssertionError("range invariant")
                raw.write(json.dumps({"encoded_margin": encoded, "values": values,
                                      "high_precision_reference": {k: str(v) for k, v in exact.items()},
                                      "absolute_errors": {k: str(v) for k, v in errors.items()}}) + "\n")
        guard_stats = {}
        for name in ("call_q28", "risk_q28"):
            for encoded in (-(1 << 63), -1, MAX_INPUT + 1, (1 << 63) - 1):
                try:
                    evaluate(program, name, [encoded], guard_stats)
                    raise AssertionError("invalid input returned")
                except CoreTrap:
                    pass
        if any(key.startswith("int.") for key in guard_stats):
            raise AssertionError("invalid input performed integer arithmetic before guard")
        result.update({"passed": True, "input_count": len(inputs), "random_seed": 2026121901,
                       "local_workload_cases": len(conformance), "workload_operation_counts": stats,
                       "invalid_input_operation_counts": guard_stats,
                       "arithmetic": arithmetic, "generated_identity": manifest,
                       "maximum_observed_errors": {key: str(value) for key, value in maxima.items()},
                       "maximum_observed_error_inputs": max_inputs,
                       "scope": "Finite development samples with Decimal(80) empirical references plus exact rational uniform derivation; no native/backend proof."})
    except Exception:
        result.update({"passed": False, "failure": traceback.format_exc()})
        raise
    finally:
        result["script_wall_seconds"] = time.perf_counter() - started
        result["source_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(snapshot.iterdir())}
        (destination / "development_summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: python develop.py FRESH_OUTPUT_DIRECTORY")
    print(json.dumps(run(sys.argv[1]), indent=2, sort_keys=True))
