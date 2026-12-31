"""Linux qualification entry; no candidate call is made at module import."""

import argparse
import json
import os
import resource
import sys
from time import monotonic_ns, process_time_ns

from .q_clock import PhaseClock
from .q_contract import AS_BYTES, FILE_CAP, NORMAL_FILES, PHASE_NS
from .q_evidence import Evidence, Failure
from .q_run import initial_report, run
from .q_wire import require


def resources():
    affinity = sorted(os.sched_getaffinity(0))
    address_space = resource.getrlimit(resource.RLIMIT_AS)
    file_size = resource.getrlimit(resource.RLIMIT_FSIZE)
    require(sys.version_info[:2] == (3, 12), "PYTHON_3_12_REQUIRED")
    require(len(affinity) == 1, "ONE_CPU_AFFINITY_REQUIRED")
    require(address_space == (AS_BYTES, AS_BYTES), "AS_512_MIB_REQUIRED")
    require(file_size == (FILE_CAP, FILE_CAP), "FSIZE_2_MIB_REQUIRED")
    usage = resource.getrusage(resource.RUSAGE_SELF)
    return {"python_version": sys.version, "affinity": affinity,
            "address_space": list(address_space), "file_size": list(file_size),
            "ru_maxrss_kib": usage.ru_maxrss,
            "aggregate_cgroup_limit": None,
            "resource_scope": "Observed process affinity/rlimits; no aggregate claim."}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-root", required=True)
    parser.add_argument("--source-freeze", required=True)
    parser.add_argument("--source-freeze-sha256", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args(argv)
    clock, failure = PhaseClock(), Failure()
    report = initial_report()
    evidence = None
    cpu_started = process_time_ns()
    try:
        clock.install()
        report["resources_before"] = resources()
        evidence = Evidence(args.output)
        run(args.source_root, args.source_freeze, args.source_freeze_sha256,
            evidence, clock, report)
        clock.check()
        report["resources_after"] = resources()
        require(report["resources_after"]["affinity"] == report["resources_before"]["affinity"],
                "AFFINITY_CHANGED")
        timing = {
            "schema": "hepta.trainable-critic-qualification.host-timing.v1",
            "phase": clock.snapshot(), "cpu_ns": process_time_ns() - cpu_started,
            "host_intervals": report["host_intervals"],
            "candidate_calls": report["candidate_calls_attempted"],
            "reference_calls": report["reference_calls_attempted"],
            "scope": "Main after CLI parsing through final semantic/source/resource checks; startup/import/CLI and later writes/stdout excluded.",
            "full_host_cost": None, "native_work_equivalence": None,
        }
        evidence.put("HOST_TIMING.json", timing, clock)
        report["passed"] = True
        report["status"] = "PASSED_FIXED_32_CASES"
        report["phase_before_final_output"] = clock.snapshot()
        evidence.put("QUALIFICATION.json", report, clock)
        before_terminal = evidence.inventory(clock)
        require({row["path"] for row in before_terminal} == NORMAL_FILES - {"TERMINAL_GATE.json"},
                "EXACT_PRETERMINAL_FILE_SET")
        evidence.put("TERMINAL_GATE.json", {
            "schema": "hepta.trainable-critic-qualification.terminal-gate.v1",
            "passed": True, "qualification_passed": True, "phase": clock.snapshot(),
            "files_before_this_record": before_terminal,
            "expected_final_file_count": len(NORMAL_FILES),
            "actual_exit_zero_and_supervisor_required": True,
            "execution_authority": "DENY_ALL",
        }, clock)
        final_rows = evidence.inventory(clock)
        require({row["path"] for row in final_rows} == NORMAL_FILES,
                "EXACT_NORMAL_FILE_SET")
        clock.check()
        print(json.dumps({
            "schema": "hepta.trainable-critic-qualification.stdout.v1",
            "passed": True, "candidate_calls": 32, "reference_calls": 10,
            "files": len(final_rows), "phase": clock.snapshot(),
            "actual_exit_zero_and_supervisor_required": True,
        }, sort_keys=True, allow_nan=False), flush=True)
        clock.check()
        require(clock.snapshot()["elapsed_ns"] < PHASE_NS, "FINAL_PHASE_ELAPSED")
    except BaseException as error:
        failure.remember("qualification", error)
    # All post-catch operations preserve the first primary and its traceback.
    try:
        clock.disarm()
    except BaseException as error:
        failure.remember("clock.disarm", error)
    try:
        clock.check()
    except BaseException as error:
        failure.remember("final.clock", error)
    if failure.primary is not None:
        try:
            report["passed"] = False
            report["status"] = "FAILED_OR_INCOMPLETE"
            report["phase_at_failure"] = clock.snapshot()
            try:
                print(json.dumps({"qualification_failure": failure.snapshot()},
                                 sort_keys=True, allow_nan=False), file=sys.stderr, flush=True)
            except BaseException as error:
                failure.remember("diagnostic.stderr", error)
            if evidence is not None:
                if "HOST_TIMING.json" not in evidence.created:
                    evidence.preserve("HOST_TIMING.json", {
                        "phase": clock.snapshot(), "cpu_ns": process_time_ns() - cpu_started,
                        "host_intervals": report["host_intervals"], "full_host_cost": None,
                        "scope": "Failed partial execution, no completed phase duration asserted.",
                    }, failure)
                if "QUALIFICATION.json" not in evidence.created:
                    report["failure"] = failure.snapshot()
                    evidence.preserve("QUALIFICATION.json", report, failure)
                if "TERMINAL_GATE.json" not in evidence.created:
                    evidence.preserve("TERMINAL_GATE.json", {
                        "schema": "hepta.trainable-critic-qualification.terminal-gate.v1",
                        "passed": False, "qualification_passed": False,
                        "phase": clock.snapshot(), "failure": failure.snapshot(),
                        "execution_authority": "DENY_ALL",
                    }, failure)
                actual_rows = None
                try:
                    actual_rows = evidence.inventory()
                except BaseException as error:
                    failure.remember("failure.inventory", error)
                evidence.preserve("FAILURE.json", {
                    "schema": "hepta.trainable-critic-qualification.failure.v1",
                    "passed": False, "failure": failure.snapshot(),
                    "phase": clock.snapshot(), "retained_before_this_file": actual_rows,
                    "candidate_calls_attempted": report["candidate_calls_attempted"],
                    "reference_calls_attempted": report["reference_calls_attempted"],
                    "candidate_cases": report["candidate_cases"],
                    "reference_cases": report["reference_cases"],
                    "earlier_pass_records_do_not_override_failed_exit": True,
                    "full_host_cost": None, "execution_authority": "DENY_ALL",
                }, failure)
        except BaseException as error:
            failure.remember("failure.finalization", error)
        failure.raise_first()
    return 0
