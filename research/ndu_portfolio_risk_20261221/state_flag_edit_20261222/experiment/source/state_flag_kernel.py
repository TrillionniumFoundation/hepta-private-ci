"""Actual state-flag edits; fixed-batch P and shared-prefix q52 diagnostics."""
import math
import time
import torch
from path_math import PathFailure
from proposal_masses import midpoint_masses
from torch_objective import conditional_utility

GRID = tuple(range(-32, 33, 2))
BATCH_SIZE, RISK, Q = 32, 5.0, 1 << 52
COLUMNS = ("p_ce5", "q_ce5", "p_quality", "q_quality", "p_macs",
           "q_macs", "proposal_ce5", "proposal_derivative")

def require(condition, message):
    if not bool(condition):
        raise ValueError(message)

def finite(value, name):
    require(value.dtype == torch.float64 and value.device.type == "cpu"
            and torch.isfinite(value).all(), "nonfinite_or_non_f64_" + name)

def bits(value):
    return value.contiguous().view(torch.int64)

class Ledger:
    def __init__(self):
        self.calls = []
        self.timings = []

    @staticmethod
    def clock():
        return time.perf_counter_ns(), time.process_time_ns()

    def elapsed(self, stage, started):
        self.timings.append(dict(stage=stage, wall_ns=time.perf_counter_ns()-started[0],
                                 cpu_ns=time.process_time_ns()-started[1]))

    def attempt(self, kind, name, rows, width, height):
        row = dict(kind=kind, name=name, rows=rows, width=width, height=height,
                   macs=rows * width * height, returned=False)
        self.calls.append(row)
        return row

    def totals(self):
        return {kind: sum(c["macs"] for c in self.calls
                          if c["kind"] == kind and c["returned"])
                for kind in ("body", "actor_actual", "actor_audit")}

def tree_once(model, inputs, ledger):
    original = model.linear
    def counted(name, value):
        height = model.theta[(name + ".weight").replace(".", "__")].shape[0]
        row = ledger.attempt("body", name, math.prod(value.shape[:-1]),
                             value.shape[-1], height)
        result = original(name, value)
        row["returned"] = True
        finite(result, "linear_" + name)
        return result
    model.linear = counted
    try:
        return model.tree(inputs)
    finally:
        model.linear = original

def edit_from_original(model, alpha, beta, c):
    require(c in GRID, "c_outside_frozen_grid")
    with torch.no_grad():
        model.alpha.copy_(alpha)
        model.beta.copy_(beta)
        if c != 0:
            model.alpha[90, 2].add_(c * model.scale[90])
            model.beta[2].add_(c * model.mean[90])
    finite(model.alpha, "edited_alpha")
    finite(model.beta, "edited_beta")
    mask = torch.ones_like(alpha, dtype=torch.bool)
    mask[90, 2] = False
    require(torch.equal(bits(model.alpha[mask]), bits(alpha[mask]))
            and torch.equal(bits(model.beta[:2]), bits(beta[:2])), "edited_extra_parameters")
    if c == 0:
        require(torch.equal(bits(model.alpha), bits(alpha)) and torch.equal(bits(model.beta), bits(beta)),
                "zero_edit_changed_bytes")

def actual_actions(model, tree, ledger):
    logits = []
    for name in ("x0", "xt", "xi"):
        x = tree[name]
        row = ledger.attempt("actor_audit", name, math.prod(x.shape[:-1]), 96, 3)
        y = ((x - model.mean) / model.scale) @ model.alpha + model.beta
        row["returned"] = True
        finite(y, "logits_" + name)
        logits.append(y)
    pending = [ledger.attempt("actor_actual", name,
                              math.prod(tree[name].shape[:-1]), 96, 3)
               for name in ("x0", "xt", "xi")]
    actions = model.action_probabilities(tree)
    for row in pending:
        row["returned"] = True
    for name, y, p, legal in zip(("x0", "xt", "xi"), logits, actions,
                                 ((True, True, True), (True, False, True),
                                  (True, True, False))):
        finite(p, "actions_" + name)
        mask = torch.tensor(legal, dtype=torch.bool)
        require(torch.equal(bits(p), bits(y.masked_fill(~mask, -torch.inf).softmax(-1))),
                "original_actor_and_audited_logits_differ")
    return logits, actions

def quantize(probabilities):
    shape = probabilities.shape
    result = midpoint_masses(probabilities.reshape(-1, shape[-1]))
    return {"probability": probabilities.detach(),
            **{key: result[key].reshape(shape) for key in
               ("mass", "counts", "cdf", "positive_p_zero_q")}}

def physical_q_tree(tree):
    out, nodes = dict(tree), {}
    for name in ("p0", "pt", "pit"):
        nodes[name] = quantize(tree[name])
        out[name] = nodes[name]["mass"]
    return out, nodes

def exact_q_total(physical, actors):
    p0, pt, pit = (physical[name]["counts"].tolist() for name in ("p0", "pt", "pit"))
    a0, at, ai = (node["counts"].tolist() for node in actors)
    for row in range(len(p0)):
        total = 0
        for k in range(10):
            text = sum(pt[row][k][j] * (at[row][k][j][0] + at[row][k][j][2])
                       for j in range(10))
            image = ai[row][k][0] * Q + ai[row][k][1] * sum(pit[row][k])
            total += p0[row][k] * (a0[row][k][0] * Q**2
                                   + a0[row][k][1] * text + a0[row][k][2] * image)
        require(total == Q**4, "rational_q_leaf_total_not_one")
    return len(p0)

def finite_law(law, name):
    finite(law, name + "_terminal_law")
    require(law.ndim == 2 and law.shape[1] == 320 and (law >= 0).all()
            and ((law.sum(-1) - 1).abs() <= 2e-13).all(),
            "invalid_" + name + "_terminal_law")

