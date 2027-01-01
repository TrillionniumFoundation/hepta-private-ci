"""No-forward continuity between already verified full parameter observations."""
import threading
import torch
import image_models
import speech_models

from .contract import need, MEMBERS, KINDS, PARAMETERS
from .continuity import assert_continuity

HOOKS = ("_forward_hooks", "_forward_pre_hooks", "_backward_hooks",
    "_backward_pre_hooks", "_state_dict_hooks", "_state_dict_pre_hooks",
    "_load_state_dict_pre_hooks", "_load_state_dict_post_hooks")
GLOBAL_HOOKS = ("_global_forward_hooks", "_global_forward_pre_hooks",
               "_global_backward_hooks", "_global_backward_pre_hooks")


def model_witness(registry, label):
    m = registry.m
    def observe():
        need(threading.active_count() == 1 and torch.get_num_threads() == 1
             and torch.get_num_interop_threads() == 1, "SINGLE_THREAD_MODEL_PROFILE")
        state = torch.nn.modules.module
        need(all(not getattr(state, name, {}) for name in GLOBAL_HOOKS),
             "NO_GLOBAL_MODEL_HOOKS")
        rows = []
        for name, kind in zip(MEMBERS, KINDS):
            model = registry.models[name]
            expected = image_models.HCSNImage if kind == "image" else speech_models.HCSNSpeech
            need(type(model) is expected and not model.training, "SAME_ORIGINAL_MODEL_TYPE")
            modules = tuple(model.modules())
            need(len(modules) <= 256 and all(not x.training for x in modules)
                 and all(not getattr(x, h, {}) for x in modules for h in HOOKS)
                 and not tuple(model.named_buffers()), "NO_MODEL_HOOKS_OR_BUFFERS")
            params = tuple(model.named_parameters())
            need(len(params) == 22 and sum(p.numel() for _, p in params) == PARAMETERS[kind],
                 "SAME_PARAMETER_AXIS")
            values = []
            for key, p in params:
                need(not p.requires_grad and p.device.type == "cpu" and p.dtype == torch.float32
                     and type(p._version) is int and 0 <= p._version < 1 << 63,
                     "FINITE_FROZEN_PARAMETER_VERSION")
                values.append((key, id(p), p._version, p.untyped_storage().data_ptr(),
                               p.untyped_storage().nbytes(), tuple(p.shape), p.storage_offset()))
            rows.append((name, id(model), tuple(id(x) for x in modules), tuple(values)))
        targets = (registry.private.values["image"],
            registry.private.values["speech"]["waveforms"],
            registry.private.values["speech"]["lengths"])
        target_versions = []
        for tensor in targets:
            need(type(tensor._version) is int and 0 <= tensor._version < 1 << 63,
                 "FINITE_TARGET_VERSION")
            target_versions.append((id(tensor), tensor._version,
                tensor.untyped_storage().data_ptr(), tuple(tensor.shape)))
        value = (tuple(rows), tuple(target_versions),
                 m.trace["model_attempts"], m.trace["model_returns"])
        m.trace.setdefault("continuity_records", []).append(
            dict(label=label, model_count=4, parameter_count=88, targets=3,
                 model_attempts=m.trace["model_attempts"],
                 model_returns=m.trace["model_returns"], matches=None))
        return value
    return m.step("continuity", 65536, observe)


def require_unchanged(registry, phase):
    m = registry.m
    def sources():
        need(phase in ("setup", "close") and m.trace.get("_source_snapshot") is not None,
             "ONLY_DECLARED_NO_FORWARD_BOUNDARY")
        assert_continuity(m.trace["_source_snapshot"])
    m.step("continuity", 65536, sources)
    actual = model_witness(registry, "after_no_forward_"+phase)
    def compare():
        need(actual == registry.guard_baseline, "NO_FORWARD_CHANGED_VERIFIED_MODEL_OR_TARGET")
        m.trace["continuity_records"][-1]["matches"] = True
    m.step("continuity", 4096, compare)
