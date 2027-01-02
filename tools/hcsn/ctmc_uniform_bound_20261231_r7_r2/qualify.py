"""One frozen qualification. No reference/model imports or provider retries."""
import argparse
import decimal
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
from time import monotonic
from uuid import uuid4
from decimal import Decimal
from fractions import Fraction
from arithmetic import Budget, Engine, SCIENCE_SECONDS, PRECISION
from model import (MUS, GRIDS, D, RESET, REFRACTORY, UPPER, MAX_TIME,
                   Q, OMEGA, TAIL_Q, BREAKPOINTS, run_configuration)

HERE = Path(__file__).resolve().parent


def clean(value):
    if isinstance(value, (Decimal, Fraction)):
        return str(value)
    if isinstance(value, dict):
        return {("aggregate_integral" if k == "_bounds" else k): clean(v)
                for k, v in value.items() if k not in ("_left", "_right")}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def atomic_json(path, obj):
    temporary = path.with_name(path.name + ".part")
    data = (json.dumps(clean(obj), indent=2, ensure_ascii=False,
                       allow_nan=False) + "\n").encode("utf-8")
    with temporary.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def source_binding():
    raw = (HERE / "SOURCE_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    rows = []
    for item in manifest["files"]:
        relative = item["path"]
        if Path(relative).is_absolute() or ".." in Path(relative).parts:
            raise ValueError("Invalid manifest path")
        data = (HERE / relative).read_bytes()
        if len(data) != item["bytes"] or hashlib.sha256(data).hexdigest() != item["sha256"]:
            raise ValueError("Frozen source mismatch: " + relative)
        rows.append(dict(item))
    return {"manifest_sha256": hashlib.sha256(raw).hexdigest(), "files": rows}


def runtime_contract():
    affinity = sorted(os.sched_getaffinity(0))
    limits = {name: resource.getrlimit(kind) for name, kind in (
        ("as", resource.RLIMIT_AS), ("cpu", resource.RLIMIT_CPU),
        ("fsize", resource.RLIMIT_FSIZE))}
    if len(affinity) != 1:
        raise ValueError("Actual one-CPU affinity required")
    for name, cap in (("as", 1024**3), ("cpu", 190), ("fsize", 64*1024**2)):
        soft, hard = limits[name]
        if not 0 < soft <= hard <= cap:
            raise ValueError("Finite actual child resource cap required: " + name)
    if sys.version_info < (3, 10):
        raise ValueError("Python >=3.10 required")
    return {"python": sys.version, "implementation": platform.python_implementation(),
            "decimal_version": decimal.__version__,
            "libmpdec_version": decimal.__libmpdec_version__,
            "affinity": affinity, "limits": limits, "precision": PRECISION,
            "binary_float_scientific_values": False}


def primitive_sanity(engine, checks, evidence):
    third = engine.i(Fraction(1, 3))
    evidence["one_third"] = third.pair()
    checks["one_third_outward"] = Fraction(third.lo) <= Fraction(1, 3) <= Fraction(third.hi)
    root = engine.i(4).sqrt()
    evidence["sqrt_four"] = root.pair()
    checks["sqrt_four_contains_two"] = root.lo <= 2 <= root.hi
    exp0 = engine.i(0).exp()
    evidence["exp_zero"] = exp0.pair()
    checks["exp_zero_contains_one"] = exp0.lo <= 1 <= exp0.hi
    evidence["pi"] = engine.pi.pair()
    checks["pi_in_coarse_exact_bracket"] = 3 < engine.pi.lo and Fraction(engine.pi.hi) < Fraction(22, 7)
    sin0, cos0 = engine.sin_cos(engine.i(0))
    evidence["sin_zero"], evidence["cos_zero"] = sin0.pair(), cos0.pair()
    checks["sin_zero_contains_zero"] = sin0.lo <= 0 <= sin0.hi
    checks["cos_zero_contains_one"] = cos0.lo <= 1 <= cos0.hi
    if not all(checks.values()):
        raise ValueError("Exact primitive identity check failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    output = Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    started = monotonic()
    result = {
        "schema": "hepta.hcsn.ctmc-uniform-transform-bound.v1",
        "execution_id": str(uuid4()), "status": "started", "acceptance": False,
        "provider": os.environ.get("HCSN_EXECUTION_PROVIDER", "unlabelled CPU"),
        "scientific_object": "ideal rational finite CTMC versus original Brownian renewal",
        "observations": "every t in [0,6/5], fixed anchors and mixed initial state",
        "new_gaussian_reference_calls": 0, "new_financial_calls": 0,
        "new_trajectory_simulations": 0, "new_ctmc_grid_trajectories": 0,
        "frozen_parameters": {
            "D": str(D), "reset": str(RESET), "refractory": str(REFRACTORY),
            "upper": str(UPPER), "Tmax": str(MAX_TIME), "q": str(Q),
            "omega": str(OMEGA), "upper_escape_q": str(TAIL_Q),
            "base_breakpoints": list(map(str, BREAKPOINTS))},
        "rows": [
            {"name": "mu%d_%s" % (i, grid[0]), "mu": str(mu),
             "grid": grid[0], "delta": str(grid[1]), "gate": str(grid[2]),
             "status": "not_started", "acceptance": False}
            for i, mu in enumerate(MUS) for grid in GRIDS],
        "open_scope": [
            "all-positive-state/all-small-time original gates are disproved",
            "uniform actual old F64 evaluator errors are not qualified here",
            "no state/parameter-gradient or variable-coefficient claim"],
    }
    atomic_json(output / "RESULTS_STARTED.json", result)
    budget = None
    try:
        result["sources"] = source_binding()
        result["runtime"] = runtime_contract()
        budget = Budget()
        engine = Engine(budget)
        result["primitive_checks"], result["primitive_evidence"] = {}, {}
        primitive_sanity(engine, result["primitive_checks"], result["primitive_evidence"])

        def progress():
            atomic_json(output / "PROGRESS.json", {
                "execution_id": result["execution_id"], "status": result["status"],
                "rows": [{"name": r["name"], "status": r["status"],
                          "latest": r.get("latest"),
                          "nodes_in_RAM": len(r.get("nodes", []))}
                         for r in result["rows"]],
                "attempts": budget.attempts,
                "scientific_elapsed_seconds": monotonic()-budget.started,
                "checkpoint_scope": "summary only; unflushed arrays unknown after OS kill",
            })

        idx = 0
        for mu in MUS:
            for grid in GRIDS:
                row = result["rows"][idx]
                row["status"] = "preparing"
                progress()
                run_configuration(engine, mu, grid, row, progress)
                idx += 1
        budget.check_time()
        result["acceptance"] = all(result["primitive_checks"].values()) and all(
            r["acceptance"] for r in result["rows"])
        result["status"] = "completed" if result["acceptance"] else "bound_method_rejected"
    except BaseException as exc:
        result["status"], result["acceptance"], result["error"] = "failed", False, repr(exc)
    finally:
        science_end = monotonic()
        if budget is not None:
            result["budget"] = budget.snapshot()
            result["science_seconds"] = science_end-budget.started
            if result["science_seconds"] > SCIENCE_SECONDS:
                result["acceptance"], result["deadline_exceeded"] = False, True
        result["process_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024
        result["elapsed_before_result_write_seconds"] = science_end-started
        atomic_json(output / "RESULTS.json", result)
        raw = (output / "RESULTS.json").read_bytes()
        receipt = {
            "execution_id": result["execution_id"],
            "scientific_acceptance": result["acceptance"], "status": result["status"],
            "results_bytes": len(raw), "results_sha256": hashlib.sha256(raw).hexdigest(),
            "total_entrypoint_seconds": monotonic()-started,
            "scope": "one bounded fixed transform-bound execution; no new Gaussian reference",
        }
        atomic_json(output / "EXECUTION_RECEIPT.json", receipt)
    print(json.dumps(receipt, sort_keys=True))
    return 0 if result["acceptance"] else 2


if __name__ == "__main__":
    sys.exit(main())
