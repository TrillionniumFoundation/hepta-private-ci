"""Separate exact policy/model decisions and explicit same-owner HIA resets."""

from dataclasses import asdict, replace
import json
from pathlib import Path

from producer import (GROUP, PROFILE, PolicyCellOwner, components, digest, envelope, learner,
                      part, producer_contract, protocol, require, sha, write_json)
from policy_owner import PolicyQualification, migration_proposal
from joint_owner import proposal
from hepta_cells.component_types import CellError, Qualification
from cutover import binding, native_credit_contract, native_score
from hia_state import (NativeKernel, Q, advance_in_transaction, create_state_in_transaction,
                       install_schema, read_state, reset_in_transaction)
from owner_data import GRAPH


def graph_contract(score, trace):
    return {"base_responsibilities": GRAPH, "explicit_learn_override": producer_contract(),
            "native_credit": native_credit_contract(score, trace),
            "serving_representation": protocol()["serving_representation"]}


def seed_feedback(owner, snapshot, trace, score, output, invocation, create=False):
    row = owner.db.execute("SELECT payload,receipt FROM intents WHERE partition=? AND request='train:000'", (part("mem").digest,)).fetchone()
    cue = json.loads(row["payload"])["inputs"][0]
    require(json.loads(row["receipt"])["output"]["logits"] == [[0.0, 0.0]], "initial feedback requires the retained zero parent")
    label = json.loads((Path(output) / "TEACHER.json").read_text())["goal"][0]
    key = binding(snapshot, trace)
    owner._begin()
    try:
        state = create_state_in_transaction(owner.db, key) if create else read_state(owner.db, key)
        raw = score.score([round(value * Q) for value in cue] + [Q], Q // 2, label)
        receipt = advance_in_transaction(owner.db, key, {"invocation_id": invocation,
            "expected_cursor": state["cursor"], "expected_state_digest": state["state_digest"],
            "decay": 0, "drive": raw["scores"], "activation": [Q] * 5}, trace)
        state = read_state(owner.db, key)
        require(any(state["eligibility"]), "cutover test requires nonzero parent-version trace")
        owner.db.commit()
        return {"raw_score": raw, "trace": receipt, "state": state}
    except BaseException:
        owner.db.rollback()
        raise


def reset_hook(owner, source_group, trace, reason):
    previous = binding(source_group, trace)
    state = read_state(owner.db, previous)
    contract = {"implementation_sha256": sha(Path(__file__)), "previous_binding": previous,
                "expected_state_digest": state["state_digest"], "reason": reason, "preserve_cursor": True}
    calls = []

    def apply(conn, prior, accepted, operation):
        old = next(g for g in prior["groups"] if g["group_id"] == GROUP) if "groups" in prior else prior
        new = next(g for g in accepted["groups"] if g["group_id"] == GROUP) if "groups" in accepted else accepted
        require(old == source_group, "state reset names another predecessor cohort")
        calls.append(operation)
        return reset_in_transaction(conn, previous, binding(new, trace), operation, state["state_digest"], reason)

    return contract, apply, calls


def adopt(config, candidates):
    from integration import verify_candidates, verify_source
    output = Path(config["output"])
    verify_source(config["source_freeze"])
    verify_candidates(output)
    result = json.loads((output / "CONFIRMATION.json").read_text())
    expected_status = "PASS_DEVELOPMENT_RAW_HEAD_AND_FULL_COHORT" if config["development_only"] else "PASS_FRESH_RAW_HEAD_AND_FULL_COHORT"
    require(result["status"] == expected_status and result["development_only"] == config["development_only"] and
            all(result["criteria"].values()), "confirmation failed or changed evaluation mode")
    require(sha(output / "CONFIRMATION_RAW.npz") == result["raw_sha256"] and
            result["candidate_identities"] == {name: value.identity.digest for name, value in candidates.items()}, "confirmation names different candidates")
    parents, rule = components(config, output), learner()
    trace = NativeKernel(Path(__file__).resolve().parents[2], output / "native-cache")
    score = native_score(config["score_root"])
    require(score.identity == rule["record"]["native_identity"]["score"], "feedback score differs from qualified arithmetic")
    owner = PolicyCellOwner(output / "owner.sqlite", envelope=envelope())
    calls = {"policy_qualifier": 0, "model_qualifier": 0}
    try:
        initial = owner.register_group(GROUP, [part(name) for name in parents], digest(graph_contract(score, trace)))
        install_schema(owner.db)
        first = seed_feedback(owner, initial, trace, score, output, "parent:trace:0", True)
        gate = {"confirmation_sha256": sha(output / "CONFIRMATION.json"), "raw_sha256": result["raw_sha256"],
                "producer_receipts_sha256": sha(output / "PRODUCER_RECEIPTS.json"), "source_profile": PROFILE,
                "native_training_sha256": sha(output / "producer-mem/TRAINING.json"), "new_rule": rule}
        premature = proposal(initial, candidates)
        expected = Qualification(premature["source_digest"], premature["candidate_digest"], digest(gate))

        def model_qualifier(request):
            calls["model_qualifier"] += 1
            return asdict(request) == asdict(expected)

        owner.qualify = model_qualifier
        before = owner._owned_rows_digest()
        try:
            owner.adopt_joint(GROUP, "model:before-policy", initial, candidates, digest(gate))
        except CellError as error:
            require("frozen update" in str(error), "premature adoption failed for an unexpected reason")
            refusal = str(error)
        else:
            raise CellError("new rule was adopted without policy migration")
        require(owner._owned_rows_digest() == before and read_state(owner.db, binding(initial, trace)) == first["state"], "refused model request changed state")
        source = owner.policy_snapshot()
        target = replace(owner.population_plan, cells=tuple(replace(cell, update_rule=rule["update_rule"]) if cell.cell_id == "mem" else cell for cell in owner.population_plan.cells))
        rules = {"mem": {"update_rule": rule["update_rule"], **{key: rule["record"][key] for key in ("implementation_digest", "configuration_digest")}}}
        contract, reset_policy, policy_resets = reset_hook(owner, initial, trace, "explicit reset after bounded native learning-rule migration")
        bound = migration_proposal(source, target, rules, digest(contract))
        policy_evaluation = {"proposal": bound, "gate": gate, "transition": contract,
            "scope": "functional bounded native admission; no improved-rule-over-incumbent claim", "passed": True}
        approved = PolicyQualification(bound["source_digest"], bound["migration_digest"], digest(policy_evaluation), envelope()["evaluator_digest"])

        def policy_qualifier(request):
            calls["policy_qualifier"] += 1
            return asdict(request) == asdict(approved)

        owner.policy_qualify = policy_qualifier
        policy_receipt = owner.migrate_policy("policy:native:1", source, target, rules, digest(policy_evaluation),
            transition_state=reset_policy, transition_state_digest=digest(contract))
        require(owner.migrate_policy("policy:native:1", source, target, rules, digest(policy_evaluation),
            transition_state=reset_policy, transition_state_digest=digest(contract)) == policy_receipt, "policy replay differs")
        after_policy = owner.snapshot(GROUP)
        policy_state = read_state(owner.db, binding(after_policy, trace))
        require(source["current_models"] == policy_receipt["accepted"]["current_models"] and
                not any(policy_state["eligibility"]) and policy_state["cursor"] == 1,
                "rule migration changed a model or failed to reset its bound trace")
        second = seed_feedback(owner, after_policy, trace, score, output, "policy:trace:1")
        model_contract, reset_model, model_resets = reset_hook(owner, after_policy, trace,
            "explicit reset after native MEM and original PRED parameter adoption")
        model_bound = proposal(after_policy, candidates, transition_state_digest=digest(model_contract))
        model_evaluation = {"proposal": model_bound, "gate": gate, "transition": model_contract,
                            "policy_receipt_digest": digest(policy_receipt), "passed": True}
        expected = Qualification(model_bound["source_digest"], model_bound["candidate_digest"], digest(model_evaluation))
        receipt = owner.adopt_joint(GROUP, "model:native:1", after_policy, candidates, digest(model_evaluation),
            transition_state=reset_model, transition_state_digest=digest(model_contract))
        require(owner.adopt_joint(GROUP, "model:native:1", after_policy, candidates, digest(model_evaluation),
            transition_state=reset_model, transition_state_digest=digest(model_contract)) == receipt,
            "model acknowledgment replay differs")
        accepted = owner.snapshot(GROUP)
        final_state = read_state(owner.db, binding(accepted, trace))
        require(not any(final_state["eligibility"]) and final_state["cursor"] == 2 and
                policy_resets == ["policy:native:1"] and model_resets == ["model:native:1"] and
                calls == {"policy_qualifier": 1, "model_qualifier": 2}, "cutover reset or replay repeated work")
        write_json(output / "DECISIONS.json", {"premature_model_refusal": refusal,
            "premature_refusal_preserved_owner_and_trace": True, "policy_evaluation": policy_evaluation,
            "policy_receipt": policy_receipt, "model_evaluation": model_evaluation, "model_receipt": receipt,
            "initial_feedback": first, "post_policy_feedback": second, "after_policy_state": policy_state,
            "final_state": final_state, "qualifier_calls": calls, "policy_reset_calls": policy_resets,
            "model_reset_calls": model_resets, "policy_and_model_ack_replay_equal": True,
            "score_native_calls": score.native_calls, "trace_native_calls": trace.native_calls})
        return {"accepted_snapshot": accepted, "accepted_policy": owner.policy_snapshot(),
                "native_binding": binding(accepted, trace), "graph_contract": graph_contract(score, trace),
                "native_credit_contract": native_credit_contract(score, trace)}
    finally:
        owner.close()
