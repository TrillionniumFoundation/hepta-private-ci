"""Exact finite public-cohort valuation; targets never enter the forward."""
import math
import torch

from experiments.multimodal_output_portfolio.initial_state_hcsn_20261228.model import PATHS
from .config import DIMENSION, COHORTS, WORLDS, KAPPA, STEP_FEE, NUMERIC_ATOL


def finite_value(value):
    if not bool(torch.isfinite(value).all()) or bool((value < -4).any()) or bool((value > 0).any()):
        raise ValueError("ndu_value_domain")


def flow(value, growth):
    return 4.0 * growth * value / (4.0 + (1.0 - growth) * value)


def conditional_logs(logits, path_logs):
    if len(logits) != 5 or any(tuple(x.shape) != (COHORTS, 5) for x in logits):
        raise ValueError("five_original_public_actors")
    logs = tuple(x.log_softmax(-1) for x in logits)
    paths = [logs[0][:, 0]]
    paths += [logs[0][:, a + 1] + logs[a + 1][:, 0] for a in range(4)]
    paths += [logs[0][:, a + 1] + logs[a + 1][:, b + 1] for a in range(4) for b in range(4)]
    if not torch.equal(torch.stack(paths, 1), path_logs):
        raise ValueError("same_forward_path_law")
    if not bool(torch.isfinite(path_logs).all()):
        raise ValueError("path_log_finite")
    if not torch.allclose(path_logs.exp().sum(-1), torch.ones(COHORTS, dtype=torch.float64), rtol=0, atol=1e-12):
        raise ValueError("public_path_mass")
    return logs


def children(node):
    return range(1, 5) if node == 0 else range(5 + 4 * (node - 1), 9 + 4 * (node - 1))


def recursion(terminal, logs, kappa, budget, retained, label):
    values = retained.setdefault(label + "_values", {})
    values.update({i: terminal[..., i] for i in range(5, 21)})
    actions = retained.setdefault(label + "_actions", {})
    growth = math.exp(kappa)
    for node in (4, 3, 2, 1, 0):
        budget.add("valuation_nodes", 1)
        retained["node_prefix"].append({"recursion": label, "node": node, "stage": "begin"})
        q = torch.stack([terminal[..., node]] + [flow(values[j], growth) for j in children(node)], -1)
        actions[node] = q
        probability = logs[node].exp()
        if terminal.ndim == 3:
            probability = probability[:, None, :]
        value = (probability * q).sum(-1)
        values[node] = value
        finite_value(value)
        retained["node_prefix"].append({"recursion": label, "node": node, "stage": "complete"})
    return values[0]


def jensen_diagnostics(logs, budget, retained):
    """Detached same-theta bounds; never used as an optimization surrogate."""
    row = retained["row_ndu_values"]
    cohort = retained["cohort_ndu_values"]
    growth = math.exp(KAPPA)
    low_curvature = (growth - 1.0) / (4.0 * growth * growth)
    high_curvature = growth * (growth - 1.0) / 4.0
    lower, upper, gaps, variances = {}, {}, {}, {}
    retained.update(jensen_lower=lower, jensen_upper=upper,
                    jensen_gap=gaps, jensen_child_variance=variances)
    with torch.no_grad():
        for node in range(5, 21):
            lower[node] = torch.zeros(COHORTS, dtype=torch.float64)
            upper[node] = torch.zeros(COHORTS, dtype=torch.float64)
            gaps[node] = row[node].mean(1) - cohort[node]
        for node in (4, 3, 2, 1, 0):
            budget.checkpoint()
            retained["node_prefix"].append({"recursion": "jensen_bounds", "node": node, "stage": "begin"})
            terms_low, terms_high, vars_for_children = [], [], []
            for child in children(node):
                budget.add("variance_cells", COHORTS * WORLDS)
                samples = row[child]
                variance = (samples - samples.mean(1, keepdim=True)).square().mean(1)
                vars_for_children.append(variance)
                terms_low.append(low_curvature * variance + lower[child] / growth)
                terms_high.append(high_curvature * variance + growth * upper[child])
            probabilities = logs[node].exp()[:, 1:]
            lower[node] = (probabilities * torch.stack(terms_low, -1)).sum(-1)
            upper[node] = (probabilities * torch.stack(terms_high, -1)).sum(-1)
            gaps[node] = row[node].mean(1) - cohort[node]
            variances[node] = torch.stack(vars_for_children, -1)
            if not all(bool(torch.isfinite(x).all()) for x in (lower[node], upper[node], gaps[node], variances[node])):
                raise ValueError("jensen_diagnostic_finite")
            if bool((gaps[node] + NUMERIC_ATOL < lower[node]).any()) or bool((gaps[node] - NUMERIC_ATOL > upper[node]).any()):
                raise ValueError("jensen_recursive_bound")
            retained["node_prefix"].append({"recursion": "jensen_bounds", "node": node, "stage": "complete"})
    retained["jensen_curvature"] = {"lower": low_curvature, "upper": high_curvature,
                                   "numeric_atol": NUMERIC_ATOL, "interval_certificate": False}


