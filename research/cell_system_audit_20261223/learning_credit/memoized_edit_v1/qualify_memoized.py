"""Unchanged finite-edit cases plus separately costed cache boundary checks."""

from collections import Counter
from dataclasses import replace
import json
import time

from finite_edit import Episode, propose, select
from memoized_edit import MemoizedReplay, assess_cached
from native_client import Q, require
from reference import certificate, check_named_cases, check_replay


def same(value, expected, label):
    require(json.loads(json.dumps(value)) == expected, f"reference parity: {label}")


def same_evaluation(value, expected):
    fields = ("theta", "context", "parent_version", "path", "final", "loss_numerator")
    same({key: value[key] for key in fields}, {key: expected[key] for key in fields}, "native trajectory and loss")


def core(cache, protocol, expected, report):
    require(expected["status"] == "PASS" and len(protocol["episodes"]) == len(expected["episodes"]) == 10,
            "fixed qualified reference")
    counts, proposal_cost, selection_cost = Counter(), Counter(), Counter()
    for record, old in zip(protocol["episodes"], expected["episodes"], strict=True):
        episode = Episode.from_record(record)
        require(episode.name == old["name"], "same episode order")
        row = dict(name=episode.name, context=episode.binding, parameter_version=episode.version, policies={})
        report["episodes"].append(row)
        baseline = cache.evaluate(episode, episode.theta, "baseline", "baseline")
        row["baseline"] = baseline
        check_replay(episode, baseline)
        same_evaluation(baseline, old["baseline"])
        views = {"full": baseline["final"][4:6], "diagonal": (0, baseline["final"][7])}
        plans = {}
        # Both complete candidate sets are fixed before any candidate is evaluated.
        for policy in protocol["proposal_policies"]:
            start, cpu = time.perf_counter_ns(), time.process_time_ns()
            plans[policy] = propose(episode, baseline["final"][1] - episode.target, views[policy], policy)
            proposal_cost["wall_ns"] += time.perf_counter_ns() - start
            proposal_cost["process_cpu_ns"] += time.process_time_ns() - cpu
            row["policies"][policy] = dict(trace_view_q24=views[policy], candidates=[])
        for policy, proposals in plans.items():
            policy_row, old_policy = row["policies"][policy], old["policies"][policy]
            same(views[policy], old_policy["trace_view_q24"], "trace view")
            for proposal, old_candidate in zip(proposals, old_policy["candidates"], strict=True):
                value = assess_cached(cache, episode, proposal, baseline)
                policy_row["candidates"].append(value)
                check_replay(episode, value["evaluation"], baseline)
                value["finite_edit_certificate"] = certificate(episode, baseline, value["evaluation"], views[policy])
                same(value["proposal"], old_candidate["proposal"], "unchanged proposal")
                same_evaluation(value["evaluation"], old_candidate["evaluation"])
                same(value["reason"], old_candidate["reason"], "candidate reason")
                same(value["finite_edit_certificate"], old_candidate["finite_edit_certificate"], "finite edit certificate")
                counts[value["reason"]] += 1
            start, cpu = time.perf_counter_ns(), time.process_time_ns()
            chosen = select(episode, baseline, policy_row["candidates"])
            selection_cost["wall_ns"] += time.perf_counter_ns() - start
            selection_cost["process_cpu_ns"] += time.process_time_ns() - cpu
            policy_row["selection"] = chosen
            same(chosen, old_policy["selection"], "unchanged selection")
            require(chosen["loss_numerator"] <= baseline["loss_numerator"], "original local monotonicity")
        if "diagnostic_witness_theta_q24" in record:
            witness = cache.evaluate(episode, tuple(record["diagnostic_witness_theta_q24"]), "witness", "diagnostic-only")
            check_replay(episode, witness, baseline)
            same_evaluation(witness, old["diagnostic_witness"]["evaluation"])
            bound = certificate(episode, baseline, witness, views["full"])
            same(bound, old["diagnostic_witness"]["finite_edit_certificate"], "diagnostic bound")
            row["diagnostic_witness"] = dict(evaluation=witness, eligible_for_policy_selection=False,
                                              finite_edit_certificate=bound)
    check_named_cases(report["episodes"], require)
    metrics = cache.metrics()
    require(metrics["requests"] == 71 and metrics["counts"] == dict(hit=39, miss=32), "core reuse plan")
    require(metrics["native_calls_by_request_group"] == dict(baseline=23, candidate=63, witness=2), "core native plan")
    require(metrics["entries"] == 32 and sum(counts.values()) == 60, "complete candidate plan")
    same(dict(counts), expected["candidate_reason_counts"], "all preserved negative cases")
    selections = {p: dict(accepted=sum(r["policies"][p]["selection"]["accepted"] for r in report["episodes"]),
                          total=len(report["episodes"])) for p in ("full", "diagonal")}
    same(selections, expected["policy_selections"], "all policy outcomes")
    report.update(core_cache=metrics, core_native_calls=88, reference_native_calls=expected["native_calls"],
                  saved_core_native_calls=expected["native_calls"] - 88, candidate_evaluations=60,
                  matched_evaluations=71, matched_policy_selections=20, finite_edit_bound_checks=61,
                  candidate_reason_counts=dict(counts), policy_selections=selections,
                  proposal_cost=dict(proposal_cost, native_calls=0), selection_cost=dict(selection_cost, native_calls=0))


