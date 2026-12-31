"""Bind the original typed storage proof to actual new producers and one paid batch."""
from dataclasses import asdict, replace
import hashlib
from pathlib import Path
import sys
import time

from durable_state_v1.budget_types import Cost, Ticket, action_set_digest
from state_codec import tree_digest
from shared_capture_copy_catalog_v1.copy_catalog import PaidQuery, catalog_identity
from shared_capture_copy_retained_v1.method_origin import declared_method
from shared_capture_copy_retained_v1.producer_guard import (
    _model, _source, validate_controller)
from shared_capture_copy_retained_v1.retained_contract import Unsupported, canonical, digest
from shared_capture_copy_retained_v1.scope_readback import ProofScope, capture_pending
from shared_capture_copy_retained_v1.storage_bounds import _table, compact_record
from shared_capture_copy_retained_v1.storage_joint_bridge import JointForward
from .pruned_contract import fixed_problem, source_generation

_STATS = dict(capture_attempts=0, capture_completions=0, capture_failures=0,
              batch_readbacks=0, host_nanoseconds=0)


def metrics():
    return dict(_STATS)


def _new_source(value, cls, filename, methods):
    module = sys.modules.get(cls.__module__)
    if type(value) is not cls or module is None or getattr(module, cls.__name__, None) is not cls:
        raise Unsupported("the exact new nominal producer class")
    path = Path(module.__file__).resolve(strict=True)
    if path != Path(__file__).resolve().with_name(filename):
        raise Unsupported("the same bounded new executable source directory")
    raw = path.read_bytes()
    if not 0 < len(raw) <= 65536:
        raise Unsupported("bounded new producer source")
    pin = hashlib.sha256(raw).hexdigest()
    for name in methods:
        if name in getattr(value, "__dict__", {}):
            raise Unsupported("per-instance new producer method replacement")
        declared_method(cls, name, getattr(cls, name, None), path, pin)
    return {"class": cls.__name__, "source_sha256": pin}


def observe_producers(joint):
    from .pruned_decision import PrunedPaidDecisionAdapter
    from .pruned_image import ImageChoiceAdapter
    from .pruned_video import DeferredVideoAdapter
    if type(joint) is not JointForward or set(joint.members) != {"decision", "image", "video"}:
        raise Unsupported("the original typed bridge and complete actual member set")
    decision = joint.members["decision"].adapter
    if type(decision) is not PrunedPaidDecisionAdapter:
        raise Unsupported("new nominal paid decision")
    generation = source_generation()
    if (decision.source_generation != generation or decision.joint is not joint
            or decision.storage_binding is not joint.storage_binding
            or decision.binding != asdict(joint.members["decision"].binding)):
        raise Unsupported("decision and actual full source/storage bindings")
    _new_source(decision, PrunedPaidDecisionAdapter, "pruned_decision.py",
        ("__init__", "attach", "initial_payload", "validate", "quote", "_paid_query",
         "execute_admitted", "completed_proof_digest"))
    image, video = joint.members["image"], joint.members["video"]
    i, v = image.adapter, video.adapter
    rows = {"image_adapter": _new_source(i, ImageChoiceAdapter, "pruned_image.py",
                ("__init__", "attach", "initial_payload", "validate", "quote",
                 "validate_raw_input", "execute_admitted")),
            "video_adapter": _new_source(v, DeferredVideoAdapter, "pruned_video.py",
                ("__init__", "attach", "initial_payload", "validate", "quote",
                 "validate_raw_input", "execute_admitted")),
            "learned_delegate": _source(i.learned, "NeuralAdapter",
                ("__init__", "validate", "execute_admitted")),
            "copy_delegate": _source(i.copy, "KnownImageCopyAdapter",
                ("__init__", "validate", "execute_admitted")),
            "video_delegate": _source(v.original, "VideoAdapter",
                ("__init__", "validate", "execute_admitted"))}
    if (i.binding != asdict(image.binding) or v.binding != asdict(video.binding)
            or i.learned.binding != asdict(image.binding)
            or v.original.binding != asdict(video.binding) or i.joint is not joint or v.joint is not joint):
        raise Unsupported("actual original delegates and complete registered Bindings")
    copy_binding = replace(image.binding, legal_actions_digest=action_set_digest(i.copy.allowed_actions),
        support_digest=digest(dict(parent_support=image.binding.support_digest,
            internal_delegate="known-frame3-copy", registered_as_separate_member=False)))
    if (i.copy.binding != asdict(copy_binding) or i.learned.kind != "image"
            or not (i.raw_input_digest == i.learned.raw_input_digest == i.copy.raw_input_digest)):
        raise Unsupported("unchanged copy binding and original known-past input")
    from shared_capture_copy_retained_v1.retained_contract import hex_digest
    for raw_digest in (i.raw_input_digest, v.original.raw_input_digest):
        hex_digest(raw_digest, "real producer raw identity")
    rows["image_model"] = _model(i.learned.model, "HCSNImage", (32, 28),
                                "decoder", ((0, (64, 128)), (2, (784, 64))))
    rows["video_model"] = _model(v.original.model, "HCSNPatches", (16, 50),
                                "head", ((0, (32, 64)), (2, (48, 32))))
    if source_generation() != generation:
        raise Unsupported("new source changed during actual producer observation")
    rows.update(schema="hepta.copy15-producer-shape-observation.v1",
        model_invocations=0, authority="DENY_ALL",
        trust_scope="frozen loaded modules and immutable original parameters; not an arbitrary-code sandbox")
    return rows


