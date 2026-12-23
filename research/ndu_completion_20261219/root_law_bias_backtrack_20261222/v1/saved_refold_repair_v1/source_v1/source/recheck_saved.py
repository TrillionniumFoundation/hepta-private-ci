"""One explicitly dispatched saved-output recheck; never launches scientific work or a child."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

ORIGINAL_ROOT = Path("/home/qian-qi/.cache/ndu-root-law-bias-backtrack-source-282018167c22-v1/runtime_v1/frozen_v1")
BOOTSTRAP_SHA = "d720b2e635b16c253481bcb08beab6cf8459c1f82c107b6779e4d7d5531f4242"


def main():
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    parser = argparse.ArgumentParser()
    for name in ("publication-receipt", "terminal-receipt", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("freeze-sha256", "publication-receipt-sha256", "terminal-receipt-sha256"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    package = Path(__file__).resolve().parent.parent
    boot, ctx, plan, made, first = None, None, None, False, None
    written, written_bytes, closure = {}, 0, None
    answer = dict(schema="hepta.saved-refold.actual-recheck.v1", passed=False,
        original_run_passed=False, original_H_exit_code=1, original_failure_rewritten=False,
        new_model_calls=0, new_reverse_API_calls=0, new_LP_solves=0, new_qplus_law_evaluations=0,
        new_exp_log_calls=0, real_holdout_qualified=False, production_adopted=False,
        child_processes_launched=0, automatic_retry=False)

    def checkpoint(closing=False):
        limit = "internal_seconds" if closing else "work_seconds"
        if plan is not None and time.perf_counter_ns() - wall >= plan["limits"][limit] * 10**9:
            raise TimeoutError("saved_only_recheck_deadline")

    def alarm(signum, frame):
        raise TimeoutError("saved_only_recheck_signal_deadline")

    def record(name, value, closing=False):
        nonlocal written_bytes
        checkpoint(closing)
        target = args.output / name
        boot.need(not Path(name).is_absolute() and ".." not in Path(name).parts
                  and name not in written, "create_only_recheck_artifact")
        raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()
        boot.need(len(raw) <= plan["limits"]["output_file_limit_bytes"]
                  and written_bytes + len(raw) <= plan["limits"]["output_limit_bytes"],
                  "bounded_recheck_artifacts")
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        written[name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        written_bytes += len(raw)

    try:
        if not (__debug__ and sys.flags.isolated == sys.flags.no_site == 1
                and sys.flags.dont_write_bytecode == 1 and sys.flags.optimize == 0
                and sys.byteorder == "little" and sys.version_info[:2] == (3, 14)):
            raise ValueError("fixed_stdlib_only_startup")
        path = ORIGINAL_ROOT / "execution/bootstrap.py"
        if hashlib.sha256(path.read_bytes()).hexdigest() != BOOTSTRAP_SHA:
            raise ValueError("original_bootstrap_before_import")
        spec = importlib.util.spec_from_file_location("saved_refold_bootstrap", path)
        boot = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = boot
        spec.loader.exec_module(boot)
        boot.need(boot.identity(package / "SOURCE_FREEZE.json")["sha256"] == args.freeze_sha256,
                  "checker_freeze_before_local_import")
        freeze = json.loads((package / "SOURCE_FREEZE.json").read_bytes())
        boot.need(boot.inventory(package) == freeze["files"] | {
                  "SOURCE_FREEZE.json": boot.identity(package / "SOURCE_FREEZE.json")},
                  "all_checker_bytes_before_local_import")
        preflight = boot.load("saved_refold_preflight", package / "source/preflight.py")
        source_before, publication = preflight.publication(
            boot, package, args.freeze_sha256, args.publication_receipt, args.publication_receipt_sha256)
        plan = preflight.read(package / "PLAN.json")
        boot.need(plan["schema"] == "hepta.saved-refold.recheck-plan.v1"
                  and args.output == Path(plan["output"]) and args.output.is_absolute()
                  and args.output.parent.resolve(strict=True) == args.output.parent
                  and not args.output.exists() and not args.output.is_symlink()
                  and not args.output.is_relative_to(package)
                  and not args.output.is_relative_to(ORIGINAL_ROOT)
                  and not args.output.is_relative_to(Path(plan["original"]["output"])),
                  "fresh_fixed_separate_recheck_output")
        args.output.mkdir(mode=0o700)
        made = True
        signal.signal(signal.SIGTERM, alarm)
        signal.signal(signal.SIGALRM, alarm)
        signal.setitimer(signal.ITIMER_REAL, max(0.001, plan["limits"]["work_seconds"]
                                                - (time.perf_counter_ns() - wall) / 1e9))
        record("START.json", dict(plan=plan, publication=publication, source=source_before,
            original_H_exit_code=1, scientific_dispatch=False))
        ctx = preflight.original(boot, plan, args.terminal_receipt, args.terminal_receipt_sha256)
        record("ORIGINAL_BINDINGS.json", dict(source=ctx["source_identity"], files=ctx["inventory"],
            terminal=ctx["terminal"], failure=ctx["parent"]["first_error"],
            original_run_passed=False, original_cost_scopes=ctx["costs"]))
        child = ctx["child"]
        boot.need(child["passed"] is True and child["failure"] is None
                  and type(child["trials"]) is list and len(child["trials"]) <= 24
                  and all(t["complete"] is True for t in child["trials"]),
                  "complete_saved_child_before_reward_read")
        reward = boot.load("saved_refold_reward_keys", package / "source/reward_keys.py")
        registry = boot.load("saved_refold_work_registry", package / "source/work_registry.py")
        checker = boot.load("saved_refold_checker_v2", package / "source/backtrack_saved_v2.py")
        boot.need(registry.PROOF == checker.PROOF, "unchanged_fixed_proof_registry")
        arithmetic = boot.load("saved_refold_original_arithmetic", ORIGINAL_ROOT / "execution/saved_outputs.py")
        inner = ctx["output"] / "science"
        ids = preflight.read(inner / "INPUT_ORDER.json")["ids"]

        def emit(row):
            record("cache_rows/" + str(row["seed"]) + "/k" + str(row["k"]) + "/"
                   + str(row["rows"][0]["input_index"]).zfill(3) + ".json", row)
        cache = reward.inspect(boot, inner, child["trials"], ids, ctx["science"], emit, checkpoint)
        record("CACHE_PROOF.json", cache)
        scientific_plan = preflight.read(ORIGINAL_ROOT / "WORK_PLAN.proposed.json")
        closure = checker.check(boot, ctx["output"], scientific_plan, ORIGINAL_ROOT,
            (arithmetic.fraction, arithmetic.interval, arithmetic.minus, arithmetic.over),
            registry, cache, record)
        record("SAVED_CLOSURE.json", closure)
        boot.need(boot.inventory(ctx["output"]) == ctx["inventory"], "all_original_output_bytes_unchanged")
        _, source_after = boot.frozen(ORIGINAL_ROOT, plan["original"]["freeze_sha256"],
            plan["original"]["publication"], Path(plan["original"]["receipt"]), plan["original"]["receipt_sha256"])
        boot.need(source_after == ctx["source_identity"], "all_original_source_bytes_unchanged")
        own_after, publication_after = preflight.publication(
            boot, package, args.freeze_sha256, args.publication_receipt, args.publication_receipt_sha256)
        boot.need(own_after == source_before and publication_after == publication
                  and boot.identity(args.terminal_receipt) == ctx["terminal"]["identity"], "all_recheck_bindings_unchanged")
        boot.need(not any(name.split(".")[0] in {"torch", "numpy", "scipy", "interval_math", "exact_law"}
                          for name in sys.modules), "no_scientific_module_import")
        checkpoint()
        answer.update(passed=True, acceptance=closure["acceptance"],
            completed_trials=closure["completed_trials"], saved_cache_keys=cache["total_keys"],
            original_cost_scopes=ctx["costs"], original_terminal=ctx["terminal"])
    except BaseException:
        first = traceback.format_exc()
        answer.update(passed=False, failure=first, acceptance=None)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        answer.update(failure=first, wall_before_result_ns=time.perf_counter_ns() - wall,
            cpu_before_result_ns=time.process_time_ns() - cpu,
            max_rss_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            cost_scope="This new saved-only checker is separate from original collector and science.")
        if made and boot is not None:
            try:
                signal.setitimer(signal.ITIMER_REAL, max(0.001, plan["limits"]["internal_seconds"]
                                                        - (time.perf_counter_ns() - wall) / 1e9))
                record("RESULT.json", answer, closing=True)
                record("MANIFEST.json", dict(written), closing=True)
            except BaseException:
                answer.update(passed=False, finalization_failure=traceback.format_exc())
        signal.setitimer(signal.ITIMER_REAL, 0)
        print(json.dumps(dict(passed=answer["passed"], original_H_exit_code=1,
            original_run_passed=False, failure=answer.get("failure"),
            finalization_failure=answer.get("finalization_failure"), files=len(written),
            bytes=written_bytes, wall_ns=time.perf_counter_ns()-wall, cpu_ns=time.process_time_ns()-cpu,
            acceptance=answer.get("acceptance")), sort_keys=True, allow_nan=False), flush=True)
    return 0 if answer["passed"] and first is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
