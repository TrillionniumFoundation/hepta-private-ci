"""One bounded direct-NDU cohort; reference imports follow sealed candidate originals."""
import time
STARTED_NS = time.monotonic_ns()
import os
import sys
sys.dont_write_bytecode = True
THREAD_KEYS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "BLIS_NUM_THREADS")
for _key in THREAD_KEYS:
    os.environ[_key] = "1"

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import resource
import stat
import traceback

SOURCE_SCHEMA = "hepta.direct-ndu-direct13-source.v1"
SOURCE_FILES = (
    "METHOD_RUNTIME_F64_V1_ZH.md",
    "qualification_direct13_v1/PROTOCOL_V1_ZH.md",
    "qualification_direct13_v1/direct13_candidate_checks.py",
    "qualification_direct13_v1/direct13_candidates.py",
    "qualification_direct13_v1/direct13_fixtures.py",
    "qualification_direct13_v1/direct13_records.py",
    "qualification_direct13_v1/direct13_reference.py",
    "qualification_direct13_v1/qualify_direct13.py",
    "reference/independent_decimal.py",
    "science_repo/direct_ndu_residual_training_v1/__init__.py",
    "science_repo/direct_ndu_residual_training_v1/contract.py",
    "science_repo/direct_ndu_residual_training_v1/objective.py",
    "science_repo/direct_ndu_residual_training_v1/optimizer.py",
)


class CohortFailure(RuntimeError):
    pass


def _limits():
    applied = {}
    for name, kind, bound in (("cpu_seconds", resource.RLIMIT_CPU, 120),
                              ("address_space_bytes", resource.RLIMIT_AS, 1 << 30)):
        soft, hard = resource.getrlimit(kind)
        limit = bound
        if soft != resource.RLIM_INFINITY:
            limit = min(limit, soft)
        if hard != resource.RLIM_INFINITY:
            limit = min(limit, hard)
        if limit <= 0:
            raise RuntimeError("positive runtime resource allowance required")
        resource.setrlimit(kind, (limit, limit))
        applied[name] = list(resource.getrlimit(kind))
    return applied


def _stat_key(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_size,
            value.st_mtime_ns, value.st_ctime_ns)


