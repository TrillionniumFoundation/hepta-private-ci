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
        image0 = op("image0/sigmoid", "sigmoid", 64, il.sigmoid)[:, None, :]
        i = choose("p0", p0)
        ti = token(i, 2)
        ctx0 = context(ti, image0)
        a0 = actor(ctx0, p0[:, None, :], ti, (0, 0), BASE, (1, 1, 1), "a0")
        action = choose("a0/" + str(i), a0)
        j, image, at_context = None, image0, None
        if action == 0:
            route, leaf, final_token = "STOP", i, i
        elif action == 1:
            refined = mlp("text_refiner", ctx0)
            text_logits = op("pt/add", "add", 10, lambda: tl[:, None, :] + refined)
            pt = op("pt/softmax", "softmax", 10, lambda: text_logits.softmax(-1))
            j = choose("pt/" + str(i), pt)
            tj = token(j, 3)
            ctx_t = context(tj, image0[:, :, None, :])
            if control is None:
                at = actor(ctx_t, pt[:, :, None, :], tj, (1, 0), BASE + ACTOR + TEXT,
                           (1, 0, 1), "at")
                last = choose("at/" + str(i) + "/" + str(j), at)
            else:
                at_context = ctx_t
                at = (actor(ctx_t, pt[:, :, None, :], tj, (1, 0), BASE + ACTOR + TEXT,
                            (1, 0, 1), "at") if at_control == "keep_at" else None)
                last = fixed_at.choose(at_control, i, j, at, internal_tickets, ledger,
                                       at_native=at_native)
            need(last in (0, 2), "text_used_action_zero")
            if last == 0:
                route, leaf, final_token = "T", 10 + 10 * i + j, j
            else:
                if ti_continuation is None:
                    correction = mlp("image_refiner", ctx_t)
                    logits = op("image_ti/add", "add", 64, lambda: il[:, None, None, :] + correction)
                    image = op("image_ti/sigmoid", "sigmoid", 64, logits.sigmoid)
                else:
                    image = ti_continuation.refine(ctx_t, il[:, None, None, :], i, j, ledger)
                route, leaf, final_token = "TI", 110 + 10 * i + j, j
        else:
            need(action == 2, "initial_action_index")
            correction = mlp("image_refiner", ctx0)
            logits = op("image_i/add", "add", 64, lambda: il[:, None, :] + correction)
            image = op("image_i/sigmoid", "sigmoid", 64, logits.sigmoid)
            ctx_i = context(ti, image)
            ai = actor(ctx_i, p0[:, None, :], ti, (0, 1), BASE + ACTOR + IMAGE,
                       (1, 1, 0), "ai")
            last = choose("ai/" + str(i), ai)
            need(last in (0, 1), "image_used_action_zero")
            if last == 0:
                route, leaf, final_token = "I", 210 + i, i
            else:
                refined = mlp("text_refiner", ctx_i)
                text_logits = op("pit/add", "add", 10, lambda: tl[:, None, :] + refined)
                pit = op("pit/softmax", "softmax", 10, lambda: text_logits.softmax(-1))
                j = choose("pit/" + str(i), pit)
                route, leaf, final_token = "IT", 220 + 10 * i + j, j
        need(type(image) is torch.Tensor and image.dtype == torch.float64
             and image.device.type == "cpu" and not image.requires_grad, "single_path_image_float64")
        need(op("output/domain", "predicates", 192, lambda: bool(torch.isfinite(image).all())
                and bool((image >= 0).all()) and bool((image <= 1).all())), "finite_unit_image")
        output = op("output/copy", "copy", 64, lambda: image.reshape(64).clone())
        expected_mac = (ROUTE_MAC[route] if control is None else
                        fixed_at.route_mac(at_control, route, ROUTE_MAC))
        need(work["attempted"] == work["returned"]
             and work["returned"]["linear_mac"] == expected_mac
             and work["internal_tickets_consumed"] == ROUTE_TICKETS[route],
             "complete_single_path_work")
        if control is not None:
            fixed_at.finish(work, at_control, route)
        work["route"], work["leaf_index"], work["completed"] = route, leaf, True
        result = dict(policy=name, route=route, leaf_index=leaf, token=final_token, image=output,
                      initial_token=i, refined_token=j, unused_internal_tickets=4 - ROUTE_TICKETS[route],
                      image_matches_old_snapshot=None, physical_budget_pass=None)
        if control is not None:
            result.update(at_profile=control["profile"], at_prefix_context=at_context,
                          controller_physical_cost=None)
            if at_native is not None:
                result.update(at_native_elf_sha256=control["hia_native"]["elf_sha256"],
                              at_native_call_index=control["hia_native"]["call_index"])
        return result if ti_continuation is None else ti_continuation.annotate(result, work)
    except BaseException as error:
        if type(work) is dict and work.get("schema") == new_work()["schema"] and work.get("first_error") is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
