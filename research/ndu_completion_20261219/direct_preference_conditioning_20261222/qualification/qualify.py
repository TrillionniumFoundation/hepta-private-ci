"""894 new differences after frozen source and prior saved-exit admission."""
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path
import sys
import time
import traceback


HERE = Path(__file__).resolve().parent
NAMES = {"qualify.py", "qualification_identity.py", "qualification_records.py", "preference_checks.py",
         "preference_gradients.py", "saved_faces.py", "QUALIFICATION_PROTOCOL_ZH.md"}
THREADS = {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1"}


def require(ok, name):
    if not ok:
        raise ValueError(name)


def save(path, value):
    with path.open("xb") as stream:
        stream.write((json.dumps(value, sort_keys=True, allow_nan=False)+"\n").encode())
        stream.flush(); os.fsync(stream.fileno())


def verifier(args):
    require(args.freeze.resolve() == HERE/"SOURCE_FREEZE.json" and not args.freeze.is_symlink(), "local freeze")
    raw = args.freeze.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == args.freeze_sha256, "new freeze bytes")
    frozen = json.loads(raw)["qualification"]
    require(set(frozen) == NAMES and {p.name for p in HERE.iterdir()} == NAMES | {"SOURCE_FREEZE.json"},
            "closed qualification directory before its import")
    for name, row in frozen.items():
        p = HERE/name
        require(p.is_file() and not p.is_symlink(), "ordinary qualification source")
        data = p.read_bytes()
        require(dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest()) == row, "qualification source pin")
    require("qualification_identity" not in sys.modules, "fresh verification module")
    sys.path.insert(0, str(HERE))
    module = importlib.import_module("qualification_identity")
    require(Path(module.__file__).resolve() == HERE/"qualification_identity.py", "fixed verifier import")
    return module


def load_science(args, identity, freeze):
    expected = {name: args.upstream/relative for name, relative in identity.UPSTREAM.items()}
    expected.update({name[:-3]: args.base_core/name for name in identity.CORE if name.endswith(".py")})
    expected.update({name[:-3]: HERE/name for name in NAMES if name.endswith(".py")
                     and name not in {"qualify.py", "qualification_identity.py"}})
    expected["preference_portfolio"] = args.adapter/"preference_portfolio.py"
    require(not any(name in sys.modules for name in (*expected, "numpy", "scipy", "mpmath")), "fresh science modules")
    sys.path[:0] = list(dict.fromkeys([str(HERE), str(args.adapter), str(args.base_core)]
                                    + sorted({str(p.parent) for p in expected.values()})))
    modules = {name: importlib.import_module(name) for name in
               ("closed_loop", "preference_portfolio", "qualification_records", "preference_checks",
                "preference_gradients", "saved_faces")}
    for name, path in expected.items():
        require(name in sys.modules and Path(sys.modules[name].__file__).resolve() == path.resolve(),
                "fixed scientific import: "+name)
    for name, row in freeze["runtime"]["packages"].items():
        module = importlib.import_module(name)
        require(Path(module.__file__).resolve() == Path(row["entry"]["path"]).resolve()
                and module.__version__ == row["version"], "actual package entry: "+name)
    return modules


