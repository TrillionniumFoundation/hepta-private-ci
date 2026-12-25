"""One independently implemented check of saved results; no new DP solve or sampling."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCES = ("audit_saved.py", "provenance.py", "saved_moments.py", "saved_bellman.py", "INPUT_BINDINGS.json", "PROTOCOL_ZH.md")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    require(path.is_file() and not path.is_symlink(), "Regular fixed file")
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def read(path):
    return json.loads(path.read_bytes())


def save(path, value):
    raw = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return identity(path)


def source_guard(args):
    require(Path(__file__).name == "audit_saved.py" and not Path(__file__).is_symlink()
            and {p.name for p in HERE.iterdir()} == set(SOURCES) | {"SOURCE_FREEZE.json"}, "Exact own source directory")
    source = {name: identity(HERE / name) for name in SOURCES}
    fid = identity(HERE / "SOURCE_FREEZE.json")
    frozen = read(HERE / "SOURCE_FREEZE.json")
    require(fid["sha256"] == args.freeze_sha256 and frozen["schema"] == "hepta.stratified-saved-audit.freeze.v1"
            and frozen["sources"] == source, "Fixed source identity before sibling imports")
    pins = read(HERE / "INPUT_BINDINGS.json")
    runtime = pins["runtime"]
    require(sys.implementation.name == "cpython" and sys.version_info[:3] == (3, 12, 16)
            and sys.flags.isolated == sys.flags.no_site == sys.flags.ignore_environment == sys.flags.no_user_site == 1
            and sys.flags.optimize == 0 and sys.dont_write_bytecode is True
            and sys.version == runtime["python"]["version"], "Actual fixed CPython -I -S -B without optimization")
    executable = Path(sys.executable).resolve()
    require(str(executable) == runtime["python"]["resolved"]
            and identity(executable) == {k: runtime["python"][k] for k in ("bytes", "sha256")}, "Interpreter bytes")
    require(not args.cache_prefix.exists() and not args.cache_prefix.is_symlink()
            and sys.pycache_prefix == str(args.cache_prefix), "Fresh nonexistent pycache prefix from process startup")
    standard = {name: identity(Path(runtime["stdlib_root"]) / name) for name in runtime["stdlib_files"]}
    require(len(standard) == 65 and standard == runtime["stdlib_files"], "Declared 65 stdlib identities")
    receipt_id = identity(args.publication_receipt)
    receipt = read(args.publication_receipt)
    require(receipt_id["sha256"] == args.publication_receipt_sha256
            and receipt["schema"] == "hepta.stratified-saved-audit.publication.v1"
            and receipt["publication"] == receipt["actual_remote_head"] == args.publication
            and receipt["source_freeze_sha256"] == args.freeze_sha256
            and receipt["actual_ls_remote_exit_code"] == 0, "Real new publication receipt, independent of old run publication")
    expected = dict(source, **{"SOURCE_FREEZE.json": fid})
    checks = receipt["readback_checks"]
    require(len(checks) == len({r["name"] for r in checks}) == len(expected)
            and {r["name"]: {k: r[k] for k in ("bytes", "sha256")} for r in checks} == expected
            and all(r["content_equal"] is True and r["git_blob_equal"] is True for r in checks), "Every published source byte read back")
    require(all(name not in sys.modules for name in ("numpy", "torch", "ctypes", "compare_stratified", "compare_saved", "coupled")),
            "No original science, array, model or native library module imported")
    return dict(source=expected, runtime_python=identity(executable), runtime_stdlib=standard,
                publication_receipt=receipt_id, fresh_cache_absent=True), pins


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("run", "execution", "prior-run", "cost-run", "output", "cache-prefix", "publication-receipt"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("freeze-sha256", "publication", "publication-receipt-sha256"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    for key in ("run", "execution", "prior_run", "cost_run", "output", "cache_prefix", "publication_receipt"):
        p = getattr(args, key)
        require(p.is_absolute() and not p.is_symlink(), "Explicit absolute nonsymlink path")
        setattr(args, key, p.resolve())
    immutable = [HERE, args.run, args.execution, args.prior_run, args.cost_run, args.publication_receipt]
    require(not args.output.exists() and args.output.parent.is_dir()
            and all(not args.output.is_relative_to(p) and not p.is_relative_to(args.output) for p in immutable), "Fresh disjoint output")
    require(not args.cache_prefix.exists() and args.cache_prefix.parent.is_dir()
            and all(not args.cache_prefix.is_relative_to(p) and not p.is_relative_to(args.cache_prefix)
                    for p in immutable + [args.output]), "Fresh independent cache prefix")
    require(len(args.publication) == 40 and all(c in "0123456789abcdef" for c in args.publication), "Actual full publication SHA")
    return args


def main():
    args = arguments()
    started = time.monotonic_ns()
    args.output.mkdir(mode=0o700)
    record = dict(schema="hepta.stratified-saved-audit.result.v1", passed=False, exit_code=1, stage="bootstrap",
        publication=args.publication, source_freeze_sha256=args.freeze_sha256, automatic_retry=False,
        newly_solved_dp_tables=0, new_dp_optimum_values=0, new_atoms=0, new_random_draws=0,
        new_native_calls=0, new_model_calls=0, optimizer_updates=0, failures=[],
        actual_external_exit_required=True, author_scope="Independent checker of this solver; auditor participated in upstream saved-cost work")
    save(args.output / "START.json", record)
    provenance, pins, deadline, inputs_attempted = None, None, None, False
    try:
        record["source_before"], pins = source_guard(args)
        deadline = started + pins["plan"]["deadline_seconds"] * 1_000_000_000
        space = os.statvfs(args.output)
        require(space.f_bavail * space.f_frsize >= pins["plan"]["minimum_free_bytes"], "Predeclared output-space gate")

        def tick():
            require(time.monotonic_ns() <= deadline, "Fixed verification deadline; external hard timeout is separate")

        sys.path.insert(0, str(HERE))
        import provenance
        import saved_moments
        import saved_bellman
        for module in (provenance, saved_moments, saved_bellman):
            require(Path(module.__file__).resolve() == HERE / (module.__name__ + ".py"), "Own fixed helper origin")
        record["stage"], inputs_attempted = "input_identity_and_actual_exit", True
        record["input_before"], original = provenance.verify(args, pins)
        record["original_publication"] = pins["original_publication"]
        tick()
        record["stage"] = "saved_level_moments"
        families, record["moments"] = saved_moments.level_moments(args, pins, tick)
        save(args.output / "LEVEL_RECHECK.json", saved_moments.wire([
            dict(profile=f, p=p, **family) for (f, p), family in sorted(families.items())]))
        record["stage"] = "saved_bellman_witnesses_and_all_inequalities"
        tables, record["states"] = saved_bellman.verify_states(args, pins, families, tick)
        save(args.output / "STATE_RECHECK.json", record["states"])
        record["stage"] = "all_saved_budget_comparisons"
        diagnostics, record["comparisons"] = saved_moments.comparisons(args, pins, families, tables, tick)
        save(args.output / "COMPARISON_RECHECK.json", saved_moments.wire(diagnostics))
        require(record["states"]["saved_states_verified"] == original["states"] == 76035
                and record["comparisons"]["rows"] == original["completed_rows"] == 75, "Complete requested saved-result scope")
        record["scope"] = dict(all_existing_states_checked=True, all_legal_predecessor_candidates_checked=True,
            all_saved_75_rows_retained=True, affine_negative_rows_retained=True, no_new_optimizer_or_solver=True,
            moments_fold_only_saved_atoms=True, finite_target="t4", allocation_class="independent five-level means, n_l >= 1",
            original_planning_timing_is_not_estimator_latency=True, deployment_or_critic_claim=False)
        tick()
        record["stage"], record["passed"], record["exit_code"] = "completed", True, 0
    except BaseException as error:
        record["failures"].append(dict(stage=record["stage"], traceback=traceback.format_exc(),
                                       saved_witness=getattr(error, "saved_witness", None)))
    finally:
        if inputs_attempted:
            try:
                record["input_after"], _ = provenance.verify(args, pins)
                require(record["input_after"] == record.get("input_before"), "All saved input files unchanged")
            except BaseException:
                record["failures"].append(dict(stage="input_after", traceback=traceback.format_exc()))
        try:
            record["source_after"], _ = source_guard(args)
            require(record["source_after"] == record.get("source_before"), "Own sources, runtime and publication receipt unchanged")
        except BaseException:
            record["failures"].append(dict(stage="source_after", traceback=traceback.format_exc()))
        if deadline is not None and time.monotonic_ns() > deadline:
            record["failures"].append(dict(stage="final_deadline", error="Fixed 240 s verification deadline exceeded"))
        if record["failures"]:
            record["passed"], record["exit_code"] = False, 1
            save(args.output / "FIRST_FAILURE.json", record["failures"][0])
    record["main_elapsed_ns"] = time.monotonic_ns() - started
    record["timing_scope"] = "Verification main including I/O; excludes startup/imports; not sampler or model latency"
    save(args.output / "AUDIT.json", record)
    members = {p.relative_to(args.output).as_posix(): identity(p) for p in args.output.rglob("*") if p.is_file()}
    save(args.output / "MANIFEST.json", dict(output_complete=record["passed"], excludes_self=True, files=members))
    print(json.dumps(dict(passed=record["passed"], exit_code=record["exit_code"], stage=record["stage"])), flush=True)
    return record["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
