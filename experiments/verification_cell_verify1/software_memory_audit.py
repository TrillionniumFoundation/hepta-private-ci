"""Independent source replay and finite selected-risk measurement consumer."""

import json
from pathlib import Path

from .model_protocol import canonical, digest, file_sha
from .software_memory_evaluate import populations, read_frozen
from .software_memory_policy import MODES, exact_observation, select
from .software_memory_cold import cold_probes
from .software_qualification import reliability
from .software_readouts import binary_metrics
from .software_tasks import reference


def read_rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def validate_outcome(case, outcome):
    exact_observation(case, outcome)
    expected = [{"value": reference(case["family"], case["parameters"], args)} for args in case["inputs"]]
    actual = outcome["returncode"] != 0 or outcome["observed"] != expected
    if (outcome["expected_sha256"] != digest(expected) or outcome["checked_cases"] != len(expected)
            or outcome["goal_error"] is not actual):
        raise ValueError("actual outcome does not match independent reference computation")
    return actual


def measure(records, prior):
    eligible = [row for row in records if row["selection"]["eligible"]]
    proposed = [row for row in records if row["selection"]["decision"] == "propose_candidate"]
    p = [row["selection"]["selected_risk"] for row in eligible]
    y = [float(row["goal_error"]) for row in eligible]
    numeric = dict(**reliability(p, y), metrics=binary_metrics(p, y),
        prior_metrics=binary_metrics([prior]*len(y), y)) if eligible else None
    return dict(pair_decisions=len(records), distinct_source_groups=len({row["source_group"] for row in records}),
        eligible_pairs=len(eligible), eligible_source_groups=len({row["source_group"] for row in eligible}),
        eligible_fraction=len(eligible)/len(records), numerical=numeric,
        chosen_errors=sum(row["goal_error"] for row in records),
        proposed=len(proposed), false_proposals=sum(row["goal_error"] for row in proposed),
        unqualified_deferred=sum(row["selection"]["decision"] == "unqualified_defer" for row in records),
        risk_deferred=sum(row["selection"]["decision"] == "risk_defer" for row in records),
        per_context={context: dict(pairs=sum(row["context"] == context for row in records),
            eligible=sum(row["context"] == context for row in eligible),
            proposed=sum(row["context"] == context for row in proposed)) for context in ("numeric", "sequence", "text")},
        unknowns_have_no_risk=all(row["selection"]["selected_risk"] is None
            and row["selection"]["decision"] == "unqualified_defer" for row in records if not row["selection"]["eligible"]))


