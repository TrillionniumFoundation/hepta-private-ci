"""Registered finite host-only nonlinear routing check; no native calls or training."""
import argparse
from dataclasses import replace
from fractions import Fraction as F
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from . import state_router as router
from . import state_router_oracle as oracle
from .native_renewal import durable_json, exception_record, prepare, require, require_unoptimized
from .qualify_edit_admission import plain
from .scalable_evidence import ScaleJournal

PROTOCOL_COMMIT = "d31fff39593b0bd3826d87ab7e14a6a7217d0f23"
PROTOCOL_PATH = "research/cell_federation/hcsn_state_router/PROTOCOL.json"


class RouterJournal(ScaleJournal):
    MAX_RECORD_BYTES = 128*1024
    MAX_BYTES = 32*1024*1024
    MAX_RECORDS = 4096


def finish_checked(journal, outcome):
    original = os.fstat(journal.fd)
    snapshot = journal.finish(outcome)
    fd = os.open(journal.path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        require((before.st_dev, before.st_ino, before.st_nlink, before.st_size) ==
                (original.st_dev, original.st_ino, 1, snapshot["durable_bytes"]),
                "router final evidence identity")
        raw = handle.read(snapshot["durable_bytes"]+1)
        after = os.fstat(handle.fileno())
        path_after = os.stat(journal.path, follow_symlinks=False)
        identity = lambda item: (item.st_dev, item.st_ino, item.st_nlink, item.st_size, item.st_mtime_ns)
        require(identity(before) == identity(after) == identity(path_after),
                "router final evidence replaced or changed")
    require(len(raw) == snapshot["durable_bytes"]
            and hashlib.sha256(raw).hexdigest() == snapshot["durable_prefix_sha256"],
            "router final evidence bytes")
    return snapshot


def changed_row(version, **fields):
    return replace(version, rows=(replace(version.rows[0], **fields),)+version.rows[1:])


def bias_edit(version, amount):
    first, second = version.rows[0].biases
    return changed_row(version, biases=(first+amount, second))


def sources(root):
    paths = {Path(module.__file__).resolve() for module in tuple(sys.modules.values())
             if getattr(module, "__file__", None) and str(module.__file__).endswith(".py")}
    paths.update(root/name for name in (PROTOCOL_PATH,
        "research/cell_federation/hcsn_state_router/BOUND.md"))
    return {str(path.relative_to(root)): dict(bytes=path.stat().st_size,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            for path in sorted(paths) if root in path.parents}


def qualify(output, source_commit):
    require_unoptimized()
    root = Path(__file__).resolve().parents[4]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
    require(head == source_commit, "explicit frozen source commit")
    require(not subprocess.check_output(["git", "status", "--porcelain"], cwd=root, text=True),
            "clean source before registered execution")
    protocol_raw = (root/PROTOCOL_PATH).read_bytes()
    require(protocol_raw == subprocess.check_output(
        ["git", "show", PROTOCOL_COMMIT+":"+PROTOCOL_PATH], cwd=root), "unchanged preregistration")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    journal = cache_before = None
    metrics = dict(evaluation_attempts=0, evaluations_returned=0, local_evaluations_in_returned_outputs=0,
                   oracle_groups_attempted=0, oracle_groups_completed=0,
                   probability_evaluations_in_completed_groups=0, native_FFI_calls=0)
    observed = dict(vertices=0, edges=0, low_temperature_pairs=0, hard_top1_pairs=0, edit_probes=0)
    orders, maximum_error, maximum_drift, maximum_edge = {}, F(0), F(0), F(0)
    try:
        journal = RouterJournal(output)
        active = router.prepared_version()
        first, second = bias_edit(active, F(1, 1024)), bias_edit(active, F(1, 512))
        original_row = active.rows[0]
        shift = tuple(F((-1)**k, 8) for k in range(8))
        common = changed_row(active, biases=(F(3, 7), F(3, 7)), features=tuple(
            tuple(a+b for a, b in zip(vector, shift)) for vector in original_row.features))
        coscaled = changed_row(active, temperature=F(2), features=tuple(
            tuple(2*a for a in vector) for vector in original_row.features))
        low_temperature = changed_row(active, temperature=F(1, 8), features=tuple(
            tuple(4*a for a in vector) for vector in original_row.features))
        versions = dict(active=active, bias_first=first, bias_second=second, common_shift=common,
                        coscaled=coscaled, low_temperature=low_temperature)
        cache_before = dict(taylor=router.exp_bounds.cache_info()._asdict(),
                            alternating=oracle.negative_exponential.cache_info()._asdict())
        plan = dict(schema="hepta.hcsn.state-router.execution-plan.v1", source_commit=head,
            protocol_commit=PROTOCOL_COMMIT, protocol_sha256=hashlib.sha256(protocol_raw).hexdigest(),
            protocol=json.loads(protocol_raw), source_manifest=sources(root), versions=versions,
            actual_preparation=[prepare(float(drive), 0.) for drive in router.CONTROLS],
            gain=router.gain_bound(active), epsilon=router.EPSILON, budget=router.BUDGET, cache_before=cache_before,
            python=sys.version, platform=platform.platform(), native_FFI_calls=0,
            live_state_owner=False, scheduler_executed=False, model_training=False)
        durable_json(output/"PLAN.json", plain(plan))
        journal.append("plan", plan)

        def observe(label, state, tag):
            nonlocal maximum_error
            journal.append("evaluation_request", dict(label=label, tag=tag, state=state))
            metrics["evaluation_attempts"] += 1
            result = router.evaluate(versions[label], state)
            metrics["evaluations_returned"] += 1
            metrics["local_evaluations_in_returned_outputs"] += result.local_integer_evaluations
            journal.append("evaluation_returned", dict(label=label, tag=tag, result=result))
            metrics["oracle_groups_attempted"] += 1
            independent = oracle.inspect(versions[label], state, result, router.EPSILON)
            metrics["oracle_groups_completed"] += 1
            metrics["probability_evaluations_in_completed_groups"] += 4
            journal.append("evaluation_checked", dict(label=label, tag=tag, independent=independent))
            maximum_error = max(maximum_error, independent["physical_error_upper"])
            for p in result.probabilities:
                orders[p.order] = orders.get(p.order, 0)+1
            return result, independent

        pending, decision = router.stage(active, active, first)
        journal.append("single_bias_stage", dict(decision=decision, pending=pending))
        require(decision.accepted and decision.drift == F(3, 16384), "registered single bias")
        retained, decision = router.stage(active, pending, second)
        journal.append("aggregate_bias_stage", dict(decision=decision, retained_first=retained is pending))
        require(not decision.accepted and decision.drift == F(3, 8192)
                and retained is pending, "aggregate rejection preserves pending")
        observed["edit_probes"] += 2
        for name in ("common_shift", "coscaled"):
            decision = router.admit(active, versions[name])
            journal.append("functional_zero_edit", dict(name=name, decision=decision))
            require(decision.accepted and decision.drift == 0, "common normalized-score invariance")
            observed["edit_probes"] += 1
        invalid_maps = ((router.Q, 0, 1, 0, 0),)+active.coefficients[1:]
        for name, candidate, reason in (
            ("temperature", changed_row(active, temperature=F(1, 2)), "registered_common_circuit_gain"),
            ("support", changed_row(active, support=(1, 3)), "support_changed"),
            ("local_domain", replace(active, coefficients=invalid_maps), "local_physical_domain")):
            decision = router.admit(active, candidate)
            journal.append("edit_refused", dict(name=name, candidate=candidate, decision=decision))
            require(not decision.accepted and decision.reason == reason, "registered edit refusal")
            observed["edit_probes"] += 1
        midpoint = ((router.Q//2, router.Q//2),)*4
        flat = replace(original_row, features=(tuple(F(0) for _ in range(8)),)*2,
                       biases=(F(-4), F(4)))
        try:
            unexpected = router.probability_word(flat, midpoint, orders=(8,))
        except router.RouterError as error:
            journal.append("finite_rounding_refused", dict(row=flat, state=midpoint, orders=(8,),
                                                          exception=exception_record(error)))
            require(str(error) == "probability_rounding_unresolved", "finite exhaustion reason")
        else:
            journal.append("unexpected_probability", dict(returned=unexpected))
            raise ArithmeticError("finite rounding exhaustion was not refused")
        observed["edit_probes"] += 1

        results = {}
        for index, bits in enumerate(itertools.product((0, router.Q), repeat=8)):
            state = tuple(tuple(bits[2*i:2*i+2]) for i in range(4))
            base_result, base_oracle = observe("active", state, ("vertex", index))
            _, edited_oracle = observe("bias_first", state, ("vertex", index))
            drift = oracle.interval_distance(base_oracle["ideal_intervals"], edited_oracle["ideal_intervals"])
            journal.append("vertex_drift", dict(index=index, drift_upper=drift, bound=F(3, 16384)))
            require(drift <= F(3, 16384), "independent full-box sample functional drift")
            results[bits] = base_result.words
            maximum_drift = max(maximum_drift, drift)
            observed["vertices"] += 1
        for bits, words in results.items():
            for coordinate in range(8):
                if bits[coordinate] != 0:
                    continue
                other = bits[:coordinate]+(router.Q,)+bits[coordinate+1:]
                distance = max(F(abs(a-b), router.Q) for left, right in zip(words, results[other])
                               for a, b in zip(left, right))
                bound = router.ALPHA+2*router.EPSILON
                journal.append("cube_edge", dict(first=bits, second=other, coordinate=coordinate,
                                                output_distance=distance, allowed=bound))
                require(distance <= bound, "quantized edge gain plus implementation error")
                maximum_edge = max(maximum_edge, distance)
                observed["edges"] += 1
        interior = ((router.Q//7, router.Q//3), (router.Q//5, router.Q//2),
                    (2*router.Q//3, router.Q//11), (router.Q, router.Q//13))
        baseline, _ = observe("active", interior, "invariance")
        for name in ("common_shift", "coscaled"):
            result, _ = observe(name, interior, "invariance")
            require(result.words == baseline.words and result.probabilities == baseline.probabilities,
                    "actual common-score invariance")

        low_gains, top_gains = [], []
        decision = router.admit(active, low_temperature)
        journal.append("low_temperature_admission", dict(decision=decision))
        require(not decision.accepted, "low temperature gain refusal")
        db, g, rb, da, ra = active.coefficients[0]
        for exponent in json.loads(protocol_raw)["planned_checks"]["counterexample_exponents"]:
            h = F(1, 2**exponent)
            pair = tuple(((router.Q//2, int((F(1, 2)+sign*h)*router.Q)), (0, router.Q//2),
                          (router.Q, router.Q//2), (router.Q//2, router.Q//2)) for sign in (-1, 1))
            journal.append("counterexample_request", dict(exponent=exponent, states=pair))
            metrics["oracle_groups_attempted"] += 1
            pminus, pplus = (oracle.probability(low_temperature.rows[0], state) for state in pair)
            metrics["oracle_groups_completed"] += 1
            metrics["probability_evaluations_in_completed_groups"] += 2
            lower_gain = F(db, router.Q)*(pplus.lower-pminus.upper)/(2*h)
            journal.append("low_temperature_expansion", dict(exponent=exponent, states=pair,
                probabilities=(pminus, pplus), ideal_gain_lower=lower_gain))
            require(lower_gain > 1, "actual unrounded HCSN local expansion")
            low_gains.append(lower_gain)
            observed["low_temperature_pairs"] += 1
            selected = [state[1 if state[0][1] < router.Q//2 else 2] for state in pair]
            outputs = [F(db*state[0]+g*state[1]+rb*router.Q, router.Q**2) for state in selected]
            top_gain = abs(outputs[1]-outputs[0])/(2*h)
            journal.append("hard_top1_jump", dict(exponent=exponent, states=pair, selected=selected,
                ideal_boundary_outputs=outputs, jump=abs(outputs[1]-outputs[0]), gain=top_gain))
            require(top_gain == F(db, router.Q)/(2*h), "hard support-switch ideal jump")
            require(not top_gains or top_gain > top_gains[-1], "hard-switch gain growth")
            top_gains.append(top_gain)
            observed["hard_top1_pairs"] += 1
        require(observed == dict(vertices=256, edges=1024, low_temperature_pairs=9,
                                 hard_top1_pairs=9, edit_probes=8), "registered finite counts")
        journal.append("scientific_checks_completed", dict(observed=observed, metrics=metrics))
        retained = finish_checked(journal, "scientific_checks_completed")
        cache_after = dict(taylor=router.exp_bounds.cache_info()._asdict(),
                           alternating=oracle.negative_exponential.cache_info()._asdict())
        report = dict(schema="hepta.hcsn.state-router.qualification.v1", passed=True,
            source_commit=head, source_manifest=plan["source_manifest"], observed=observed, metrics=metrics,
            output_selected_interval_orders=orders, cache_before=cache_before, cache_after=cache_after,
            actual_interval_recomputations={name: cache_after[name]["misses"]-cache_before[name]["misses"]
                                            for name in cache_before},
            maximum_independent_physical_error=maximum_error,
            maximum_sample_functional_drift=maximum_drift, maximum_edge_output_distance=maximum_edge,
            low_temperature_gain_lower_min=min(low_gains), hard_top1_gain_range=(min(top_gains), max(top_gains)),
            gain_bound=router.ALPHA, epsilon=router.EPSILON, edit_budget=router.BUDGET,
            journal=retained, wall_ns=time.perf_counter_ns()-started, process_cpu_ns=time.process_time_ns()-cpu,
            process_cpu_total_at_finish_ns=time.process_time_ns(),
            external_model_tokens=None, external_costs_complete=False,
            scope="Host functional admission and finite counterexamples; analytic proof supplies the global bound",
            new_native_codegen=False, HIA_router=False, live_state_owner=False,
            scheduler_executed=False, semantic_utility_measured=False, model_weights_trained=False)
        durable_json(output/"QUALIFICATION.json", plain(report))
        return plain(report)
    except BaseException as error:
        failure = dict(passed=False, exception=exception_record(error), observed=observed, metrics=metrics,
                       uncompleted_internal_evaluations=dict(
                           local=None if metrics["evaluation_attempts"] != metrics["evaluations_returned"] else 0,
                           oracle_probability=None if metrics["oracle_groups_attempted"] != metrics["oracle_groups_completed"] else 0),
                       cache_before=cache_before, cache_after=dict(taylor=router.exp_bounds.cache_info()._asdict(),
                           alternating=oracle.negative_exponential.cache_info()._asdict()),
                       cache_failure_scope="Misses can include failed computations; completed internal calls are not inferred.",
                       retention_errors=[], wall_ns=time.perf_counter_ns()-started,
                       process_cpu_ns=time.process_time_ns()-cpu)
        if journal is not None:
            try:
                if not journal.closed and not journal.failed:
                    journal.append("execution_raised", failure)
                    finish_checked(journal, "failed")
                journal.close()
            except BaseException as storage_error:
                failure["retention_errors"].append(exception_record(storage_error))
            failure["journal"] = journal.snapshot()
        durable_json(output/"FAILURE.json", plain(failure))
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--source-commit", required=True)
    args = parser.parse_args()
    print(json.dumps(qualify(args.output, args.source_commit), sort_keys=True))