def _source_snapshot(root):
    records, total = [], 0
    for relative in SOURCE_FILES:
        path = root
        for part in Path(relative).parts:
            path = path / part
            if path.is_symlink():
                raise ValueError("source symlink rejected")
        before = path.lstat()
        if not stat.S_ISREG(before.st_mode) or before.st_size > 65536:
            raise ValueError("bounded regular source required")
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        primary = None
        try:
            opened = os.fstat(descriptor)
            raw = os.read(descriptor, 65537)
            after_fd = os.fstat(descriptor)
        except BaseException as error:
            primary = (error, error.__traceback__)
        finally:
            try:
                os.close(descriptor)
            except BaseException as error:
                if primary is None:
                    primary = (error, error.__traceback__)
                else:
                    primary[0].ndu_retention_secondary = error
        if primary is not None:
            raise primary[0].with_traceback(primary[1])
        after_path = path.lstat()
        if (len(raw) > 65536 or len(raw) != before.st_size
                or len({_stat_key(x) for x in (before, opened, after_fd, after_path)}) != 1):
            raise RuntimeError("source changed during bounded observation")
        total += len(raw)
        if total > 1 << 20:
            raise ValueError("complete source byte cap")
        records.append(dict(path=relative, bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(), text=raw.decode("utf-8")))
    pins = [{key: row[key] for key in ("path", "bytes", "sha256")} for row in records]
    encoded = json.dumps(dict(schema=SOURCE_SCHEMA, files=pins), sort_keys=True,
                         separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    return dict(schema=SOURCE_SCHEMA, generation=hashlib.sha256(encoded).hexdigest(),
                files=records, bytes=total, atomic_hostile_writer_snapshot=False)


def _module_source(module, expected):
    if Path(module.__file__).resolve() != expected.resolve():
        raise RuntimeError("loaded module does not bind frozen source")


def _reference_totals(result, writer):
    keys = ("reference_attempts", "reference_returns", "prediction_context_attempts",
            "prediction_context_returns", "node_attempts", "node_returns",
            "inverse_attempts", "inverse_calls", "inverse_iterations_completed", "h_evaluations")
    totals = {key: 0 for key in keys}
    for row in result["records"]:
        work = writer.read(row["pin"])["partial_work"]
        for key in keys:
            value = work[key]
            if type(value) is not int or value < 0:
                raise AssertionError("actual independent work counter")
            totals[key] += value
    return totals


def _returned_updates(inventory, writer):
    total = 0
    for row in inventory["cases"]:
        outcome = writer.read(row["outcome"])
        result = outcome["result"]
        if type(result) is dict and "accepted_updates" in result:
            total += result["accepted_updates"]
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--expected-source-generation", required=True)
    args = parser.parse_args()
    if (len(args.expected_source_generation) != 64
            or any(c not in "0123456789abcdef" for c in args.expected_source_generation)):
        parser.error("one exact lowercase source-generation SHA256 is required")
    out = Path(args.out)
    if not out.is_absolute():
        parser.error("Runtime must bind an absolute fresh output directory")
    root = Path(__file__).absolute().parents[1]
    writer, clock = None, None
    context = dict(status="BOOTSTRAP", started_ns=STARTED_NS,
                   scientific_deadline_ns=STARTED_NS + 90_000_000_000,
                   process_id=os.getpid(), expected_source_generation=args.expected_source_generation)
    try:
        limits = _limits()
        from direct13_records import Clock, Writer
        _module_source(sys.modules["direct13_records"],
                       root / "qualification_direct13_v1" / "direct13_records.py")
        clock = Clock(STARTED_NS)
        writer = Writer(out, clock)
        before = _source_snapshot(root)
        source_before = writer.save("SOURCE_BEFORE.json", before)
        context["source_before"] = source_before
        if before["generation"] != args.expected_source_generation:
            raise CohortFailure("frozen source generation mismatch")
        import numpy as np
        environment = dict(python=sys.version, numpy=np.__version__, platform=sys.platform,
            pid=os.getpid(), thread_environment={key: os.environ[key] for key in THREAD_KEYS},
            resource_limits=limits, monotonic_clock=time.get_clock_info("monotonic").implementation,
            started_ns=STARTED_NS, scientific_deadline_ns=clock.deadline_ns,
            outer_wall_limit_seconds_required=120, neural_model_inputs=False)
        environment_pin = writer.save("ENVIRONMENT.json", environment)
        from direct13_fixtures import specifications, REFERENCE_TARGETS
        _module_source(sys.modules["direct13_fixtures"],
                       root / "qualification_direct13_v1" / "direct13_fixtures.py")
        specs = specifications()
        fixture_pin = writer.save("FIXTURE_SPECIFICATIONS.json",
            dict(cases=specs, reference_targets=REFERENCE_TARGETS, prepared_before_core_import=True))
        context["fixture_specifications"] = fixture_pin
        if any(name == "direct_ndu_residual_training_v1" or
               name.startswith("direct_ndu_residual_training_v1.") for name in sys.modules):
            raise RuntimeError("candidate package was loaded before cohort admission")
        sys.path.insert(0, str(root / "science_repo"))
        import direct_ndu_residual_training_v1 as core
        from direct_ndu_residual_training_v1 import contract
        for name in ("__init__", "contract", "objective", "optimizer"):
            module = core if name == "__init__" else sys.modules[
                "direct_ndu_residual_training_v1." + name]
            _module_source(module, root / "science_repo" /
                           "direct_ndu_residual_training_v1" / (name + ".py"))
        from direct13_candidates import run_candidates
        for name in ("direct13_candidates", "direct13_candidate_checks"):
            _module_source(sys.modules[name], root / "qualification_direct13_v1" / (name + ".py"))
        context["status"] = "CANDIDATE_COHORT"
        inventory, seal = run_candidates(specs, core, contract, writer, clock, context)
        if not inventory["passed"]:
            raise CohortFailure("fixed candidate checks or counts failed; originals retained")
        context["status"] = "INDEPENDENT_REFERENCE"
        from direct13_reference import run_references
        _module_source(sys.modules["direct13_reference"],
                       root / "qualification_direct13_v1" / "direct13_reference.py")
        oracle_path = root / "reference" / "independent_decimal.py"
        oracle_spec = importlib.util.spec_from_file_location("direct13_independent_decimal", oracle_path)
        if oracle_spec is None or oracle_spec.loader is None:
            raise RuntimeError("independent reference loader")
        oracle = importlib.util.module_from_spec(oracle_spec)
        oracle_spec.loader.exec_module(oracle)
        _module_source(oracle, oracle_path)
        reference_result = run_references(REFERENCE_TARGETS, inventory, oracle,
                                          writer, clock, context)
        reference_pin = writer.save("REFERENCE_SUMMARY.json", reference_result)
        context["reference_summary"] = reference_pin
        if not reference_result["passed"]:
            raise CohortFailure("fixed independent reference checks failed; originals retained")
        context["status"] = "SOURCE_AFTER"
        after = _source_snapshot(root)
        after_pin = writer.save("SOURCE_AFTER.json", after)
        context["source_after"] = after_pin
        if after["generation"] != before["generation"]:
            raise CohortFailure("source generation changed across actual cohort")
        elapsed = time.monotonic_ns() - STARTED_NS
        usage = resource.getrusage(resource.RUSAGE_SELF)
        summary = dict(schema="hepta.direct-ndu-direct13-result.v1",
            status="PASS_BINARY64_DIAGNOSTIC", candidate_ledger=inventory["ledger"],
            candidate_originals_seal=seal, reference_summary=reference_pin,
            reference_ledger=reference_result["ledger"],
            reference_work_totals=_reference_totals(reference_result, writer),
            returned_accepted_updates=_returned_updates(inventory, writer),
            actual_elapsed_ns=elapsed, process_cpu_seconds=time.process_time(),
            user_cpu_seconds=usage.ru_utime, system_cpu_seconds=usage.ru_stime,
            maximum_rss_platform_units=usage.ru_maxrss, process_id=os.getpid(),
            source_before=source_before, source_after=after_pin,
            source_generation=before["generation"], environment=environment_pin,
            fixture_specifications=fixture_pin, strict_global_gap=None,
            natural_law_calibration=None, net_utility_improvement=None,
            external_native_solver_calls=0, neural_model_forward_calls=0,
            full_stem_updates=0, execution_permission="DENY_ALL",
            claim_scope="fixed synthetic numerical and retention qualification only",
            actual_pass_requires_exit_zero_complete_and_no_FAILED=True)
        summary_pin = writer.save("QUALIFICATION.json", summary)
        index = writer.save("ORIGINALS.json", dict(files=list(writer.saved),
            write_attempts=list(writer.attempts), reserved_bytes=writer.reserved_bytes,
            source_generation=before["generation"], includes_full_numeric_words=True,
            self_and_terminal_records_are_in_outer_runtime_inventory=True))
        terminal = writer.save("COMPLETE.json", dict(schema="hepta.direct-ndu-direct13-complete.v1",
            qualification=summary_pin, originals=index, source_generation=before["generation"],
            phase_complete=True, success_requires_actual_exit_zero=True,
            prefix_alone_is_not_final=True))
        context.update(status="COMPLETE_RECORD_WRITTEN", terminal=terminal)
        clock.check()
        print(json.dumps(dict(status="PASS_BINARY64_DIAGNOSTIC",
            qualification=summary_pin, originals=index, complete=terminal),
            sort_keys=True, separators=(",", ":")), flush=True)
        return 0
    except BaseException as error:
        context["status"] = "FAILED"
        if writer is not None:
            pending = writer.pending
            if writer.first_error is None and not any(
                    x["path"] in ("SOURCE_AFTER.json", "SOURCE_AFTER_FAILURE.json")
                    for x in writer.attempts):
                try:
                    observation = _source_snapshot(root)
                    context["source_after_failure"] = writer.save(
                        "SOURCE_AFTER_FAILURE.json", observation, deadline=False)
                except BaseException as secondary:
                    writer.note_secondary("failure_source_observation", secondary)
                finally:
                    writer.pending = pending
            writer.fail(error, context)
        traceback.print_exception(type(error), error, error.__traceback__, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
