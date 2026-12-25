"""Fixed terminal-reward score objectives; no neural or data access at import."""
import math


def coefficients(rewards, arm, rho=2.0):
    """Return detached numeric score coefficients for exactly eight paths.

    The M arm is (W_i - mean(W))/(n-1); the loss is the SUM of c_i log q_i.
    There is no additional division by n or rho in that arm.
    """
    if len(rewards) != 8 or rho != 2.0:
        raise ValueError("the frozen four-context/two-path/rho=2 protocol is required")
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in rewards):
        raise ValueError("rewards must be bounded missing-character accuracies")
    weights = [math.exp(-rho*x) for x in rewards]
    n = len(weights)
    if arm == "ndu_self_normalized":
        total = math.fsum(weights)
        values = [(value/total-1/n)/rho for value in weights]
    elif arm == "ndu_unbiased_m":
        mean = math.fsum(weights)/n
        values = [(value-mean)/(n-1) for value in weights]
    else:
        raise ValueError("unrecognized risk-gradient arm")
    # Enforce exact zero in the mathematically constant-reward case. This is
    # an identity, not a zero-gradient repair or a parameter-dependent rule.
    if len(set(rewards)) == 1:
        values = [0.0]*n
    if abs(math.fsum(values)) > 1e-14:
        raise ValueError("centered score coefficients do not sum to zero")
    return values, weights


def missing_accuracy(damaged, output, target):
    if not (len(damaged) == len(output) == len(target)):
        raise ValueError("reward strings have unequal lengths")
    holes = [i for i, c in enumerate(damaged) if c == "_"]
    if not holes:
        raise ValueError("reward requires at least one missing character")
    return sum(output[i] == target[i] for i in holes)/len(holes)


def risk_surrogate(path_logq, rewards, arm):
    """Differentiable log normalizers remain in each full-path logq tensor."""
    import torch
    values, weights = coefficients(rewards, arm)
    scores = torch.stack(path_logq)
    coeff = torch.tensor(values, device=scores.device, dtype=scores.dtype).detach()
    return (coeff*scores).sum(), {"coefficients": values, "exponential_rewards": weights,
                                 "coefficient_sum": math.fsum(values),
                                 "all_rewards_equal": len(set(rewards)) == 1,
                                 "path_count": len(values), "context_group_count": 4}
