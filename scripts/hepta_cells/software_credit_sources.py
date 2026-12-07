"""Authenticate only the original TRAIN/DEV source prefix and fixed pairs."""

import hashlib
import json
from pathlib import Path
import time

from experiments.verification_cell_verify1.model_protocol import (
    canonical,
    digest,
    file_sha,
)
from experiments.verification_cell_verify1.software_audit import check_record
from experiments.verification_cell_verify1.software_pair_protocol import (
    pair_cases,
    raw_score,
    selected_index,
    selector_identity,
)
from experiments.verification_cell_verify1.software_service import (
    read_pinned,
    validate_bundle,
)
from experiments.verification_cell_verify1.software_tasks import cases

from .software_retention import CONTEXTS, load_software_panel, unique_object


def write_json(path, value):
    with Path(path).open("x") as stream:
        stream.write(canonical(value) + "\n")
    return file_sha(path)


def read_protocol(path, expected_sha):
    protocol = read_pinned(path, expected_sha)
    if protocol["schema"] != "hepta.masked-software-credit-replay-protocol.v1":
        raise ValueError("frozen masked source-replay protocol required")
    return protocol


def operation_prefix(path, required):
    found, seen, raw_rows, prefix_hash = {}, set(), [], hashlib.sha256()
    scanned, byte_count = 0, 0
    with Path(path).open("rb") as stream:
        while required - found.keys():
            raw = stream.readline(1024 * 1024 + 1)
            if not raw or len(raw) > 1024 * 1024:
                raise ValueError("bounded original operation prefix is incomplete")
            row = json.loads(raw, object_pairs_hook=unique_object)
            if row.get("context", {}).get("split") == "confirmation":
                raise ValueError("TRAIN/DEV linkage must finish before confirmation")
            identifier = row["operation_id"]
            if identifier in seen:
                raise ValueError("duplicate original operation identifier")
            seen.add(identifier)
            prefix_hash.update(raw)
            scanned += 1
            byte_count += len(raw)
            if identifier in required:
                found[identifier] = row
                raw_rows.append(raw)
    return (
        found,
        b"".join(raw_rows),
        dict(
            parsed_rows=scanned,
            parsed_bytes=byte_count,
            parsed_prefix_sha256=prefix_hash.hexdigest(),
            required_operations=len(found),
            last_operation_id=identifier,
            parsed_confirmation_rows=0,
        ),
    )


def load_sources(directory, protocol, project_root, output):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    root, project, out = Path(directory), Path(project_root), Path(output)
    for name, expected in protocol["source_files"].items():
        if file_sha(root / name) != expected:
            raise ValueError("original source file changed: " + name)
    for name, expected in protocol["original_source_pins"].items():
        path = project / "experiments/verification_cell_verify1" / name
        if file_sha(path) != expected:
            raise ValueError("frozen source implementation changed: " + name)
    checkpoint = project / protocol["frozen_checkpoint"]
    bundle = validate_bundle(
        read_pinned(checkpoint, protocol["frozen_checkpoint_sha256"])
    )
    plan = json.loads((root / "plan.json").read_text(), object_pairs_hook=unique_object)
    if plan["groups"] != 2 or digest(plan) != bundle["source_plan_sha256"]:
        raise ValueError("exact original source plan required")
    rows, case_map, panels = {}, {}, {}
    for split in protocol["allowed_splits"]:
        if split not in ("train", "development"):
            raise ValueError("confirmation cannot enter source replay")
        path = root / (split + "_features.jsonl")
        panel = load_software_panel(path, expected_split=split)
        if (
            len(panel.records) != 60
            or json.loads(panel.encoder_json) != bundle["encoder_identity"]
        ):
            raise ValueError(
                "sixty exact source-bound observations per allowed split required"
            )
        panels[split] = panel
        rows[split] = [
            json.loads(raw, object_pairs_hook=unique_object)
            for raw in path.read_text().splitlines()
        ]
        case_map.update({case["task_id"]: case for case in cases(split, 2)})
    if panels["train"].source_groups & panels["development"].source_groups:
        raise ValueError("split source groups overlap")
    records = [row for split in protocol["allowed_splits"] for row in rows[split]]
    required = {
        row[key]
        for row in records
        for key in ("feature_operation_id", "outcome_operation_id")
    }
    if len(required) != 240 or len(case_map) != 120:
        raise ValueError("original distinct feature/outcome roster changed")
    operations, raw_rows, prefix = operation_prefix(root / "operations.jsonl", required)
    if not all(
        check_record(row, operations, case_map[row["task_id"]]) for row in records
    ):
        raise ValueError("actual feature/program-outcome provenance failed")
    (out / "authenticated_operations.jsonl").write_bytes(raw_rows)
    write_json(out / "authenticated_sources.json", records)
    source_cost = dict(
        status="reused_original_costs_not_new_execution",
        feature_operations=120,
        outcome_operations=120,
        feature_wall_ns=sum(
            operations[r["feature_operation_id"]]["wall_ns"] for r in records
        ),
        feature_cpu_ns=sum(
            operations[r["feature_operation_id"]]["cpu_ns"] for r in records
        ),
        feature_prompt_tokens=sum(
            operations[r["feature_operation_id"]]["prompt_tokens"] for r in records
        ),
        outcome_wall_ns=sum(
            operations[r["outcome_operation_id"]]["wall_ns"] for r in records
        ),
        outcome_cpu_ns=sum(
            operations[r["outcome_operation_id"]]["cpu_ns"] for r in records
        ),
        other_original_model_load_score_and_head_fit_cost="not newly incurred; complete upstream ledger remains in the pinned original archive",
    )
    receipt = dict(
        schema="hepta.masked-credit-original-source-audit.v1",
        all_120_records_checked=True,
        original_files=protocol["source_files"],
        encoder_identity=bundle["encoder_identity"],
        operation_prefix=prefix,
        original_reused_cost=source_cost,
        new_encoder_forwards=0,
        new_program_executions=0,
        new_independent_source_units=0,
        wall_ns=time.perf_counter_ns() - started,
        cpu_ns=time.process_time_ns() - cpu,
    )
    return rows, operations, bundle, receipt


