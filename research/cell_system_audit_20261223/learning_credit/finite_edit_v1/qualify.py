"""Frozen finite-edit qualification: real native replay, exact loss, retained failures."""

import argparse
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import platform
import shutil
import sys
import time
import traceback

from finite_edit import Episode, STEPS, assess, propose, replay, select
from native_client import Kernel, Q, require, sha
from reference import certificate, check_named_cases, check_replay

SOURCES = ("PROTOCOL.json", "KERNEL_REFERENCE.json", "THEORY_ZH.md", "native_client.py",
           "finite_edit.py", "reference.py", "qualify.py")


def qualify(kernel, protocol, report):
    require(tuple(protocol["step_sizes_q24"]) == STEPS and protocol["proposal_policies"] == ["full", "diagonal"],
            "frozen proposal order")
    require(len(protocol["episodes"]) == protocol["planned_episode_count"] == 10, "episode plan")
    proposal_wall = proposal_cpu = selection_wall = selection_cpu = 0
    candidate_count = certificates = 0
    reasons = Counter()
    first = None
    for record in protocol["episodes"]:
        episode = Episode.from_record(record)
        row = dict(name=episode.name, context=episode.binding, parameter_version=episode.version, policies={})
        report["episodes"].append(row)
        baseline = replay(kernel, episode, episode.theta, "baseline", "baseline")
        row["baseline"] = baseline
        check_replay(episode, baseline)
        residual = baseline["final"][1] - episode.target
        views = {"full": baseline["final"][4:6], "diagonal": (0, baseline["final"][7])}
        plans = {}
        # Freeze both complete candidate sets before evaluating any candidate.
        for policy in protocol["proposal_policies"]:
            start, cpu = time.perf_counter_ns(), time.process_time_ns()
            plans[policy] = propose(episode, residual, views[policy], policy)
            wall, used_cpu = time.perf_counter_ns() - start, time.process_time_ns() - cpu
            proposal_wall += wall
            proposal_cpu += used_cpu
            row["policies"][policy] = dict(trace_view_q24=views[policy], candidates=[],
                                            proposal_wall_ns=wall, proposal_cpu_ns=used_cpu)
        if first is None:
            first = (episode, baseline, plans["full"][0])
        for policy, proposals in plans.items():
            policy_row = row["policies"][policy]
            for proposal in proposals:
                value = assess(kernel, episode, proposal, baseline)
                policy_row["candidates"].append(value)
                check_replay(episode, value["evaluation"], baseline)
                value["finite_edit_certificate"] = certificate(episode, baseline, value["evaluation"], views[policy])
                candidate_count += 1
                certificates += 1
                reasons[value["reason"]] += 1
            start, cpu = time.perf_counter_ns(), time.process_time_ns()
            selected = select(episode, baseline, policy_row["candidates"])
            selection_wall += time.perf_counter_ns() - start
            selection_cpu += time.process_time_ns() - cpu
            policy_row["selection"] = selected
            require(selected["loss_numerator"] <= baseline["loss_numerator"], "selection monotonicity")
            if selected["accepted"]:
                require(selected["loss_numerator"] < baseline["loss_numerator"], "strict acceptance")
            else:
                require(selected["theta"] == episode.theta, "rejection keeps original parameters")
        if "diagnostic_witness_theta_q24" in record:
            witness = replay(kernel, episode, tuple(record["diagnostic_witness_theta_q24"]), "witness", "diagnostic-only")
            check_replay(episode, witness, baseline)
            row["diagnostic_witness"] = dict(evaluation=witness, eligible_for_policy_selection=False,
                                              finite_edit_certificate=certificate(episode, baseline, witness, views["full"]))
            certificates += 1
    episode, baseline, proposal = first
    before = dict(kernel.calls)
    rejected = 0
    for bad in (replace(proposal, context="different-context"),
                replace(proposal, parent_version="different-parameter-version"),
                replace(proposal, theta=(Q + 1, 0))):
        try:
            assess(kernel, episode, bad, baseline)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError("invalid binding or parameter domain accepted")
        require(dict(kernel.calls) == before, "invalid candidate dispatched native work")
    require(rejected == protocol["planned_invalid_binding_rejections"] == 3, "binding rejection plan")
    require(candidate_count == protocol["planned_candidate_evaluations"] == 60, "candidate plan")
    require(dict(kernel.calls) == dict(baseline=23, candidate=138, witness=2), "native cost attribution")
    require(sum(kernel.calls.values()) == protocol["planned_native_calls"] == 163, "complete finite budget")
    check_named_cases(report["episodes"], require)
    replay_groups = dict(baseline=[row["baseline"] for row in report["episodes"]],
                         candidate=[item["evaluation"] for row in report["episodes"]
                                    for policy in row["policies"].values() for item in policy["candidates"]],
                         witness=[row["diagnostic_witness"]["evaluation"] for row in report["episodes"] if "diagnostic_witness" in row])
    report.update(candidate_evaluations=candidate_count, finite_edit_bound_checks=certificates,
                  invalid_binding_rejections=rejected, candidate_reason_counts=dict(reasons),
                  proposal_cost=dict(wall_ns=proposal_wall, process_cpu_ns=proposal_cpu, native_calls=0),
                  selection_cost=dict(wall_ns=selection_wall, process_cpu_ns=selection_cpu, native_calls=0),
                  replay_cost_by_phase={phase: {key: sum(value[key] for value in values)
                                       for key in ("wall_ns", "cpu_ns", "native_calls")} for phase, values in replay_groups.items()},
                  policy_selections={p: dict(accepted=sum(row["policies"][p]["selection"]["accepted"] for row in report["episodes"]),
                                            total=len(report["episodes"])) for p in ("full", "diagonal")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kernel-source", type=Path, required=True)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    source = Path(__file__).resolve().parent
    started, cpu, kernel = time.perf_counter_ns(), time.process_time_ns(), None
    report = dict(schema="hepta.cell-credit.finite-edit.qualification.v1", status="FAIL", episodes=[],
                  argv=sys.argv, python=sys.version, platform=platform.platform(), training_updates=0,
                  T_D_E_reads=0, production_commits=0, new_hia_builds=0,
                  loss="exact integer squared residual divided by 2*Q^2; Q=2^24",
                  scope="Restricted local parameter selections; Python proposals and acceptance, real pinned B3 native forward; not general training or RSI")
    try:
        frozen = {name: sha(source / name) for name in SOURCES}
        snapshot = args.output / "source_snapshot"
        snapshot.mkdir()
        for name in SOURCES:
            shutil.copyfile(source / name, snapshot / name)
        shutil.copyfile(source / "PROTOCOL.json", args.output / "PROTOCOL_AT_START.json")
        protocol = json.loads((source / "PROTOCOL.json").read_bytes())
        kernel_reference = json.loads((source / "KERNEL_REFERENCE.json").read_bytes())
        with (args.output / "NATIVE_TRACE.jsonl").open("x") as trace:
            kernel = Kernel(args.kernel_source, args.kernel_build, kernel_reference, trace, protocol["planned_native_calls"])
            kernel.snapshot(args.output / "kernel_snapshot")
            qualify(kernel, protocol, report)
            kernel.guard_identity()
            require(frozen == {name: sha(source / name) for name in SOURCES}, "finite-edit source changed")
            report.update(status="PASS", source_files=frozen, kernel_library_sha256=kernel_reference["library_sha256"],
                          original_compiler_sha256=kernel_reference["compiler_sha256"])
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        if kernel is not None:
            report.update(native_calls=sum(kernel.calls.values()), native_calls_by_phase=dict(kernel.calls),
                          ctypes_call_wall_ns_by_phase=dict(kernel.call_wall_ns),
                          kernel_identity_checks=kernel.identity_checks, kernel_identity_wall_ns=kernel.identity_wall_ns)
        report.update(wall_ns=time.perf_counter_ns() - started, process_cpu_ns=time.process_time_ns() - cpu)
        with (args.output / "QUALIFICATION.json").open("x") as stream:
            json.dump(report, stream, indent=2)
            stream.write("\n")
        summary = {key: value for key, value in report.items() if key not in ("episodes", "argv", "source_files")}
        with (args.output / "SUMMARY.json").open("x") as stream:
            json.dump(summary, stream, indent=2)
            stream.write("\n")
        print(json.dumps({key: report[key] for key in ("status", "native_calls", "candidate_evaluations",
                                                      "policy_selections", "wall_ns", "error") if key in report}))


if __name__ == "__main__":
    main()