def main():
    parser = argparse.ArgumentParser()
    for name in ("adapter", "base-core", "upstream", "prior-run", "prior-execution", "prior-freeze",
                 "freeze", "publication-receipt", "output"):
        parser.add_argument("--"+name, type=Path, required=True)
    for name in ("freeze-sha256", "publication", "publication-receipt-sha256"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    started = time.monotonic(); deadline = started+600
    require(sys.flags.isolated and sys.flags.dont_write_bytecode and not sys.flags.optimize, "-I -B nonoptimized")
    require(sys.pycache_prefix is not None and Path(sys.pycache_prefix).is_dir()
            and not list(Path(sys.pycache_prefix).rglob("*")), "fresh external empty cache")
    require(all(os.environ.get(k) == v for k, v in THREADS.items()), "single-thread BLAS environment")
    identity = verifier(args)
    output = args.output.resolve()
    for source in (args.adapter, args.base_core, args.upstream, args.prior_run, args.prior_execution, HERE):
        root = source.resolve()
        require(output != root and output not in root.parents and root not in output.parents, "nonoverlapping output")
    require(not args.output.exists() and not args.output.is_symlink(), "create-only output")
    output.mkdir(parents=True)
    before = after = records = model = parameters = record_module = initial_bytes = None
    summaries, errors, science_complete = [], [], False
    try:
        freeze, before = identity.verify(args, HERE)
        save(output/"IDENTITY_BEFORE.json", before)
        modules = load_science(args, identity, freeze)
        np = sys.modules["numpy"]
        record_module = modules["qualification_records"]
        records = record_module.Records(output, deadline)
        records.stats.pop("legacy_faces")
        records.stats.update(zero_v_faces=0, aliasing_forwards=0, shift_forwards=0)
        records.clock()
        model = modules["preference_portfolio"].DirectPreferencePortfolio(
            modules["closed_loop"].ClosedLoop(input_size=5, bins=16, delay_bins=4))
        parameters = model.default_parameters()
        parameters["actor.preference"][:] = [.12, -.08, -.04]
        gradients, checks, faces = (modules[n] for n in ("preference_gradients", "preference_checks", "saved_faces"))
        initial_bytes = gradients.parameter_bytes(parameters)
        record_module.save_tree(output, "INITIAL_PARAMETERS", parameters)
        first = None
        for case, (values, u0) in enumerate(record_module.CASES):
            x = np.array(values, dtype=np.float64)
            trace = records.forward(model, parameters, x, u0)
            reverse = records.reverse(model, trace)
            record_module.save_tree(output, f"base_{case}", dict(trace=trace, reverse=reverse))
            summaries.append(checks.check_trace(model, parameters, trace, reverse, records, case))
            if case == 0:
                first = (x.copy(), trace, reverse)
            gradients.check_coordinates(model, parameters, x, u0, reverse, records, case)
            gradients.check_shared_state(model, parameters, x, u0, reverse, records, case)
        for case, (values, u0) in enumerate(record_module.CASES):
            faces.zero_face(model, parameters, np.array(values, dtype=np.float64), u0,
                            args.prior_run/"science", records, case)
        faces.alias_and_shift(model, parameters, *first, records)
        expected = dict(forward_attempts=1799, forward_completed=1799, reverse_attempts=6,
                        reverse_completed=6, body_steps=5397, coordinate_comparisons=840,
                        state_direction_comparisons=54, structural_cases=3, zero_v_faces=3,
                        aliasing_forwards=4, shift_forwards=1)
        records.require("complete_declared_counts", records.stats == expected, actual=records.stats, expected=expected)
        records.require("all_parameter_bytes_restored", gradients.parameter_bytes(parameters) == initial_bytes)
        records.require("no_bytecode", not list(Path(sys.pycache_prefix).rglob("*")))
        records.clock(); science_complete = True
    except BaseException as exc:
        errors.append(dict(type=type(exc).__name__, message=str(exc), traceback=traceback.format_exc()))
    finally:
        if record_module is not None and parameters is not None:
            try:
                record_module.save_tree(output, "FINAL_PARAMETERS", parameters)
            except BaseException as exc:
                errors.append(dict(phase="final_parameter_capture", type=type(exc).__name__, message=str(exc)))
        try:
            _, after = identity.verify(args, HERE)
            save(output/"IDENTITY_AFTER.json", after)
            require(before is not None and before == after, "all source/runtime/prior identities unchanged")
        except BaseException as exc:
            errors.append(dict(phase="identity_after", type=type(exc).__name__, message=str(exc)))
        if records is not None:
            for phase, operation in (("final_log", lambda: records.emit(dict(event="qualification_final",
                    science_complete=science_complete, errors=errors, io_failures=records.io_failures))),
                                     ("log_close", records.close)):
                try:
                    operation()
                except BaseException as exc:
                    errors.append(dict(phase=phase, type=type(exc).__name__, message=str(exc)))
    if time.monotonic() >= deadline:
        errors.append(dict(phase="final_deadline", type="TimeoutError", message="600-second internal budget exhausted"))
    passed = bool(science_complete and not errors and records is not None and not records.io_failures and before == after)
    result = dict(schema="hepta.ndu.direct-preference.qualification.v1", passed=passed,
                  planned_difference_comparisons=894, counts={} if records is None else records.stats,
                  actual_record_count=0 if records is None else records.count,
                  failed_checks=[] if records is None else records.failed,
                  io_failures=[] if records is None else records.io_failures, errors=errors, summaries=summaries,
                  optimizer_updates=0, training_updates=0, old_model_reruns=0,
                  prior_scope="Read saved 131 arrays; pinned body/formation execute only inside the new adapter",
                  source_freeze_sha256=args.freeze_sha256, source_publication=args.publication,
                  source_identity_before_after_equal=before is not None and before == after,
                  main_wall_seconds=time.monotonic()-started,
                  timing_scope="main includes imports and qualification, excludes process start/top stdlib imports",
                  runtime_scope="executable, versions and three package entry anchors; not full ABI attestation")
    if model is not None:
        result["body_counters"] = dict(controller_scalar_solves=model.body.controller.scalar_solves_total,
            population_forward_solves=sum(c.forward_solves for c in model.body.cells),
            population_adjoint_solves=sum(c.adjoint_solves for c in model.body.cells))
    save(output/"RESULT.json", result)
    if errors:
        save(output/"FIRST_FAILURE.json", errors[0])
    save(output/"MANIFEST.json", dict(schema="hepta.ndu.direct-preference.outputs.v1",
        files={str(p.relative_to(output)): identity.identity(p) for p in sorted(output.rglob("*")) if p.is_file()}))
    print(json.dumps(dict(passed=passed, differences=894 if science_complete else None, optimizer_updates=0)), flush=True)
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    main()
