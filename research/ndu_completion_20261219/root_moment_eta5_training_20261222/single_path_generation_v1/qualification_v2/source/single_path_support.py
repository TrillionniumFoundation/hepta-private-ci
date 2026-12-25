"""Bounded helpers for one selected physical path; no file or random source."""
import math
import time
import torch
from training_shape import fixed_training_model
from positive_midpoint import compile_positive_midpoint, select_cell

ORDER = ("initial_baseline", "mean600", "full_root600")
Q32, Q52 = 1 << 32, 1 << 52
CAPS = dict(linear_mac=14496, linear_bias_add=266, tanh=112, sigmoid=128,
            softmax=26, add=74, sub=194, div=192, sort=20, gather=2,
            copy=1024, predicates=20000, float_export=218, scalar_flags=4,
            q52_calls=4, q52_ratio_reserved=26, q52_div_reserved=26)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def new_work():
    return dict(schema="hepta.single-path.work.v2", started=False, completed=False,
        attempted={k: 0 for k in CAPS}, returned={k: 0 for k in CAPS},
        events=[], rejected_operation=None, first_error=None, root=None, nodes=[], actor_features=[],
        internal_tickets_consumed=0, route=None, leaf_index=None, selected_policy=None,
        training_updates=0, reverse_calls=0, full_tree_calls=0,
        external_ticket_generation_cost=None, total_physical_cost=None,
        decoder_cost=None, controller_feature_units="original_linear_MAC")


def choose_root(counts, ticket):
    need(type(counts) is tuple and len(counts) == 3
         and all(type(n) is int and 0 <= n <= Q32 for n in counts)
         and sum(counts) == Q32, "root_count_table")
    need(type(ticket) is int and 0 <= ticket < Q32, "root_uint32_ticket")
    boundary = 0
    for index, count in enumerate(counts):
        boundary += count
        if ticket < boundary:
            need(count > 0, "root_positive_cell")
            return index
    raise ValueError("root_cell_not_found")


class Ledger:
    def __init__(self, work, deadline, mac_limit):
        need(type(work) is dict and work == new_work(), "fresh_single_path_work")
        need(type(deadline) in (int, float) and math.isfinite(deadline)
             and time.monotonic() < deadline, "single_path_deadline")
        need(type(mac_limit) is int and 0 < mac_limit <= CAPS["linear_mac"],
             "single_path_mac_limit")
        self.work, self.deadline, self.limits = work, deadline, dict(CAPS)
        self.limits["linear_mac"] = mac_limit
        work["started"] = True

    def call(self, name, charges, function):
        need(time.monotonic() < self.deadline, "single_path_deadline")
        need(len(self.work["events"]) < 96, "single_path_event_cap")
        need(type(charges) is dict and charges
             and all(k in CAPS and type(n) is int and n >= 0 for k, n in charges.items()),
             "single_path_charge_layout")
        if any(self.work["attempted"][k] + n > self.limits[k] for k, n in charges.items()):
            self.work["rejected_operation"] = dict(name=name, charges=dict(charges))
            raise ValueError("single_path_forward_budget")
        row = dict(name=name, charges=dict(charges), returned=False)
        self.work["events"].append(row)
        for k, n in charges.items():
            self.work["attempted"][k] += n
        value = function()
        for k, n in charges.items():
            self.work["returned"][k] += n
        row["returned"] = True
        need(time.monotonic() < self.deadline, "single_path_deadline")
        return value


def admit_model(model, inputs, ledger):
    need(fixed_training_model(model) == dict(parameters=18, buffers=3, modules=2),
         "fixed_single_path_model")
    need(type(inputs) is torch.Tensor and inputs.device.type == "cpu"
         and inputs.dtype == torch.float64 and tuple(inputs.shape) == (1, 128)
         and inputs.is_contiguous() and not inputs.requires_grad, "single_public_input")
    need(all(not m._forward_hooks and not m._forward_pre_hooks and not m._backward_hooks
             for m in model.modules()), "no_single_path_hooks")
    for name, value in (*model.named_parameters(), *model.named_buffers()):
        need(value.is_contiguous(), "contiguous_single_path_model:" + name)
        if type(value) is torch.nn.Parameter:
            need(value.grad is None, "no_preexisting_parameter_gradient")
        ok = ledger.call("finite/" + name, {"predicates": value.numel()},
                         lambda v=value: bool(torch.isfinite(v).all()))
        need(ok, "finite_single_path_model:" + name)
    tests = (
        ("finite_input", 128, lambda: bool(torch.isfinite(inputs).all())),
        ("input_lower", 128, lambda: bool((inputs >= 0).all())),
        ("input_upper", 128, lambda: bool((inputs <= 1).all())),
        ("public_visibility_bits", 64, lambda: bool(((inputs[:, 64:] == 0) |
                                                   (inputs[:, 64:] == 1)).all())),
        ("fixed_scale_floor", 96, lambda: bool((model.scale >= 1e-3).all())),
    )
    for name, n, function in tests:
        need(ledger.call(name, {"predicates": n}, function), name)
    expected = ledger.call("fixed_cost_tensor", {"copy": 320}, lambda: model.costs.new_tensor(
        [6080] * 10 + [9568] * 100 + [14496] * 100 + [11296] * 10 + [14496] * 100))
    need(ledger.call("fixed_legacy_costs", {"predicates": 320},
                     lambda: bool(torch.equal(model.costs, expected))), "fixed_legacy_costs")


def node_choice(name, probabilities, tickets, ledger):
    work = ledger.work
    need(len(work["nodes"]) < 4 and tuple(probabilities.shape)[-1] in (3, 10)
         and probabilities.numel() == probabilities.shape[-1], "single_actual_node")
    width = probabilities.numel()
    values = ledger.call(name + "/export", {"float_export": width},
                         lambda: tuple(float(v) for v in probabilities.reshape(-1).tolist()))
    node = dict(name=name, probability_hex=tuple(v.hex() for v in values),
                counts=None, compiler_work=None, ticket=None, selected=None, completed=False)
    work["nodes"].append(node)
    compiled = ledger.call(name + "/q52",
        dict(q52_calls=1, q52_ratio_reserved=width, q52_div_reserved=width),
        lambda: compile_positive_midpoint(values, Q52))
    node["counts"], node["compiler_work"] = compiled["counts"], compiled["work"]
    need(compiled["work"]["largest_weight_bits"] <= 1075
         and compiled["work"]["total_weight_bits"] <= 1079, "q52_binary64_bit_envelope")
    offset = work["internal_tickets_consumed"]
    need(offset < 4, "internal_ticket_cap")
    node["ticket"] = tickets[offset]
    work["internal_tickets_consumed"] += 1
    node["selected"] = select_cell(compiled, node["ticket"])
    node["completed"] = True
    return node["selected"]
