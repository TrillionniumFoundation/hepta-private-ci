"""Twenty fixed source/provenance and owner rejections without neural work."""
from copy import deepcopy
from dataclasses import asdict, replace
import json
import os

import torch

from durable_state_v1.budget_types import BudgetError, Cost, Frontier
from state_codec import tree_digest

from . import capture_contract as contract
from .context_contract import required_context_capabilities


def reject(name, operation, controller, registry, meter, output, evidence, message=None):
    joint = controller.joint
    def observation():
        view = joint.owner.inspect(joint.frontier.run_id)
        return dict(owner_digest=contract.digest(view), owner_budget=view["run"],
            owner_frontiers=[{k: row[k] for k in ("process_id", "epoch", "revision", "state_digest", "status", "pending_operation")} for row in view["processes"]], meter=meter.rows,
            raw_attempts=registry.raw_attempts, raw_returns=registry.raw_returns,
            control_digest=tree_digest(joint.control),
            model_digests={k: tree_digest(m.payload) for k, m in joint.members.items()},
            adapter_calls={k: m.adapter.physical_calls for k, m in joint.members.items()})
    before = contract.canonical(observation())
    rng = torch.get_rng_state().clone()
    evidence.stage = "reject:" + name
    evidence.extra["current_rejection"] = dict(name=name, observed_before=json.loads(before))
    try:
        operation()
    except (ValueError, BudgetError) as error:
        if message is not None and message not in str(error):
            raise AssertionError("rejection occurred at the wrong guard: " + name) from error
        detail = dict(type=type(error).__name__, message=str(error)[:512])
    else:
        raise AssertionError("forbidden operation was accepted: " + name)
    after = contract.canonical(observation())
    row = dict(name=name, rejected=True, unchanged=before == after,
        global_rng_unchanged=torch.equal(rng, torch.get_rng_state()), error=detail,
        observed_before=json.loads(before), observed_after=json.loads(after))
    evidence.extra["current_rejection"] = row
    if not row["unchanged"] or not row["global_rng_unchanged"]:
        raise AssertionError("rejection changed physical work, state, RNG or owner: " + name)
    # Full observations remain in the final record and bounded exception context.
    summary = {k: row[k] for k in ("name", "rejected", "unchanged", "global_rng_unchanged", "error")}
    with os.fdopen(os.open(output / "REJECTIONS.partial.jsonl",
            os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "ab") as handle:
        handle.write(contract.canonical(summary) + b"\n")
        handle.flush()
        os.fsync(handle.fileno())
    evidence.completed.append(summary)
    return row


def initial_cases(controller, registry, meter, output, evidence):
    joint, owner = controller.joint, controller.joint.owner
    run_id, current = joint.frontier.run_id, joint.frontier
    all_bindings = [("controller", joint.binding)] + [
        (k, joint.members[k].binding) for k in contract.KINDS]
    image = joint.members["image"].frontier
    def changed(path, value):
        record = deepcopy(registry.context)
        cursor = record
        for key in path[:-1]:
            cursor = cursor[key]
        cursor[path[-1]] = value
        return lambda: contract.validate_metadata(record)
    context = [
        ("required_text_unavailable", lambda: required_context_capabilities(("image", "video", "text"))),
        ("required_speech_unavailable", lambda: required_context_capabilities(("image", "video", "speech"))),
        ("native_four_output_claim_unavailable", lambda: required_context_capabilities(("text", "image", "speech", "video"))),
        ("context_digest_mismatch", changed(("context_digest",), "0" * 64)),
        ("future_frame_as_input", changed(("views", "video", "input_frame_indices"), [1, 2, 3, 4])),
        ("different_gray_derivation", changed(("image_derivation", "integer_rgb_weights"), [76, 150, 29])),
        ("same_time_output_claim", changed(("views", "video", "output_frame_indices"), [3, 4, 5, 6])),
        ("fashion_source_identity_substitution", changed(("source", "capture"), "Fashion-MNIST")),
        ("class_label_is_not_pairing_evidence", changed(("class_label",), "bear")),
    ]
    wrong_image = [(k, replace(b, support_digest="0" * 64) if k == "image" else b) for k, b in all_bindings]
    wrong_objective = [(k, replace(b, objective_digest="0" * 64) if k == "controller" else b) for k, b in all_bindings]
    owner_cases = [
        ("duplicate_setup", controller.setup),
        ("premature_close", controller.close),
        ("missing_registered_view", lambda: owner.restore_portfolio(run_id, all_bindings[:-1])),
        ("wrong_image_support", lambda: owner.restore_portfolio(run_id, wrong_image)),
        ("wrong_objective_restore", lambda: owner.restore_portfolio(run_id, wrong_objective)),
        ("physical_budget_overflow", lambda: owner.admit_batch("negative-overflow", [
            (current, "negative:controller", "dispatch", Cost()),
            (image, "negative:image", "initialize", Cost(dense_macs=contract.FULL_PHYSICAL_COST[0] + 1))])),
    ]
    return [reject(name, fn, controller, registry, meter, output, evidence)
            for name, fn in context + owner_cases]


def stale_cases(controller, registry, meter, output, evidence, prior_view):
    joint, owner = controller.joint, controller.joint.owner
    rows = {row["process_id"]: row for row in prior_view["processes"]}
    def prior(kind):
        return Frontier(**{key: rows[kind][key] for key in asdict(joint.frontier)})
    video_cost = Cost(**dict(zip(contract.AXES, contract.NEXT_COST["video.advance"])))
    actions = [
        ("stale_controller_epoch", lambda: owner.admit_batch("negative-old-controller",
            [(prior("controller"), "negative:controller", "wait", Cost())])),
        ("stale_video_epoch", lambda: owner.admit_batch("negative-old-video", [
            (joint.frontier, "negative:vc", "dispatch", Cost()),
            (prior("video"), "negative:vv", "advance", video_cost)])),
    ]
    return [reject(name, fn, controller, registry, meter, output, evidence) for name, fn in actions]


def final_cases(controller, registry, meter, output, evidence):
    return [reject(name, fn, controller, registry, meter, output, evidence) for name, fn in (
        ("terminal_dispatch", controller.dispatch_round),
        ("repeat_close", controller.close),
        ("setup_after_close", controller.setup))]