def assess(predictions, targets, observed, path_logs, logits, budget, retained):
    if tuple(predictions.shape) != (COHORTS, 21, 4, DIMENSION):
        raise ValueError("public_prediction_shape")
    if (tuple(targets.shape) != (WORLDS, 4, DIMENSION)
            or targets.dtype != torch.float64 or targets.requires_grad):
        raise ValueError("private_assessor_target_shape")
    if not bool(torch.isfinite(targets).all()) or bool((targets.abs() > 1).any()):
        raise ValueError("private_assessor_target_domain")
    budget.add("assessor_calls", 1)
    budget.add("assessor_squared_error_cells", COHORTS * WORLDS * 21 * 4 * DIMENSION)
    mode_errors = (predictions[:, None, :, :, :] - targets[None, :, None, :, :]).square().mean(-1)
    hidden = 1.0 - torch.nn.functional.one_hot(observed, 4).to(torch.float64)
    errors = (mode_errors * hidden[:, None, None, :]).sum(-1) / 3.0
    scaled = DIMENSION * errors
    if not bool(torch.isfinite(scaled).all()) or bool((scaled < 0).any()):
        raise ValueError("per_world_error_domain")
    loss = scaled / (1.0 + scaled)
    depths = torch.tensor([len(p) for p in PATHS], dtype=torch.float64)
    terminal = -loss - STEP_FEE * depths
    finite_value(terminal)
    cohort_terminal = terminal.mean(1)
    retained.update(targets=targets, world_modality_mse=mode_errors, world_mse=errors,
                    world_loss=loss, world_terminal=terminal, cohort_terminal=cohort_terminal)
    logs = conditional_logs(logits, path_logs)
    retained["conditional_logs"] = logs
    retained["path_probabilities"] = path_logs.exp()
    c = recursion(cohort_terminal, logs, KAPPA, budget, retained, "cohort_ndu")
    r = recursion(terminal, logs, KAPPA, budget, retained, "row_ndu")
    n = recursion(cohort_terminal, logs, 0.0, budget, retained, "cohort_rn")
    nr = recursion(terminal, logs, 0.0, budget, retained, "row_rn")
    if not torch.allclose(n, nr.mean(1), rtol=0, atol=NUMERIC_ATOL):
        raise ValueError("risk_neutral_conditioning_commutes")
    if not torch.allclose(n, (path_logs.exp() * cohort_terminal).sum(-1), rtol=0, atol=NUMERIC_ATOL):
        raise ValueError("risk_neutral_path_law")
    retained["roots"] = {"cohort_ndu": c.mean(), "cohort_risk_neutral": n.mean(),
                         "row_first_ndu": r.mean()}
    if not all(root.requires_grad for root in retained["roots"].values()):
        raise ValueError("root_graph_detached")
    jensen_diagnostics(logs, budget, retained)
    return retained


def detached(value):
    return value.detach().tolist()


def observations(retained, world_indices):
    """A cohort value is not mislabeled as a mean of additive per-world NDU."""
    result = {"world_context_indices": list(world_indices), "world_weights": [1.0 / WORLDS] * WORLDS,
        "cohort_mode_indices": list(range(COHORTS)), "cohort_weights": [1.0 / COHORTS] * COHORTS,
        "root_values": {name: float(x.detach()) for name, x in retained["roots"].items()},
        "world_modality_mse": detached(retained["world_modality_mse"]),
        "world_hidden_mse": detached(retained["world_mse"]),
        "world_bounded_loss": detached(retained["world_loss"]),
        "world_terminal": detached(retained["world_terminal"]),
        "cohort_terminal": detached(retained["cohort_terminal"]),
        "path_probabilities": detached(retained["path_probabilities"]),
        "conditional_logs": [detached(x) for x in retained["conditional_logs"]],
        "jensen_curvature": retained["jensen_curvature"],
        "population_conditional_law_identified": False, "independence_claim": False,
        "nonzero_Db_DP_Dkappa_tested": False}
    for label in ("cohort_ndu", "row_ndu", "cohort_rn", "row_rn"):
        result[label + "_node_values"] = {str(i): detached(x) for i, x in retained[label + "_values"].items()}
    for label in ("jensen_gap", "jensen_lower", "jensen_upper", "jensen_child_variance"):
        result[label] = {str(i): detached(x) for i, x in retained[label].items()}
    return result
