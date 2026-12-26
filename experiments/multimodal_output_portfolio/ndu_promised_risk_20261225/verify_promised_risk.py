"""One finite qualification, retaining the first failure and prefix."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback
import qualification_contracts
import qualification_edges
import qualification_policies

HERE = Path(__file__).resolve().parent


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def identity():
    source = json.loads((HERE/"SOURCE_MANIFEST.json").read_text())
    for name, record in source["files"].items():
        path = HERE/name
        if (Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink()
                or not path.resolve().is_relative_to(HERE)):
            raise ValueError("invalid source manifest path")
        value = path.read_bytes()
        if len(value) != record["bytes"] or hashlib.sha256(value).hexdigest() != record["sha256"]:
            raise ValueError("source identity mismatch: "+name)
    return hashlib.sha256((HERE/"SOURCE_MANIFEST.json").read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    before = identity()
    args.out.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    write(args.out/"ADMISSION.json", {"source_manifest_sha256": before,
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(), "platform": platform.platform(),
        "benchmark_rows": 0, "training_updates": 0, "physical_model_calls": 0})
    def emit(row):
        with (args.out/"PREFIX.jsonl").open("a") as stream:
            stream.write(json.dumps(row, allow_nan=False)+"\n")
    try:
        refusals = qualification_contracts.run(emit)
        write(args.out/"REFUSALS.json", refusals)
        resources = qualification_edges.resource_limits(emit)
        write(args.out/"RESOURCE_LIMITS.json", resources)
        negatives = qualification_policies.algebraic_counterexamples()
        write(args.out/"COUNTEREXAMPLES.json", negatives)
        edge_costs = qualification_edges.branch_costs(emit)
        write(args.out/"BRANCH_COSTS.json", edge_costs)
        policies = qualification_policies.run(emit)
        write(args.out/"POLICIES.json", policies)
        if identity() != before:
            raise ValueError("source changed during qualification")
        result = {"schema": "hepta.promised-risk.qualification.v1", "passed": True,
            "source_manifest_sha256": before,
            **{k: v for k, v in policies.items() if k != "cases"},
            "contract_refusals": refusals["total_refusals"],
            "before_kernel_refusals": refusals["pre_kernel_refusals"],
            "additional_resource_refusals": resources["resource_refusals"],
            "production_branch_cost_fixtures": edge_costs["production_branch_cost_fixtures"],
            "wall_seconds": time.perf_counter()-started, "external_moment_arithmetic": "exact Fraction",
            "ndu_arithmetic": "unchanged binary64 weighted implicit driver",
            "learned_law_claim": False, "real_media_or_hcsn_execution": False}
        write(args.out/"qualification.json", result)
        print(json.dumps(result, allow_nan=False))
    except BaseException as error:
        write(args.out/"FAILURE.json", {"error_type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "wall_seconds": time.perf_counter()-started,
            "source_manifest_sha256": before, "automatic_retry": False})
        raise
    finally:
        files = {p.relative_to(args.out).as_posix(): {"bytes": p.stat().st_size,
                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
                 for p in sorted(args.out.rglob("*")) if p.is_file() and p.name != "FILE_MANIFEST.json"}
        write(args.out/"FILE_MANIFEST.json", {"files": files})


if __name__ == "__main__":
    main()
