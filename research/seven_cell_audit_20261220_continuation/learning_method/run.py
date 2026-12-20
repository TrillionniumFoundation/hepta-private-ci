"""CLI entry: verify pinned source bytes before importing any study package."""

import argparse
import datetime
import hashlib
import importlib
import json
import sys
import time
from importlib.machinery import PathFinder
from pathlib import Path

REL = Path("research/seven_cell_audit_20261220_continuation/learning_method")
OLD = Path("research/seven_cell_audit_20261219/calibrated_fresh")
PREFIXES = ("hepta_cells", "hepta_pred1")


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def bootstrap(root, pin):
    root = Path(root).resolve()
    manifest_path = root / "SOURCE_MANIFEST.json"
    if not pin or file_sha(manifest_path) != pin:
        raise ValueError("external source pin differs before package import")
    manifest = json.loads(manifest_path.read_text())
    source = root / "source"
    if Path(__file__).resolve() != source / REL / "run.py":
        raise ValueError("execute the frozen run.py")
    names = {
        Path(name).stem
        for name in manifest["files"]
        if name.startswith(str(REL) + "/") and name.endswith(".py")
    }
    names.add("calibration_core")
    for name in sys.modules:
        if name in names or any(
            name == p or name.startswith(p + ".") for p in PREFIXES
        ):
            raise ValueError(
                "a study package was already imported before frozen bootstrap"
            )
    for name, entry in manifest["files"].items():
        relative = Path(name)
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("invalid source path")
        path = source / relative
        if file_sha(path) != entry["sha256"] or path.stat().st_size != entry["bytes"]:
            raise ValueError("source closure differs before package import")
    wanted = {
        str(p.relative_to(source))
        for p in source.rglob("*")
        if p.is_file() and p.suffix in (".py", ".md", ".json")
    }
    if wanted != set(manifest["files"]):
        raise ValueError("unindexed source before import")
    # These explicit directories precede all inherited working-copy paths.
    sys.path[:0] = [str(source / REL), str(source / OLD), str(source / "scripts")]
    for name, directory in [
        (name, source / REL) for name in names if name != "calibration_core"
    ] + [
        ("calibration_core", source / OLD),
        ("hepta_cells", source / "scripts"),
        ("hepta_pred1", source / "scripts"),
    ]:
        spec = PathFinder.find_spec(name, [str(directory)])
        expected = directory / (
            name + "/__init__.py" if name in PREFIXES else name + ".py"
        )
        if (
            spec is None
            or spec.origin is None
            or Path(spec.origin).resolve() != expected.resolve()
        ):
            raise ValueError(
                "package resolution differs before executing its code: " + name
            )
    for name in (
        "study_io",
        "study_fit",
        "study_calibrate",
        "study_confirm",
        "hepta_cells.joint_continual_support",
    ):
        importlib.import_module(name)
    return manifest, names, origins(source, manifest, names)


def origins(source, manifest, names):
    result = {}
    for name, module in list(sys.modules.items()):
        if name in names or any(
            name == p or name.startswith(p + ".") for p in PREFIXES
        ):
            path = Path(getattr(module, "__file__", "")).resolve()
            try:
                relative = str(path.relative_to(source))
            except ValueError as error:
                raise ValueError(
                    "study import escaped the pinned source: " + name
                ) from error
            entry = manifest["files"].get(relative)
            if entry is None or file_sha(path) != entry["sha256"]:
                raise ValueError("imported study source is not pinned: " + name)
            result[name] = {"origin": relative, "sha256": entry["sha256"]}
    return result


