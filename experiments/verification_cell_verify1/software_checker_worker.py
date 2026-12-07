"""Actual exact-oracle cost worker; a policy never receives old outcome labels."""

import argparse
import json
import math
from pathlib import Path
import resource
import time
import traceback

from .model_protocol import Journal, canonical, digest, file_sha
from .software_tasks import execute


LIMITS = dict(assessments=24, forward_passes=24, input_tokens=12288,
              prompt_tokens=512, elapsed_seconds=600)


def children_cpu_ns():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((value.ru_utime + value.ru_stime) * 1e9)


def verify_published_runtime(journal, expected):
    """The backend owns the create-only identity; consumers verify its original."""
    published = json.loads((journal.directory / "runtime_identity.json").read_text())
    if published != expected:
        raise ValueError("published model runtime identity differs from live backend")
    return published


def rank_and_check(views, strategy, feature, score, oracle, register_decision):
    """Rank using public views; acquire feedback only by a new oracle call."""
    keys = {"schema", "context", "specification", "source"}
    if len(views) != 2 or any(type(v) is not dict or set(v) != keys for v in views):
        raise ValueError("two public views without hidden labels or parameters required")
    if any(v["schema"] != "hepta.software-view.v1" for v in views):
        raise ValueError("registered public software views required")
    if len({(v["context"], v["specification"]) for v in views}) != 1:
        raise ValueError("same public task required")
    identities = [digest(view) for view in views]
    if len(set(identities)) != 2:
        raise ValueError("distinct implementations required")
    started, cpu, children = time.perf_counter_ns(), time.process_time_ns(), children_cpu_ns()
    scores, feature_operations = [None, None], []
    if strategy == "exact_input_order":
        order = [0, 1]
    elif strategy == "model_raw_then_exact":
        for index, view in enumerate(views):
            actual = feature(view)
            scores[index] = score(actual["values"])
            if not math.isfinite(scores[index]):
                raise ValueError("finite actual-model ranking required")
            feature_operations.append(actual["operation_id"])
        order = sorted(range(2), key=lambda i: (scores[i], identities[i]))
    else:
        raise ValueError("unknown frozen strategy")
    rank_cost = dict(wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu)
    decision = dict(schema="hepta.exact-checker-ranking-decision.v1", strategy=strategy,
        candidate_ids=identities, order=order, raw_scores=scores,
        feature_operations=feature_operations, outcomes_visible_before_ranking=0)
    decision_sha = digest(decision)
    register_decision(decision)
    feedback, success, selected = [], False, None
    for index in order:
        outcome = oracle(index, decision_sha)
        if outcome["task_id"] != identities[index] or type(outcome["goal_error"]) is not bool:
            raise ValueError("new actual outcome must belong to the executed candidate")
        feedback.append(dict(candidate_index=index, outcome=outcome))
        if not outcome["goal_error"]:
            success, selected = True, index
            break
    return dict(decision=decision, decision_sha256=decision_sha, feedback=feedback,
        success=success, selected_index=selected, oracle_calls=len(feedback),
        checked_inputs=sum(row["outcome"]["checked_cases"] for row in feedback),
        ranking_cost=rank_cost, resident_pair_cost=dict(wall_ns=time.perf_counter_ns()-started,
            cpu_ns=time.process_time_ns()-cpu, child_cpu_ns=children_cpu_ns()-children))


