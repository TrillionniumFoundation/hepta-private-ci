"""Bind reproduced candidates, a fixed confirmation and explicit native reset."""

from dataclasses import asdict
import json
import math
from pathlib import Path

import numpy as np

from owner_data import (BUDGET, FAMILY, GRAPH, GROUP, PROFILE, SEED, TOTAL,
                        JointCellOwner, components, part, sha, write_json)
from joint_owner import proposal
from hepta_cells.component_types import CellError, Qualification, digest
from models import evaluate, load_models
from hia_state import (NativeKernel, Q, advance_in_transaction, create_state_in_transaction,
                       install_schema, read_state, reset_in_transaction)
from native_score import NativeScore

FROZEN_MODELS = "703533f3556f5cee992f180fd37ff6014ca3088ea248a6a2fda51c547c5a8ba1"


def native_score(score_root):
    root = Path(score_root)
    report = json.loads((root / "REPORT.json").read_text())
    if report["status"] != "PASS_NATIVE_LOGIT_SCORE_AND_EXACT_EXPECTATIONS":
        raise CellError("native local score has not passed its fixed qualification")
    shared = report["builds"]["shared"]
    return NativeScore(root / "score.so", artifact_sha256=shared["artifact_sha256"],
                       source_sha256=report["source_sha256"]["score_q24.hepta"],
                       core_sha256=shared["core_sha256"])


def binding(snapshot, kernel):
    member = next(m for m in snapshot["members"] if m["partition"]["cell_id"] == "mem")
    return {"cell_id": "mem", "snapshot_digest": digest(snapshot),
            "owner_generation": member["owner_generation"], "width": 5,
            "kernel_digest": kernel.identity_digest}


def native_credit_contract(score, kernel):
    return {"raw_score": score.identity, "trace_kernel": kernel.identity,
        "feature_coordinates": ["numeric_cue_0", "numeric_cue_1", "numeric_cue_2", "numeric_cue_3", "bias_1"],
        "probability_convention": "MEM softmax class1, RNE Q24 clamped to [1,Q-1] for supervised labels",
        "credit_scope": "goal logit-difference supervised log-likelihood", "serving_decay_q24": Q // 4,
        "source_score_wrapper_sha256": sha(Path(__file__).parent.parent / "cell-hia-local-credit/native_score.py")}


def validate_confirmation(confirmation_root, candidates):
    root = Path(confirmation_root)
    frozen = json.loads((root / "MODELS_FROZEN.json").read_text())
    if sha(root / "MODELS_FROZEN.json") != FROZEN_MODELS or frozen["protocol_sha256"] != PROFILE:
        raise CellError("the declared training freeze differs")
    selected = root / (FAMILY + "-" + str(SEED))
    for name, expected in frozen["files"].items():
        if name.startswith(selected.name + "/") and sha(root / name) != expected:
            raise CellError("a fixed integration candidate artifact changed")
    report = json.loads((selected / "confirmation_8.json").read_text())
    if (report["family"] != FAMILY or report["seed"] != SEED or report["length"] != 8
        or report["phase"] != 2 or report["protocol_sha256"] != PROFILE or report["rows"] != 4096
        or sha(selected / report["raw_file"]) != report["raw_sha256"]):
        raise CellError("confirmation does not bind the preselected condition")
    models = load_models(selected)
    for name, candidate in candidates.items():
        if candidate.identity != models[name + "_candidate"].identity:
            raise CellError("adoption candidate differs from the confirmed model")
        models[name + "_candidate"] = candidate
    with np.load(selected / report["raw_file"], allow_pickle=False) as raw:
        data = {name: raw[name].copy() for name in ("cue", "unrelated_cue", "history", "action", "goal", "outcome", "optimal_action", "final_mode")}
    checked, decisions = evaluate(models, data)
    if checked != report["arms"]:
        raise CellError("actual reproduced candidates disagree with retained confirmation")
    radius = math.sqrt(2 * math.log(192 / 0.05) / 4096)
    for arm in ("mem_erased", "pred_reset"):
        joint = decisions["action_joint"] == data["optimal_action"]
        control = decisions["action_" + arm] == data["optimal_action"]
        gap = float(np.mean(joint.astype(float) - control.astype(float)))
        if report["comparisons"][arm] != {"gap": gap, "radius": radius, "lower_bound": gap - radius,
                                         "exceeds_practical_margin": gap - radius > 0.1}:
            raise CellError("retained confirmation bound differs from the original decisions")
    passed = (checked["joint"]["accuracy"] >= 0.8
        and all(report["comparisons"][arm]["lower_bound"] > 0.1 for arm in ("mem_erased", "pred_reset"))
        and checked["diagnostics"]["flat_prediction_max_difference"] <= 1e-12
        and checked["diagnostics"]["candidate_order_mismatches"] == 0)
    if not passed:
        raise CellError("preselected candidate failed; another seed cannot be substituted")
    return {"condition": {"family": FAMILY, "seed": SEED, "length": 8}, "passed": passed,
            "confirmation_sha256": sha(selected / "confirmation_8.json"), "raw_sha256": report["raw_sha256"],
            "frozen_models_sha256": FROZEN_MODELS, "actual_candidates_reevaluated": True,
            "comparisons": report["comparisons"], "joint_accuracy": checked["joint"]["accuracy"]}