def main():
    started = {
        "perf": time.perf_counter(),
        "cpu": time.process_time(),
        "utc": datetime.datetime.now(datetime.UTC).isoformat(),
    }
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "stage", choices=("init", "fit", "seal-candidates", "calibrate", "confirm")
    )
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source-pin")
    parser.add_argument("--candidate-pin")
    parser.add_argument("--calibration-pin")
    parser.add_argument("--publication-commit")
    parser.add_argument("--fixture", action="store_true")
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--case-index", type=int)
    choice.add_argument("--seed-index", type=int)
    args = parser.parse_args()
    root = args.root.resolve()
    costs = {}
    try:
        if args.stage == "init":
            if not args.publication_commit or (
                not args.fixture
                and (
                    len(args.publication_commit) != 40
                    or any(c not in "0123456789abcdef" for c in args.publication_commit)
                )
            ):
                raise ValueError(
                    "formal initialization requires root's published 40-hex source commit"
                )
            from study_io import initialize

            result = initialize(
                Path(__file__).resolve().parents[3],
                root,
                args.publication_commit,
                fixture=args.fixture,
            )
        else:
            if args.fixture or args.publication_commit:
                raise ValueError(
                    "fixture/publication settings belong only to initialization"
                )
            manifest, names, imported = bootstrap(root, args.source_pin)
            import study_io as io
            from study_calibrate import calibrate
            from study_confirm import confirm
            from study_fit import fit_case, seal_candidates

            started["imported_sources"] = imported
            p, _ = io.load(root, args.source_pin, costs)
            if args.stage == "fit":
                registry = io.cases(p)
                if args.case_index is not None:
                    if not 0 <= args.case_index < len(registry):
                        raise ValueError("case index outside the fixed registry")
                    selected = [registry[args.case_index]]
                elif args.seed_index is not None:
                    if not 0 <= args.seed_index < len(p["seeds"]):
                        raise ValueError("seed index outside the fixed registry")
                    selected = [
                        row
                        for row in registry
                        if row["seed"] == p["seeds"][args.seed_index]
                    ]
                else:
                    raise ValueError("fit requires a predeclared case or seed index")
                results = []
                for case in selected:
                    case_start = io.clock()
                    case_start["imported_sources"] = origins(
                        root / "source", manifest, names
                    )
                    with io.cost_scope(costs, "casework") as local:
                        case_protocol, _ = io.load(root, args.source_pin, local)
                        results.append(
                            fit_case(
                                root,
                                case_protocol,
                                case,
                                args.source_pin,
                                case_start,
                                local,
                            )
                        )
                origins(root / "source", manifest, names)
                run = {
                    "status": "completed",
                    "source_pin": args.source_pin,
                    "case_indices": [c["index"] for c in selected],
                    "cases": results,
                    "costs": costs,
                    "timing": io.elapsed(started),
                    "imported_sources": imported,
                }
                label = "-".join(str(c["index"]) for c in selected)
                run_pin = io.write(
                    root / "FIT_RUNS" / ("cases-" + label + ".json"), run
                )
                result = {"cases": results, "invocation_sha256": run_pin}
            elif args.stage == "seal-candidates":
                result = {
                    "candidate_pin": seal_candidates(
                        root, p, args.source_pin, started, costs
                    )
                }
            elif args.stage == "calibrate":
                if not args.candidate_pin:
                    raise ValueError("external candidate pin required")
                result = {
                    "calibration_pin": calibrate(
                        root, p, args.source_pin, args.candidate_pin, started, costs
                    )
                }
            else:
                if not args.candidate_pin or not args.calibration_pin:
                    raise ValueError(
                        "both external candidate and calibration pins required"
                    )
                result = confirm(
                    root,
                    p,
                    args.source_pin,
                    args.candidate_pin,
                    args.calibration_pin,
                    started,
                    costs,
                )
            origins(root / "source", manifest, names)
        print(
            json.dumps(
                {
                    "status": "completed",
                    "stage": args.stage,
                    "root": str(root),
                    "result": result,
                },
                sort_keys=True,
            ),
            flush=True,
        )
    except Exception as error:
        # Also records pre-import source failures without importing unverified code.
        failure = root / "FAILURES" / f"{args.stage}-{time.time_ns()}.json"
        failure.parent.mkdir(parents=True, exist_ok=True)
        body = {
            "stage": args.stage,
            "error": f"{type(error).__name__}: {error}",
            "costs": costs,
            "partial_operator_receipt": getattr(error, "receipt", None),
            "automatic_restart": False,
            "source_pin": args.source_pin,
            "argv": sys.argv,
            "python": sys.version,
            "timing": {
                "utc_start": started["utc"],
                "utc_end": datetime.datetime.now(datetime.UTC).isoformat(),
                "wall_seconds": time.perf_counter() - started["perf"],
                "process_cpu_seconds": time.process_time() - started["cpu"],
            },
            "imported_sources": started.get("imported_sources", {}),
        }
        with failure.open("x") as stream:
            json.dump(body, stream, sort_keys=True, indent=2, allow_nan=False)
            stream.write("\n")
        raise


if __name__ == "__main__":
    main()