def _batch(query, joint):
    if type(joint.pending) is not tuple or len(joint.pending) != 2:
        raise Unsupported("one complete actual pending batch")
    batch_id, tickets = joint.pending
    if (type(tickets) is not tuple or len(tickets) != 2
            or any(type(t) is not Ticket or t.cost != Cost() for t in tickets)
            or [(t.frontier.process_id, t.action) for t in tickets] !=
                [("controller", "dispatch"), ("decision", "plan")]):
        raise Unsupported("exact two original nominal zero-cost planning tickets")
    expected = {"run_id": query.run_id, "batch_id": batch_id, "outcome": "pending",
                "tickets": [asdict(t) for t in tickets]}
    _STATS["batch_readbacks"] += 1
    actual = joint.owner.inspect_batch(query.run_id, batch_id)
    if type(actual) is not dict or actual != expected or digest(actual) != query.admitted_batch_digest:
        raise Unsupported("query names the complete actual pending owner batch")
    return actual


def capture_pruned_joint(query, joint):
    _STATS["capture_attempts"] += 1
    started = time.perf_counter_ns()
    try:
        fixed_problem(query)
        if (type(query) is not PaidQuery or type(joint) is not JointForward
                or joint.failed or joint.pending is None):
            raise Unsupported("one real new-profile pending planning bridge")
        JointForward.check_storage_binding(joint.storage_binding, joint.binding,
            {key: member.binding for key, member in joint.members.items()})
        validate_controller(joint.control)
        decision = joint.members["decision"].adapter
        producers = observe_producers(joint)
        if (query.run_id != joint.frontier.run_id or query.capture_id != decision.capture_id
                or query.past_rgb_sha256 != decision.past_sha256
                or query.model_family_generation != decision.model_family_generation
                or query.objective_digest != joint.binding.objective_digest
                or joint.control["objective_digest"] != query.objective_digest
                or joint.control["execution_generation"] != joint.binding.model_generation
                or joint.control["original_decoder_family"] != query.model_family_generation
                or joint.control["source_generation"] != decision.source_generation
                or joint.control["catalog_identity"] != catalog_identity()):
            raise Unsupported("same actual query, controller, model and source identities")
        local = {"controller": (joint.frontier, joint.control)}
        for key, member in joint.members.items():
            member.adapter.validate(member.payload)
            local[key] = (member.frontier, member.payload)
        for frontier, payload in local.values():
            if tree_digest(payload) != frontier.state_digest:
                raise Unsupported("actual local payload and original predecessor")
        query_identity, batch = query.identity(), _batch(query, joint)
        batch_id, tickets = joint.pending
        observed = capture_pending(joint.owner, query.run_id, batch_id, tickets,
            joint.storage_binding, {key: pair[0] for key, pair in local.items()}).record()
        current = dict(observed["local_frontiers"])
        current.update({t.frontier.process_id: asdict(t.frontier) for t in tickets})
        if (digest(current) != query.owner_anchor_digest
                or digest(observed["binding_scope"]["bound"]) != query.binding_set_digest
                or _batch(query, joint) != batch
                or query.identity() != query_identity
                or canonical(observe_producers(joint)) != canonical(producers)
                or joint.frontier != local["controller"][0]
                or tree_digest(joint.control) != local["controller"][0].state_digest
                or any(member.frontier != local[key][0]
                       or tree_digest(member.payload) != local[key][0].state_digest
                       for key, member in joint.members.items())):
            raise Unsupported("query, whole batch, local state or actual producer changed")
        observed["observation_kind"] = "owner-and-frozen-actual-producers"
        observed["producers"] = producers
        result = ProofScope(canonical(observed))
        _STATS["capture_completions"] += 1
        return result
    except BaseException:
        _STATS["capture_failures"] += 1
        raise
    finally:
        _STATS["host_nanoseconds"] += time.perf_counter_ns() - started


def assert_scope_current(query, joint, scope):
    if type(scope) is not ProofScope:
        raise Unsupported("the original immutable ProofScope, not a Boolean receipt")
    current = capture_pruned_joint(query, joint)
    if current.encoded != scope.encoded:
        raise Unsupported("complete producer and owner scope changed")
    return current


def prepare_scope(query, joint):
    scope = capture_pruned_joint(query, joint)
    proof = compact_record(scope, _table(scope))
    assert_scope_current(query, joint, scope)
    return scope, proof
