"""One actual selected path. It never calls draft/tree/objective or computes rejected branches."""
import torch
from torch.nn import functional as F
from model import key, BASE, ACTOR, TEXT, IMAGE, BUDGET
from single_path_support import (ORDER, Q52, Ledger, admit_model, choose_root,
                                 need, new_work, node_choice)
from shared_ti_state import TIContinuation
import at_profile_control as fixed_at

ROUTE_MAC = {"STOP": 6080, "T": 9568, "TI": 14496, "I": 11296, "IT": 14496}
ROUTE_TICKETS = {"STOP": 2, "T": 4, "TI": 4, "I": 3, "IT": 4}


@torch.no_grad()
def generate(policies, inputs, root_counts, root_ticket, internal_tickets, *,
             work, deadline, forward_mac_limit=14496, ti_continuation=None, at_control=None,
             at_native=None):
    try:
        ledger = Ledger(work, deadline, forward_mac_limit)
        need(type(policies) is dict and tuple(policies) == ORDER, "fixed_three_policy_registry")
        need(type(internal_tickets) is tuple and len(internal_tickets) == 4
             and all(type(t) is int and 0 <= t < Q52 for t in internal_tickets),
             "four_external_uint52_tickets")
        if at_native is not None:
            need(at_control is not None, "hia_at_requires_fixed_profile")
        control = None if at_control is None else fixed_at.begin(
            at_control, root_counts, ti_continuation, ledger, at_native=at_native)
        if ti_continuation is not None:
            need(type(ti_continuation) is TIContinuation, "typed_shared_TI_extension")
            ti_continuation.prepare(policies, inputs, root_counts, root_ticket)
        selected = choose_root(root_counts, root_ticket)
        work["root"] = dict(counts=root_counts, ticket=root_ticket, selected=selected,
                            conditional_uniformity="external_precondition_not_certified")
        name, model = ORDER[selected], policies[ORDER[selected]]
        work["selected_policy"] = name
        admit_model(model, inputs, ledger)
        op = lambda n, k, u, f: ledger.call(n, {k: u}, f)

        def linear(layer, value):
            weight, bias = model.theta[key(layer + ".weight")], model.theta[key(layer + ".bias")]
            need(value.shape[-1] == weight.shape[1] and value.numel() == weight.shape[1],
                 "single_row_linear_shape")
            result = ledger.call(layer, dict(linear_mac=weight.numel(), linear_bias_add=bias.numel()),
                                 lambda: F.linear(value, weight, bias))
            need(type(result) is torch.Tensor and result.dtype == torch.float64
                 and result.device.type == "cpu", "single_path_linear_float64")
            return result

        def mlp(layer, value):
            middle = linear(layer + ".0", value)
            middle = op(layer + "/tanh", "tanh", middle.numel(), middle.tanh)
            return linear(layer + ".2", middle)

        def token(index, depth):
            shape = (1, 1) if depth == 2 else (1, 1, 1)
            return op("token/" + str(index), "copy", 1,
                      lambda: torch.tensor(index, dtype=torch.int64).reshape(shape))

        def context(tok, image):
            hidden = h[:, None, :] if tok.ndim == 2 else h[:, None, None, :]
            one = op("context/one_hot", "copy", 10, lambda: F.one_hot(tok, 10).to(h.dtype))
            return op("context/cat", "copy", 90, lambda: torch.cat((hidden, one, image), -1))

        def actor(ctx, probabilities, tok, used, spent, legal, tag):
            flags = ledger.call(tag + "/flags", dict(copy=3, scalar_flags=2),
                lambda: ctx.new_tensor([*used, (BUDGET - spent) / BUDGET]))
            chosen = op(tag + "/selected", "gather", 1,
                        lambda: probabilities.gather(-1, tok[..., None]))
            ordered = op(tag + "/sort", "sort", 10, lambda: probabilities.sort(-1).values)
            margin = op(tag + "/margin", "sub", 1, lambda: ordered[..., -1] - ordered[..., -2])
            confidence = op(tag + "/confidence", "copy", 2,
                            lambda: torch.stack((ordered[..., -1], margin), -1))
            feature = op(tag + "/features", "copy", 96,
                lambda: torch.cat((ctx, flags.expand(*tok.shape, 3), chosen, confidence), -1))
            feature_hex = op(tag + "/feature_export", "float_export", 96,
                lambda: tuple(float(v).hex() for v in feature.reshape(-1).tolist()))
            work["actor_features"].append(dict(name=tag, feature_hex=feature_hex))
            centered = op(tag + "/center", "sub", 96, lambda: feature - model.mean)
            scaled = op(tag + "/scale", "div", 96, lambda: centered / model.scale)
            scores = op(tag + "/matmul", "linear_mac", 288, lambda: scaled @ model.alpha)
            scores = op(tag + "/bias", "linear_bias_add", 3, lambda: scores + model.beta)
            need(op(tag + "/finite", "predicates", 3, lambda: bool(torch.isfinite(scores).all())),
                 "finite_actor_scores")
            mask = op(tag + "/legal", "copy", 3,
                      lambda: torch.tensor(legal, dtype=torch.bool, device=scores.device))
            masked = op(tag + "/mask", "copy", 3, lambda: scores.masked_fill(~mask, -torch.inf))
            return op(tag + "/softmax", "softmax", 3, lambda: masked.softmax(-1))

        def choose(tag, probabilities):
            return node_choice(tag, probabilities, internal_tickets, ledger)

        h = mlp("encoder", inputs)
        h = op("encoder/output_tanh", "tanh", 16, h.tanh)
        tl, il = linear("text_head", h), linear("image_head", h)
        p0 = op("p0/softmax", "softmax", 10, lambda: tl.softmax(-1))
