"""Durable direct-OS controller for the unchanged a733 joint capital algebra.

This is an explicit orchestration fork, not a patch to the sealed mathematical
gate. The runner pins and qualifies the actual neural callback before invoking
this controller. No model update or deployment operation is provided here.
"""

from copy import deepcopy
from dataclasses import asdict
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json
import os

from joint_gate import (Bindings, Proposal, JointPlan, Capital, DIFFERENCE_WIDTH,
                        CAP_BIAS, digest, require, evaluate_block, decision_receipt)
from gate_streams import issue_case, validate_case, specification


def _fsync_directory(path):
    descriptor = os.open(str(path), os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_durable(path, value):
    path = Path(path)
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
    _fsync_directory(path.parent)


def _file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def default_plan(maximum_blocks=2048):
    # Unlimited one-use spending alpha/[j(j+1)]: j=1 receives 1/40,
    # split equally into two 1/80 nulls. A later candidate cannot reuse j=1.
    return JointPlan(F(1, 20), F(1, 2), F(0), F(13, 20), F(1),
                     maximum_blocks, maximum_candidates=None)


def reserve_candidate(directory, plan, proposal):
    require(isinstance(plan, JointPlan) and isinstance(proposal, Proposal)
            and isinstance(proposal.bindings, Bindings), "Use the sealed gate's typed scientific bindings")
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    _fsync_directory(root.parent)
    fixed_context = {name: value for name, value in asdict(proposal.bindings).items()
                     if name not in {"incumbent_model_sha256", "candidate_model_sha256"}}
    family_contents = {"plan": plan.json(), "fixed_scientific_context": fixed_context,
                       "actual_issue_contract": specification()}
    family = root / "FAMILY.json"
    try:
        write_durable(family, family_contents)
    except FileExistsError:
        require(json.loads(family.read_text()) == family_contents,
                "The one-use family plan, scientific context or direct-OS issue law changed")
    alpha = plan.alpha(proposal.candidate_index)
    claim = root / f"candidate-{proposal.candidate_index:09d}.json"
    write_durable(claim, {"proposal": asdict(proposal), "plan_sha256": digest(plan.json()),
                  "issue_contract_sha256": digest(specification()),
                  "alpha_candidate_ndu_risk": list(map(str, alpha)),
                  "not_refunded_after_failure_or_exhaustion": True})
    return alpha, str(claim)


def run_joint_gate(plan, proposal, callback, kernel, output, family_directory):
    """Same scientific interface as a733, with fully durable explicit issues.

An issue is a whole new IID input block, not a mask cycle or re-seeded retry.
The real callback must use the already qualified forward execution contract,
read targets only after all eight roots are completely delivered, and return
the original RootRecord/Block types. All numerical capital operations below
are the original sealed Capital/evaluate_block/decision_receipt methods.
"""
    require(callable(callback) and callable(kernel), "Actual evaluator and native interval kernel are required")
    alpha, claim = reserve_candidate(family_directory, plan, proposal)
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    _fsync_directory(output.parent)
    freeze = {"proposal": asdict(proposal), "plan": plan.json(),
              "alpha_candidate_ndu_risk": list(map(str, alpha)),
              "family_claim": claim, "actual_issue_contract": specification(),
              "new_draws_before_freeze": 0}
    write_durable(output / "FREEZE.json", freeze)
    freeze_sha = digest(freeze)
    ndu = Capital(DIFFERENCE_WIDTH + CAP_BIAS + plan.minimum_ndu_improvement,
                  plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    risk = Capital(1 + plan.uniform_QQ_upper - plan.risk_cap,
                   plan.bet_fractions, plan.mixture_weights, plan.capital_bits)
    ndu_crossed = risk_crossed = False
    status, completed, issued, stage = "retained_budget_exhausted", 0, 0, "frozen"
    try:
        for index in range(1, plan.maximum_blocks + 1):
            directory = output / f"block-{index:07d}"
            directory.mkdir()
            _fsync_directory(output)
            stage = "issuing_complete_input_and_all_innovations"
            case = issue_case(freeze_sha, index)
            counts = validate_case(case, freeze_sha, index, require_fresh=True)
            write_durable(directory / "ISSUED.json", case)
            issued = index
            issued_digest, issued_file_sha = digest(case), _file_sha(directory / "ISSUED.json")
            stage = "actual_complete_neural_callback"
            block = callback(case, directory)
            require(digest(case) == issued_digest
                    and _file_sha(directory / "ISSUED.json") == issued_file_sha,
                    "The callback modified its already durable random/input issue")
            validate_case(case, freeze_sha, index, require_fresh=True)
            stage = "original_interval_evaluator"
            difference, risk_interval, arithmetic = evaluate_block(plan, proposal, case, block, kernel)
            require(all(record.shape == case["root_streams"][i]["shape"]
                        for roots in (block.incumbent_roots, block.candidate_roots)
                        for i, record in enumerate(roots)),
                    "A callback substituted an auxiliary shape after the complete issue")
            require(arithmetic["shape_declared_complete_outputs"] == counts["two_model_actual_outputs"]
                    and arithmetic["shape_declared_core"] == counts["two_model_actual_core_calls"],
                    "The callback completed a different auxiliary population")
            # Work on copies, then commit only after the observation is durable.
            # If observation IO fails, the failure receipt retains the last
            # completely persisted capital prefix; it never creates admission.
            following_ndu, following_risk = deepcopy(ndu), deepcopy(risk)
            following_ndu_crossed, following_risk_crossed = ndu_crossed, risk_crossed
            if not ndu_crossed:
                following_ndu.advance(difference.upper + CAP_BIAS + plan.minimum_ndu_improvement)
                following_ndu_crossed = following_ndu.crossed(alpha[1])
            if not risk_crossed:
                following_risk.advance(risk_interval.upper - plan.risk_cap)
                following_risk_crossed = following_risk.crossed(alpha[2])
            stage = "persist_complete_observation_before_capital_commit"
            write_durable(directory / "OBSERVATION.json", {
                "issued_case_sha256": issued_digest, "issued_file_sha256": issued_file_sha,
                "complete_issue_counts": counts, "arithmetic": arithmetic,
                "ndu_capital": following_ndu.json(), "risk_capital": following_risk.json(),
                "ndu_crossed": following_ndu_crossed, "risk_crossed": following_risk_crossed})
            ndu, risk = following_ndu, following_risk
            ndu_crossed, risk_crossed = following_ndu_crossed, following_risk_crossed
            completed += 1
            stage = "complete_statistical_block"
            if ndu_crossed and risk_crossed:
                status = "admitted_both_conditions"
                break
            if ((not ndu_crossed and not any(ndu.values))
                    or (not risk_crossed and not any(risk.values))):
                status = "retained_irrecoverable_zero_capital"
                break
    except BaseException as error:
        receipt = decision_receipt(proposal, "retained_failure", completed, ndu, risk, alpha, freeze_sha)
        receipt.update(exception=type(error).__name__, message=str(error), automatic_retry=False,
                       issued_input_blocks=issued, failure_stage=stage,
                       failed_block_is_not_a_complete_statistical_unit=True,
                       already_completed_prefix_preserved=True,
                       alpha_slot_not_refunded=True)
        write_durable(output / "FAILURE.json", receipt)
        raise
    receipt = decision_receipt(proposal, status, completed, ndu, risk, alpha, freeze_sha)
    receipt.update(issued_input_blocks=issued, alpha_slot_not_refunded=True,
                   complete_issue_contract_sha256=digest(specification()))
    write_durable(output / "DECISION.json", receipt)
    return receipt
