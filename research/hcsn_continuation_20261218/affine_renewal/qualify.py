"""One frozen run of affine-law and state qualification, with mesh diagnostics."""

import argparse
import hashlib
import json
import platform
import time
import traceback
from pathlib import Path

import mpmath
import numpy as np
import scipy
from threadpoolctl import threadpool_limits

from .operator import evaluate, REFERENCE
from .qual_checks import high_precision, distributions
from aggregate_renewal.forward import AggregateProfile, evaluate as grid_evaluate


def sources():
    root = Path(__file__).parent
    files = [root / name for name in ("__init__.py", "operator.py", "reference.py",
             "qual_checks.py", "qualify.py", "state.py", "state_checks.py", "protocol_v1.json")]
    files += [REFERENCE / name for name in ("moving_boundary.py", "renewal_transport.py",
                                          "aggregate_renewal/forward.py")]
    return {str(p.relative_to(root.parent.parent)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in files}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    raw = Path(__file__).with_name("protocol_v1.json").read_bytes()
    protocol, before = json.loads(raw), sources()
    (out / "protocol.json").write_bytes(raw)
    (out / "sources_before.json").write_text(json.dumps(before, indent=2) + "\n")
    records, failure, start = [], None, time.perf_counter()

    def serial(value):
        if isinstance(value, np.ndarray):
            return value.tolist()
        if isinstance(value, np.generic):
            return value.item()
        raise TypeError(type(value).__name__)

    def emit(name, passed, required=True, **data):
        file = f"{len(records):03d}_{name}.json"
        record = {"name": name, "passed": bool(passed), "required": required, **data}
        (out / file).write_text(json.dumps(record, default=serial, allow_nan=False, indent=2) + "\n")
        records.append({"name": name, "passed": bool(passed), "required": required, "file": file})
        print(json.dumps({"stage": name, "passed": bool(passed), "required": required}), flush=True)

    try:
        with threadpool_limits(limits=1):
            high_precision(protocol, emit)
            distributions(protocol, emit, out)
            from .state_checks import run as state_checks
            state_checks(protocol, emit)
            values = protocol["base"]
            exact = evaluate(*values)
            for steps in protocol["mesh_steps"]:
                try:
                    times = np.linspace(0, values[5], steps + 1)
                    p = AggregateProfile(times, values[4], nodes=protocol["mesh_nodes"],
                                         cutoff=protocol["mesh_cutoff"])
                    tick = time.perf_counter()
                    result = grid_evaluate(p, np.full(steps + 1, 0.08), *values[:4])
                    elapsed = time.perf_counter() - tick
                    np.savez_compressed(out / f"mesh_{steps}.npz", density=result.density,
                                        intensity=result.intensity, grid=p.grid, weights=p.weights)
                    emit(f"mesh_{steps}", True, required=False, steps=steps, nodes=p.nodes,
                         exact_count=exact["mean_count"], grid_count=result.mean_count,
                         count_error=abs(exact["mean_count"] - result.mean_count),
                         exact_rate=exact["intensity"], grid_rate=float(result.intensity[-1]),
                         rate_error=abs(exact["intensity"] - result.intensity[-1]),
                         single_evaluation_seconds=elapsed, diagnostics=result.diagnostics,
                         scope=protocol["mesh_scope"])
                except Exception as exc:
                    emit(f"mesh_{steps}", False, required=False, steps=steps,
                         failure={"type": type(exc).__name__, "message": str(exc)},
                         scope=protocol["mesh_scope"])
    except Exception as exc:
        failure = {"type": type(exc).__name__, "message": str(exc), "traceback": traceback.format_exc()}
        (out / "failure.json").write_text(json.dumps(failure, indent=2) + "\n")
    after = sources()
    required = [r for r in records if r["required"]]
    passed = failure is None and bool(required) and all(r["passed"] for r in required) and before == after
    summary = {"core_qualification_passed": passed, "records": records, "failure": failure,
               "diagnostic_failures": [r["name"] for r in records if not r["required"] and not r["passed"]],
               "sources_before": before, "sources_after": after, "source_commit": args.source_commit,
               "elapsed_seconds": time.perf_counter() - start, "python": platform.python_version(),
               "numpy": np.__version__, "scipy": scipy.__version__, "mpmath": mpmath.__version__}
    (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({"core_passed": passed, "stages": len(records), "failure": failure}), flush=True)
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
