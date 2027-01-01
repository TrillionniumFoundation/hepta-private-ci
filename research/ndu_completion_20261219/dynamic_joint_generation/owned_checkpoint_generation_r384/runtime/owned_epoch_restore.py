"""Private owned-epoch restore; original complete 48-tensor checks retained.

This successor removes the old composite restore's mean-target/Fence dependency.
It does not construct models, initialize missing heads, or invoke a model.
"""
from dataclasses import asdict
import hashlib
import io
import json
import torch
from context_stream import ContextHead, ContextStream, file_digest

BINDING_BYTES = 12031
BINDING_SHA256 = "dee88b52266072b23d4261387383f7e690428543dba227214b515f2b0727d778"
CHECKPOINT_BYTES = 3597523
CHECKPOINT_SHA256 = "3666b2c57055a86299e3e81bcf945e1f458b2f5588e81109cde4af8176851494"
CONTEXT_SOURCE_SHA256 = "6de4820634392621a6a8192baaa65345174ee99865b89622f62bfbd8411021f1"
CONFIG_PINS = {
    "image": (1267, "15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"),
    "speech": (1388, "d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"),
}


def _identity(value):
    words = value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
    return dict(shape=list(value.shape), dtype=str(value.dtype), device=str(value.device),
                sha256=hashlib.sha256(words).hexdigest())


def _restore_owned(raw, binding_raw, models, heads, original_config_raw, journal, _identity):
    if type(journal) is not dict or journal:
        raise ValueError("fresh caller-retained restore journal")
    journal.update(status="STARTED", tensors_validated=0, copies_started=0,
                   tensors_copied=0, partial_restore_instances_must_be_discarded=False,
                   model_forward_calls=0, target_quality_reads=0,
                   checkpoint_sha256=CHECKPOINT_SHA256)
    try:
        if (type(raw) is not bytes or len(raw) != CHECKPOINT_BYTES or
                hashlib.sha256(raw).hexdigest() != CHECKPOINT_SHA256 or
                type(binding_raw) is not bytes or len(binding_raw) != BINDING_BYTES or
                hashlib.sha256(binding_raw).hexdigest() != BINDING_SHA256):
            raise ValueError("exact original context checkpoint and complete public binding")
        if (set(models) != {"image", "speech"} or set(heads) != set(models) or
                set(original_config_raw) != set(models) or
                file_digest(ContextStream) != CONTEXT_SOURCE_SHA256 or
                torch.is_inference_mode_enabled()):
            raise ValueError("two pinned original model/head instances with versioned tensors")
        declaration = json.loads(binding_raw)
        expected, configurations = {}, {}
        for kind, seed, steps in (("image", 3301, 28), ("speech", 3302, 64)):
            config_raw = original_config_raw[kind]
            count, sha = CONFIG_PINS[kind]
            if (type(config_raw) is not bytes or len(config_raw) != count or
                    hashlib.sha256(config_raw).hexdigest() != sha):
                raise ValueError("original model configuration bytes")
            config = json.loads(config_raw)
            model, head = models[kind], heads[kind]
            if (type(head) is not ContextHead or head.kind != kind or
                    head.seed != seed or head.steps != steps or
                    any(not p.requires_grad for p in head.parameters()) or
                    model.configuration != config["model"] or
                    asdict(model.stem.config) != config["model"]["hcsn_config"] or
                    any(m.training for m in model.modules()) or
                    any(m.training for m in head.modules())):
                raise ValueError("complete original configuration, fixed heads and eval mode")
            ContextStream(model, head, kind, declaration["generation"])
            expected.update((kind + "." + n, p) for n, p in model.named_parameters())
            expected.update((kind + ".context_head." + n, p) for n, p in head.named_parameters())
            if list(model.named_buffers()) or list(head.named_buffers()):
                raise ValueError("the fixed complete checkpoint has no extra buffers")
            configurations[kind] = dict(
                model=config["model"], stem=config["model"]["hcsn_config"],
                head=dict(kind=kind, seed=seed, steps=steps),
                model_training=[False for _ in model.modules()],
                head_training=[False for _ in head.modules()])
        if len(expected) != 48:
            raise ValueError("44 original body tensors plus four full ContextHead tensors")
        payload = torch.load(io.BytesIO(raw), map_location="cpu", weights_only=True)
        if (type(payload) is not dict or set(payload) != {"models", "accepted_steps", "generation"} or
                payload["accepted_steps"] != 6 or payload["generation"] != declaration["generation"] or
                type(payload["models"]) is not dict or set(payload["models"]) != set(models)):
            raise ValueError("exact retained parent generation and complete checkpoint container")
        values = {}
        for kind in ("image", "speech"):
            group = payload["models"][kind]
            if (type(group) is not dict or set(group) != {"model", "head"} or
                    type(group["model"]) is not dict or type(group["head"]) is not dict):
                raise ValueError("complete original model and nonmissing head dictionaries")
            values.update((kind + "." + n, v) for n, v in group["model"].items())
            values.update((kind + ".context_head." + n, v) for n, v in group["head"].items())
        if set(values) != set(expected):
            raise ValueError("strict complete tensor key join")
        identities = {}
        for name, target in expected.items():
            value = values[name]
            if (type(value) is not torch.Tensor or value.device.type != "cpu" or
                    value.dtype != torch.float64 or value.shape != target.shape or
                    not value.is_contiguous() or not target.is_contiguous() or
                    target.dtype != torch.float64 or target.device.type != "cpu" or
                    not bool(torch.isfinite(value).all())):
                raise ValueError("original finite contiguous binary64 tensor: " + name)
            identities[name] = _identity(value)
            journal["tensors_validated"] += 1
        if identities != declaration["tensor_identities"]:
            raise ValueError("all 48 actual tensor values must match the public parent registry")
        with torch.no_grad():
            for name, target in expected.items():
                journal["copies_started"] += 1
                target.copy_(values[name])
                journal["tensors_copied"] += 1
        if {n: _identity(t) for n, t in expected.items()} != identities:
            raise ArithmeticError("complete restored parameter word readback")
        admissions = {
            kind: dict(
                parent_generation=declaration["generation"],
                checkpoint_container_sha256=CHECKPOINT_SHA256,
                expected_full_state={n: value for n, value in identities.items()
                                     if n.startswith(kind + ".")},
                expected_configuration=configurations[kind])
            for kind in ("image", "speech")
        }
        journal.update(status="COMPLETE", complete_tensors=48,
                       original_accepted_steps=6, original_generation=declaration["generation"],
                       full_state_bytes=sum(t.numel() * t.element_size() for t in expected.values()),
                       old_target_mean_or_all_split_Fence_used=False,
                       input_provenance_checked_by_this_loader=False,
                       new_input_word_identity_required_at_bank_capture=True)
        return admissions
    except BaseException as error:
        journal.update(status="FAILED", partial_restore_instances_must_be_discarded=True,
                       primary_error=dict(type=type(error).__name__, message=str(error)))
        raise
