"""Nineteen fixed rejections; each must leave owner and physical work unchanged."""
from copy import copy
from dataclasses import asdict, replace
import json
import os

import torch

from durable_state_v1.budget_types import BudgetError, Cost, Frontier
from state_codec import tree_digest

from . import four_contract as contract
from .four_registry import FourRegistry
from .functional_joint import FourFunctionalJoint


def reject(name, operation, controller, registry, meter, output, evidence, message=None):
    joint = controller.joint
    def observation():
        return dict(owner=joint.owner.inspect(joint.frontier.run_id), meter=meter.rows,
            raw_attempts=registry.raw_attempts, raw_returns=registry.raw_returns,
            control_digest=tree_digest(joint.control), model_digests={k: tree_digest(m.payload) for k, m in joint.members.items()},
            adapter_calls={k: m.adapter.physical_calls for k, m in joint.members.items()})
    before = contract.canonical(observation())
    rng = torch.get_rng_state().clone()
    evidence.stage = "reject:" + name
    try:
        operation()
    except (ValueError, BudgetError) as error:
        if message is not None and message not in str(error):
            raise AssertionError("rejection occurred at the wrong guard: " + name) from error
        detail = dict(type=type(error).__name__, message=str(error)[:512])
    else:
        raise AssertionError("forbidden operation was accepted: " + name)
    if before != contract.canonical(observation()) or not torch.equal(rng, torch.get_rng_state()):
        raise AssertionError("rejected operation changed physical work, state, RNG or owner: " + name)
    row = dict(name=name, rejected=True, unchanged=True, error=detail)
    raw = contract.canonical(row) + b"\n"
    with os.fdopen(os.open(output / "REJECTIONS.partial.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    evidence.completed.append(row)
    return row


def initial_cases(controller, registry, meter, output, evidence):
    joint, run_id = controller.joint, controller.joint.frontier.run_id
    owner = joint.owner
    all_bindings = [("controller", joint.binding)] + [(k, joint.members[k].binding) for k in contract.KINDS]
    wrong_video = [(k, replace(b, support_digest="0" * 64) if k == "video" else b) for k, b in all_bindings]
    current = joint.frontier
    text = joint.members["text"].frontier
    def wrong_control():
        altered = copy(joint)
        altered.binding = replace(joint.binding, support_digest="0" * 64)
        FourFunctionalJoint(altered, registry)
    actions = [
        ("duplicate_setup", controller.setup, "setup already committed"),
        ("premature_close", controller.close, "all fixed rounds"),
        ("duplicate_batch", lambda: owner.admit_batch("four-setup", [(current, "negative:batch", "wait", Cost())]), "batch already admitted"),
        ("duplicate_operation", lambda: owner.admit_batch("negative-op", [(current, "four-setup:controller", "wait", Cost())]), "operation already admitted"),
        ("missing_portfolio_member", lambda: owner.restore_portfolio(run_id, all_bindings[:-1]), "complete portfolio"),
        ("wrong_video_binding", lambda: owner.restore_portfolio(run_id, wrong_video), "binding mismatch"),
        ("single_member_admit", lambda: owner.admit(current, "negative:old", "wait", Cost()), "requires admit_batch"),
        ("single_member_restore", lambda: owner.restore_state(run_id, "text", joint.members["text"].binding), "requires restore_portfolio"),
        ("six_ticket_batch", lambda: owner.admit_batch("negative-six", [(current, "negative:" + str(i), "wait", Cost()) for i in range(6)]), "bounded batch"),
        ("duplicate_member", lambda: owner.admit_batch("negative-member", [(current, "negative:a", "wait", Cost()), (current, "negative:b", "wait", Cost())]), "distinct members"),
        ("wrong_coordinator_order", lambda: owner.admit_batch("negative-order", [(text, "negative:t", "initialize", Cost()), (current, "negative:c", "dispatch", Cost())]), "must begin"),
        ("physical_budget_overflow", lambda: owner.admit_batch("negative-overflow", [(current, "negative:oc", "dispatch", Cost()), (text, "negative:ot", "initialize", Cost(dense_macs=contract.FULL_PHYSICAL_COST[0] + 1))]), None),
        ("different_controller_binding", wrong_control, "same frozen composition"),
        ("required_video_missing", lambda: FourRegistry(registry.three, None), "original two frozen model stores"),
    ]
    return [reject(name, fn, controller, registry, meter, output, evidence, msg) for name, fn, msg in actions]


def stale_cases(controller, registry, meter, output, evidence, prior_view):
    joint, owner = controller.joint, controller.joint.owner
    rows = {row["process_id"]: row for row in prior_view["processes"]}
    def prior(kind):
        return Frontier(**{key: rows[kind][key] for key in asdict(joint.frontier)})
    video_cost = Cost(**dict(zip(contract.AXES, contract.NEXT_COST["video.advance"])))
    actions = [
        ("stale_controller_epoch", lambda: owner.admit_batch("negative-old-control", [(prior("controller"), "negative:sc", "wait", Cost())])),
        ("stale_video_epoch", lambda: owner.admit_batch("negative-old-video", [(joint.frontier, "negative:vc", "dispatch", Cost()), (prior("video"), "negative:vv", "advance", video_cost)])),
    ]
    return [reject(name, fn, controller, registry, meter, output, evidence) for name, fn in actions]


def final_cases(controller, registry, meter, output, evidence):
    return [reject(name, fn, controller, registry, meter, output, evidence, msg) for name, fn, msg in (
        ("terminal_dispatch", controller.dispatch_round, "no next functional round"),
        ("repeat_close", controller.close, "all fixed rounds"),
        ("setup_after_close", controller.setup, "setup already committed"))]
