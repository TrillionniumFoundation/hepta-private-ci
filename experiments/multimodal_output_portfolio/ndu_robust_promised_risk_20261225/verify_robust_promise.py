"""Single frozen finite qualification; preserve the first observed outcome."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import time
import traceback
import qualification_contracts
import qualification_policies
import qualification_semantics
from qualification_fixtures import CASES, public, specification

HERE = Path(__file__).resolve().parent


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)+"\n")


def identity():
    raw = (HERE/"SOURCE_MANIFEST.json").read_bytes()
    for name, record in json.loads(raw)["files"].items():
        path = HERE/name
        if (Path(name).is_absolute() or ".." in Path(name).parts or path.is_symlink()
                or not path.resolve().is_relative_to(HERE)):
            raise ValueError("Invalid frozen source path")
        data = path.read_bytes()
        if len(data) != record["bytes"] or hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError("Frozen source differs: "+name)
    return hashlib.sha256(raw).hexdigest()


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
        "benchmark_rows": 0, "training_updates": 0, "real_hcsn_or_media_calls": 0})
    write(args.out/"FIXTURES.json", public([specification(case) for case in CASES]))

    def emit(row):
        with (args.out/"PREFIX.jsonl").open("a") as stream:
            stream.write(json.dumps(row, allow_nan=False)+"\n")
    try:
        refusals = qualification_contracts.run(emit)
        write(args.out/"REFUSALS.json", refusals)
        semantics = qualification_semantics.run(emit)
        write(args.out/"SEMANTICS.json", semantics)
        policies = qualification_policies.run(emit)
        write(args.out/"POLICIES.json", policies)
        if identity() != before:
            raise ValueError("Source changed during qualification")
        result = {"schema": "hepta.robust-promised-risk.qualification.v1", "passed": True,
            "source_manifest_sha256": before,
            **{k: v for k, v in policies.items() if k != "records"},
            **{k: v for k, v in refusals.items() if k != "rows"},
            "semantic_groups": len(semantics), "wall_seconds": time.perf_counter()-started,
            "external_risk_arithmetic": "exact Fraction", "ranking": "frozen nominal NDU only",
            "unknown_population_membership_claim": False, "true_law_ndu_optimum_claim": False,
            "real_data_or_physical_execution": False}
        write(args.out/"qualification.json", result)
        print(json.dumps(result, allow_nan=False))
    except BaseException as error:
        write(args.out/"FAILURE.json", {"error_type": type(error).__name__, "message": str(error),
            "traceback": traceback.format_exc(), "wall_seconds": time.perf_counter()-started,
            "source_manifest_sha256": before, "scientific_retry": False})
        raise
    finally:
        records = {p.relative_to(args.out).as_posix(): {"bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
            for p in sorted(args.out.rglob("*")) if p.is_file() and p.name != "FILE_MANIFEST.json"}
        write(args.out/"FILE_MANIFEST.json", {"files": records})


if __name__ == "__main__":
    main()