def qualify(directory, frozen, protocol_sha, output_name="QUALIFICATION.json"):
    root, frozen = Path(directory), Path(frozen)
    protocol, checkpoint, memories = read_frozen(frozen, protocol_sha)
    plan = json.loads((root/"plan.json").read_text())
    if plan["protocol_sha256"] != protocol_sha or plan["checkpoint_sha256"] != protocol["checkpoint_sha256"]:
        raise ValueError("execution plan and original frozen policy differ")
    for name, sha in plan["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != sha:
            raise ValueError("actual evaluation source differs from its immutable plan")
    feedback = read_rows(frozen/"ORIGINAL_FEEDBACK.jsonl")
    training = []
    for row in feedback:
        validate_outcome(row["case"], row["outcome"])
        if row["case"]["split"] == "train":
            training.append(exact_observation(row["case"], row["outcome"]))
    if any(memory.records != training for memory in memories.values()):
        raise ValueError("candidate memory used other than the original actual TRAIN labels")
    decisions = read_rows(root/"decisions.jsonl")
    observations = read_rows(root/"observations.jsonl")
    operations = read_rows(root/"operations.jsonl")
    attempts = read_rows(root/"attempts.jsonl")
    by_decision = {row["pair_id"]: row for row in decisions}
    by_observation = {(row["pair_id"], row["candidate_index"]): row for row in observations}
    by_operation = {row["operation_id"]: row for row in operations}
    gates = dict(unique_pair_ids=len(by_decision) == len(decisions),
        unique_pair_candidate_records=len(by_observation) == len(observations),
        unique_operation_ids=len(by_operation) == len(operations),
        all_attempts_completed=len(attempts) == len(operations)
            and {row["operation_id"] for row in attempts} == set(by_operation)
            and all(row["status"] == "completed" for row in operations),
        complete_operation_roster=(len(operations) == 2+4*protocol["planned_pairs"]
            and sum(row["kind"] == "independent_software_execution" for row in operations) == len(observations)
            and sum(row["kind"] == "ordinary_memory_selection" for row in operations) == 2*len(decisions)),
        exact_source_roster=True, actual_outcomes=True, predictions_reproduced=True,
        selection_before_outcomes=True, zero_neural_inference=all(row["counters"] ==
            dict(assessments=0, forward_passes=0, input_tokens=0) for row in operations))
    measurements, all_pairs = {}, []
    for population, pairs in populations(protocol):
        all_pairs.extend(pairs)
        records = {mode: [] for mode in MODES}
        for item in pairs:
            decision = by_decision.get(item["pair_id"])
            if decision is None:
                raise ValueError("missing declared source pair")
            gates["exact_source_roster"] &= (decision["population"] == population
                and decision["source_group"] == item["source_group"] and decision["composition"] == item["composition"]
                and decision["task_ids"] == [case["task_id"] for case in item["cases"]])
            targets = []
            for index, case in enumerate(item["cases"]):
                row = by_observation[(item["pair_id"], index)]
                operation = by_operation[row["outcome_operation_id"]]
                actual = validate_outcome(case, row["outcome"])
                targets.append(actual)
                gates["actual_outcomes"] &= (row["case"] == case and row["goal_error"] is actual
                    and row["population"] == population and row["decision_sha256"] == digest(decision)
                    and operation["kind"] == "independent_software_execution" and operation["outcome"] == row["outcome"]
                    and operation["context"]["decision_sha256"] == digest(decision)
                    and operation["context"]["case_id"] == case["task_id"])
                gates["selection_before_outcomes"] &= decision["recorded_unix_ns"] < operation["started_unix_ns"]
            for mode, memory in memories.items():
                selected = select(memory, item["cases"], checkpoint["calibration"][mode])
                op = by_operation[decision["selection_operations"][mode]]
                gates["predictions_reproduced"] &= (selected == decision["selections"][mode] == op["selection"]
                    and op["kind"] == "ordinary_memory_selection" and op["context"]["mode"] == mode
                    and op["context"]["pair_id"] == item["pair_id"])
                gates["selection_before_outcomes"] &= op["started_unix_ns"] < decision["recorded_unix_ns"]
                records[mode].append(dict(source_group=item["source_group"], pair_id=item["pair_id"],
                    selection=selected, goal_error=targets[selected["selected_index"]],
                    context=item["cases"][0]["public"]["context"]))
        measurements[population] = {mode: measure(rows, checkpoint["calibration_receipts"][mode]["prior"])
                                    for mode, rows in records.items()}
    gates["exact_source_roster"] &= (len(decisions) == len(all_pairs) == protocol["planned_pairs"]
        and len(observations) == 2*len(decisions) == protocol["planned_actual_program_executions"]
        and set(by_decision) == {item["pair_id"] for item in all_pairs})
    request = json.loads((frozen/"COLD_REQUEST.json").read_text())
    cold = [row for row in operations if row["kind"] == "actual_cold_memory_process"]
    gates["exact_actual_cold_forecasts"] = (len(cold) == 2
        and {json.loads(row["stdout"])["mode"] for row in cold} == set(MODES))
    for operation in cold:
        receipt = json.loads(operation["stdout"])
        mode = receipt["mode"]
        gates["exact_actual_cold_forecasts"] &= (operation["returncode"] == 0 and receipt["pid"] != plan["runtime"]["pid"]
            and receipt["checkpoint_sha256"] == protocol["checkpoint_sha256"] and receipt["neural_forward_count"] == 0
            and receipt["prediction"] == select(memories[mode], request, checkpoint["calibration"][mode]))
        expected_probes = {name: select(memories[mode], items, checkpoint["calibration"][mode])
                           for name, items in cold_probes(checkpoint, request, mode).items()}
        gates["exact_actual_cold_forecasts"] &= (receipt["probe_predictions"] == expected_probes
            and all(expected_probes[name]["eligible"] for name in ("known_training_good_bad", "known_training_bad_bad")))
    threshold, primary_gates = protocol["gates"], {}
    for population in protocol["primary_populations"]:
        measurement = measurements[population["name"]][protocol["primary"]]
        number = measurement["numerical"]
        primary_gates[population["name"]] = dict(
            eligible_pairs=measurement["eligible_pairs"] >= threshold["minimum_primary_eligible_pairs"],
            eligible_groups=measurement["eligible_source_groups"] >= threshold["minimum_primary_eligible_groups"],
            selected_ece=bool(number and number["ece"] <= threshold["maximum_selected_ece"]),
            selected_brier=bool(number and number["metrics"]["brier"] <= number["prior_metrics"]["brier"]
                +threshold["maximum_brier_excess_over_eligible_development_prior"]))
    gates["no_false_primary_proposals"] = all(item[protocol["primary"]]["false_proposals"]
        <= threshold["maximum_false_proposals"] for item in measurements.values())
    gates["unknowns_never_inherit_qualified_risk"] = all(item[protocol["primary"]]["unknowns_have_no_risk"]
        for item in measurements.values())
    result = dict(schema="hepta.mixed-memory-finite-measurement.v1",
        measurement_status="MEASUREMENTS_PASS" if all(gates.values()) and all(all(g.values()) for g in primary_gates.values()) else "HOLD",
        protocol_sha256=protocol_sha, checkpoint_sha256=protocol["checkpoint_sha256"], audit_gates=gates,
        primary_gates=primary_gates, populations=measurements,
        observations_sha256=file_sha(root/"observations.jsonl"), decisions_sha256=file_sha(root/"decisions.jsonl"),
        operations_sha256=file_sha(root/"operations.jsonl"), actual_program_executions=len(observations),
        unique_public_programs=len({row["case"]["task_id"] for row in observations}),
        actual_neural_forwards=0, training_updates_during_confirmation=0,
        paired_decisions_are_independent=False, iid_claim=False, statistical_calibration_certificate=False,
        scope="ordinary source-memory selector, eligible finite population only; report coverage and every deferred context",
        adoption_status="NO_ADOPTION", seven_cell_superiority=False)
    with (root/output_name).open("x") as stream:
        stream.write(canonical(result)+"\n")
    return result
