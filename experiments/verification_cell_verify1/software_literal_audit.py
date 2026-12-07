"""Audit literal binding on original executed sources and declared edge cases.

No original confirmation is reused as fresh confirmation. Re-executing a
transformed original program checks equivalence, not an independent task.
"""

import argparse
import copy
import json
from pathlib import Path
import time

from .model_protocol import canonical, digest, file_sha
from .software_audit import audit as original_source_audit
from .software_literals import CanonicalRiskMemory, normalize, verify_record
from .software_pair_audit import qualify as pair_source_audit
from .software_pair_protocol import pair_cases
from .software_tasks import SPLIT_SEEDS, cases, execute


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def edge_cases():
    """Declared challenge, not sampled confirmation or a claimed IID test."""
    result = []
    for a in (1, 3):
        for b in (0, 2):
            lo, hi = -9, 11
            spec = f"Compute {a} times x plus {b}, then clamp the result to [{lo}, {hi}], including both bounds."
            for expression in (f"min({hi}, max({lo}, {a} * x + {b}))",
                               f"min({hi}, max({lo}, {a} * (x + {b})))"):
                public = dict(schema="hepta.software-view.v1", context="numeric", specification=spec,
                              source=f"def solve(x):\n    return {expression}\n")
                result.append(dict(task_id=digest(public), source_group=f"declared-edge/affine_clip/{a}/{b}",
                    split="declared-edge", family="affine_clip", public=public,
                    parameters=dict(a=a, b=b, lo=lo, hi=hi), inputs=[[x/4] for x in range(-32, 33)]))
    return result


def cohort_summary(rows):
    return dict(cases=len(rows), known=sum(row["forecast"]["known"] for row in rows),
        class_errors=sum((row["forecast"]["score"] >= .5) != row["goal_error"] for row in rows),
        within_training_key_conflicts=sum(row["forecast"]["conflicts"] for row in rows),
        training_key_label_disagreements=sum(row["forecast"]["known"] and not row["forecast"]["conflicts"]
            and (row["forecast"]["score"] >= .5) != row["goal_error"] for row in rows),
        brier=sum((row["forecast"]["score"]-float(row["goal_error"]))**2 for row in rows)/len(rows),
        actual_execution_wall_ns=sum(row["execution"]["wall_ns"] for row in rows))


def select_summary(pairs, by_id):
    choices = []
    for pair in pairs:
        rows = [by_id[case["task_id"]] for case in pair]
        index = min(range(2), key=lambda i: (rows[i]["forecast"]["score"], pair[i]["task_id"]))
        choices.append(dict(source_group=pair[0]["source_group"], selected_task_id=pair[index]["task_id"],
            goal_error=rows[index]["goal_error"], scores=[row["forecast"]["score"] for row in rows],
            known=[row["forecast"]["known"] for row in rows]))
    return dict(pairs=len(pairs), errors=sum(row["goal_error"] for row in choices), choices=choices,
                calibrated_risk=False, new_independent_cases=0)