def boundaries(cache, protocol, report):
    kernel, trace = cache.kernel, cache.trace
    original = Episode.from_record(protocol["episodes"][0])
    rows = report["boundary_checks"] = []
    changes = (
        ("new_parameter_version", replace(original, version=original.version + ":new"), original.theta),
        ("new_target", replace(original, target=original.target - 1), original.theta),
        ("new_initial_state", replace(original, initial=(1, 0)), original.theta),
        ("new_input_sequence", replace(original, inputs=((Q - 1, 0), *original.inputs[1:])), original.theta),
        ("new_matrix_sequence", replace(original, matrices=((Q // 2 - 1, Q // 4, Q // 2), *original.matrices[1:])), original.theta),
        ("new_actual_theta", original, (1, 0)),
    )
    before = sum(kernel.calls.values())
    for label, episode, theta in changes:
        value = cache.evaluate(episode, theta, "boundary", label)
        check_replay(episode, value)
        require(not value["provenance"]["cache_hit"] and value["native_calls"] == 2, f"miss required: {label}")
        rows.append(dict(name=label, evaluation=value))
    equal_clone = Episode.from_record(protocol["episodes"][0])
    require(equal_clone is not original and equal_clone == original, "equal distinct immutable context")
    for label in ("equal_context_clone", "caller_mutation_first_read", "caller_mutation_second_read"):
        value = cache.evaluate(equal_clone, equal_clone.theta, "boundary", label)
        check_replay(equal_clone, value)
        require(value["provenance"]["cache_hit"] and value["native_calls"] == 0, f"hit required: {label}")
        rows.append(dict(name=label, evaluation=value.copy()))
        if label == "caller_mutation_first_read":
            value["final"], value["path"], value["loss_numerator"] = (123,) * 8, (), -1
            value["provenance"] = dict(execution_id="caller-only")
    require(cache.metrics()["entries"] == 38 and cache.metrics()["counts"] == dict(hit=42, miss=38), "main cache plan")

    def rejects(label, action, expected_error):
        calls = sum(kernel.calls.values())
        try:
            action()
        except ValueError as error:
            require(str(error) == expected_error, f"specific rejection: {label}")
            rows.append(dict(name=label, rejected=True, error=str(error), native_calls=0))
        else:
            raise AssertionError(f"accepted invalid cache request: {label}")
        require(sum(kernel.calls.values()) == calls, f"rejected before native: {label}")

    rejects("invalid_parameter_domain", lambda: cache.evaluate(original, (Q + 1, 0), "boundary", "invalid-theta"),
            "parameter domain")
    saved_reference = kernel.reference
    try:
        kernel.reference = dict(saved_reference, library_sha256="0" * 64)
        rejects("changed_kernel_reference_identity", lambda: cache.evaluate(original, original.theta, "boundary", "changed-kernel"),
                "kernel reference identity changed")
    finally:
        kernel.reference = saved_reference
    small = MemoizedReplay(kernel, trace, name="capacity-one", capacity=1)
    value = small.evaluate(original, original.theta, "boundary", "fresh-capacity-one-baseline")
    check_replay(original, value)
    rows.append(dict(name="fresh_capacity_one_cache_baseline", evaluation=value))
    rejects("capacity_exhausted", lambda: small.evaluate(changes[0][1], original.theta, "boundary", "over-capacity"),
            "cache capacity exhausted")
    require(sum(kernel.calls.values()) - before == 14, "separate boundary budget")
    require(dict(kernel.calls) == dict(baseline=23, candidate=63, witness=16), "all real native calls")
    report.update(boundary_native_calls=14, final_main_cache=cache.metrics(), capacity_one_cache=small.metrics(),
                  total_actual_native_replays=39, total_cache_hits=42, total_served_evaluations=81,
                  zero_native_rejections=3)
