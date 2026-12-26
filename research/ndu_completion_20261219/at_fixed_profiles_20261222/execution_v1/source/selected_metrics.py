"""Versioned selected 320-leaf metrics for same-mu training constraints.
The old selected_leaf.py and default model objective remain unchanged.
"""
import torch

from model import (ACTOR, BASE, BUDGET, FEE, GENERATOR_SHAPES, IMAGE, ROUTES, TEXT, WIDTHS,
                   JointLowCost, key)

DENOMINATOR = 1 << 20
FLOOR_DENOMINATOR = 8
MAX_BATCH = 64
MAX_DRAWS = 100
RESIDUAL_MACS = (ACTOR, TEXT + 2 * ACTOR, TEXT + IMAGE + 2 * ACTOR,
                 IMAGE + 2 * ACTOR, IMAGE + TEXT + 2 * ACTOR)
PHYSICAL_MACS = tuple(BASE + value for value in RESIDUAL_MACS)
MAX_FORWARD_MACS = MAX_BATCH * (BASE + MAX_DRAWS * sum(RESIDUAL_MACS))


def need(condition, message):
    if not condition:
        raise ValueError(message)


def new_work():
    return dict(schema="hepta.selected-leaf.four-metric-work.v1", linear_events=[],
                linear_attempted_mac=0, linear_returned_mac=0,
                moment_exp_attempted_elements=0, moment_exp_returned_elements=0,
                planned_mac=None, metric_events=[], metric_scalar_attempted=0,
                metric_scalar_returned=0, completed=False, first_error=None)


