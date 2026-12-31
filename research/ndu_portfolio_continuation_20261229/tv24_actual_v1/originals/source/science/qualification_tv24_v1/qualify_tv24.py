"""One TV-law qualification process; no reference imports before candidate retention."""
import time
STARTED_NS = time.monotonic_ns()
import os
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import importlib
import json
from pathlib import Path
import resource
import stat
import traceback

SOURCE_SCHEMA = "hepta.tv24-qualification-source.v1"
SOURCE_FILES = (
    "qualification_tv24_v1/PROTOCOL_V1_ZH.md",
    "qualification_tv24_v1/qualify_tv24.py",
    "qualification_tv24_v1/tv24_candidates.py",
    "qualification_tv24_v1/tv24_fixtures.py",
    "qualification_tv24_v1/tv24_records.py",
    "qualification_tv24_v1/tv24_references.py",
    "qualification_tv24_v1/tv24_transport_reference.py",
    "qualification_tv24_v1/tv24_vertex_reference.py",
    "science_repo/tv_robust_joint_law_v1/__init__.py",
    "science_repo/tv_robust_joint_law_v1/exact_law.py",
)


class CohortFailure(RuntimeError):
    pass


def _limits():
    if not sys.platform.startswith("linux"):
        raise RuntimeError("this finite qualification entry requires the bound Linux runtime")
    applied = {}
    for name, kind, maximum in (("cpu_seconds", resource.RLIMIT_CPU, 60),
                               ("address_space_bytes", resource.RLIMIT_AS, 512 * 1024 * 1024)):
        soft, hard = resource.getrlimit(kind)
        limit = min([maximum] + [value for value in (soft, hard)
                                 if value != resource.RLIM_INFINITY])
        if limit <= 0:
            raise RuntimeError("positive existing resource allowance")
        resource.setrlimit(kind, (limit, limit))
        applied[name] = list(resource.getrlimit(kind))
    return applied


def _key(value):
    return (value.st_dev, value.st_ino, value.st_mode, value.st_nlink,
            value.st_size, value.st_mtime_ns, value.st_ctime_ns)


def _source_snapshot(root, clock, *, deadline=True):
    records, total = [], 0
    for relative in SOURCE_FILES:
        if deadline:
            clock.check()
        path = root / relative
        cursor = Path(path.anchor)
        for part in path.parts[1:]:
            cursor = cursor / part
            if cursor.is_symlink():
                raise ValueError("source symlink rejected")
        before = path.lstat()
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or not 0 <= before.st_size <= 65536):
            raise ValueError("bounded regular single-link source required")
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        primary = None
        try:
            opened = os.fstat(descriptor)
            raw = bytearray()
            while len(raw) <= 65536:
                block = os.read(descriptor, min(16384, 65537 - len(raw)))
                if not block:
                    break
                raw.extend(block)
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
        if (len(raw) != before.st_size or len(raw) > 65536
                or len({_key(item) for item in (before, opened, after_fd, after_path)}) != 1):
            raise RuntimeError("source changed during bounded observation")
        total += len(raw)
        if total > 1 << 20:
            raise ValueError("complete source byte cap")
        records.append(dict(path=relative, bytes=len(raw),
            sha256=hashlib.sha256(raw).hexdigest(), text=raw.decode("utf-8")))
    pins = [{key: record[key] for key in ("path", "bytes", "sha256")} for record in records]
    encoded = json.dumps(dict(schema=SOURCE_SCHEMA, files=pins), sort_keys=True,
                         ensure_ascii=True, separators=(",", ":")).encode("utf-8")
    return dict(schema=SOURCE_SCHEMA, generation=hashlib.sha256(encoded).hexdigest(),
        files=records, bytes=total, atomic_snapshot_against_hostile_same_uid_writer=False)


def _module_source(module, expected):
    if Path(module.__file__).resolve() != expected.resolve():
        raise RuntimeError("loaded module differs from exact frozen source")


