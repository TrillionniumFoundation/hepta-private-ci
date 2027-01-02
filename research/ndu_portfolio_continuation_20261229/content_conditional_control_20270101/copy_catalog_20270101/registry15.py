"""Lazy real-adapter composition. Importing this module loads no model or Torch."""
from dataclasses import asdict
from hashlib import sha256
from pathlib import Path

from catalog15 import (
    ALL_MEMBERS, MODEL_MEMBERS, COPY_ADAPTER_SHA, CopyTask, image_member,
    validate_output_counts)
from shared_capture_conditional_selector_v1.return_contract import digest


def generation_members(registry, task):
    """Return three actual adapters; the caller must add a new four-noncontroller-member decision."""
    from durable_state_v1.budget_types import Binding, action_set_digest
    from real_adapters import NeuralAdapter
    from video_adapter import VideoAdapter, ALLOWED_ACTIONS
    from shared_capture_conditional_data_v1.capture_registry import CaptureRegistry
    from shared_capture_conditional_selector_v1 import known_image_copy as copy_source
    if type(registry) is not CaptureRegistry or type(task) is not CopyTask:
        raise ValueError("actual per-capture registry and new task")
    if (registry.generation != task.model_family_generation
            or registry.resource_digest != task.legacy_resource_digest):
        raise ValueError("actual model/resource identities differ")
    if sha256(Path(copy_source.__file__).read_bytes()).hexdigest() != COPY_ADAPTER_SHA:
        raise ValueError("original executable copy adapter source changed")
    adapters = {}
    for member in MODEL_MEMBERS:
        kind = "image" if member == "image_copy" else member
        actions = (copy_source.KnownImageCopyAdapter.allowed_actions if member == "image_copy"
                   else (("initialize", "readout", "stop") if member == "image"
                         else ALLOWED_ACTIONS))
        support = dict(schema="hepta.copy15-member-support.v1", member=member,
            media_kind=kind, task_digest=task.identity(), request=registry.support(),
            consumed_view=kind, output_frames=[3] if kind == "image" else [4, 5, 6, 7])
        binding = Binding(task.model_family_generation, task.identity(),
            action_set_digest(actions), digest(support), task.resource_digest())
        raw_digest = registry.request["input_tensor_digests"][kind]
        if member == "image_copy":
            adapter = copy_source.KnownImageCopyAdapter(binding, raw_digest)
        elif member == "image":
            adapter = NeuralAdapter(kind, registry.models[kind], binding, raw_digest)
        else:
            adapter = VideoAdapter(registry.models[kind], binding, raw_digest)
        if adapter.kind != kind or adapter.binding != asdict(binding):
            raise ValueError("media kind and immutable owner binding differ")
        adapters[member] = adapter, binding
    return adapters


def bind_controller(task, registry, adapters, decision):
    """Create a controller binding without registering or consuming any input."""
    from durable_state_v1.budget_types import Binding, action_set_digest
    from joint_state_v1.joint_owner import CONTROL_ACTIONS
    if tuple(adapters) != MODEL_MEMBERS or type(decision) is not tuple or len(decision) != 2:
        raise ValueError("three generation members plus a separately bound decision")
    combined = dict(adapters, decision=decision)
    if set(combined) != set(ALL_MEMBERS):
        raise ValueError("exactly four owner members")
    for member, (adapter, binding) in combined.items():
        if (type(binding) is not Binding or adapter.binding != asdict(binding)
                or binding.model_generation != task.model_family_generation
                or binding.objective_digest != task.identity()
                or binding.legal_actions_digest != action_set_digest(adapter.allowed_actions)):
            raise ValueError("new owner/member binding, no R5 three-member substitution")
    bindings = {member: asdict(pair[1]) for member, pair in combined.items()}
    return Binding(task.model_family_generation, task.identity(),
        action_set_digest(CONTROL_ACTIONS),
        digest(dict(request=registry.support(), task=task.identity(), members=bindings)),
        task.resource_digest()), combined


def raw_for_member(registry, member):
    if member not in MODEL_MEMBERS:
        raise ValueError("generation member only")
    # CaptureRegistry.raw_input enforces one total initialization of each raw view.
    return registry.raw_input("image" if member == "image_copy" else member)


def emission_sources(task, choice, counts):
    """Names for serialization only; never rename owner frontiers or outbox keys."""
    from catalog15 import unpack_choice
    _, plan = unpack_choice(task, choice)
    return validate_output_counts(plan, counts)


def collect_histories(joint, task, choice):
    """Read actual validated histories; emits no bytes and acknowledges no outbox."""
    from catalog15 import unpack_choice
    _, plan = unpack_choice(task, choice)
    if set(joint.members) != set(ALL_MEMBERS):
        raise ValueError("same four-member portfolio")
    joint.verify_local()
    histories = {}
    for member in MODEL_MEMBERS:
        item = joint.members[member]
        item.adapter.validate(item.payload)
        if item.binding.objective_digest != task.identity():
            raise ValueError("history belongs to another task")
        histories[member] = item.payload["history"]
    source = validate_output_counts(plan, {k: len(v) for k, v in histories.items()})
    image = [] if source["image"] is None else histories[source["image"]]
    return dict(image=image, video=histories["video"],
                owner_process_for_image=source["image"], owner_process_for_video="video")
