"""Pre-draw action baselines and residual means from completed prior batches.

This removes use of current/future episodes in baseline coefficients. It does
not identify direct hardware derivatives, certify a complete physical law, or
restore cross-request causal reward terms omitted by an episodic estimator.
"""

from dataclasses import dataclass
import hashlib
import json
import math


def _finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


@dataclass(frozen=True)
class FrozenResidualBaseline:
    update: int
    expected_episodes: int
    prior_updates: int
    prior_episodes: int
    mean: float
    strength: float
    history_sha256: str

    def receipt(self):
        return {"schema": "hepta.v3.predictable-residual-baseline", "update": self.update,
                "expected_episodes": self.expected_episodes, "prior_updates": self.prior_updates,
                "prior_episodes": self.prior_episodes, "mean": self.mean, "strength": self.strength,
                "history_sha256": self.history_sha256,
                "information_scope": "completed_prior_batches_only; frozen_before_current_requests"}


class HistoricalResidualBaseline:
    """Create one immutable snapshot, then atomically commit the entire batch."""

    def __init__(self, *, strength=1.):
        if not _finite_number(strength):
            raise ValueError("Proxy strength must be one fixed finite number")
        self._strength = float(strength)
        self.updates, self.episodes, self.total = 0, 0, 0.
        self._active = None

    @property
    def strength(self):
        return self._strength

    def state(self):
        return {"schema": "hepta.v3.completed-residual-history", "completed_updates": self.updates,
                "completed_episodes": self.episodes, "residual_sum": self.total,
                "mean": self.total / self.episodes if self.episodes else 0., "strength": self.strength}

    def begin_update(self, update, expected_episodes):
        if (type(update) is not int or update != self.updates or self._active is not None
                or type(expected_episodes) is not int or expected_episodes < 1):
            raise ValueError("Begin the next complete update exactly once, before its requests")
        identity = hashlib.sha256(json.dumps(self.state(), sort_keys=True, allow_nan=False).encode()).hexdigest()
        self._active = FrozenResidualBaseline(update, expected_episodes, self.updates, self.episodes,
            self.total / self.episodes if self.episodes else 0., self.strength, identity)
        return self._active

    def commit(self, snapshot, residual_values):
        values = tuple(residual_values)
        if (not isinstance(snapshot, FrozenResidualBaseline) or snapshot is not self._active or snapshot.update != self.updates
                or len(values) != snapshot.expected_episodes
                or any(not _finite_number(value) for value in values)):
            raise ValueError("Commit exactly the retained full population as detached finite residuals")
        updated = math.fsum((self.total, *values))
        if not math.isfinite(updated):
            raise ValueError("Historical residual sum overflow; no silent clipping")
        self.total = updated
        self.episodes += len(values)
        self.updates += 1
        self._active = None
        return self.state()