def adopt(confirmation_root, output, score_root, candidates):
    output, root = Path(output), Path(confirmation_root)
    artifact_root = root / (FAMILY + "-" + str(SEED))
    checked = validate_confirmation(root, candidates)
    parents = components(artifact_root, output)
    kernel = NativeKernel(Path(__file__).resolve().parents[2], output / "native-cache")
    score = native_score(score_root)
    credit_contract = native_credit_contract(score, kernel)
    owner = JointCellOwner(output / "owner.sqlite")
    try:
        source = owner.register_group(GROUP, [part(name) for name in parents],
                                      digest({"roles": GRAPH, "native_credit": credit_contract}))
        old_binding = binding(source, kernel)
        install_schema(owner.db)
        # The first retained cue and exogenous teacher label populate a real
        # parent-version supervised head trace before the explicit cutover reset.
        row = owner.db.execute("SELECT payload FROM intents WHERE partition=? AND request='train:000'", (part("mem").digest,)).fetchone()
        cue = json.loads(row["payload"])["inputs"][0]
        teacher = json.loads((output / "TEACHER.json").read_text())["goal"][0]
        features = [round(value * Q) for value in cue] + [Q]
        raw = score.score(features, Q // 2, teacher)
        owner.db.execute("BEGIN IMMEDIATE")
        try:
            initial = create_state_in_transaction(owner.db, old_binding)
            old_trace = advance_in_transaction(owner.db, old_binding, {
                "invocation_id": "parent:supervised:0", "expected_cursor": initial["cursor"],
                "expected_state_digest": initial["state_digest"], "decay": 0,
                "drive": raw["scores"], "activation": [Q] * 5}, kernel)
            old_state = read_state(owner.db, old_binding)
            owner.db.commit()
        except BaseException:
            owner.db.rollback()
            raise
        if not any(old_state["eligibility"]):
            raise CellError("reset fixture requires a nonzero predecessor trace")
        contract = {"implementation_sha256": sha(Path(__file__)), "old_binding": old_binding,
                    "expected_state_digest": old_state["state_digest"], "reset_policy": "explicit_zero_reset",
                    "state_adapter_sha256": sha(Path(__file__).parent.parent / "cell-hia-state-integration/hia_state.py")}
        contract_digest = digest(contract)
        bound = proposal(source, candidates, transition_state_digest=contract_digest)
        evaluation = {"proposal": bound, "confirmation": checked,
            "native_credit_contract": credit_contract,
            "committed_source_provenance": {cell: sha(output / ("producer-" + cell) / "PROVENANCE.json") for cell in candidates},
            "producer_receipts_sha256": sha(output / "PRODUCER_RECEIPTS.json"), "transition_contract": contract,
            "scope": "same trusted host; fixed synthetic panel reused for this candidate's engineering adoption"}
        approved = Qualification(bound["source_digest"], bound["candidate_digest"], digest(evaluation))
        owner.qualify = lambda request: asdict(request) == asdict(approved)
        hook_calls = []

        def reset(conn, prior, accepted, operation):
            if prior != source:
                raise CellError("state transition names another predecessor")
            hook_calls.append(operation)
            return reset_in_transaction(conn, old_binding, binding(accepted, kernel), operation,
                                        old_state["state_digest"], "explicit reset after MEM/PRED parameter adoption")

        receipt = owner.adopt_joint(GROUP, "adopt:001", source, candidates, digest(evaluation),
                                   transition_state=reset, transition_state_digest=contract_digest)
        replay = owner.adopt_joint(GROUP, "adopt:001", source, candidates, digest(evaluation),
                                  transition_state=reset, transition_state_digest=contract_digest)
        accepted = receipt["accepted_snapshot"]
        new_state = read_state(owner.db, binding(accepted, kernel))
        if receipt != replay or hook_calls != ["adopt:001"] or any(new_state["eligibility"]) or new_state["cursor"] != old_state["cursor"]:
            raise CellError("joint cutover, explicit reset or exact acknowledgment replay differs")
        write_json(output / "ADOPTION.json", {"evaluation": evaluation, "receipt": receipt,
            "parent_score": raw, "parent_trace": old_trace, "reset_state": new_state,
            "hook_calls": hook_calls, "ack_replay_equal": True,
            "score_native_calls": score.native_calls, "trace_native_calls": kernel.native_calls})
        return accepted, binding(accepted, kernel), credit_contract
    finally:
        owner.close()
