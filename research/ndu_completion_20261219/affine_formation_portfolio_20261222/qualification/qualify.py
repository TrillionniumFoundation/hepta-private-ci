"""Run only after exact source/runtime publication gates; zero optimizer updates."""
import argparse
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
CORE = {"formation_forward.py", "formation_math.py", "formation_reverse.py",
        "QUALIFICATION_PLAN_ZH.md", "SOURCE_BINDINGS.json"}
QUALIFICATION = {"qualify.py", "qualification_checks.py", "qualification_gradients.py",
                 "qualification_records.py", "QUALIFICATION_PROTOCOL_ZH.md"}
UPSTREAM = {
    "closed_loop": "tools/hcsn/fixed_upper_closed_loop_20261222/closed_loop.py",
    "coupled": "tools/hcsn/fixed_upper_cost_20261222/coupled.py",
    "fixed_upper": "tools/hcsn/fixed_upper_cost_20261222/fixed_upper.py",
    "temporal": "tools/hcsn/fixed_upper_temporal_20261222/temporal.py",
    "dynamic_portfolio": "research/ndu_completion_20261219/hcsn_dynamic_portfolio_20261222/dynamic_portfolio.py"}
THREADS = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def pinned(path, row):
    actual = identity(path)
    require(actual == {k: row[k] for k in ("bytes", "sha256")}, "fixed bytes differ: "+str(path))
    return actual


