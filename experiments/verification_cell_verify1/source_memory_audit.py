"""Independent replay of frozen source credit, observations and coverage gates."""

import json
from pathlib import Path

from .model_protocol import canonical, digest, file_sha
from .software_alpha import alpha_public, observation_contract
from .software_memory_audit import measure, validate_outcome
from .software_memory_policy import exact_observation, select
from .software_mixed_cases import mixed_cases
from .software_tasks import SPLIT_SEEDS
from .source_key_memory import REPRESENTATIONS
from .source_memory_cold import probes
from .source_memory_development import decision_core
from .source_memory_experiment import read_frozen, source_groups
from .source_memory_exposure import exposure_record, read_registry


def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def qualify(directory, frozen, protocol_sha, output_name="QUALIFICATION.json"):
    root, frozen = Path(directory), Path(frozen)
    protocol, checkpoint, memories = read_frozen(frozen, protocol_sha)
    plan = json.loads((root/"plan.json").read_text())
    if plan["protocol_sha256"] != protocol_sha or plan["checkpoint_sha256"] != protocol["checkpoint_sha256"]:
        raise ValueError("observed execution plan differs from frozen inputs")
    for name, expected in plan["source_sha256"].items():
        if Path(name).name != name or file_sha(Path(__file__).with_name(name)) != expected:
            raise ValueError("actual evaluation source differs from the recorded plan")
    training = []
    for item in rows(frozen/"ORIGINAL_FEEDBACK.jsonl"):
        validate_outcome(item["case"], item["outcome"])
        if observation_contract(item["outcome"])["status"] != "OBSERVED_IN_CONTRACT":
            raise ValueError("original feedback has no normal finite observation credit")
        if item["case"]["split"] == "train":
            training.append(exact_observation(item["case"], item["outcome"]))
    if any(memory.records != training for memory in memories.values()):
        raise ValueError("learner used other than original actual TRAIN observations")
    development = {row["pair_id"]: row for row in json.loads(
        (frozen/"PARENT_DEVELOPMENT_SELECTIONS.json").read_text())["binding_guarded"]}
    for item in mixed_cases(SPLIT_SEEDS["development"], 2, 16, "development"):
        expected = decision_core(development[item["pair_id"]]["selection"])
        if any(decision_core(select(memory, item["cases"])) != expected for memory in memories.values()):
            raise ValueError("original selected calibration examples changed")
    operations, attempts = rows(root/"operations.jsonl"), rows(root/"attempts.jsonl")
    decisions, observations, equivalences = rows(root/"decisions.jsonl"), rows(root/"observations.jsonl"), rows(root/"equivalence.jsonl")
    by_op = {row["operation_id"]: row for row in operations}
    by_pair = {row["pair_id"]: row for row in decisions}
    by_observation = {(row["original_task_id"], row["representation"]): row for row in observations}
    by_equivalence = {row["original_task_id"]: row for row in equivalences}
    planned = protocol["planned"]
    roster = json.loads((root/"SOURCE_ROSTER.json").read_text())
    expected_groups = source_groups(protocol)
    roster_valid = (roster["schema"] == "hepta.first-source-memory-roster.v1"
        and roster["protocol_sha256"] == protocol_sha and roster["groups"] == expected_groups
        and roster["groups_sha256"] == digest(expected_groups) and roster["prior_observations_in_roster"] == 0
        and roster["oracle_inputs_visible_to_selector"] is False)
    exposure = json.loads((root/"SOURCE_EXPOSURE.json").read_text())
    if exposure != exposure_record(expected_groups, read_registry(frozen/"PRIOR_PUBLIC_IDS.json")):
        raise ValueError("source exposure differs from the complete frozen prior registry")
    kinds = {kind: sum(row["kind"] == kind for row in operations) for kind in (
        "actual_cold_source_memory", "ordinary_source_memory_selection", "alpha_source_reconstruction", "actual_program_execution")}
    expected_kinds = dict(actual_cold_source_memory=2, ordinary_source_memory_selection=2*planned["pairs"],
        alpha_source_reconstruction=planned["original_programs"], actual_program_execution=planned["program_executions"])
    gates = dict(unique_records=len(by_op) == len(operations) and len(by_pair) == len(decisions)
            and len(by_observation) == len(observations) and len(by_equivalence) == len(equivalences),
        complete_operations=kinds == expected_kinds and len(operations) == sum(expected_kinds.values())
            and len(attempts) == len(operations) and {row["operation_id"] for row in attempts} == set(by_op)
            and all(row["status"] == "completed" for row in operations),
        zero_neural_operations=all(row["counters"] == dict(assessments=0, forward_passes=0, input_tokens=0) for row in operations),
        exact_source_roster=roster_valid, exact_public_predictions=True, source_before_group_outcomes=True,
        finite_positional_inputs=True,
        protocol_frozen_before_generation=protocol["frozen_unix_ns"] < roster["generated_unix_ns"],
        actual_independent_outcomes=True, exact_alpha_witnesses=True, all_observations_in_contract=True,
        all_values_and_goal_errors_equal=True, exact_cold_state_and_forecasts=True)
    measures, expected_pairs, expected_tasks = {}, set(), set()
    for group in expected_groups:
        actual_decisions = [by_pair[item["pair_id"]] for item in group["pairs"]]
        group_digest = digest(actual_decisions)
        truths = {}
        for case in group["cases"]:
            expected_tasks.add(case["task_id"])
            canonical(case["inputs"])
            gates["finite_positional_inputs"] &= (type(case["inputs"]) is list and bool(case["inputs"])
                and all(type(arguments) is list for arguments in case["inputs"]))
            public, witness = alpha_public(case["public"])
            projected = dict(case, public=public, task_id=digest(public))
            eq = by_equivalence[case["task_id"]]
            transform = by_op[eq["transform_operation_id"]]
            gates["exact_alpha_witnesses"] &= (eq["alpha_witness"] == witness == transform["alpha_witness"]
                and transform["projected_public"] == public and transform["kind"] == "alpha_source_reconstruction"
                and transform["context"]["task_id"] == case["task_id"]
                and transform["context"]["group_decisions_sha256"] == group_digest)
            actual = {}
            for representation, expected_case in (("original", case), ("alpha", projected)):
                row = by_observation[(case["task_id"], representation)]
                operation = by_op[row["outcome_operation_id"]]
                goal_error = validate_outcome(expected_case, row["outcome"])
                domain = observation_contract(row["outcome"])
                actual[representation] = row["outcome"]
                gates["actual_independent_outcomes"] &= (row["case"] == expected_case
                    and row["population"] == group["population"] and row["source_group"] == group["source_group"]
                    and row["group_decisions_sha256"] == group_digest and row["observation_contract"] == domain
                    and operation["kind"] == "actual_program_execution" and operation["outcome"] == row["outcome"]
                    and operation["context"]["original_task_id"] == case["task_id"]
                    and operation["context"]["representation"] == representation
                    and operation["context"]["group_decisions_sha256"] == group_digest)
                gates["all_observations_in_contract"] &= domain["status"] == "OBSERVED_IN_CONTRACT"
                gates["source_before_group_outcomes"] &= all(item["recorded_unix_ns"] < operation["started_unix_ns"] for item in actual_decisions)
                gates["source_before_group_outcomes"] &= roster["generated_unix_ns"] < operation["started_unix_ns"]
                if representation == "original":
                    truths[case["task_id"]] = goal_error
            expected_equivalence = dict(original_task_id=case["task_id"], source_group=group["source_group"],
                transform_operation_id=eq["transform_operation_id"], alpha_witness=witness,
                original_outcome_id=by_observation[(case["task_id"], "original")]["outcome_operation_id"],
                alpha_outcome_id=by_observation[(case["task_id"], "alpha")]["outcome_operation_id"],
                both_observed_in_contract=all(observation_contract(row)["status"] == "OBSERVED_IN_CONTRACT" for row in actual.values()),
                values_equal=actual["original"]["observed"] == actual["alpha"]["observed"],
                goal_errors_equal=actual["original"]["goal_error"] == actual["alpha"]["goal_error"])
            gates["all_values_and_goal_errors_equal"] &= (eq == expected_equivalence and eq["both_observed_in_contract"]
                and eq["values_equal"] and eq["goal_errors_equal"])
        collection = measures.setdefault(group["population"], {mode: [] for mode in REPRESENTATIONS})
        for item in group["pairs"]:
            expected_pairs.add(item["pair_id"])
            decision = by_pair[item["pair_id"]]
            gates["exact_source_roster"] &= (decision["source_group"] == group["source_group"]
                and decision["population"] == group["population"] and decision["composition"] == item["composition"]
                and decision["task_ids"] == [case["task_id"] for case in item["cases"]])
            for mode, memory in memories.items():
                selection = select(memory, item["cases"], checkpoint["calibration"])
                operation = by_op[decision["selection_operations"][mode]]
                gates["exact_public_predictions"] &= (selection == decision["selections"][mode] == operation["selection"]
                    and operation["kind"] == "ordinary_source_memory_selection" and operation["context"]["mode"] == mode
                    and operation["context"]["pair_id"] == item["pair_id"])
                gates["source_before_group_outcomes"] &= operation["started_unix_ns"] < decision["recorded_unix_ns"]
                gates["source_before_group_outcomes"] &= roster["generated_unix_ns"] < operation["started_unix_ns"]
                collection[mode].append(dict(pair_id=item["pair_id"], source_group=group["source_group"], selection=selection,
                    context=item["cases"][0]["public"]["context"], goal_error=truths[item["cases"][selection["selected_index"]]["task_id"]]))
    gates["exact_source_roster"] &= (set(by_pair) == expected_pairs and len(expected_pairs) == planned["pairs"]
        and len(expected_tasks) == planned["original_programs"] and set(by_equivalence) == expected_tasks
        and set(by_observation) == {(task, representation) for task in expected_tasks for representation in ("original", "alpha")})
    request = json.loads((frozen/"COLD_REQUEST.json").read_text())
    cold = [row for row in operations if row["kind"] == "actual_cold_source_memory"]
    gates["exact_cold_state_and_forecasts"] &= len(cold) == 2 and {row["context"]["mode"] for row in cold} == set(REPRESENTATIONS)
    for operation in cold:
        receipt = json.loads(operation["stdout"])
        mode = operation["context"]["mode"]
        expected = {name: select(memories[mode], items, checkpoint["calibration"]) for name, items in probes(checkpoint, request, mode).items()}
        gates["exact_cold_state_and_forecasts"] &= (operation["returncode"] == 0 and receipt["mode"] == mode
            and receipt["pid"] != plan["runtime"]["pid"] and receipt["probe_predictions"] == expected
            and receipt["checkpoint_sha256"] == protocol["checkpoint_sha256"]
            and receipt["restored_snapshot_sha256"] == digest(memories[mode].snapshot())
            and receipt["model_forwards"] == 0 and receipt["actual_program_executions"] == 0
            and receipt["restored_original_programs"] == len(training)
            and receipt["authority"] is False and receipt["adoption_status"] == "NO_ADOPTION"
            and all(expected[name]["eligible"] for name in ("known_training_good_bad", "known_training_bad_bad")))
    measurements = {name: {mode: measure(records, checkpoint["prior"]) for mode, records in modes.items()}
                    for name, modes in measures.items()}
    thresholds, primary = protocol["gates"], {}
    for population in protocol["populations"]:
        measurement = measurements[population["name"]]["alpha"]
        numeric = measurement["numerical"]
        primary[population["name"]] = dict(eligible_pairs=measurement["eligible_pairs"] >= thresholds["minimum_eligible_pairs"],
            eligible_groups=measurement["eligible_source_groups"] >= thresholds["minimum_eligible_groups"],
            ece=bool(numeric and numeric["ece"] <= thresholds["maximum_ece"]),
            brier=bool(numeric and numeric["metrics"]["brier"] <= numeric["prior_metrics"]["brier"]+thresholds["maximum_brier_excess"]))
        if population["renamed"]:
            primary[population["name"]]["coverage_gain"] = (measurement["eligible_pairs"]
                -measurements[population["name"]]["identity"]["eligible_pairs"] >= thresholds["minimum_renamed_coverage_gain_pairs"])
        primary[population["name"]]["unexposed_public_sources"] = (
            exposure["populations"][population["name"]]["previously_exposed_public_programs"] == 0)
    gates["no_false_alpha_proposals"] = all(modes["alpha"]["false_proposals"] == 0 for modes in measurements.values())
    gates["unknowns_have_no_qualified_risk"] = all(row["unknowns_have_no_risk"] for modes in measurements.values() for row in modes.values())
    result = dict(schema="hepta.alpha-memory-finite-confirmation.v1",
        measurement_status="MEASUREMENTS_PASS" if all(gates.values()) and all(all(value.values()) for value in primary.values()) else "HOLD",
        protocol_sha256=protocol_sha, checkpoint_sha256=protocol["checkpoint_sha256"], audit_gates=gates,
        primary_gates=primary, populations=measurements, source_exposure=exposure, operation_kinds=kinds,
        actual_program_executions=len(observations), unique_original_programs=len(expected_tasks),
        unique_alpha_programs=len({row["case"]["task_id"] for row in observations if row["representation"] == "alpha"}),
        source_groups=planned["source_groups"], pair_decisions=len(decisions), neural_forwards=0, training_updates=0,
        original_feedback_sha256=file_sha(frozen/"ORIGINAL_FEEDBACK.jsonl"),
        evidence_sha256={name: file_sha(root/name) for name in ("SOURCE_ROSTER.json", "SOURCE_EXPOSURE.json", "operations.jsonl", "attempts.jsonl", "decisions.jsonl", "observations.jsonl", "equivalence.jsonl")},
        scope="ordinary public representation and source-memory mechanism; finite declared populations only",
        iid_claim=False, statistical_calibration_certificate=False, seven_cell_superiority=False, adoption_status="NO_ADOPTION")
    with (root/output_name).open("x") as stream:
        stream.write(canonical(result)+"\n")
    return result
