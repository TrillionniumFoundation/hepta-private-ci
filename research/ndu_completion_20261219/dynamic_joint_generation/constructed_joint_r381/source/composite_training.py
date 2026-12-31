"""SOURCE_ONLY: learned joint execution law and a fixed-policy recursive objective.

This defines a new controlled generator; it does not estimate the copula of the
old task-mixture data. Both output tensors exist at every state.
"""
from fractions import Fraction
import torch
from torch import nn
from composite_refinement import CompositeState, FixedMask
from composite_costs import CostContract, GATE_DENSE_MACS
from training_implicit_ndu import Profile, ndu_backup

PROFILE = Profile(1.0, 0.02, 0.005, 0.1, 4.0, 0.02)
TICK_RATE = -1.0 / 64
MASKS = ((0, 0), (1, 0), (0, 1), (1, 1))


class JointGate(nn.Module):
    """Explicitly new 324-to-6 gate; never silently added to an old checkpoint."""

    def __init__(self, declared_new_gate_seed):
        super().__init__()
        if declared_new_gate_seed != 3801024:
            raise ValueError("predeclared new gate initialization")
        with torch.random.fork_rng(devices=[]):
            torch.manual_seed(declared_new_gate_seed)
            self.linear = nn.Linear(324, 6, dtype=torch.float64, device="cpu")
            with torch.no_grad():
                self.linear.weight.zero_()
                self.linear.bias.copy_(torch.tensor(
                    [0., 0., 1. / 8, -1. / 8, -1. / 8, 1. / 8],
                    dtype=torch.float64,
                ))
        self.eval()

    def forward(self, features):
        logits = self.linear(features)
        if logits.shape != (1, 6) or not bool(torch.isfinite(logits).all()):
            raise ValueError("six finite joint-law logits")
        if bool((logits.abs() > 4).any()):
            raise ValueError("outside declared smooth gate domain; no clipping")
        weights = torch.softmax(logits[0, :2], dim=0)
        rates = torch.sigmoid(logits[0, 2:]).reshape(2, 2)
        return weights, rates


def _allocation(pair):
    if (type(pair) is not tuple or len(pair) != 2
            or any(type(x) is not Fraction for x in pair)
            or any(x < 0 for x in pair) or sum(pair) != 1):
        raise ValueError("frozen rational resource allocation on the two-simplex")
    return pair


def joint_probabilities(table, gate, state, allocation):
    allocation = _allocation(allocation)
    weights, rates = gate(table.gate_features(state))
    active = (state.image_steps < 2, state.speech_steps < 2)
    a = rates.new_tensor([float(allocation[0]), float(allocation[1])])
    effective = a * rates.new_tensor(active, dtype=torch.float64)
    success = rates * effective
    masks, raw = [], []
    for mask in MASKS:
        if (sum(mask) > state.budget
                or any(mask[i] and (not active[i] or allocation[i] == 0)
                       for i in range(2))):
            continue
        term = weights
        for i in range(2):
            term = term * (success[:, i] if mask[i] else 1 - success[:, i])
        masks.append(mask)
        raw.append(term.sum())
    raw = torch.stack(raw)
    # Conditioning on hard-budget admissibility is part of the defined law.
    # The denominator stays in the autograd graph.
    probabilities = raw / raw.sum()
    if (not bool(torch.isfinite(probabilities).all())
            or not bool((probabilities > 0).all())):
        raise ArithmeticError("strict positive probabilities on structural support")
    return tuple(masks), probabilities


def _key(state):
    return (state.image_steps, state.speech_steps, state.budget, state.ticks_left)


