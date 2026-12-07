"""Fresh-process, public-only ordinary memory ordering with real stop checks."""

import argparse
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from experiments.verification_cell_verify1.model_protocol import Journal, canonical, digest, file_sha
from experiments.verification_cell_verify1.software_alpha import observation_contract
from experiments.verification_cell_verify1.software_tasks import execute


CHECKPOINT_SHA = "53d73457b8365511452e2a642221e3b2f474a452606572d35dd64203244c5f99"
STRATEGIES = ("sha", "identity", "alpha")
PUBLIC_FIELDS = {"schema", "context", "specification", "source"}
CASE_FIELDS = {"task_id", "source_group", "split", "family", "public", "parameters", "inputs"}


def child_cpu_ns():
    value = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((value.ru_utime+value.ru_stime)*1e9)


def public_pair(cases):
    if len(cases) != 2:
        raise ValueError("two candidate public observations required")
    result = []
    for case in cases:
        view = case["public"]
        if (type(view) is not dict or set(view) != PUBLIC_FIELDS
                or view["schema"] != "hepta.software-view.v1"
                or case["task_id"] != digest(view)):
            raise ValueError("exact original public fields and recomputed SHA required")
        result.append(dict(task_id=case["task_id"], public=json.loads(canonical(view))))
    if (result[0]["task_id"] == result[1]["task_id"]
            or any(result[0]["public"][key] != result[1]["public"][key] for key in ("context", "specification"))):
        raise ValueError("distinct candidates for the same public task required")
    return result


def checked_roster(roster):
    if type(roster) is not list or not 1 <= len(roster) <= 72:
        raise ValueError("bounded original source roster required")
    for item in roster:
        if (set(item) != {"population", "pair_id", "source_group", "composition", "cases"}
                or any(type(case) is not dict or set(case) != CASE_FIELDS for case in item["cases"])
                or any(case["source_group"] != item["source_group"] for case in item["cases"])):
            raise ValueError("roster cannot contain prior observations or labels")
        public_pair(item["cases"])
    if len({item["pair_id"] for item in roster}) != len(roster):
        raise ValueError("duplicate pair identity")
    return roster


def order_public(pair, strategy, memory=None, calibration=None):
    if any(type(item) is not dict or set(item) != {"task_id", "public"} for item in pair):
        raise ValueError("ordering entry receives only task_id and public, never oracle case metadata")
    pair = public_pair(pair)
    default = sorted(range(2), key=lambda index: pair[index]["task_id"])
    selection = None
    if strategy not in STRATEGIES:
        raise ValueError("frozen ordinary strategy required")
    if strategy != "sha":
        from experiments.verification_cell_verify1.software_memory_policy import select
        if memory is None or memory.mode != strategy:
            raise ValueError("original mode-specific frozen memory required")
        selection = select(memory, pair, calibration)
    proposed = selection is not None and selection["decision"] == "propose_candidate"
    order = [selection["selected_index"], 1-selection["selected_index"]] if proposed else default
    return dict(strategy=strategy, candidate_ids=[case["task_id"] for case in pair],
        order=order, default_sha_order=default, selection=selection,
        fallback_to_sha=not proposed, observations_visible_before_order=0)