def run_worker(args):
    started, cpu, children = time.perf_counter_ns(), time.process_time_ns(), children_cpu_ns()
    protocol = json.loads(Path(args.protocol).read_text())
    if file_sha(args.protocol) != args.protocol_sha or protocol["schema"] != "hepta.exact-checker-model-ranking-cost-protocol.v1":
        raise ValueError("exact frozen cost protocol required")
    if file_sha(args.cohort) != args.cohort_sha:
        raise ValueError("original generated cohort changed")
    cohort = json.loads(Path(args.cohort).read_text())
    if len(cohort) != 12:
        raise ValueError("twelve predeclared pairs required")
    plan = dict(schema="hepta.exact-checker-worker-plan.v1", strategy=args.strategy, block=args.block,
        protocol_sha256=args.protocol_sha, cohort_sha256=args.cohort_sha,
        checkpoint_sha256=protocol["checkpoint_sha256"], limits=LIMITS,
        source_sha256=file_sha(__file__), policy_boundary="public views only; new selected feedback only")
    journal = Journal(args.output, plan, limits=LIMITS)
    result = dict(schema="hepta.exact-checker-worker-result.v1", status="STARTED", plan=plan,
                  pairs=[], oracle_attempts=0, completed_feedback=0, new_fits=0)
    backend, bundle = None, None
    try:
        if args.strategy == "model_raw_then_exact":
            load_start, load_cpu = time.perf_counter_ns(), time.process_time_ns()
            import torch
            torch.set_num_threads(4)
            from .software_backend import SoftwareBackend
            from .software_service import read_pinned, validate_bundle
            from .software_pair_protocol import raw_score
            bundle = validate_bundle(read_pinned(args.checkpoint, protocol["checkpoint_sha256"]))
            backend = SoftwareBackend(journal, args.assets, args.assets_sha, device="cpu")
            verify_published_runtime(journal, backend.runtime_identity)
            if backend.encoder_identity() != bundle["encoder_identity"]:
                raise ValueError("all eight original encoder basis fields must match")
            result["model_load_cost"] = dict(wall_ns=time.perf_counter_ns()-load_start,
                cpu_ns=time.process_time_ns()-load_cpu, loaded_models=sorted(backend.models),
                actual_feature_model="qwen", encoder_identity=backend.encoder_identity())
        else:
            result["model_load_cost"] = None
        for pair_index, pair in enumerate(cohort):
            views = [case["public"] for case in pair]
            context = dict(block=args.block, pair_index=pair_index, source_group=pair[0]["source_group"])
            def feature(view):
                if backend is None:
                    raise AssertionError("ordinary exact checker must not call a model")
                actual = backend.features(view, {**context, "case_id": digest(view)})
                journal.append("features.jsonl", dict(case_id=digest(view), values=actual["values"],
                    feature_operation_id=actual["operation_id"], pair_index=pair_index))
                return actual
            def score(values):
                if bundle is None:
                    raise AssertionError("ordinary exact checker must not call a readout")
                return raw_score(bundle, values)
            def oracle(index, decision_sha):
                result["oracle_attempts"] += 1
                if result["oracle_attempts"] > 24:
                    raise ValueError("declared feedback-attempt budget exceeded")
                with journal.operation("independent_software_execution", {
                    **context, "case_id": pair[index]["task_id"], "decision_sha256": decision_sha,
                    "candidate_index": index,
                }) as operation:
                    outcome = execute(pair[index])
                    operation["outcome"] = outcome
                result["completed_feedback"] += 1
                return outcome
            measured = rank_and_check(views, args.strategy, feature, score, oracle,
                                      lambda row: journal.append("decisions.jsonl", row))
            measured.update(source_group=pair[0]["source_group"], pair_index=pair_index)
            journal.append("pairs.jsonl", measured)
            result["pairs"].append(measured)
        expected_forwards = 24 if args.strategy == "model_raw_then_exact" else 0
        if journal.counters["forward_passes"] != expected_forwards:
            raise ValueError("actual forward count differs from predeclared strategy")
        result.update(status="COMPLETED", tasks_successful=sum(row["success"] for row in result["pairs"]))
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(actual_inference_counters=dict(journal.counters), worker_interval_cost=dict(
            wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu,
            child_cpu_ns=children_cpu_ns()-children, peak_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope="worker function after module imports; outer driver separately times the complete fresh process"))
        journal.write("result.json", result)
    print(canonical(dict(strategy=args.strategy, block=args.block, status=result["status"],
        oracle_attempts=result["oracle_attempts"], actual_forwards=journal.counters["forward_passes"], error=result.get("error"))))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--strategy", choices=("exact_input_order", "model_raw_then_exact"), required=True)
    for name in ("block", "protocol", "protocol-sha", "cohort", "cohort-sha", "checkpoint", "assets", "assets-sha", "output"):
        parser.add_argument("--"+name, required=True)
    run_worker(parser.parse_args())