def verify(args):
    require(args.freeze.resolve() == HERE / "SOURCE_FREEZE.json", "freeze must be beside exact qualification source")
    require(not args.freeze.is_symlink() and identity(args.freeze)["sha256"] == args.freeze_sha256,
            "source freeze identity")
    freeze = json.loads(args.freeze.read_text())
    require(freeze["schema"] == "hepta.ndu.affine-formation.qualification-freeze.v1", "freeze schema")
    require(set(freeze["core"]) == CORE and set(freeze["qualification"]) == QUALIFICATION
            and set(freeze["upstream"]) == set(UPSTREAM.values()), "exact source inventories")
    require(identity(args.publication_receipt)["sha256"] == args.publication_receipt_sha256,
            "actual publication receipt identity")
    receipt = json.loads(args.publication_receipt.read_text())
    require(receipt["schema"] == "hepta.ndu.affine-formation.publication.v1"
            and receipt["commit"] == args.publication == receipt["observed_commit"]
            and receipt["source_freeze_sha256"] == args.freeze_sha256
            and receipt["all_content_equal"] is True and receipt["all_git_blob_equal"] is True
            and receipt["actual_ref_exit_code"] == 0, "published source was actually read back")
    groups = ((args.core, freeze["core"], set()),
              (HERE, freeze["qualification"], {"SOURCE_FREEZE.json"}),
              (args.upstream, freeze["upstream"], set()))
    identities = {}
    for root, expected, permitted in groups:
        require(root.is_dir() and not root.is_symlink(), "ordinary source root")
        paths = list(root.rglob("*"))
        require(not any(p.is_symlink() for p in paths), "source symlink forbidden")
        require(all(p.is_file() or p.is_dir() for p in paths), "no special source member")
        require({str(p.relative_to(root)) for p in paths if p.is_file()} == set(expected) | permitted,
                "closed source member set")
        for name, row in expected.items():
            identities[str(root / name)] = pinned(root / name, row)
    binding = json.loads((args.core / "SOURCE_BINDINGS.json").read_text())
    require({name.removeprefix("upstream/"): {k: q[k] for k in ("bytes", "sha256")}
             for name, q in binding["upstream_files"].items()} == freeze["upstream"],
            "core upstream binding agrees with freeze")
    runtime = freeze["runtime"]
    require(list(sys.version_info[:3]) == runtime["python"]["version"]
            and sys.implementation.name == "cpython"
            and Path(sys.executable).resolve() == Path(runtime["python"]["path"]).resolve(),
            "fixed interpreter")
    identities[str(Path(sys.executable).resolve())] = pinned(sys.executable, runtime["python"])
    require(set(runtime["packages"]) == {"numpy", "scipy", "mpmath"}, "three pinned package anchors")
    for name, row in runtime["packages"].items():
        require(importlib.metadata.version(name) == row["version"], "fixed package metadata: "+name)
        identities[row["entry"]["path"]] = pinned(row["entry"]["path"], row["entry"])
    return freeze, identities


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode()
    with path.open("xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())


def load_science(args, freeze):
    expected = {name: args.upstream / relative for name, relative in UPSTREAM.items()}
    expected.update({name[:-3]: args.core / name for name in CORE if name.endswith(".py")})
    expected.update({name[:-3]: HERE / name for name in QUALIFICATION if name.endswith(".py") and name != "qualify.py"})
    require(not any(name in sys.modules for name in (*expected, "numpy", "scipy", "mpmath")),
            "scientific modules not preimported")
    directories = [str(HERE), str(args.core)] + sorted({str(p.parent) for p in expected.values()})
    sys.path[:0] = list(dict.fromkeys(directories))
    modules = {name: importlib.import_module(name) for name in
               ("closed_loop", "dynamic_portfolio", "formation_forward", "qualification_records",
                "qualification_checks", "qualification_gradients")}
    for name, path in expected.items():
        require(name in sys.modules and Path(sys.modules[name].__file__).resolve() == path.resolve(),
                "scientific import resolves to fixed file: "+name)
    for name, row in freeze["runtime"]["packages"].items():
        module = importlib.import_module(name)
        require(Path(module.__file__).resolve() == Path(row["entry"]["path"]).resolve()
                and module.__version__ == row["version"], "actual imported package anchor: "+name)
    return modules


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--upstream", type=Path, required=True)
    parser.add_argument("--freeze", type=Path, required=True)
    parser.add_argument("--freeze-sha256", required=True)
    parser.add_argument("--publication", required=True)
    parser.add_argument("--publication-receipt", type=Path, required=True)
    parser.add_argument("--publication-receipt-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    deadline = started+600
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize,
            "isolated -I -B nonoptimized scientific process")
    require(sys.pycache_prefix is not None and Path(sys.pycache_prefix).is_dir()
            and not list(Path(sys.pycache_prefix).rglob("*")), "fresh empty external pycache")
    require(all(os.environ.get(k) == v for k, v in THREADS.items()), "fixed single-thread BLAS environment")
    output = args.output.resolve()
    for source in (args.core.resolve(), args.upstream.resolve(), HERE):
        require(output != source and output not in source.parents and source not in output.parents,
                "outputs do not overlap source trees")
    require(not args.output.exists() and not args.output.is_symlink(), "create-only science output")
    output.mkdir(parents=True)
    before = after = freeze = records = None
    summaries, errors, models, parameters = [], [], {}, {}
    setup_attempts, setup_completed, science_complete = 0, 0, False
    try:
        freeze, before = verify(args)
        write_json(output / "IDENTITY_BEFORE.json", before)
        modules = load_science(args, freeze)
        record_module = modules["qualification_records"]
        records = record_module.Records(output, deadline)
        np = sys.modules["numpy"]
        ClosedLoop = modules["closed_loop"].ClosedLoop
        Affine = modules["formation_forward"].AffineFormationPortfolio
        Old = modules["dynamic_portfolio"].DynamicPortfolio
        for name in ("main", "new_face", "old_face"):
            records.clock(); setup_attempts += 1
            body = ClosedLoop(input_size=5, bins=16, delay_bins=4)
            models[name] = (Old(body) if name == "old_face" else
                            Affine(body, delta=0.0, formation_enabled=False) if name == "new_face" else Affine(body))
            parameters[name] = models[name].default_parameters()
            setup_completed += 1
            records.clock()
        record_module.save_tree(output, "INITIAL_PARAMETERS", parameters)
        checks, gradients = modules["qualification_checks"], modules["qualification_gradients"]
        for case, (values, u0) in enumerate(record_module.CASES):
            x = np.array(values, dtype=float)
            trace = records.forward(models["main"], parameters["main"], x, u0)
            reverse = records.reverse(models["main"], trace)
            record_module.save_tree(output, f"base_{case}", dict(trace=trace, reverse=reverse))
            summaries.append(checks.check_trace(models["main"], trace, reverse, records, case))
            # The analytic reverse is complete before parameter/state perturbation.
            gradients.check_coordinates(models["main"], parameters["main"], x, u0, reverse, records, case)
            gradients.check_shared_state(models["main"], parameters["main"], x, u0, reverse, records, case)
        for case, (values, _) in enumerate(record_module.CASES):
            checks.check_legacy_face(models["new_face"], models["old_face"], parameters["new_face"],
                                     parameters["old_face"], np.array(values, dtype=float), records, case)
        expected = dict(forward_attempts=1761, forward_completed=1761, reverse_attempts=9,
                        reverse_completed=9, body_steps=5283, coordinate_comparisons=822,
                        state_direction_comparisons=54, structural_cases=3, legacy_faces=3)
        records.require("complete_declared_counts", records.stats == expected,
                        actual=records.stats, expected=expected)
        records.require("no_bytecode_written", not list(Path(sys.pycache_prefix).rglob("*")))
        records.clock()
        science_complete = True
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
    finally:
        if records is not None:
            try:
                record_module.save_tree(output, "FINAL_PARAMETERS", parameters)
            except BaseException as exc:
                errors.append(dict(phase="final_parameter_capture", type=type(exc).__name__, message=str(exc)))
        try:
            _, after = verify(args)
            write_json(output / "IDENTITY_AFTER.json", after)
            require(before is not None and before == after, "source/runtime anchors unchanged")
        except BaseException as exc:
            errors.append(dict(phase="identity_after", type=type(exc).__name__, message=str(exc)))
        if records is not None:
            try:
                records.emit(dict(event="qualification_final", science_complete=science_complete,
                                  errors=errors, io_failures=records.io_failures))
            except BaseException as exc:
                errors.append(dict(phase="final_log", type=type(exc).__name__, message=str(exc)))
            try:
                records.close()
            except BaseException as exc:
                errors.append(dict(phase="log_close", type=type(exc).__name__, message=str(exc)))
    passed = bool(science_complete and not errors and records is not None and not records.io_failures
                  and before == after)
    body_counters = {name: dict(controller_scalar_solves=model.body.controller.scalar_solves_total,
                               population_forward_solves=sum(c.forward_solves for c in model.body.cells),
                               population_adjoint_solves=sum(c.adjoint_solves for c in model.body.cells))
                     for name, model in models.items()}
    result = dict(schema="hepta.ndu.affine-formation.qualification.v1", passed=passed,
                  planned_difference_comparisons=876, counts={} if records is None else records.stats,
                  actual_record_count=0 if records is None else records.count,
                  failed_checks=[] if records is None else records.failed,
                  io_failures=[] if records is None else records.io_failures, errors=errors,
                  summaries=summaries, setup_attempts=setup_attempts, setup_completed=setup_completed,
                  body_counters=body_counters, optimizer_updates=0, training_updates=0,
                  source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
                  source_identity_before_after_equal=before is not None and before == after,
                  main_wall_seconds=time.monotonic()-started,
                  timing_scope="main includes gated imports and qualification; excludes process start/top stdlib imports",
                  runtime_scope="fixed executable, versions and three package entry anchors; not a full ABI proof")
    write_json(output / "RESULT.json", result)
    if errors:
        write_json(output / "FIRST_FAILURE.json", errors[0])
    members = {str(p.relative_to(output)): identity(p) for p in sorted(output.rglob("*")) if p.is_file()}
    write_json(output / "MANIFEST.json", dict(schema="hepta.ndu.affine-formation.outputs.v1", files=members))
    print(json.dumps(dict(passed=passed, differences=records.stats["coordinate_comparisons"]
                         +records.stats["state_direction_comparisons"] if records else 0,
                         optimizer_updates=0), sort_keys=True), flush=True)
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
