"""Separate rule migration and model adoption using the existing owner APIs."""

from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path

import owner_data
from cutover import binding, native_credit_contract, native_score
from hia_state import (NativeKernel, Q, advance_in_transaction, create_state_in_transaction,
                       install_schema, read_state, reset_in_transaction)
from joint_owner import proposal
from owner_data import GRAPH, GROUP, components, part, sha, write_json
from policy_owner import PolicyCellOwner, PolicyQualification, migration_proposal
from hepta_cells.component_types import CellError, Qualification, digest


def database_digest(owner):
    return hashlib.sha256("\n".join(owner.db.iterdump()).encode()).hexdigest()


def integrate(output, roots, candidate, pred, reproduction, panel, protocol):
    output = Path(output)
    parents = components(roots["artifacts"], output)
    trace = NativeKernel(Path(owner_data.__file__).resolve().parents[2], output / "native-cache")
    score = native_score(roots["score"])
    credit = native_credit_contract(score, trace)
    envelope = {"evaluator_digest": digest("trusted-host-native-head-compatibility-evaluator-v1"),
                "qualification_profile": digest(protocol), "max_migrations": protocol["max_policy_migrations"]}
    owner = PolicyCellOwner(output / "owner.sqlite", envelope=envelope)
    refusals, hooks = [], []
    try:
        initial = owner.register_group(GROUP, [part(name) for name in parents], digest({"roles": GRAPH, "native_credit": credit}))
        old_binding = binding(initial, trace)
        install_schema(owner.db)
        row = owner.db.execute("SELECT payload FROM intents WHERE partition=? AND request='train:000'", (part("mem").digest,)).fetchone()
        cue = json.loads(row["payload"])["inputs"][0]
        label = json.loads((output / "TEACHER.json").read_text())["goal"][0]
        raw = score.score([round(value * Q) for value in cue] + [Q], Q // 2, label)
        owner.db.execute("BEGIN IMMEDIATE")
        try:
            state = create_state_in_transaction(owner.db, old_binding)
            parent_trace = advance_in_transaction(owner.db, old_binding, {
                "invocation_id": "native-policy:parent-trace", "expected_cursor": state["cursor"],
                "expected_state_digest": state["state_digest"], "decay": 0,
                "drive": raw["scores"], "activation": [Q] * 5}, trace)
            state = read_state(owner.db, old_binding)
            owner.db.commit()
        except BaseException:
            owner.db.rollback()
            raise
        if not any(state["eligibility"]):
            raise CellError("qualification requires a genuinely nonzero predecessor trace")

        def refused(label, function, message):
            before = database_digest(owner)
            try:
                function()
            except CellError as error:
                if message not in str(error) or database_digest(owner) != before:
                    raise CellError("refusal reason or unchanged-owner check failed") from error
                refusals.append({"case": label, "reason": str(error), "unchanged_database": True})
            else:
                raise CellError("a required policy/model refusal was not enforced")

        candidates = {"mem": candidate, "pred": pred}
        early = proposal(initial, candidates)
        early_eval = digest({"known_panel": panel, "proposal": early})
        early_request = Qualification(early["source_digest"], early["candidate_digest"], early_eval)
        owner.qualify = lambda request: asdict(request) == asdict(early_request)
        refused("native candidate before rule migration", lambda: owner.adopt_joint(
            GROUP, "native-policy:before-rule", initial, candidates, early_eval), "candidate changed the frozen update or evaluation rule")

        rule = reproduction["learner"]
        target = replace(owner.population_plan, cells=tuple(
            replace(cell, update_rule=rule["update_rule"]) if cell.cell_id == "mem" else cell
            for cell in owner.population_plan.cells))
        contract = {"mem": {"update_rule": rule["update_rule"],
                            "implementation_digest": rule["record"]["implementation_digest"],
                            "configuration_digest": rule["record"]["configuration_digest"]}}
        source = owner.policy_snapshot()
        policy_state_contract = {"implementation_sha256": sha(Path(__file__)), "old_binding": old_binding,
                                 "state_digest": state["state_digest"], "decision": "explicit zero reset on rule migration"}
        policy_state_digest = digest(policy_state_contract)

        def policy_reset(conn, previous, accepted, operation):
            if previous != source:
                raise CellError("rule reset names another policy predecessor")
            hooks.append(operation)
            return reset_in_transaction(conn, old_binding, binding(accepted["groups"][0], trace), operation,
                                        state["state_digest"], "explicit reset after learning-rule migration")

        policy_bound = migration_proposal(source, target, contract, policy_state_digest)
        policy_eval = {"proposal": policy_bound, "learner": rule, "native_reproduction": sha(output / "native-reproduction/REPRODUCTION.json"),
                       "known_panel": panel, "scope": "trusted-host compatibility decision; fixed previously inspected task"}
        policy_request = PolicyQualification(policy_bound["source_digest"], policy_bound["migration_digest"],
                                             digest(policy_eval), envelope["evaluator_digest"])
        policy_args = ("native-policy:rule", source, target, contract, digest(policy_eval))
        policy_kw = {"transition_state": policy_reset, "transition_state_digest": policy_state_digest}
        owner.policy_qualify = lambda request: False
        refused("denied learning-rule decision", lambda: owner.migrate_policy(*policy_args, **policy_kw), "host evaluator did not qualify")
        owner.policy_qualify = lambda request: asdict(request) == asdict(policy_request)
        policy_receipt = owner.migrate_policy(*policy_args, **policy_kw)
        if owner.migrate_policy(*policy_args, **policy_kw) != policy_receipt:
            raise CellError("policy acknowledgment replay changed")
        after_policy = owner.snapshot(GROUP)
        if policy_receipt["accepted"]["current_models"] != source["current_models"]:
            raise CellError("policy-only migration changed model parameters")
        intermediate_binding = binding(after_policy, trace)
        intermediate = read_state(owner.db, intermediate_binding)
        if any(intermediate["eligibility"]) or intermediate["cursor"] != state["cursor"]:
            raise CellError("policy trace reset or monotone cursor differs")
        refused("old cohort after rule migration", lambda: owner.consume(
            GROUP, "native-policy:stale-consumer", initial, [(part("mem"), parents["mem"], "stale", {"inputs": [cue]})]), "snapshot is no longer")

        model_state_digest = digest({"implementation_sha256": sha(Path(__file__)), "old_binding": intermediate_binding,
                                    "state_digest": intermediate["state_digest"], "decision": "explicit zero reset on model adoption"})

        def model_reset(conn, previous, accepted, operation):
            if previous != after_policy:
                raise CellError("model reset names another accepted policy cohort")
            hooks.append(operation)
            return reset_in_transaction(conn, intermediate_binding, binding(accepted, trace), operation,
                                        intermediate["state_digest"], "explicit reset after native MEM and PRED adoption")

        model_bound = proposal(after_policy, candidates, transition_state_digest=model_state_digest)
        model_eval = {"proposal": model_bound, "known_panel": panel, "policy_receipt_sha256": digest(policy_receipt),
                      "native_candidate_bundle": candidate.bundle.record(), "PRED_candidate_bundle": pred.bundle.record(),
                      "scope": "full-cohort engineering qualification; retained panels, no new confidence claims"}
        model_request = Qualification(model_bound["source_digest"], model_bound["candidate_digest"], digest(model_eval))
        model_args = (GROUP, "native-policy:models", after_policy, candidates, digest(model_eval))
        model_kw = {"transition_state": model_reset, "transition_state_digest": model_state_digest}
        owner.qualify = None
        refused("policy decision without model decision", lambda: owner.adopt_joint(*model_args, **model_kw), "host did not qualify")
        owner.qualify = lambda request: asdict(request) == asdict(model_request)
        model_receipt = owner.adopt_joint(*model_args, **model_kw)
        if owner.adopt_joint(*model_args, **model_kw) != model_receipt or hooks != ["native-policy:rule", "native-policy:models"]:
            raise CellError("model acknowledgment replay repeated or changed a transition")
        accepted = model_receipt["accepted_snapshot"]
        native_binding = binding(accepted, trace)
        current_state = read_state(owner.db, native_binding)
        if any(current_state["eligibility"]) or current_state["cursor"] != state["cursor"]:
            raise CellError("model trace reset or cursor continuity differs")
        report = {"policy_evaluation": policy_eval, "policy_receipt": policy_receipt,
                  "model_evaluation": model_eval, "model_receipt": model_receipt,
                  "parent_score": raw, "parent_trace": parent_trace, "resets": hooks,
                  "reset_state": current_state, "refusals": refusals,
                  "score_native_calls": score.native_calls, "trace_native_calls": trace.native_calls,
                  "accepted_policy_snapshot": owner.policy_snapshot(), "independent_evaluator_authority": False}
        write_json(output / "ADOPTION.json", report)
        return {"accepted_snapshot": accepted, "accepted_policy_snapshot": report["accepted_policy_snapshot"],
                "native_binding": native_binding, "native_credit_contract": credit}
    finally:
        owner.close()