def run(pilot, exposed, checkpoint, checkpoint_sha, output):
    pilot, exposed, out = Path(pilot), Path(exposed), Path(output)
    out.mkdir(parents=True, exist_ok=False)
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    protocol = dict(schema="hepta.public-literal-audit-protocol.v1",
        source_sha256={name: file_sha(Path(__file__).with_name(name)) for name in
            ("software_literal_audit.py", "software_literals.py", "software_tasks.py")},
        original_checkpoint_sha256=checkpoint_sha,
        original_feature_sha256={split: file_sha(pilot/(split+"_features.jsonl"))
            for split in ("train", "development", "confirmation")},
        exposed_pair_sha256=file_sha(exposed/"observations.jsonl"),
        original_sources=180, exposed_pair_sources=240, declared_edge_sources=8,
        original_equivalence_execution_count=420, declared_edge_execution_count=8,
        training="only original 60 TRAIN program labels; one ordinary normalized-key count table",
        invariant_claim="pointwise executable reconstruction, with exact bindings; value-free view not universally label sufficient",
        exposure="all original development/confirmation and failed pair panel are already exposed; no fresh confirmation",
        model_forwards=0, neural_head_fits=0, production_qualification="HOLD")
    (out/"PROTOCOL.json").write_text(canonical(protocol)+"\n")
    audit = original_source_audit(pilot)
    if not audit["all_gates_pass"]:
        raise ValueError("original source ledger audit failed")
    (out/"ORIGINAL_SOURCE_AUDIT.json").write_text(canonical(audit)+"\n")
    pair_audit = pair_source_audit(exposed, checkpoint, checkpoint_sha, str(out/"PAIR_SOURCE_AUDIT.json"))
    if pair_audit["measurement_status"] != "HOLD":
        raise ValueError("the declared original failed panel changed")
    old_ops = {row["operation_id"]: row for row in read_rows(pilot/"operations.jsonl")}
    pair_ops = {row["operation_id"]: row for row in read_rows(exposed/"operations.jsonl")}
    original_cases = {case["task_id"]: case for split in ("train", "development", "confirmation") for case in cases(split, 2)}
    cohorts = {split: [(original_cases[row["task_id"]], old_ops[row["outcome_operation_id"]]["outcome"])
        for row in read_rows(pilot/(split+"_features.jsonl"))] for split in ("train", "development", "confirmation")}
    cohorts["exposed_failed_pairs"] = [(row["case"], pair_ops[row["outcome_operation_id"]]["outcome"])
        for row in read_rows(exposed/"observations.jsonl")]
    memory = CanonicalRiskMemory()
    for case, outcome in cohorts["train"]:
        memory.observe(case["public"], outcome["goal_error"], case["task_id"], "train")
    frozen = dict(counts=memory.counts, source_ids=sorted(memory.source_ids), labels=memory.labels,
                  transform_source_sha256=protocol["source_sha256"]["software_literals.py"])
    (out/"FROZEN_MEMORY.json").write_text(canonical(frozen)+"\n")
    rows, class_members = {}, {}
    for cohort, items in cohorts.items():
        rows[cohort] = []
        for case, original in items:
            forecast = memory.forecast(case["public"])
            witness = normalize(case["public"])
            verify_record(witness, case["public"])
            rewritten = copy.deepcopy(case)
            rewritten["public"]["source"] = witness["reconstructed_source"]
            rewritten["task_id"] = digest(rewritten["public"])
            result = execute(rewritten)
            if result["observed"] != original["observed"] or result["goal_error"] != original["goal_error"]:
                raise ValueError("actual reconstructed program differs from original execution: "+case["task_id"])
            record = dict(cohort=cohort, original_task_id=case["task_id"], source_group=case["source_group"],
                goal_error=original["goal_error"], forecast=forecast, witness=witness,
                original_outcome_sha256=digest(original), execution=result, pointwise_outputs_equal=True)
            rows[cohort].append(record)
            class_members.setdefault(forecast["key"], []).append(dict(cohort=cohort, task_id=case["task_id"],
                goal_error=original["goal_error"], source_group=case["source_group"]))
            with (out/"equivalence_records.jsonl").open("a") as stream:
                stream.write(canonical(record)+"\n")
    rows["declared_edges"] = []
    for case in edge_cases():
        # Forecast is frozen and emitted before the fresh edge execution.
        forecast = memory.forecast(case["public"])
        decision = dict(task_id=case["task_id"], forecast=forecast, recorded_unix_ns=time.time_ns())
        with (out/"edge_decisions.jsonl").open("a") as stream:
            stream.write(canonical(decision)+"\n")
        outcome = execute(case)
        record = dict(cohort="declared_edges", case=case, forecast=forecast, goal_error=outcome["goal_error"],
                      decision_sha256=digest(decision), execution=outcome)
        rows["declared_edges"].append(record)
        class_members.setdefault(forecast["key"], []).append(dict(cohort="declared_edges", task_id=case["task_id"],
            goal_error=outcome["goal_error"], source_group=case["source_group"]))
        with (out/"edge_records.jsonl").open("a") as stream:
            stream.write(canonical(record)+"\n")
    by_id = {row["original_task_id"]: row for records in rows.values() for row in records if "original_task_id" in row}
    selections = {split: select_summary(pair_cases(SPLIT_SEEDS[split], 2, slot, split), by_id)
                  for split, slot in (("development", 16), ("confirmation", 32))}
    protocol_pair = json.loads((exposed/"PROTOCOL.json").read_text())
    for population in protocol_pair["confirmation_populations"]:
        name = "pair-confirmation/"+str(population["seed"])
        selections[name] = select_summary(pair_cases(population["seed"], population["groups_per_family"],
            population["slot_base"], name), by_id)
    collisions = {key: members for key, members in class_members.items()
                  if len({member["goal_error"] for member in members}) > 1}
    result = dict(schema="hepta.public-literal-audit-result.v1", status="COMPLETED",
        protocol_sha256=file_sha(out/"PROTOCOL.json"), frozen_memory_sha256=file_sha(out/"FROZEN_MEMORY.json"),
        actual_equivalence_executions=sum(len(items) for items in cohorts.values()), actual_edge_executions=8,
        original_source_audit_pass=True, pair_source_audit_pass=True, all_original_outputs_equal=True,
        learned_normalized_keys=len(memory.counts), class_label_collisions=collisions,
        cohorts={name: cohort_summary(records) for name, records in rows.items()}, selections=selections,
        actual_model_forwards=0, actual_neural_head_fits=0, new_independent_confirmation_cases=0,
        declared_challenge_groups=4, wall_ns=time.perf_counter_ns()-started, cpu_ns=time.process_time_ns()-cpu,
        production_qualification="HOLD", ordinary_control="canonical count memory, not a special neural or seven-cell gain")
    (out/"RESULT.json").write_text(canonical(result)+"\n")
    print(canonical({key: result[key] for key in ("status", "actual_equivalence_executions", "learned_normalized_keys", "cohorts")}))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("pilot", "exposed", "checkpoint", "checkpoint-sha", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    run(args.pilot, args.exposed, args.checkpoint, args.checkpoint_sha, args.output)