def fixed_policy_value(table, gate, frozen_policy, trace, costs):
    """Policy map values are STOP or rational allocations, fixed before gradients.

    The root is a mean-conditional NDU task, not F applied across input contexts.
    No max/Danskin assertion is made inside this fixed-policy derivative.
    """
    if type(costs) is not CostContract:
        raise ValueError("frozen same-event and setup cost contract")
    if type(frozen_policy) is not dict:
        raise ValueError("a predeclared fixed state-to-action dictionary")
    frozen_policy = dict(frozen_policy)
    for key, choice in frozen_policy.items():
        if (type(key) is not tuple or len(key) != 4
                or any(type(v) is not int for v in key)):
            raise ValueError("exact finite state keys")
        CompositeState(*key)
        if choice != "STOP" and type(choice) is not FixedMask:
            _allocation(choice)
    table.fence.check(content=True)
    gate_versions = tuple((id(p), p._version, p.requires_grad)
                          for p in gate.parameters())
    memo, law_rows = {}, []
    work_rows = table.journal.setdefault("recursive_attempts", [])

    def visit(state):
        if state in memo:
            return memo[state]
        choice = "STOP" if state.forced_stop else frozen_policy[_key(state)]
        if choice == "STOP":
            value = table.terminal_value(state)
        else:
            gate_evaluated = type(choice) is not FixedMask
            if gate_evaluated:
                attempt = {"state": _key(state), "phase": "joint_gate",
                           "status": "STARTED", "dense_macs_completed": None}
                work_rows.append(attempt)
                masks, p = joint_probabilities(table, gate, state, choice)
                attempt.update(status="SUCCEEDED", dense_macs_completed=GATE_DENSE_MACS)
            else:
                masks = (choice.mask,)
                state.child(*choice.mask)
                p = table.nodes["image"][state.image_steps]["terminal"].new_ones(1)
            children, y = [], []
            for mask in masks:
                child = state.child(*mask)
                continuation = visit(child)
                cost = costs.mask_cost(mask, gate_evaluated)
                y.append(continuation - float(cost))
                children.append(_key(child))
            values = torch.stack(y)
            log_p = torch.log(p)
            if bool((log_p.abs() > 32).any()):
                raise ValueError("original implicit kernel logit admission")
            # Audit the very logit interface used by the unchanged kernel.
            backup_p = torch.softmax(log_p, dim=0)
            mean = (backup_p * values).sum()
            variance = (backup_p * (values - mean).square()).sum()
            psi = torch.sqrt(1. + variance / PROFILE.delta)
            signed_density = 1. - PROFILE.beta * (values - mean) / psi
            if (not bool(torch.isfinite(signed_density).all())
                    or not bool((signed_density >= 0).all())):
                raise ArithmeticError("original-F signed continuation weights")
            value = ndu_backup(
                values, log_p, values.new_tensor(TICK_RATE), PROFILE, trace
            )
            law_rows.append({
                "state": _key(state), "masks": masks, "children": tuple(children),
                "gate_evaluated": gate_evaluated,
                "probabilities": p, "backup_probabilities": backup_p,
                "signed_density": signed_density, "joint_payoffs": values,
                "mask_costs": tuple(costs.mask_cost(mask, gate_evaluated) for mask in masks),
                "both_outputs_retained": True,
            })
        memo[state] = value
        return value

    root = visit(CompositeState(0, 0, 2, 2))
    # The scalar count includes this separate one-atom setup backup.
    setup_cost, cost_ledger = costs.setup_cost(
        table.completed_work()["declared_dense_macs"],
        sum(row["gate_evaluated"] for row in law_rows), len(law_rows) + 1
    )
    setup_y = (root - float(setup_cost)).reshape(1)
    result = ndu_backup(
        setup_y, torch.zeros_like(setup_y), setup_y.new_tensor(0.), PROFILE, trace
    )
    table.fence.check(content=True)
    if tuple((id(p), p._version, p.requires_grad) for p in gate.parameters()) != gate_versions:
        raise ValueError("joint gate changed during the same graph")
    return result, {
        "law_rows": law_rows, "state_values": memo, "setup_cost": setup_cost,
        "cost_ledger": cost_ledger,
        "same_event_gate_dense_macs": GATE_DENSE_MACS,
        "fresh_live_encode_and_mask_execution_required": True,
        "H_inverse_interval_proof": False,
        "scalar_kernel": "unchanged e24be0aae02ec02382e52550e06acbc50ba30943",
    }


def differentiate_context(table, gate, frozen_policy, trace, costs):
    """One graph derivative; does not update parameters or replay a consumed graph."""
    if not torch.is_grad_enabled() or torch.is_inference_mode_enabled():
        raise ValueError("training requires an attached autograd graph")
    if table.journal.get("backward_started", False):
        raise RuntimeError("no backward replay from a consumed table")
    named = {}
    for kind in ("image", "speech"):
        named.update(table.predictors[kind].parameters(active_only=True))
    named.update(("joint_gate." + n, p) for n, p in gate.named_parameters()
                 if p.requires_grad)
    if len({id(p) for p in named.values()}) != len(named):
        raise ValueError("complete nonaliased parameter registry")
    table.journal["backward_started"] = False
    table.journal["backward_completed"] = False
    table.journal["failed_backward_work_unknown"] = False
    try:
        value, graph = fixed_policy_value(
            table, gate, frozen_policy, trace, costs
        )
        if value.requires_grad:
            table.journal["backward_started"] = True
            gradient = torch.autograd.grad(value, tuple(named.values()), allow_unused=True)
        else:
            # A genuine constant STOP/fixed-noop graph has an exact zero derivative.
            gradient = (None,) * len(named)
        gradients = {
            n: torch.zeros_like(p) if g is None else g
            for (n, p), g in zip(named.items(), gradient)
        }
        if any(not bool(torch.isfinite(g).all()) for g in gradients.values()):
            raise ArithmeticError("nonfinite full joint-law/path gradient")
        table.fence.check(content=True)
        table.journal["backward_completed"] = table.journal["backward_started"]
        table.journal["gradient_complete"] = True
        return value.detach(), {n: g.detach() for n, g in gradients.items()}, graph
    except BaseException as error:
        table.journal["failed_backward_work_unknown"] = (
            table.journal["backward_started"]
            and not table.journal["backward_completed"]
        )
        table.journal["status"] = "FAILED"
        table.journal["gradient_error"] = {
            "type": type(error).__name__, "message": str(error)
        }
        raise
    finally:
        if table.journal.get("gradient_complete", False):
            table.journal["status"] = "BACKWARD_CONSUMED"