def balanced_counts(batch):
    need(type(batch) is int and 1 <= batch <= MAX_BATCH, "batch_count")
    result = []
    for width in WIDTHS:
        counts = torch.full((batch, width), DENOMINATOR // width, dtype=torch.int64)
        counts[:, :DENOMINATOR % width] += 1
        result.append(counts)
    return tuple(result)


def make_words(generator, batch, samples=(1, 1, 1, 1, 1)):
    """Caller fixes an independent CPU generator and this plan before drawing."""
    need(isinstance(generator, torch.Generator) and str(generator.device) == "cpu",
         "explicit_cpu_leaf_generator")
    need(type(batch) is int and 1 <= batch <= MAX_BATCH, "batch_count")
    need(type(samples) is tuple and len(samples) == 5
         and all(type(n) is int and 1 <= n <= MAX_DRAWS for n in samples), "sample_plan")
    return tuple(torch.randint(DENOMINATOR, (batch, n), dtype=torch.int64,
                               device="cpu", generator=generator) for n in samples)


def _cpu(value, dtype, shape):
    return (isinstance(value, torch.Tensor) and value.device.type == "cpu"
            and value.dtype == dtype and tuple(value.shape) == tuple(shape))


def _plan(inputs, target, label, counts, words):
    need(isinstance(inputs, torch.Tensor) and inputs.ndim == 2, "inputs_rank")
    batch = len(inputs)
    need(1 <= batch <= MAX_BATCH and _cpu(inputs, torch.float64, (batch, 128))
         and _cpu(target, torch.float64, (batch, 64))
         and _cpu(label, torch.int64, (batch,)), "input_shapes_dtype_device")
    need(bool(torch.isfinite(inputs).all()) and bool(torch.isfinite(target).all())
         and bool(((inputs >= 0) & (inputs <= 1)).all())
         and bool(((target >= 0) & (target <= 1)).all())
         and bool(((inputs[:, 64:] == 0) | (inputs[:, 64:] == 1)).all())
         and bool(((label >= 0) & (label < 10)).all()), "input_domain")
    need(type(counts) is tuple and type(words) is tuple
         and len(counts) == len(words) == 5, "five_route_plans")
    selections = []
    for width, count, draw in zip(WIDTHS, counts, words):
        need(_cpu(count, torch.int64, (batch, width)), "proposal_count_shape")
        floor = (DENOMINATOR + FLOOR_DENOMINATOR * width - 1) // (FLOOR_DENOMINATOR * width)
        need(bool(((count >= floor) & (count <= DENOMINATOR)).all()), "proposal_support_floor")
        need(bool((count.sum(-1) == DENOMINATOR).all()), "proposal_count_sum")
        need(isinstance(draw, torch.Tensor) and draw.ndim == 2
             and 1 <= draw.shape[1] <= MAX_DRAWS
             and _cpu(draw, torch.int64, (batch, draw.shape[1])), "draw_shape")
        need(bool(((draw >= 0) & (draw < DENOMINATOR)).all()), "draw_range")
        cumulative = count.cumsum(-1)
        index = (draw[:, :, None] >= cumulative[:, None, :]).sum(-1)
        selected_count = count.gather(1, index)
        probability = (selected_count.to(torch.float64) / DENOMINATOR).detach()
        selections.append((index, selected_count, probability))
    return batch, selections


def _model(model, arm):
    need(type(model) is JointLowCost, "fixed_model_class")
    need(type(model.theta) is torch.nn.ParameterDict
         and set(model._modules) == {"theta"}
         and set(model._parameters) == {"alpha", "beta"}
         and set(model._buffers) == {"mean", "scale", "costs"}, "fixed_model_registration")
    keys = {key(name) for name in GENERATOR_SHAPES}
    need(set(model.theta) == keys and set(model.theta._parameters) == keys
         and not model.theta._modules and not model.theta._buffers, "fixed_theta_keys")
    parameters = [(model.theta[key(name)], shape) for name, shape in GENERATOR_SHAPES.items()]
    parameters += [(model.alpha, (96, 3)), (model.beta, (3,))]
    need(all(type(p) is torch.nn.Parameter and p.layout == torch.strided
             and tuple(p.shape) == shape for p, shape in parameters), "fixed_parameter_shapes_types")
    linear = model.linear
    need(getattr(linear, "__self__", None) is model
         and getattr(linear, "__func__", None) is JointLowCost.linear
         and all(getattr(model, name) is getattr(JointLowCost, name)
                 for name in ("context", "features", "reward")), "fixed_selected_operations")
    need(all(type(getattr(model, name)) is torch.Tensor
             and getattr(model, name).layout == torch.strided
             for name in ("mean", "scale", "costs")), "fixed_plain_buffers")
    need(arm in ("actor_only", "generator_only", "joint"), "dynamic_training_arm")
    need(all(p.device.type == "cpu" and p.dtype == torch.float64
             for p, _shape in parameters)
         and _cpu(model.mean, torch.float64, (96,))
         and _cpu(model.scale, torch.float64, (96,))
         and _cpu(model.costs, torch.float64, (320,))
         and not model.mean.requires_grad and not model.scale.requires_grad
         and bool(torch.isfinite(model.mean).all()) and bool(torch.isfinite(model.scale).all())
         and bool((model.scale >= 1e-3).all()), "model_cpu_f64")
    theta_active = arm != "actor_only"
    actor_active = arm != "generator_only"
    need(all(p.requires_grad == theta_active for p in model.theta.values())
         and model.alpha.requires_grad == actor_active
         and model.beta.requires_grad == actor_active, "training_arm_flags")
    expected = torch.repeat_interleave(torch.tensor(PHYSICAL_MACS, dtype=torch.float64),
                                      torch.tensor(WIDTHS, dtype=torch.int64))
    need(torch.equal(model.costs, expected) and not model.costs.requires_grad,
         "original_physical_cost_buffer")


def _op(work, name, value, out_width, operation):
    mac = value.numel() * out_width
    need(type(mac) is int and mac >= 0 and type(work["planned_mac"]) is int
         and mac <= work["planned_mac"] - work["linear_attempted_mac"],
         "linear_operation_exceeds_plan")
    event = dict(name=name, shape=list(value.shape), out_width=out_width,
                 mac=mac, returned=False)
    work["linear_events"].append(event)
    work["linear_attempted_mac"] += mac
    result = operation()
    event["returned"] = True
    work["linear_returned_mac"] += mac
    return result


def _linear(model, name, value, work, tag):
    out_width = model.theta[key(name + ".weight")].shape[0]
    return _op(work, tag + "/" + name, value, out_width,
               lambda: model.linear(name, value))


def _mlp(model, name, value, work, tag):
    hidden = _linear(model, name + ".0", value, work, tag).tanh()
    return _linear(model, name + ".2", hidden, work, tag)


def _actor(model, context, probabilities, token, used, spent, legal, work, tag):
    features = model.features(context, probabilities, token, used, spent)
    normalized = (features - model.mean) / model.scale
    scores = _op(work, tag, normalized, 3, lambda: normalized @ model.alpha + model.beta)
    mask = torch.tensor(legal, dtype=torch.bool, device="cpu")
    return scores.masked_fill(~mask, -torch.inf).softmax(-1)


def _importance_term(mass, quality, cost, proposal, work):
    work["moment_exp_attempted_elements"] += mass.numel()
    exponential = torch.exp(-5.0 * (quality - FEE * cost))
    work["moment_exp_returned_elements"] += exponential.numel()
    return mass * exponential / proposal.detach()


MAX_METRIC_SCALAR = 263 * MAX_BATCH * 5 * MAX_DRAWS + 969 * MAX_BATCH


def _metric(work, name, count, operation):
    need(type(count) is int and 0 <= count <= MAX_METRIC_SCALAR - work["metric_scalar_attempted"],
         "metric_scalar_budget")
    row = dict(name=name, scalar_ops=count, returned=False)
    work["metric_events"].append(row)
    work["metric_scalar_attempted"] += count
    value = operation()
    row["returned"] = True
    work["metric_scalar_returned"] += count
    return value


def _pixel(image, target, work, tag):
    """The same normalized squared image error used inside JointLowCost.reward."""
    b, d = len(target), image.numel() // 64
    clean = target.reshape((b,) + (1,) * (image.ndim - 2) + (64,))
    scaled = _metric(work, tag + "/weight_scale", 64 * b, lambda: 3.0 * clean)
    weight = _metric(work, tag + "/weight_add", 64 * b, lambda: 1.0 + scaled)
    denominator = _metric(work, tag + "/weight_sum", 63 * b, lambda: weight.sum(-1))
    difference = _metric(work, tag + "/difference", 64 * d, lambda: image - clean)
    squared = _metric(work, tag + "/square", 64 * d, lambda: difference.square())
    weighted = _metric(work, tag + "/weighted_square", 64 * d, lambda: squared * weight)
    total = _metric(work, tag + "/weighted_sum", 63 * d, lambda: weighted.sum(-1))
    return _metric(work, tag + "/normalized", d, lambda: total / denominator)


def selected_metrics(model, inputs, target, label, counts, words, *, work,
                    arm="joint", static=False, greedy=False,
                    forward_mac_limit=MAX_FORWARD_MACS):
    """Each route is an independently sampled stratum; return their sum, not /5.
    counts/words are caller-owned, immutable for this call. Only proposal is detached.
    work is a fresh caller-retained ledger, including failed attempted operations.
    """
    need(type(work) is dict and work == new_work(), "fresh_work")
    try:
        need(static is False and greedy is False, "stochastic_dynamic_tree_only")
        need(type(forward_mac_limit) is int and 0 < forward_mac_limit <= MAX_FORWARD_MACS,
             "finite_forward_mac_limit")
        _model(model, arm)
        batch, selected = _plan(inputs, target, label, counts, words)
        plan_mac = batch * (BASE + sum(len(index[0]) * cost
                           for (index, _, _), cost in zip(selected, RESIDUAL_MACS)))
        work["planned_mac"] = plan_mac
        need(plan_mac <= forward_mac_limit, "forward_plan_exceeds_budget")
        h = _mlp(model, "encoder", inputs, work, "draft").tanh()
        tl = _linear(model, "text_head", h, work, "draft")
        il = _linear(model, "image_head", h, work, "draft")
        p0, image0 = tl.softmax(-1), il.sigmoid()
        strata, estimated = {}, []
        quality_parts, pixel_parts, cost_parts = [], [], []
        offset = 0
        for route, width, (leaf, chosen_count, proposal) in zip(ROUTES, WIDTHS, selected):
            n = leaf.shape[1]
            token0 = leaf if width == 10 else leaf // 10
            token1 = leaf if width == 10 else leaf % 10
            original_image = image0[:, None, :].expand(batch, n, 64)
            root_probabilities = p0[:, None, :].expand(batch, n, 10)
            context0 = model.context(h, token0, original_image)
            a0 = _actor(model, context0, root_probabilities, token0, (0, 0), BASE,
                        (1, 1, 1), work, route + "/actor0")
            mass = p0.gather(1, token0)
            image, terminal_token = original_image, token0
            if route == "STOP":
                mass = mass * a0[..., 0]
            elif route in ("T", "TI"):
                pt = (tl[:, None, :] + _mlp(model, "text_refiner", context0, work, route)).softmax(-1)
                context_t = model.context(h, token1, original_image)
                at = _actor(model, context_t, pt, token1, (1, 0), BASE + ACTOR + TEXT,
                            (1, 0, 1), work, route + "/actor_t")
                mass = mass * a0[..., 1] * pt.gather(-1, token1[..., None]).squeeze(-1)
                mass = mass * at[..., 0 if route == "T" else 2]
                terminal_token = token1
                if route == "TI":
                    image = (il[:, None, :] + _mlp(model, "image_refiner", context_t,
                                                   work, route)).sigmoid()
            else:
                image = (il[:, None, :] + _mlp(model, "image_refiner", context0,
                                               work, route)).sigmoid()
                context_i = model.context(h, token0, image)
                ai = _actor(model, context_i, root_probabilities, token0, (0, 1),
                            BASE + ACTOR + IMAGE, (1, 1, 0), work, route + "/actor_i")
                mass = mass * a0[..., 2]
                if route == "I":
                    mass = mass * ai[..., 0]
                else:
                    pit = (tl[:, None, :] + _mlp(model, "text_refiner", context_i,
                                               work, route)).softmax(-1)
                    mass = mass * ai[..., 1] * pit.gather(-1, token1[..., None]).squeeze(-1)
                    terminal_token = token1
            quality = model.reward(image, terminal_token, target, label)
            pixel = _pixel(image, target, work, route + "/pixel")
            cost = model.costs[offset + leaf]
            importance = _importance_term(mass, quality, cost, proposal, work)
            count = mass.numel()
            ratio = _metric(work, route + "/mass_over_q", count, lambda: mass / proposal.detach())
            qm = _metric(work, route + "/quality_importance", count, lambda: ratio * quality)
            pm = _metric(work, route + "/pixel_importance", count, lambda: ratio * pixel)
            cm = _metric(work, route + "/cost_importance", count, lambda: ratio * cost)
            quality_parts.append(_metric(work, route + "/quality_mean", count, lambda: qm.mean(-1)))
            pixel_parts.append(_metric(work, route + "/pixel_mean", count, lambda: pm.mean(-1)))
            cost_parts.append(_metric(work, route + "/cost_mean", count, lambda: cm.mean(-1)))
            need(bool(torch.isfinite(importance).all()) and bool(torch.isfinite(mass).all())
                 and bool(torch.isfinite(quality).all()) and bool(torch.isfinite(pixel).all())
                 and bool(((pixel >= -2e-13) & (pixel <= 1 + 2e-13)).all())
                 and bool(((mass >= 0) & (mass <= 1 + 2e-13)).all())
                 and bool(((quality >= -2e-13) & (quality <= 1 + 2e-13)).all())
                 and bool((cost <= BUDGET).all()), "finite_selected_leaf")
            strata[route] = dict(leaf=leaf, proposal_count=chosen_count, proposal=proposal,
                                mass=mass, quality=quality, physical_cost=cost,
                                importance_moment=importance, pixel_error=pixel,
                                importance_quality=qm, importance_pixel=pm, importance_cost=cm)
            estimated.append(importance.mean(-1))
            offset += width
        moment = torch.stack(estimated, dim=-1).sum(-1)
        need(bool(torch.isfinite(moment).all()) and bool((moment >= 0).all()),
             "finite_nonnegative_estimated_moment")
        need(len(work["linear_events"]) == 25
             and work["linear_attempted_mac"] == work["linear_returned_mac"] == plan_mac
             and work["moment_exp_attempted_elements"] == work["moment_exp_returned_elements"]
             == sum(index.numel() for index, _, _ in selected), "complete_forward_ledger")
        quality = _metric(work, "sum_quality", 4 * batch,
                          lambda: torch.stack(quality_parts, -1).sum(-1))
        pixel = _metric(work, "sum_pixel", 4 * batch,
                        lambda: torch.stack(pixel_parts, -1).sum(-1))
        cost = _metric(work, "sum_cost", 4 * batch,
                       lambda: torch.stack(cost_parts, -1).sum(-1))
        negative_quality = _metric(work, "negative_quality", batch, lambda: -quality)
        scaled_cost = _metric(work, "normalized_physical_cost", batch, lambda: cost / BUDGET)
        table = torch.stack((moment, negative_quality, pixel, scaled_cost), -1)
        expected = 263 * sum(index.numel() for index, _, _ in selected) + 969 * batch
        need(bool(torch.isfinite(table).all()) and len(work["metric_events"]) == 80
             and work["metric_scalar_attempted"] == work["metric_scalar_returned"] == expected,
             "complete_selected_metric_ledger")
        work["completed"] = True
        return dict(schema="hepta.selected-leaf.four-metric-estimate.v1",
                    estimated_moment=moment, loss=moment.mean(), strata=strata,
                    metrics=table, quality=quality, pixel=pixel, macs=cost,
                    metric_order=["moment_eta5", "negative_quality", "pixel", "mac_over_18000"])

    except BaseException as error:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