def read_protocol(path, expected_sha):
    if file_sha(path) != expected_sha:
        raise ValueError("frozen cost protocol changed")
    plan = json.loads(Path(path).read_text())
    if (plan["schema"] != "hepta.source-memory-checker-cost-protocol.v1"
            or plan["checkpoint_sha256"] != CHECKPOINT_SHA
            or plan["maximum_program_calls"] != 1152 or plan["new_fits"] != 0):
        raise ValueError("registered no-fit source-memory cost protocol required")
    required = {"software_source_checker_worker.py", "software_source_checker.py",
                "software_source_checker_audit.py", "source_memory_cold.py", "source_key_memory.py",
                "software_alpha.py", "software_memory_policy.py", "software_literals.py", "software_tasks.py"}
    if not required.issubset(plan["source_sha256"]):
        raise ValueError("cost and execution source identities are incomplete")
    for name, sha in plan["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != sha:
            raise ValueError("frozen cost source changed: "+name)
    return plan


def run_worker(args):
    began, cpu, children = time.perf_counter_ns(), time.process_time_ns(), child_cpu_ns()
    protocol = read_protocol(args.protocol, args.protocol_sha)
    if file_sha(args.cohort) != args.cohort_sha or file_sha(args.checkpoint) != CHECKPOINT_SHA:
        raise ValueError("original cohort or checkpoint bytes changed")
    roster = checked_roster(json.loads(Path(args.cohort).read_text()))
    block = next(row for row in protocol["blocks"] if row["id"] == args.block)
    if args.strategy != block["strategy"]:
        raise ValueError("strategy differs from fixed ABBA position")
    limits = dict(assessments=1, forward_passes=1, input_tokens=1, prompt_tokens=512, elapsed_seconds=20)
    plan = dict(schema="hepta.source-memory-checker-worker-plan.v1", block=block,
        protocol_sha256=args.protocol_sha, cohort_sha256=args.cohort_sha,
        checkpoint_sha256=CHECKPOINT_SHA, limits=limits, pid=os.getpid(),
        policy_inputs="two task_id/public views only; no old outcome files")
    journal = Journal(args.output, plan, limits)
    result = dict(schema="hepta.source-memory-checker-worker-result.v1", status="STARTED",
        plan=plan, pairs=[], actual_program_attempts=0, completed_contract_observations=0,
        new_fits=0, new_model_forwards=0, online_updates=0, pair_recording_costs=[])
    memory, saved = None, None
    try:
        cold_began, cold_cpu = time.perf_counter_ns(), time.process_time_ns()
        if args.strategy != "sha":
            from experiments.verification_cell_verify1.source_memory_cold import load_checkpoint
            saved, memories = load_checkpoint(args.checkpoint, CHECKPOINT_SHA)
            memory = memories[args.strategy]
        before = digest(memory.snapshot()) if memory is not None else None
        result["cold_restore"] = dict(wall_ns=time.perf_counter_ns()-cold_began,
            cpu_ns=time.process_time_ns()-cold_cpu, snapshot_sha256=before,
            complete_two_memory_checkpoint_validated=memory is not None)
        items = list(reversed(roster)) if block["reverse_roster"] else roster
        for position, item in enumerate(items):
            journal.consume()
            pair_began, pair_cpu, pair_children = time.perf_counter_ns(), time.process_time_ns(), child_cpu_ns()
            rank_began, rank_cpu = time.perf_counter_ns(), time.process_time_ns()
            choice = order_public(public_pair(item["cases"]), args.strategy, memory,
                                  saved["calibration"] if saved is not None else None)
            rank_cost = dict(wall_ns=time.perf_counter_ns()-rank_began, cpu_ns=time.process_time_ns()-rank_cpu)
            decision = dict(**choice, block=args.block, pair_id=item["pair_id"],
                source_group=item["source_group"], population=item["population"],
                recorded_unix_ns=time.time_ns(), parameter_sha256=digest(memory.counts) if memory else None)
            journal.append("decisions.jsonl", decision)
            row = dict(pair_id=item["pair_id"], source_group=item["source_group"], population=item["population"],
                position=position, decision_sha256=digest(decision), targets=[None, None],
                executed_indices=[], observations=[], terminal="INCOMPLETE_EXECUTION", successful_index=None,
                order_cost=rank_cost, failure=None)
            try:
                for index in choice["order"]:
                    journal.consume()
                    result["actual_program_attempts"] += 1
                    if result["actual_program_attempts"] > 2*len(roster):
                        raise ValueError("bounded actual oracle attempt budget exceeded")
                    row["executed_indices"].append(index)
                    with journal.operation("policy_program_check", dict(pair_id=item["pair_id"],
                            candidate_index=index, case_id=item["cases"][index]["task_id"],
                            decision_sha256=digest(decision))) as operation:
                        outcome = execute(item["cases"][index])
                        operation["outcome"] = outcome
                        if (outcome["task_id"] != choice["candidate_ids"][index]
                                or outcome["operation_id"] != digest({k: v for k, v in outcome.items() if k != "operation_id"})
                                or observation_contract(outcome)["status"] != "OBSERVED_IN_CONTRACT"):
                            raise ValueError("actual program observation is outside the source/JSON contract")
                    result["completed_contract_observations"] += 1
                    row["targets"][index] = outcome["goal_error"]
                    row["observations"].append(dict(index=index, outcome=outcome, operation_id=operation["operation_id"]))
                    if outcome["goal_error"] is False:
                        row.update(terminal="VERIFIED_SUCCESS", successful_index=index)
                        break
                else:
                    row["terminal"] = "EXHAUSTED_NO_SUCCESS"
            except BaseException as error:
                row["failure"] = dict(type=type(error).__name__, message=str(error))
            row["resident_cost"] = dict(wall_ns=time.perf_counter_ns()-pair_began,
                cpu_ns=time.process_time_ns()-pair_cpu, child_cpu_ns=child_cpu_ns()-pair_children)
            recording_began, recording_cpu = time.perf_counter_ns(), time.process_time_ns()
            journal.append("pairs.jsonl", row)
            result["pair_recording_costs"].append(dict(pair_id=item["pair_id"],
                wall_ns=time.perf_counter_ns()-recording_began, cpu_ns=time.process_time_ns()-recording_cpu))
            result["pairs"].append(row)
            if row["terminal"] == "INCOMPLETE_EXECUTION":
                raise RuntimeError("incomplete real execution; retain attempts and stop this block")
        result["after_snapshot_sha256"] = digest(memory.snapshot()) if memory is not None else None
        if result["after_snapshot_sha256"] != before:
            raise ValueError("confirmation feedback changed frozen memory")
        result["status"] = "COMPLETED"
    except BaseException as error:
        result.update(status="FAILED", error=dict(type=type(error).__name__, message=str(error), traceback=traceback.format_exc()))
    finally:
        result.update(worker_interval_cost=dict(wall_ns=time.perf_counter_ns()-began,
            cpu_ns=time.process_time_ns()-cpu, child_cpu_ns=child_cpu_ns()-children,
            peak_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            scope="worker function only; driver separately measures complete fresh process"),
            actual_neural_counters=dict(journal.counters), adoption_status="NO_ADOPTION", authority=False)
        journal.write("RESULT.json", result)
    print(canonical(dict(status=result["status"], block=args.block, pid=os.getpid(),
        actual_program_attempts=result["actual_program_attempts"], error=result.get("error"))))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("protocol", "protocol-sha", "cohort", "cohort-sha", "checkpoint", "block", "strategy", "output"):
        parser.add_argument("--"+name, required=True)
    run_worker(parser.parse_args())
