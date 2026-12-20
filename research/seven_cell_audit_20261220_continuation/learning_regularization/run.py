"""Explicit phases, external barriers, retained failed prefixes; no scheduled loop."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

REL = Path("research/seven_cell_audit_20261220_continuation/learning_regularization")
BASE = Path("research/seven_cell_audit_20261220_continuation/learning_method")
CAL = Path("research/seven_cell_audit_20261219/calibrated_fresh")


def paths(repo):
    for item in (repo / "scripts", repo / CAL, repo / BASE, repo / REL):
        sys.path.insert(0, str(item))


def preflight(root, pin):
    source = root / "source"
    manifest_path = root / "SOURCE_MANIFEST.json"
    raw = manifest_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("external source pin mismatch before study imports")
    manifest = json.loads(raw)
    if Path(__file__).resolve() != source / REL / "run.py":
        raise ValueError("frozen entrypoint required")
    for name, row in manifest["files"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("source-relative paths required")
        b = (source / name).read_bytes()
        if len(b) != row["bytes"] or hashlib.sha256(b).hexdigest() != row["sha256"]:
            raise ValueError("source bytes differ before imports")
    return source


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--phase",
        required=True,
        choices=("initialize", "fixture", "fit", "seal-fit", "calibrate", "confirm"),
    )
    parser.add_argument("--root", required=True)
    parser.add_argument("--repo")
    parser.add_argument("--publication")
    parser.add_argument("--source-pin")
    parser.add_argument("--fit-pin")
    parser.add_argument("--calibration-pin")
    parser.add_argument("--indices")
    args = parser.parse_args()
    root = Path(args.root).resolve()
    if args.phase == "initialize":
        if not args.repo or not args.publication:
            parser.error("initialization requires repo and publication")
        paths(Path(args.repo).resolve())
        from reg_io import initialize

        print(json.dumps(initialize(args.repo, root, args.publication)))
        return
    source = preflight(root, args.source_pin)
    paths(source)
    from reg_io import cases, clock, imported_sources, load, timing, write

    start = clock()
    p, manifest = load(root, args.source_pin)
    indices = []
    if args.phase == "fit":
        if not args.indices:
            parser.error("fit requires explicit case indices")
        indices = [int(x) for x in args.indices.split(",")]
        if len(set(indices)) != len(indices) or any(not 0 <= x < 24 for x in indices):
            parser.error("unique complete-registry indices required")
    if args.phase in ("calibrate", "confirm") and not args.fit_pin:
        parser.error("external complete fit pin required")
    if args.phase == "confirm" and not args.calibration_pin:
        parser.error("external complete calibration pin required")
    label = args.phase + ("-" + "-".join(map(str, indices)) if indices else "")
    directory = root / "PHASE_RUNS" / label
    directory.mkdir(parents=True, exist_ok=False)
    write(
        directory / "INTENT.json",
        {
            "phase": args.phase,
            "indices": indices,
            "source_pin": args.source_pin,
            "fit_pin": args.fit_pin,
            "calibration_pin": args.calibration_pin,
            "automatic_retry": False,
        },
    )
    completed = []
    try:
        if args.phase == "fixture":
            from fixture import run

            value = run(root / "fixture")
        elif args.phase == "fit":
            from reg_study import fit_case

            registry = cases(p)
            for index in indices:
                completed.append(fit_case(root, p, registry[index], args.source_pin))
            value = completed
        elif args.phase == "seal-fit":
            from reg_study import seal_fits

            value = seal_fits(root, p, args.source_pin)
        elif args.phase == "calibrate":
            from reg_calibrate import calibrate

            value = calibrate(root, p, args.source_pin, args.fit_pin)
        else:
            from reg_confirm import confirm

            value = confirm(
                root, p, args.source_pin, args.fit_pin, args.calibration_pin
            )
        load(root, args.source_pin)
        imports = imported_sources(root)
        for row in imports.values():
            if manifest["files"][row["path"]]["sha256"] != row["sha256"]:
                raise ValueError("actually imported source differs")
        receipt = {
            "status": "completed",
            "phase": args.phase,
            "value": value,
            "timing": timing(start),
            "source_pin": args.source_pin,
            "imported_sources": imports,
            "native_calls": 0,
        }
        pin = write(directory / "RESULT.json", receipt)
        print(
            json.dumps(
                {
                    "status": "completed",
                    "phase": args.phase,
                    "phase_result_pin": pin,
                    "value": value if not isinstance(value, list) else len(value),
                }
            )
        )
    except Exception as error:
        write(
            directory / "FAILURE.json",
            {
                "status": "failed",
                "error": repr(error),
                "timing": timing(start),
                "completed_cases": completed,
                "source_pin": args.source_pin,
                "automatic_retry": False,
            },
        )
        raise


if __name__ == "__main__":
    main()