def _ledger_from_originals(inventory, references, writer):
    candidate = dict(public_calls=0, checkpoint_attempts=0, sort_pair_decisions=0,
                     sort_assignments=0, cdf_coordinates=0, verification_coordinates=0)
    reference = dict(public_calls=0, checkpoint_attempts=0, groups_completed=0,
                     pivot_attempts=0, eliminated_rows=0, constraint_evaluations=0,
                     completed_moves=0, batches_emitted=0)
    for row in inventory["cases"]:
        original = writer.read(row["outcome"])
        candidate["public_calls"] += int(original["call_started"])
        candidate["checkpoint_attempts"] += original["meter"]["checkpoint_attempts"]
        for key in ("sort_pair_decisions", "sort_assignments", "cdf_coordinates",
                    "verification_coordinates"):
            candidate[key] += original["work"].get(key, 0)
    for row in references["records"]:
        original = writer.read(row["outcome"])
        reference["public_calls"] += int(original["call_started"])
        reference["checkpoint_attempts"] += original["meter"]["checkpoint_attempts"]
        for key in ("groups_completed", "pivot_attempts", "eliminated_rows",
                    "constraint_evaluations", "completed_moves", "batches_emitted"):
            reference[key] += original["partial_work"].get(key, 0)
    if (candidate["public_calls"] != inventory["ledger"]["public_calls"]
            or candidate["checkpoint_attempts"] != inventory["ledger"]["checkpoint_attempts"]
            or reference["public_calls"] != references["ledger"]["public_calls"]
            or reference["checkpoint_attempts"] != references["ledger"]["checkpoint_attempts"]):
        raise AssertionError("global counters agree with complete actual call originals")
    return dict(candidate=candidate, reference=reference)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--expected-source-generation", required=True)
    args = parser.parse_args()
    if (len(args.expected_source_generation) != 64
            or any(char not in "0123456789abcdef" for char in args.expected_source_generation)):
        parser.error("one exact lowercase source-generation SHA256 required")
    out = Path(args.out)
    if not out.is_absolute():
        parser.error("Runtime must bind an absolute fresh output directory")
    root = Path(__file__).absolute().parents[1]
    writer, clock = None, None
    context = dict(status="BOOTSTRAP", process_id=os.getpid(), started_ns=STARTED_NS,
        scientific_deadline_ns=STARTED_NS + 30_000_000_000,
        expected_source_generation=args.expected_source_generation)
    try:
        limits = _limits()
        from tv24_records import Clock, Writer
        _module_source(sys.modules["tv24_records"],
                       root / "qualification_tv24_v1" / "tv24_records.py")
        clock = Clock(STARTED_NS)
        writer = Writer(out, clock)
        before = _source_snapshot(root, clock)
        before_pin = writer.save("SOURCE_BEFORE.json", before)
        context["source_before"] = before_pin
        if before["generation"] != args.expected_source_generation:
            raise CohortFailure("frozen complete source generation mismatch")
        environment_pin = writer.save("ENVIRONMENT.json", dict(
            python=sys.version, executable=sys.executable, platform=sys.platform,
            process_id=os.getpid(), resource_limits=limits, requested_cpus=1,
            pure_stdlib=True, started_ns=STARTED_NS, scientific_deadline_ns=clock.deadline_ns,
            monotonic_clock=time.get_clock_info("monotonic").implementation,
            required_outer_seconds=60, interpreter_is_bound_by_outer_Runtime=True))
        from tv24_fixtures import specifications
        _module_source(sys.modules["tv24_fixtures"],
                       root / "qualification_tv24_v1" / "tv24_fixtures.py")
        specs = specifications()
        fixtures_pin = writer.save("FIXTURE_SPECIFICATIONS.json", dict(
            cases=specs, fixed_public_calls=24, fixed_reference_calls=10,
            prepared_before_candidate_import=True))
        context["fixtures"] = fixtures_pin
        names = ("tv24_references", "tv24_vertex_reference", "tv24_transport_reference")
        if any(name in sys.modules for name in names):
            raise RuntimeError("reference loaded before candidate originals")
        if any(name == "tv_robust_joint_law_v1"
               or name.startswith("tv_robust_joint_law_v1.") for name in sys.modules):
            raise RuntimeError("candidate was loaded before cohort admission")
        sys.path.insert(0, str(root / "science_repo"))
        import tv_robust_joint_law_v1 as core
        _module_source(core, root / "science_repo" / "tv_robust_joint_law_v1" / "__init__.py")
        _module_source(sys.modules["tv_robust_joint_law_v1.exact_law"],
                       root / "science_repo" / "tv_robust_joint_law_v1" / "exact_law.py")
        from tv24_candidates import run_candidates
        _module_source(sys.modules["tv24_candidates"],
                       root / "qualification_tv24_v1" / "tv24_candidates.py")
        context["status"] = "CANDIDATES"
        inventory, seal = run_candidates(specs, core, writer, clock, context)
        if not inventory["passed"]:
            raise CohortFailure("fixed candidate cases or counts failed; no reference execution")
        if writer.read(seal) != inventory:
            raise AssertionError("candidate seal exact readback")
        context["candidate_seal"] = seal
        context["status"] = "REFERENCES"
        for name in names:
            module = importlib.import_module(name)
            _module_source(module, root / "qualification_tv24_v1" / (name + ".py"))
        references = sys.modules["tv24_references"].run_references(
            inventory, sys.modules["tv24_vertex_reference"],
            sys.modules["tv24_transport_reference"], writer, clock, context)
        reference_pin = writer.save("REFERENCE_SUMMARY.json", references)
        context["reference_summary"] = reference_pin
        if not references["passed"]:
            raise CohortFailure("fixed complete-reference checks or counts failed")
        totals = _ledger_from_originals(inventory, references, writer)
        context["status"] = "SOURCE_AFTER"
        after = _source_snapshot(root, clock)
        after_pin = writer.save("SOURCE_AFTER.json", after)
        context["source_after"] = after_pin
        if after != before:
            raise CohortFailure("exact source snapshot changed across the actual cohort")
        usage = resource.getrusage(resource.RUSAGE_SELF)
        summary_pin = writer.save("QUALIFICATION.json", dict(
            schema="hepta.tv24-result.v1", status="PASS_EXACT_FINITE_CDF_QUALIFICATION",
            candidate_ledger=inventory["ledger"], reference_ledger=references["ledger"],
            actual_work_from_full_originals=totals, candidate_originals_seal=seal,
            reference_summary=reference_pin, fixtures=fixtures_pin, environment=environment_pin,
            source_before=before_pin, source_after=after_pin,
            source_generation=before["generation"], process_id=os.getpid(),
            actual_elapsed_ns=time.monotonic_ns() - STARTED_NS,
            actual_process_cpu_ns=time.process_time_ns(),
            user_cpu_seconds_hex=usage.ru_utime.hex(), system_cpu_seconds_hex=usage.ru_stime.hex(),
            maximum_rss_platform_units=usage.ru_maxrss,
            natural_calibration=None, future_drift=None, global_coupled_row_extrema=None,
            actual_legacy_32bit_consumer_admission=False, inverse_h_numeric_enclosure=None,
            net_natural_utility_improvement=None, external_native_calls=0,
            model_forward_calls=0, training_updates=0,
            claim_scope="fixed synthetic exact-law, CDF, error and retention qualification",
            actual_pass_requires_exit_zero_complete_and_no_FAILED=True))
        index = writer.save("ORIGINALS.json", dict(files=list(writer.saved),
            write_attempts=list(writer.attempts), reserved_bytes=writer.reserved_bytes,
            source_generation=before["generation"], includes_full_exact_originals=True,
            self_and_terminal_are_in_outer_Runtime_inventory=True))
        terminal = writer.save("COMPLETE.json", dict(schema="hepta.tv24-complete.v1",
            qualification=summary_pin, originals=index, source_generation=before["generation"],
            phase_complete=True, success_requires_actual_exit_zero=True,
            prefix_alone_is_not_final=True))
        context.update(status="COMPLETE_RECORD_WRITTEN", terminal=terminal)
        clock.check()
        print(json.dumps(dict(status="PASS_EXACT_FINITE_CDF_QUALIFICATION",
            qualification=summary_pin, originals=index, complete=terminal),
            sort_keys=True, separators=(",", ":")), flush=True)
        clock.check()
        return 0
    except BaseException as error:
        context["status"] = "FAILED"
        if writer is not None:
            pending = writer.pending
            if writer.first_error is None and not any(
                    item["path"] in ("SOURCE_AFTER.json", "SOURCE_AFTER_FAILURE.json")
                    for item in writer.attempts):
                try:
                    observation = _source_snapshot(root, clock, deadline=False)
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
