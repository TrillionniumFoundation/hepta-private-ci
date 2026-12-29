"""Paired-example objective, not an estimated physical conditional outcome law.

Hidden targets enter only the terminal assessor. Actual actor logits come from
the original retained forward; its law-changing derivative is not detached.
"""
import math
import torch

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import PATHS
from .config import DIMENSION, KAPPA, STEP_FEE


def bounded_loss(errors):
    scaled = DIMENSION * errors
    if not bool(torch.isfinite(scaled).all()) or bool((scaled < 0).any()):
        raise ValueError("feature_error_domain")
    return scaled / (1.0 + scaled)


def flow(value, growth):
    return 4.0 * growth * value / (4.0 + (1.0 - growth) * value)


def finite_terminal(value):
    if not bool(torch.isfinite(value).all()) or bool((value < -4).any()) or bool((value > 0).any()):
        raise ValueError("ndu_domain")


def conditional_logs(logits, original_paths):
    if len(logits) != 5:
        raise ValueError("actor_count")
    logs = tuple(value.log_softmax(-1) for value in logits)
    rebuilt = [logs[0][:, 0]]
    rebuilt += [logs[0][:, m + 1] + logs[m + 1][:, 0] for m in range(4)]
    rebuilt += [logs[0][:, m + 1] + logs[m + 1][:, n + 1] for m in range(4) for n in range(4)]
    if not torch.equal(torch.stack(rebuilt, dim=1), original_paths):
        raise ValueError("same_forward_path_law_binding")
    if not torch.allclose(original_paths.exp().sum(-1), torch.ones_like(original_paths[:, 0]), rtol=0, atol=1e-12):
        raise ValueError("path_mass")
    return logs


def recursion(terminal, logs, kappa, budget, retained, label, greedy=False):
    values = retained.setdefault(label + "_values", {})
    values.update({i: terminal[:, i] for i in range(5, 21)})
    q_rows = retained.setdefault(label + "_action_values", {})
    growth = math.exp(kappa)
    for i in (4, 3, 2, 1, 0):
        budget.checkpoint()
        retained["node_prefix"].append({"recursion": label, "node": i, "stage": "begin"})
        children = range(1, 5) if i == 0 else range(5 + 4 * (i - 1), 9 + 4 * (i - 1))
        q = torch.stack([terminal[:, i]] + [flow(values[j], growth) for j in children], -1)
        q_rows[i] = q
        value = (q.gather(1, logs[i].argmax(-1, keepdim=True)).squeeze(1) if greedy
                 else (logs[i].exp() * q).sum(-1))
        values[i] = value
        finite_terminal(value)
        retained["node_prefix"].append({"recursion": label, "node": i, "stage": "complete"})
    return values[0]


def assess(errors, original_paths, logits, arm, budget, retained):
    loss = bounded_loss(errors)
    retained["loss"] = loss
    if arm == "direct_supervised":
        terminal = -loss
        retained["terminal"] = terminal
        finite_terminal(terminal)
        retained.update({"root": terminal.mean(), "loss": loss, "terminal": terminal,
                "ndu": terminal, "risk_neutral": terminal, "greedy": terminal,
                "flat_flow": terminal, "fixed_paths": terminal[:, None],
                "path_probabilities": torch.ones_like(terminal[:, None]), "logs": ()})
        return retained
    if tuple(errors.shape[1:]) != (21,):
        raise ValueError("twenty_one_paths")
    steps = torch.tensor([len(path) for path in PATHS], dtype=errors.dtype, device=errors.device)
    terminal = -loss - STEP_FEE * steps
    retained["terminal"] = terminal
    finite_terminal(terminal)
    logs = conditional_logs(logits, original_paths)
    ndu = recursion(terminal, logs, KAPPA, budget, retained, "ndu")
    rn = recursion(terminal, logs, 0.0, budget, retained, "risk_neutral")
    greedy = recursion(terminal, logs, KAPPA, budget, retained, "greedy", greedy=True)
    probabilities = original_paths.exp()
    if not torch.allclose(rn, (probabilities * terminal).sum(-1), rtol=0, atol=2e-12):
        raise ValueError("risk_neutral_tree_path_consistency")
    fixed = torch.stack([flow(terminal[:, i], math.exp(KAPPA * len(path)))
                         for i, path in enumerate(PATHS)], 1)
    root = {"ndu_policy": ndu.mean(), "risk_neutral_policy": rn.mean(),
            "fixed_mu_supervised": terminal.mean()}[arm]
    retained.update({"root": root, "loss": loss, "terminal": terminal,
            "ndu": ndu, "risk_neutral": rn, "greedy": greedy,
            "flat_flow": (probabilities * fixed).sum(-1), "fixed_paths": fixed,
            "path_probabilities": probabilities, "logs": logs})
    return retained


def rows(result, errors, modality_errors, request_rows):
    """Detached observations, never a replacement tape or deployable value oracle."""
    probabilities = result["path_probabilities"].detach()
    e, loss = errors.detach(), result["loss"].detach()
    if e.ndim == 1:
        e, loss, modality_errors = e[:, None], loss[:, None], modality_errors[:, None, :]
    paths = PATHS if probabilities.shape[1] == 21 else ((),)
    output = []
    for i, (context, observed) in enumerate(request_rows):
        mean_error = float((probabilities[i] * e[i]).sum())
        refines = [sum(float(probabilities[i, j]) * path.count(m) for j, path in enumerate(paths)) for m in range(4)]
        per_mode = [None if m == observed else float((probabilities[i] * modality_errors[i, :, m]).sum()) for m in range(4)]
        output.append({"context": context.index, "split": context.split,
            "observed_mode": observed, "public_root": context.public_roots[observed],
            "ndu_policy": float(result["ndu"][i].detach()),
            "risk_neutral_policy": float(result["risk_neutral"][i].detach()),
            "greedy_actor_ndu": float(result["greedy"][i].detach()),
            "leafwise_flow_mean": float(result["flat_flow"][i].detach()),
            "policy_hidden_mse": mean_error, "policy_hidden_sse_mean": DIMENSION * mean_error,
            "policy_bounded_loss": float((probabilities[i] * loss[i]).sum()),
            "per_hidden_modality_mse": per_mode,
            "per_hidden_modality_sse": [None if x is None else DIMENSION * x for x in per_mode],
            "stop_depth_probabilities": [sum(float(probabilities[i, j]) for j, path in enumerate(paths) if len(path) == k) for k in range(3)],
            "expected_refinements_by_modality": refines,
            "expected_refinements": sum(refines), "expected_fee": STEP_FEE * sum(refines),
            "fixed_path_values": result["fixed_paths"][i].detach().tolist(),
            "path_probabilities": probabilities[i].tolist(),
            "path_hidden_mse": e[i].tolist(), "path_bounded_loss": loss[i].tolist(),
            "path_modality_mse": modality_errors[i].detach().tolist()})
    return output
