"""Fixed-graph semantic state. Counters/timing are not inputs to this frozen model."""
import hashlib
import json
import random
import numpy as np
import torch
from forward_ledger import need
from pinned_inputs import model_identity, raw
from model import JointLowCost

HOOKS = ("_forward_hooks", "_forward_pre_hooks", "_backward_hooks", "_backward_pre_hooks")
GLOBAL_HOOKS = ("_global_forward_hooks", "_global_forward_pre_hooks",
                "_global_backward_hooks", "_global_backward_pre_hooks")
METHODS = ("draft", "mlp", "linear", "context", "features")
PHYSICAL_FIELDS = ("spec", "complete", "role", "nodes", "model_identity", "dense",
                   "wall_ns", "cpu_ns", "baseline_restored")


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def pin(value):
    need(type(value) is bytes, "baseline_byte_identity")
    return dict(bytes=len(value), sha256=hashlib.sha256(value).hexdigest())


def physical(record):
    need(all(name in record for name in PHYSICAL_FIELDS), "complete_origin_physical_record")
    return {name: record[name] for name in PHYSICAL_FIELDS}


def semantic(record):
    value = physical(record)
    value = {k: v for k, v in value.items() if k not in ("wall_ns", "cpu_ns")}
    strip = lambda rows: [{k: v for k, v in row.items() if k not in ("wall_ns", "cpu_ns")} for row in rows]
    value["nodes"] = strip(value["nodes"])
    value["dense"] = dict(value["dense"], calls=strip(value["dense"]["calls"]))
    return pin(encoded(value))


def row_key(seed, index, identifier, public, target, label):
    need(type(seed) is type(index) is type(identifier) is type(label) is int,
         "baseline_row_key_integer_fields")
    return dict(seed=seed, input_index=index, identifier=identifier, label=label,
                public=pin(raw(public)), target=pin(raw(target)))


class FixedState:
    def __init__(self, models, originals):
        self.models, self.originals = models, originals
        self.methods = {name: getattr(JointLowCost, name) for name in METHODS}
        self.attributes = {s: tuple(sorted(vars(m))) for s, m in models.items()}
        self.references = {}
        for seed, model in models.items():
            self.references[seed] = self.capture(seed, model)

    def capture(self, seed, model):
        need(model is self.models[seed] and type(model) is JointLowCost
             and tuple(sorted(vars(model))) == self.attributes[seed]
             and all(getattr(JointLowCost, n) is fn for n, fn in self.methods.items())
             and not any(n in vars(model) for n in METHODS),
             "same_fixed_model_class_methods_and_no_instance_override")
        need(model_identity(model) == self.originals[seed]
             and not any(p.requires_grad or p.grad is not None for p in model.parameters()),
             "cache_requires_complete_baseline_roles_and_clean_gradients")
        for module in model.modules():
            need(not module.training and all(not getattr(module, name) for name in HOOKS),
                 "fixed_eval_no_module_observer_side_effects")
        hooks = torch.nn.modules.module
        need(all(not getattr(hooks, name) for name in GLOBAL_HOOKS),
             "no_global_forward_or_backward_observers")
        need(not torch.is_autocast_enabled("cpu"), "no_CPU_autocast_in_cache_contract")
        numpy_rng = np.random.get_state()
        need(numpy_rng[0] == "MT19937" and numpy_rng[1].dtype == np.uint32,
             "registered_numpy_global_RNG_layout")
        value = dict(model=self.originals[seed], python_rng=pin(encoded(random.getstate())),
            numpy_rng=dict(kind=numpy_rng[0], words=pin(numpy_rng[1].tobytes()),
                           position=int(numpy_rng[2]), has_gauss=int(numpy_rng[3]),
                           cached_gaussian=float(numpy_rng[4]).hex()),
            torch_cpu_rng=pin(torch.get_rng_state().numpy().tobytes()),
            numpy_error_mode=np.geterr(), torch_default_dtype=str(torch.get_default_dtype()),
            torch_grad_enabled=torch.is_grad_enabled(), inference_mode=torch.is_inference_mode_enabled(),
            threads=torch.get_num_threads(), interop_threads=torch.get_num_interop_threads(),
            deterministic_algorithms=torch.are_deterministic_algorithms_enabled(),
            deterministic_warn_only=torch.is_deterministic_algorithms_warn_only_enabled(),
            cpu_autocast=False, linear_instance_override=False)
        need(value["threads"] > 0 and value["interop_threads"] > 0,
             "positive_fixed_CPU_thread_settings")
        return value

    def check(self, seed, model):
        value = self.capture(seed, model)
        need(value == self.references[seed], "same_baseline_semantic_state_before_candidate")
        return pin(encoded(value))
