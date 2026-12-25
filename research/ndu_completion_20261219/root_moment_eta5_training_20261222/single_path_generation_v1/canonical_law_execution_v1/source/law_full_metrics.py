"""Initial/final four-metric snapshot: one original full tree per batch.
No extra generator forward for pixel. This continuous F64 table is not a q+ certificate.
"""
import torch
import selected_metrics as core
from model import JointLowCost, WIDTHS, BUDGET, FEE

FULL_MAC_PER_CONTEXT = 646432


def new_work():
    return dict(schema="hepta.same-mu.full-metrics-work.v1", planned_mac=None,
                linear_attempted_mac=0, linear_returned_mac=0,
                moment_exp_attempted_elements=0, moment_exp_returned_elements=0,
                metric_events=[], metric_scalar_attempted=0, metric_scalar_returned=0,
                completed=False, first_error=None)


def full_metrics(model, inputs, target, label, *, work, arm="joint",
                 forward_mac_limit=64 * FULL_MAC_PER_CONTEXT,
                 capture_law_snapshot=False):
    core.need(type(work) is dict and work == new_work(), "fresh_full_metric_work")
    try:
        core.need(type(capture_law_snapshot) is bool, "literal_law_snapshot_flag")
        core._model(model, arm)
        for name in ("draft", "tree", "mlp", "action_probabilities", "terminal_mass", "flat_rewards"):
            method = getattr(model, name)
            core.need(getattr(method, "__func__", method) is getattr(JointLowCost, name),
                      "fixed_full_tree_operation")
        core.need(type(inputs) is torch.Tensor and inputs.ndim == 2, "full_input_rank")
        b = len(inputs)
        core.need(1 <= b <= 64 and core._cpu(inputs, torch.float64, (b, 128))
                  and core._cpu(target, torch.float64, (b, 64))
                  and core._cpu(label, torch.int64, (b,)), "full_input_shapes")
        core.need(bool(torch.isfinite(inputs).all()) and bool(torch.isfinite(target).all())
                  and bool(((inputs >= 0) & (inputs <= 1)).all())
                  and bool(((target >= 0) & (target <= 1)).all())
                  and bool(((inputs[:, 64:] == 0) | (inputs[:, 64:] == 1)).all())
                  and bool(((label >= 0) & (label < 10)).all()), "full_input_domain")
        core.need(type(forward_mac_limit) is int and 0 < forward_mac_limit <= 64 * FULL_MAC_PER_CONTEXT,
                  "finite_full_forward_limit")
        plan = b * FULL_MAC_PER_CONTEXT
        work["planned_mac"] = plan
        core.need(plan <= forward_mac_limit, "full_forward_plan_exceeds_budget")
        work["linear_attempted_mac"] = plan
        tree = model.tree(inputs)
        actions = model.action_probabilities(tree)
        work["linear_returned_mac"] = plan
        mass = model.terminal_mass(tree, actions)
        rewards = model.flat_rewards(tree, target, label)
        op = lambda name, count, fn: core._metric(work, name, count, fn)
        qm = op("full/quality_products", 320 * b, lambda: mass * rewards)
        quality = op("full/quality_sum", 319 * b, lambda: qm.sum(-1))
        cm = op("full/cost_products", 320 * b, lambda: mass * model.costs)
        cost = op("full/cost_sum", 319 * b, lambda: cm.sum(-1))
        price = op("full/leaf_fee", 320, lambda: FEE * model.costs)
        net = op("full/net_reward", 320 * b, lambda: rewards - price)
        argument = op("full/eta_argument", 320 * b, lambda: -5.0 * net)
        work["moment_exp_attempted_elements"] = 320 * b
        exponentials = torch.exp(argument)
        work["moment_exp_returned_elements"] = exponentials.numel()
        weighted = op("full/moment_products", 320 * b, lambda: mass * exponentials)
        moment = op("full/moment_sum", 319 * b, lambda: weighted.sum(-1))
        p0 = core._pixel(tree["image0"], target, work, "full/pixel_0")
        pi = core._pixel(tree["image_i"], target, work, "full/pixel_i")
        pti = core._pixel(tree["image_ti"], target, work, "full/pixel_ti")
        pixels = torch.cat((p0, p0[:, :, None].expand(b, 10, 10).reshape(b, 100),
                            pti.reshape(b, 100), pi,
                            pi[:, :, None].expand(b, 10, 10).reshape(b, 100)), -1)
        pm = op("full/pixel_products", 320 * b, lambda: mass * pixels)
        pixel = op("full/pixel_sum", 319 * b, lambda: pm.sum(-1))
        nq = op("full/negative_quality", b, lambda: -quality)
        normalized_cost = op("full/normalized_cost", b, lambda: cost / BUDGET)
        fee = op("full/expected_fee", b, lambda: FEE * cost)
        utility = op("full/utility", b, lambda: quality - fee)
        routes = [op("full/route_" + str(i), (width - 1) * b, lambda part=part: part.sum(-1))
                  for i, (part, width) in enumerate(zip(mass.split(WIDTHS, -1), WIDTHS))]
        table = torch.stack((moment, nq, pixel, normalized_cost), -1)
        core.need(bool(torch.isfinite(table).all()) and bool((mass >= 0).all())
                  and bool((mass.sum(-1) - 1).abs().le(2e-13).all())
                  and bool(((pixels >= -2e-13) & (pixels <= 1 + 2e-13)).all())
                  and bool((moment > 0).all()) and bool((cost <= BUDGET).all()),
                  "full_metric_domain")
        expected = 34808 * b + 320
        core.need(len(work["metric_events"]) == 44
                  and work["metric_scalar_attempted"] == work["metric_scalar_returned"] == expected
                  and work["moment_exp_attempted_elements"] == work["moment_exp_returned_elements"],
                  "complete_full_metric_ledger")
        work["completed"] = True
        result = dict(metrics=table, quality=quality, pixel=pixel, macs=cost, utility=utility,
                      root_moment_eta5=moment, route_mass=torch.stack(routes, -1), mass=mass)
        if capture_law_snapshot:
            result["law_snapshot"] = dict(p0=tree["p0"], pt=tree["pt"], pit=tree["pit"],
                a0=actions[0], at=actions[1], ai=actions[2], leaf_mass=mass,
                leaf_quality=rewards, leaf_pixel=pixels, leaf_exp=exponentials,
                leaf_argument=argument, leaf_cost=model.costs)
        return result
    except BaseException as error:
        if work["first_error"] is None:
            work["first_error"] = dict(type=type(error).__name__, message=str(error)[:1000])
        raise