def metrics(law, quality, costs):
    reward = quality - 5e-6 * costs
    value = torch.stack((conditional_utility(law, reward, RISK),
                         (law * quality).sum(-1), (law * costs).sum(-1)), -1)
    finite(value, "metrics")
    return value

def q_evaluation(model, qtree, physical, actions, quality, c):
    nodes = []
    try:
        for p in actions:
            nodes.append(quantize(p))
        exact_rows = exact_q_total(physical, nodes)
        q = model.terminal_mass(qtree, [n["mass"] for n in nodes])
        finite_law(q, "q")
        return dict(valid=True, nodes=nodes, mass=q,
                    metrics=metrics(q, quality, model.costs),
                    exact_rational_rows=exact_rows, error=None)
    except PathFailure as error:
        if c == 0 or str(error) != "Positive CDF interval disappeared":
            raise
        return dict(valid=False, nodes=nodes, mass=None, metrics=None,
                    exact_rational_rows=0, error=dict(type=type(error).__name__,
                    message=str(error), evidence=error.evidence))

def coefficients(tree, actions, logits, mass, reward):
    n = len(mass)
    w = (tree["p0"] * actions[0][..., 1])[..., None] * tree["pt"]
    eta = logits[1][..., 2] - logits[1][..., 0]
    exponential = (-RISK * reward).exp()
    a = exponential[:, 10:110].reshape(n, 10, 10)
    b = exponential[:, 110:210].reshape(n, 10, 10)
    other = torch.cat((mass[:, :10] * exponential[:, :10],
                       mass[:, 210:] * exponential[:, 210:]), -1).sum(-1)
    return w, eta, a, b, other

def proposal(coeff, c):
    w, eta, a, b, other = coeff
    rho = (eta + c).sigmoid()
    moment = other + (w * ((1 - rho) * a + rho * b)).sum((-1, -2))
    derivative = (w * rho * (1 - rho) * (b - a)).sum((-1, -2))
    result = torch.stack((-moment.log() / RISK,
                          -derivative / (RISK * moment)), -1)
    finite(result, "proposal")
    return result

def drift(logits, actions, qresult, base, c):
    old_l, old_a, old_q = base
    residual = logits[1] - old_l[1]
    residual[..., 2] -= c
    d = dict(root_logit_max=float((logits[0] - old_l[0]).abs().max()),
             post_i_logit_max=float((logits[2] - old_l[2]).abs().max()),
             root_probability_max=float((actions[0] - old_a[0]).abs().max()),
             post_i_probability_max=float((actions[2] - old_a[2]).abs().max()),
             post_t_shift_residual_max=float(residual.abs().max()))
    for idx, name in ((0, "root"), (2, "post_i")):
        d[name + "_logit_changed_bits"] = int((bits(logits[idx]) != bits(old_l[idx])).sum())
        d[name + "_probability_changed_bits"] = int((bits(actions[idx]) != bits(old_a[idx])).sum())
        d[name + "_q_count_max"] = (int((qresult["nodes"][idx]["counts"]
             - old_q["nodes"][idx]["counts"]).abs().max())
             if len(qresult["nodes"]) > idx else None)
    return d

def evaluate_batch(model, inputs, targets, labels, alpha, beta, ledger, callback):
    require(not torch.is_grad_enabled() and not any(p.requires_grad for p in model.parameters()),
            "frozen_no_grad_execution_required")
    stamp = ledger.clock()
    tree = tree_once(model, inputs, ledger)
    ledger.elapsed("body", stamp)
    stamp = ledger.clock()
    qtree, physical = physical_q_tree(tree)
    ledger.elapsed("physical_q_nodes", stamp)
    stamp = ledger.clock()
    quality = model.flat_rewards(tree, targets, labels)
    finite(quality, "quality")
    reward = quality - 5e-6 * model.costs
    ledger.elapsed("terminal_rewards", stamp)
    require(torch.equal(tree["xt"][..., 90], torch.ones_like(tree["xt"][..., 90]))
            and not bool(tree["x0"][..., 90].any())
            and not bool(tree["xi"][..., 90].any()), "state_flag_layout_changed")
    base, coeff = None, None
    for c in (0, *(c for c in GRID if c != 0)):
        stamp = ledger.clock()
        edit_from_original(model, alpha, beta, c)
        ledger.elapsed("parameter_edit_and_guard", stamp)
        stamp = ledger.clock()
        logits, actions = actual_actions(model, tree, ledger)
        ledger.elapsed("actor_actual_and_logit_audit", stamp)
        stamp = ledger.clock()
        p = model.terminal_mass(tree, actions)
        finite_law(p, "p")
        value = metrics(p, quality, model.costs)
        ledger.elapsed("p_law_and_scoring", stamp)
        stamp = ledger.clock()
        qresult = q_evaluation(model, qtree, physical, actions, quality, c)
        ledger.elapsed("q_nodes_rational_law_and_scoring", stamp)
        stamp = ledger.clock()
        if c == 0:
            base = logits, actions, qresult
            coeff = coefficients(tree, actions, logits, p, reward)
        predicted = proposal(coeff, c)
        ledger.elapsed("proposal_diagnostic", stamp)
        stamp = ledger.clock()
        callback(c, value, predicted, qresult, p,
                 drift(logits, actions, qresult, base, c),
                 {"p_mass_max_error": float((p.sum(-1) - 1).abs().max()),
                  "proposal_actual_ce_max_error": float((value[:, 0] - predicted[:, 0]).abs().max())},
                 {"logits": logits, "actions": actions})
        ledger.elapsed("candidate_evidence_callback", stamp)
    edit_from_original(model, alpha, beta, 0)
    return {"quality": quality, "reward": reward, "physical": physical}