def reconstruct_pairs(rows, operations, bundle, protocol):
    started, cpu = time.perf_counter_ns(), time.process_time_ns()
    selector = selector_identity(bundle, protocol["frozen_checkpoint_sha256"])
    profile = dict(
        schema="hepta.masked-credit-feature-profile.v1",
        encoder_identity=bundle["encoder_identity"],
        frozen_selector=selector,
        features=protocol["features"],
        bias=protocol["bias"],
        normalization=protocol["normalization"],
    )
    profile_sha, result = digest(profile), {}
    for split in ("train", "development"):
        by_id = {row["task_id"]: row for row in rows[split]}
        settings = protocol["pair_construction"]
        pairs = pair_cases(
            settings[split + "_seed"], 2, settings[split + "_slot_base"], split
        )
        result[split] = []
        for pair in pairs:
            original = [by_id[case["task_id"]] for case in pair]
            scores = [raw_score(bundle, row["features"]) for row in original]
            winner = selected_index(pair, scores)
            context = pair[0]["public"]["context"]
            features = (
                scores
                + [scores[0] - scores[1]]
                + [float(context == name) for name in CONTEXTS]
            )
            decision = dict(
                schema="hepta.masked-credit-source-replay-decision.v1",
                split=split,
                source_group=pair[0]["source_group"],
                task_ids=[c["task_id"] for c in pair],
                raw_scores=scores,
                selected_index=winner,
                feature_profile=profile_sha,
                feature_sha256=digest(features),
                selector_sha256=digest(selector),
                authority="none; original-source numerical replay",
            )
            outcomes = [operations[row["outcome_operation_id"]] for row in original]
            actual = [record["outcome"]["goal_error"] for record in outcomes]
            result[split].append(
                dict(
                    decision=decision,
                    decision_sha256=digest(decision),
                    features=features,
                    context=context,
                    cases=pair,
                    original_rows=original,
                    original_outcome_sha256=[digest(record) for record in outcomes],
                    actual_outcomes=actual,
                    selected_mask=[index == winner for index in range(2)],
                    selected_visible_outcomes=[
                        value if index == winner else None
                        for index, value in enumerate(actual)
                    ],
                )
            )
    cost = dict(
        wall_ns=time.perf_counter_ns() - started,
        cpu_ns=time.process_time_ns() - cpu,
        pair_count=24,
        raw_candidate_scores=48,
        frozen_head_scores=96,
        logistic_head_dense_dot_multiplications=96
        * bundle["heads"][0]["feature_count"],
        normalization_and_nonlinear_scalar_operations="not included in dense-dot count; included in measured CPU/wall",
        new_encoder_forwards=0,
        new_feedback_observations=0,
    )
    return result, profile, cost


def observations_for(pairs, feature_profile, *, full_oracle=False):
    observed = []
    for pair in pairs:
        targets = (
            pair["actual_outcomes"]
            if full_oracle
            else pair["selected_visible_outcomes"]
        )
        for index, target in enumerate(targets):
            if target is None:
                continue
            if type(target) is not bool:
                raise ValueError(
                    "missing targets stay None and observed outcomes stay bool"
                )
            observed.append(
                dict(
                    schema="hepta.observed-action-credit.v1",
                    feature_profile=feature_profile,
                    features=pair["features"],
                    feature_sha256=digest(pair["features"]),
                    executed_action=("left", "right")[index],
                    goal_error=target,
                    decision_sha256=pair["decision_sha256"],
                    outcome_sha256=pair["original_outcome_sha256"][index],
                    source_group=pair["decision"]["source_group"],
                )
            )
    return observed