def conditional_predictable_hybrid_cv_loss(episodes, targets, snapshot, *, baseline_log_bound=12.):
    """Use only detached pre-action critics and the pre-batch residual mean.

    Returns (loss, statistics, detached_residual_values). The caller may commit
    those residuals only after the complete update, so no current-batch value
    influences another current action/emission baseline. A correctly modeled
    conditional score law is still required for the zero-mean subtraction.
    """
    import torch
    from .hybrid_cv_v3 import conditional_hybrid_cv_loss, _proxy
    from .learning_v3 import _baseline, _scalar

    if (not isinstance(snapshot, FrozenResidualBaseline) or not _finite_number(snapshot.mean)
            or not _finite_number(snapshot.strength) or len(episodes) != snapshot.expected_episodes
            or snapshot.prior_updates != snapshot.update or snapshot.prior_episodes < 0):
        raise ValueError("A finite pre-batch snapshot must cover the entire admitted population")
    base, statistics = conditional_hybrid_cv_loss(episodes, targets, strength=snapshot.strength,
        action_baseline="zero", emission_baseline="zero", baseline_log_bound=baseline_log_bound,
        independent_episodes=False)
    reference = _scalar(episodes[0].log_probability, "Joint score")
    corrections, residual_values, action_coefficients = [], [], []
    clipped = 0
    with torch.no_grad():
        full = torch.expm1(-2 * reference.new_tensor([episode.net_return for episode in episodes])) / 2
        proxy_values, conditional_values = [], []
        for episode, target in zip(episodes, targets, strict=True):
            if episode.emission_draw is None:
                proxy_values.append(reference.new_zeros(())); conditional_values.append(reference.new_zeros(()))
            else:
                proxy, conditional = _proxy(episode, target)
                proxy_values.append(proxy); conditional_values.append(conditional)
        residual = full - snapshot.strength * torch.stack(proxy_values)
        if not bool(torch.isfinite(residual).all()):
            raise ValueError("Every retained failure and proxy residual must be finite")
        residual_values = [float(value) for value in residual]
    for index, episode in enumerate(episodes):
        correction = reference * 0
        for term in episode.score_terms:
            if term.kind == "action":
                value, clipped_here = _baseline(term.prior_log_moment, term.prefix_cost, 2., baseline_log_bound)
                clipped += clipped_here
                correction = correction + value.detach() * term.log_probability
                coefficient = residual[index] + snapshot.strength * conditional_values[index] - value
                action_coefficients.append(float(coefficient.detach()))
            elif term.kind == "emission":
                correction = correction + reference.new_tensor(snapshot.mean).detach() * term.log_probability
        corrections.append(correction)
    loss = base - torch.stack(corrections).mean()
    statistics.update({"action_baseline": "pure_pre_draw_critic_without_batch_LOO",
        "emission_baseline": "frozen_completed_prior_batches_residual_mean",
        "baseline_protocol": "predictable_history", "same_batch_or_future_baseline_used": False,
        "historical_baseline": snapshot.receipt(), "current_residual_population_count": len(residual_values),
        "current_residual_population_mean_for_next_update_only": math.fsum(residual_values) / len(residual_values),
        "baseline_only_clipped": clipped,
        "emission_residual_coefficient_mean_square": math.fsum((r - snapshot.mean)**2 for r in residual_values) / len(residual_values),
        "action_coefficient_mean_square": math.fsum(c * c for c in action_coefficients) / max(1, len(action_coefficients)),
        "current_batch_episode_independence_required_for_baseline_subtraction": False,
        "conditional_score_mean_zero_required": True,
        "complete_cross_request_causal_credit_restored": False,
        "complete_physical_objective_gradient_certified": False})
    return loss, statistics, residual_values


def bernoulli_future_baseline_example(probability, kappa=1., historical_baseline=7.):
    """Exact four-atom score expectations; coefficients are moment losses.

    A1,A2 are independent Bernoulli(p). H1=A1, H2=kappa*A1+A2.
    For logit parameter theta, Si=Ai-p. Each nonnegative Hi can be realized as
    the gamma2 moment loss of Ri=-log(1+2Hi)/2. Both same-batch LOO subtraction
    bias and the distinct omitted cross-request credit are reported explicitly.
    """
    if (not _finite_number(probability) or not 0 < probability < 1
            or not _finite_number(kappa) or kappa < 0 or not _finite_number(historical_baseline)):
        raise ValueError("Use an interior Bernoulli law and finite nonnegative coupling")
    p = probability
    values = {key: [] for key in ("future_baseline_times_current_score", "historical_baseline_times_score",
                                  "episodic_own_score", "complete_joint_score", "same_batch_LOO_score")}
    for a1 in (0, 1):
        for a2 in (0, 1):
            mass = (p if a1 else 1 - p) * (p if a2 else 1 - p)
            s1, s2 = a1 - p, a2 - p
            h1, h2 = a1, kappa * a1 + a2
            values["future_baseline_times_current_score"].append(mass * h2 * s1)
            values["historical_baseline_times_score"].append(mass * historical_baseline * (s1 + s2) / 2)
            values["episodic_own_score"].append(mass * (h1 * s1 + h2 * s2) / 2)
            values["complete_joint_score"].append(mass * (h1 + h2) * (s1 + s2) / 2)
            values["same_batch_LOO_score"].append(mass * ((h1 - h2) * s1 + (h2 - h1) * s2) / 2)
    result = {name: math.fsum(value) for name, value in values.items()}
    result.update({"analytic_full_objective_logit_derivative": (1 + kappa / 2) * p * (1 - p),
                   "missing_cross_request_credit": kappa * p * (1 - p) / 2,
                   "additional_LOO_baseline_bias": -kappa * p * (1 - p) / 2,
                   "independent_action_seeds_suffice_for_cost_independence": False})
    return result
