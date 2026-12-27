"""Retained arithmetic development for monotone scalar Core candidates."""

from decimal import Decimal, localcontext
import hashlib
import json
from pathlib import Path
import random
import shutil
import sys
import time
import traceback

import jsonschema

from build_core import write_bundle
from local_core import CoreTrap, check_shape, evaluate as core_evaluate
from monotone import COEFFICIENTS, Q, R, evaluate, workload_inputs


def run(destination, contracts):
    started = time.perf_counter()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    snapshot = destination / "source_snapshot"
    snapshot.mkdir()
    sources = ["monotone.py", "proof.py", "build_core.py", "local_core.py", "develop.py",
               "WORKLOAD_PROTOCOL.json", "ARITHMETIC_PROOF_ZH.md"]
    for name in sources:
        shutil.copyfile(Path(__file__).parent / name, snapshot / name)
    schema_bytes = (Path(contracts) / "workload_schema.json").read_bytes()
    (destination / "retained_workload_schema.json").write_bytes(schema_bytes)
    result = {"schema": "hcsn.hia.monotone-q28.development.v1", "development_only": True,
              "native_execution": False, "hia_admission": False}
    try:
        manifest = write_bundle(destination / "generated")
        programs = {name: json.loads((destination / "generated" / (name + "_program.json")).read_text()) for name in COEFFICIENTS}
        bounds = json.loads((destination / "generated/analytic_bounds.json").read_text())["channels"]
        conformance, workloads = [], {}
        operation_counts = {}
        for name, program in programs.items():
            check_shape(program)
            workload = json.loads((destination / "generated" / (name + "_workload.json")).read_text())
            jsonschema.validate(workload, json.loads(schema_bytes))
            workloads[name] = len(workload["cases"])
            for case in workload["cases"]:
                try:
                    observed = {"status": "returned", "values": [core_evaluate(program, case["arguments"][0], operation_counts)]}
                except CoreTrap:
                    observed = {"status": "trapped"}
                conformance.append({"case": case, "observed": observed, "equal": observed == case["expected"]})
        (destination / "workload_conformance.json").write_text(json.dumps(conformance, indent=2) + "\n")
        if not all(row["equal"] for row in conformance):
            raise AssertionError("local Core/reference workload mismatch")
        valid, invalid = workload_inputs()
        rng = random.Random(2026121902)
        centers = set(valid + [k * R // 32 for k in range(33)] + [rng.randrange(R + 1) for _ in range(64)])
        inputs = sorted(centers | {value + 1 for value in centers if value < R})
        maxima = {name: Decimal(0) for name in COEFFICIENTS}
        max_inputs, previous = {}, None
        arithmetic = {"operations": 0, "largest_absolute_value": 0}

        def observe(name, left, right, value):
            arithmetic["operations"] += 1
            arithmetic["largest_absolute_value"] = max(arithmetic["largest_absolute_value"], left, right, value)

        with localcontext() as context, (destination / "arithmetic_observations.jsonl").open("w") as raw:
            context.prec = 80
            for encoded in inputs:
                s = Decimal(encoded) / Q
                exponential = (-s).exp()
                exact = {"call": s + exponential - 1, "risk": (1 + s) * exponential}
                values, errors = {}, {}
                for name in COEFFICIENTS:
                    values[name] = evaluate(name, encoded, observe)
                    if values[name] != core_evaluate(programs[name], encoded):
                        raise AssertionError((name, encoded, "local Core differs"))
                    errors[name] = abs(Decimal(values[name]) / Q - exact[name])
                    bound = bounds[name]["encoded_input_error"]
                    if errors[name] > Decimal(bound["numerator"]) / Decimal(bound["denominator"]):
                        raise AssertionError((name, encoded, "exceeds analytic bound"))
                    if errors[name] > maxima[name]:
                        maxima[name], max_inputs[name] = errors[name], encoded
                if not (0 <= values["call"] <= encoded and 0 <= values["risk"] <= Q):
                    raise AssertionError("range invariant failed")
                if previous is not None and not (values["call"] >= previous["call"] and values["risk"] <= previous["risk"]):
                    raise AssertionError("observed discrete monotonicity failed")
                previous = values
                raw.write(json.dumps({"encoded_margin": encoded, "values": values,
                                      "high_precision_reference": {k: str(v) for k, v in exact.items()},
                                      "absolute_errors": {k: str(v) for k, v in errors.items()}}) + "\n")
        guard_stats = {}
        for name, program in programs.items():
            for encoded in invalid:
                try:
                    core_evaluate(program, encoded, guard_stats)
                    raise AssertionError("invalid unsigned input returned")
                except CoreTrap:
                    pass
            for encoded in (-1, 1 << 64, True):
                try:
                    core_evaluate(program, encoded)
                    raise AssertionError("non-u64 ABI value accepted")
                except TypeError:
                    pass
        if any(op.startswith("int.") for op in guard_stats):
            raise AssertionError("invalid domain input performed arithmetic")
        regressions = {name: {str(value): evaluate(name, value) for value in (15, 16, Q // 4, Q // 4 + 1, Q, Q + 15)} for name in COEFFICIENTS}
        result.update({"passed": True, "input_count": len(inputs), "random_seed": 2026121902,
                       "workload_cases": workloads, "workload_operation_counts": operation_counts,
                       "guard_operation_counts": guard_stats, "maximum_observed_errors": {k: str(v) for k, v in maxima.items()},
                       "maximum_observed_error_inputs": max_inputs, "old_failure_regression_outputs": regressions,
                       "arithmetic": arithmetic, "generated_identity": manifest,
                       "live_workload_schema_sha256": hashlib.sha256(schema_bytes).hexdigest(),
                       "scope": "Finite local development checks; uniform shape/error comes from exact coefficient and joint-induction proofs, not these samples."})
    except Exception:
        result.update({"passed": False, "failure": traceback.format_exc()})
        raise
    finally:
        result["script_wall_seconds"] = time.perf_counter() - started
        result["source_sha256"] = {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in sorted(snapshot.iterdir())}
        (destination / "development_summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python develop.py FRESH_OUTPUT_DIRECTORY RETAINED_CONTRACTS_DIRECTORY")
    print(json.dumps(run(sys.argv[1], sys.argv[2]), indent=2, sort_keys=True))
