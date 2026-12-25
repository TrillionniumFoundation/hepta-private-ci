"""Explicit cross-run equivalence; preserve both complete RNG histories."""
import sys
from pathlib import Path
import torch
from baseline_state import FixedState, encoded, pin
from pinned_inputs import raw
from forward_ledger import need

RNG = frozenset(("python_rng", "numpy_rng", "torch_cpu_rng"))
STATE_FIELDS = RNG | {"model", "numpy_error_mode", "torch_default_dtype", "torch_grad_enabled",
    "inference_mode", "threads", "interop_threads", "deterministic_algorithms",
    "deterministic_warn_only", "cpu_autocast", "linear_instance_override"}


def semantic_projection(value):
    need(type(value) is dict and set(value) == STATE_FIELDS,
         "complete_fixed_state_before_projecting_only_three_RNG_records")
    return {key: value[key] for key in value if key not in RNG}


def source_closure(frozen, history_frozen, files, reads):
    answer = {}
    need(type(files) is dict and len(files) == 22, "finite_reviewed_endpoint_dependency_closure")
    for relative, expected in sorted(files.items()):
        need(relative.startswith("source/") and relative.endswith(".py")
             and ".." not in Path(relative).parts and not Path(relative).is_absolute(),
             "fixed_endpoint_source_relative")
        old, old_pin = reads.read(Path(history_frozen) / relative, expected, 1 << 20)
        new, new_pin = reads.read(Path(frozen) / relative, expected, 1 << 20)
        need(old == new and old_pin == new_pin == expected,
             "same_reviewed_physical_endpoint_dependency_bytes")
        answer[relative] = expected
    required = {
        "model": "source/references/model.py",
        "positive_midpoint": "source/references/positive_midpoint.py",
        "pinned_inputs": "source/pinned_inputs.py",
        "weight_inputs": "source/weight_inputs.py",
        "prototype": "source/prototype.py",
        "forward_ledger": "source/forward_ledger.py",
        "endpoint_row": "source/endpoint_row.py",
        "row_ops": "source/row_ops.py",
        "directed_path": "source/directed_path.py",
        "exact_law": "source/exact_law.py",
        "endpoint_law": "source/endpoint_law.py",
        "baseline_state": "source/baseline_state.py",
        "baseline_blocks": "source/baseline_blocks.py",
        "bounded_npz": "source/bounded_npz.py",
        "e96_bias_edit": "source/e96_bias_edit.py",
        "weight_witness": "source/weight_witness.py",
        "e96_backtrack_runtime": "source/e96_backtrack_runtime.py",
        "endpoint_metrics": "source/endpoint_metrics.py",
        "row_evidence": "source/row_evidence.py",
        "row_metrics": "source/row_metrics.py",
        "hard_mac_actual": "source/hard_mac_actual.py",
        "exact_cost": "source/exact_cost.py"
    }
    need(set(files) == set(required.values()), "entire_fixed_dependency_menu")
    for name, relative in required.items():
        need(relative in answer and name in sys.modules
             and Path(sys.modules[name].__file__).resolve(strict=True) == Path(frozen) / relative,
             "actual_loaded_endpoint_dependency:" + name)
    modules = {name: sys.modules[name] for name in required}
    need(modules["endpoint_row"].draft_row is modules["row_ops"].draft_row
         and modules["endpoint_row"].compile_node is modules["directed_path"].compile_node
         and modules["directed_path"].compile_positive_midpoint
             is modules["positive_midpoint"].compile_positive_midpoint
         and modules["directed_path"].reference_node is modules["exact_law"].reference_node
         and modules["row_ops"].finite is modules["forward_ledger"].finite
         and modules["pinned_inputs"].JointLowCost is modules["model"].JointLowCost
         and modules["endpoint_row"].Ledger is modules["forward_ledger"].Ledger
         and all(getattr(modules["endpoint_row"], name) is getattr(modules["row_ops"], name)
                 for name in ("choose_token", "actor_row", "advance_row", "terminal"))
         and modules["model"].F is torch.nn.functional,
         "actual_aliases_follow_the_reviewed_call_graph")
    return answer


class CrossRunState:
    def __init__(self, models, originals, historical, dependency_identity):
        self.current = FixedState(models, originals)
        self.historical = historical
        self.dependencies = dependency_identity
        self.references = self.current.references
        self.old_pins, self.current_pins = {}, {}
        need(set(historical) == {"7103", "8207", "9301"}, "three_historical_full_states")
        for seed, model in models.items():
            old, now = historical[str(seed)], self.references[seed]
            need(semantic_projection(old) == semantic_projection(now)
                 and now["threads"] == now["interop_threads"] == 1
                 and now["torch_grad_enabled"] is True and now["inference_mode"] is False,
                 "same_non_RNG_semantic_inputs_across_runs")
            parameters, buffers = dict(model.named_parameters()), dict(model.named_buffers())
            values = model.state_dict()
            need(len(parameters) == 18 and len(buffers) == 3 and len(values) == 21
                 and set(values) == set(parameters) | set(buffers)
                 and all(value.device.type == "cpu" and value.dtype == torch.float64
                         and torch.isfinite(value).all() for value in values.values()),
                 "all_state_dict_parameters_buffers_covered_CPU_F64")
            need(all(raw(values[name]) == raw(value)
                     for name, value in {**parameters, **buffers}.items()),
                 "state_dict_has_no_unbound_numeric_state")
            self.old_pins[seed], self.current_pins[seed] = pin(encoded(old)), pin(encoded(now))

    def check(self, seed, model):
        observed = self.current.check(seed, model)
        need(observed == self.current_pins[seed], "current_complete_state_still_exact")
        return observed

    def origin_pin(self, seed):
        return self.old_pins[seed]

    def report(self):
        return dict(schema="hepta.e96.closed-origin.state-equivalence.v1",
            equivalence_basis="Fixed deterministic endpoint dependency closure; no reachable RNG numerical input.",
            dependencies=self.dependencies, historical=self.historical,
            current={str(seed): value for seed, value in self.references.items()},
            differing_fields_permitted=sorted(RNG),
            old_RNG_reconstructed=False, current_RNG_reseeded=False,
            current_full_state_checked_before_and_after_every_reuse=True,
            historical_full_state_fields_preserved=True,
            CPU_kernel_semantics="Same fixed CPU runtime and numerical environment; no claim of an all-hardware proof.")
