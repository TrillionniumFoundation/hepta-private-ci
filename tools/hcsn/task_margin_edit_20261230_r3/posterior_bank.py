"""Frozen 12-model log-state filter; expose its full joint posterior."""
import math

import numpy as np

SOURCE_CLOCK_COMMIT = "31c70c29434b8b7a9a356b827a359b0cbcb4e429"
SOURCE_CLOCK_SHA256 = "8b1412f6ad9de1c63eaf61ded07ab0e4e0d06fbb045865c326e036b47e9d49f6"
BAYES_P, BAYES_H = (.6, .75, .9), (0., .02, .1, .3)


def normalize(log_weights):
    values = np.asarray(log_weights, dtype=np.float64)
    return values-np.logaddexp.reduce(values)


def weights(log_weights):
    values = np.exp(log_weights)
    return values/values.sum()


class UnknownBayesBank:
    """Fixed off-grid HMM hypotheses, with stable internal log-odds."""
    def __init__(self):
        pairs = [(p, h) for p in BAYES_P for h in BAYES_H]
        self.p = np.array([p for p, h in pairs])
        self.h = np.array([h for p, h in pairs])
        self.log_odds = np.zeros(len(pairs))
        self.log_weights = np.full(len(pairs), -math.log(len(pairs)))
        self.component_loss = np.zeros(len(pairs))
        self.mixture_loss = 0.
        self.observations = 0

    def forecast(self):
        prior = self.log_odds.copy()
        if self.observations:
            active = self.h > 0
            h, value = self.h[active], prior[active]
            prior[active] = (np.logaddexp(np.log1p(-h)+value, np.log(h))
                             -np.logaddexp(np.log(h)+value, np.log1p(-h)))
        log_positive = -np.logaddexp(0., -prior)
        log_negative = -np.logaddexp(0., prior)
        lp = np.logaddexp(np.log(self.p)+log_positive, np.log1p(-self.p)+log_negative)
        lm = np.logaddexp(np.log1p(-self.p)+log_positive, np.log(self.p)+log_negative)
        log_mix_plus = float(np.logaddexp.reduce(self.log_weights+lp))
        log_mix_minus = float(np.logaddexp.reduce(self.log_weights+lm))
        return dict(prior_log_odds=prior, log_plus=lp, log_minus=lm,
                    mixture=math.exp(log_mix_plus), mixture_log_plus=log_mix_plus,
                    mixture_log_minus=log_mix_minus)

    def observe(self, forecast, observation):
        ll = forecast["log_plus"] if observation == 1 else forecast["log_minus"]
        self.component_loss -= ll
        self.mixture_loss -= forecast["mixture_log_plus"] if observation == 1 else forecast["mixture_log_minus"]
        self.log_weights = normalize(self.log_weights+ll)
        self.log_odds = forecast["prior_log_odds"]+observation*np.log(self.p/(1-self.p))
        self.observations += 1

    def latent_score(self):
        return float(weights(self.log_weights) @ np.tanh(self.log_odds/2))



def replay_observations(histories, counters):
    """Only observation strings enter the filter; no task/label/seed argument."""
    if len(histories) != 384 or any(not isinstance(x, str) or len(x) != 64
                                  or set(x) - {"+", "-"} for x in histories):
        raise ValueError("Exactly the fixed 384 stored binary histories required")
    saved = {key: [] for key in ("joint", "log_odds", "log_weights",
                                "component_loss", "mixture_loss", "legacy_scores")}
    for history in histories:
        bank = UnknownBayesBank()
        counters["episodes_started"] += 1
        for symbol in history:
            counters["bank_update_attempts"] += 1
            forecast = bank.forecast()
            bank.observe(forecast, 1 if symbol == "+" else -1)
            counters["bank_updates_completed"] += 1
            counters["hypothesis_updates_completed"] += 12
        # The terminal query does not advance this bank or its hazard clock.
        mass = weights(bank.log_weights)
        positive = mass*np.exp(-np.logaddexp(0., -bank.log_odds))
        negative = mass*np.exp(-np.logaddexp(0., bank.log_odds))
        joint = np.stack((positive, negative), axis=1).reshape(24)
        assert np.isfinite(joint).all() and np.all(joint > 0)
        assert abs(float(joint.sum())-1.) <= 1e-12
        saved["joint"].append(joint)
        saved["log_odds"].append(bank.log_odds.copy())
        saved["log_weights"].append(bank.log_weights.copy())
        saved["component_loss"].append(bank.component_loss.copy())
        saved["mixture_loss"].append(bank.mixture_loss)
        saved["legacy_scores"].append(bank.latent_score())
    arrays = {key: np.asarray(value, dtype="<f8") for key, value in saved.items()}
    for value in arrays.values():
        assert np.isfinite(value).all()
        value.flags.writeable = False
    return arrays
