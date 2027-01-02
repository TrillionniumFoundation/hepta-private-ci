"""Observation-only composition. Adaptive weights are state, not model parameters.

No predictor accepts a family, sequence length, latent label, true p/h or seed.
"""
import hashlib
import copy
import math
from pathlib import Path

import numpy as np

from ..leased_stem_20261230.model import Stem, affine_coefficients

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT.parent/"evidence_cell_20261230/results"
ARTIFACT_COMMIT = "7df9370e0c632f2ddf4288cd02ab5cccf7231c2b"
ARTIFACT_SHA256 = {
    "fast": "2a6eb28a552bd271ba29e3ef900fb633ddc42a9fa2ccd104740c776025f66187",
    "slow": "7ddbc98a68bbb62259c8e8c4e1810e382b0ef2b9505729e82855ed96b580d316",
}
BETA, DELTA = 4., .01
BAYES_P, BAYES_H = (.6, .75, .9), (0., .02, .1, .3)


def normalize(log_weights):
    values = np.asarray(log_weights, dtype=np.float64)
    return values-np.logaddexp.reduce(values)


def weights(log_weights):
    values = np.exp(log_weights)
    return values/values.sum()


def probability(margin):
    """Authored bounded score map, not a claim of calibration."""
    z = BETA*float(margin)
    logistic = 1/(1+math.exp(-z)) if z >= 0 else math.exp(z)/(1+math.exp(z))
    return DELTA+(1-2*DELTA)*logistic


def log_likelihood(probabilities, observation):
    p = np.asarray(probabilities, dtype=np.float64)
    return np.log(p) if observation == 1 else np.log1p(-p)


def margin(output):
    if not (np.array_equal(output[8:10], output[12:14])
            and np.array_equal(output[8:10], output[20:22])):
        raise AssertionError("the copied readout pairs must agree")
    return float(output[9]-output[8])


def load_cells(directory=ARTIFACTS):
    result = {}
    for name, expected in ARTIFACT_SHA256.items():
        raw = (Path(directory)/("evidence_"+name+".npz")).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("published weight artifact changed: "+name)
        result[name] = Stem.loads(raw)
    return result


class ExpertGate:
    def __init__(self):
        self.log_weights = np.full(3, -math.log(3.))
        self.expert_loss = np.zeros(3)
        self.mixture_loss = 0.

    def forecast(self, margins):
        p = np.array([probability(margins[0]), probability(margins[1]), .5])
        w = weights(self.log_weights)
        return dict(experts=p, weights=w, mixture=float(w @ p))

    def observe(self, forecast, observation):
        likelihood = log_likelihood(forecast["experts"], observation)
        self.expert_loss -= likelihood
        self.mixture_loss -= float(log_likelihood(forecast["mixture"], observation))
        self.log_weights = normalize(self.log_weights+likelihood)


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


class ClockOrgan:
    def __init__(self, artifact_directory=ARTIFACTS):
        self.cells = load_cells(artifact_directory)
        self.states = {name: cell.initial() for name, cell in self.cells.items()}
        self.margins = np.zeros(2)
        self.ewma = np.zeros(2)
        self.decays = np.array([affine_coefficients(np.zeros(4),
            cell.core["blocks.0.time.bias"].astype(np.float64), cell.config.dt_min,
            cell.config.dt_max)["db"][0] for cell in self.cells.values()])
        self.hcsn_gate, self.ewma_gate = ExpertGate(), ExpertGate()
        self.bayes = UnknownBayesBank()
        self.last, self.total, self.observations, self.forward_calls = 0., 0., 0, 0
        self.pending, self.closed = None, False

    def predict(self):
        if self.pending is not None or self.closed:
            raise ValueError("exactly one forecast must precede each observation")
        h, e, b = self.hcsn_gate.forecast(self.margins), self.ewma_gate.forecast(self.ewma), self.bayes.forecast()
        probabilities = dict(hcsn_fast=float(h["experts"][0]), hcsn_slow=float(h["experts"][1]),
            uniform=.5, hcsn_mix=h["mixture"], hcsn_equal=float(np.mean(h["experts"])),
            ewma_fast=float(e["experts"][0]), ewma_slow=float(e["experts"][1]),
            ewma_mix=e["mixture"], ewma_equal=float(np.mean(e["experts"])),
            unknown_bayes=b["mixture"], last=probability(self.last),
            majority=probability(self.total/self.observations if self.observations else 0.))
        if not all(0 < p < 1 and np.isfinite(p) for p in probabilities.values()):
            raise ValueError("finite interior forecast probabilities required")
        self.pending = dict(hcsn=h, ewma=e, bayes=b, probabilities=probabilities)
        return dict(index=self.observations, probabilities=dict(probabilities),
                    hcsn_weights_before=h["weights"].tolist(), ewma_weights_before=e["weights"].tolist(),
                    hcsn_margins_before=self.margins.tolist(), ewma_scalars_before=self.ewma.tolist(),
                    core_ids_before={name: state.core_id for name, state in self.states.items()},
                    core_cursors_before={name: state.cursor for name, state in self.states.items()})

    def observe(self, inputs):
        if self.pending is None or self.closed:
            raise ValueError("predict() must commit a forecast before observe()")
        if np.iscomplexobj(inputs):
            raise ValueError("real observations required")
        x = np.asarray(inputs, dtype=np.float64)
        if x.shape != (32,) or not np.isfinite(x).all() or np.max(abs(x)) > 1 or x[0] not in (-1., 1.):
            raise ValueError("an observed numeric32 event with binary first coordinate is required")
        observation, record = int(x[0]), self.pending
        next_states, next_margins = {}, []
        for name, cell in self.cells.items():
            output, state, features = cell.step(x, self.states[name], elapsed=1.)
            self.forward_calls += 1
            next_states[name], next_margins = state, next_margins+[margin(output)]
        next_hcsn, next_ewma, next_bayes = (copy.deepcopy(self.hcsn_gate),
                                           copy.deepcopy(self.ewma_gate), copy.deepcopy(self.bayes))
        next_hcsn.observe(record["hcsn"], observation)
        next_ewma.observe(record["ewma"], observation)
        next_bayes.observe(record["bayes"], observation)
        response = dict(observation=observation,
                    losses={name: -float(log_likelihood(p, observation)) for name, p in record["probabilities"].items()},
                    hcsn_weights_after=weights(next_hcsn.log_weights).tolist(),
                    ewma_weights_after=weights(next_ewma.log_weights).tolist(),
                    core_cursors_after={name: state.cursor for name, state in next_states.items()})
        proposal = dict(states=next_states, margins=np.asarray(next_margins),
            hcsn_gate=next_hcsn, ewma_gate=next_ewma, bayes=next_bayes,
            ewma=self.decays*self.ewma+(1-self.decays)*observation,
            last=float(observation), total=self.total+observation,
            observations=self.observations+1, pending=None)
        self.__dict__.update(proposal)  # One semantic commit after all proposal computations.
        return response

    def terminal_query(self):
        if self.pending is not None or self.closed:
            raise ValueError("terminal query requires an open organ with no pending observation")
        old_h, old_e, old_b = (self.hcsn_gate.log_weights.copy(), self.ewma_gate.log_weights.copy(),
                               self.bayes.log_weights.copy())
        next_states, next_margins = {}, []
        for name, cell in self.cells.items():
            output, state, features = cell.step(np.zeros(32), self.states[name], elapsed=1.)
            self.forward_calls += 1
            next_states[name], next_margins = state, next_margins+[margin(output)]
        query_margins = np.asarray(next_margins)
        query_ewma = self.decays*self.ewma
        wh, we = weights(old_h), weights(old_e)
        scores = dict(hcsn_fast=float(query_margins[0]), hcsn_slow=float(query_margins[1]), uniform=0.,
            hcsn_mix=float(wh[:2] @ query_margins), hcsn_equal=float(np.sum(query_margins)/3),
            ewma_fast=float(query_ewma[0]), ewma_slow=float(query_ewma[1]),
            ewma_mix=float(we[:2] @ query_ewma), ewma_equal=float(np.sum(query_ewma)/3),
            unknown_bayes=self.bayes.latent_score(), last=self.last, majority=self.total)
        unchanged = (np.array_equal(old_h, self.hcsn_gate.log_weights)
            and np.array_equal(old_e, self.ewma_gate.log_weights)
            and np.array_equal(old_b, self.bayes.log_weights))
        response = dict(scores=scores, gate_weights_unchanged_by_query=unchanged,
            hcsn_weights=wh.tolist(), ewma_weights=we.tolist(), bayes_weights=weights(old_b).tolist(),
            bayes_log_odds=self.bayes.log_odds.tolist(),
            core_ids={name: state.core_id for name, state in next_states.items()},
            core_cursors={name: state.cursor for name, state in next_states.items()},
            physical_times={name: state.physical_time for name, state in next_states.items()},
            complete_core_states={name: dict(core_id=state.core_id, cursor=state.cursor,
                physical_time=state.physical_time, boundary=state.boundary.tolist(), ready=state.ready.tolist(),
                memory=state.memory.tolist(), receipt=state.receipt, receipt_cursor=state.receipt_cursor)
                for name, state in next_states.items()},
            online_state=dict(hcsn_log_weights=old_h.tolist(), ewma_log_weights=old_e.tolist(),
                bayes_log_weights=old_b.tolist(), bayes_log_odds=self.bayes.log_odds.tolist(),
                bayes_hypothesis_p=self.bayes.p.tolist(), bayes_hypothesis_h=self.bayes.h.tolist(),
                bayes_observations=self.bayes.observations, hcsn_margins=query_margins.tolist(),
                ewma_scalars=query_ewma.tolist(), last=self.last, observation_sum=self.total,
                observations=self.observations, closed=True, pending=False),
            hcsn_expert_losses=self.hcsn_gate.expert_loss.tolist(),
            ewma_expert_losses=self.ewma_gate.expert_loss.tolist(),
            bayes_component_losses=self.bayes.component_loss.tolist(),
            hcsn_internal_mixture_loss=self.hcsn_gate.mixture_loss,
            ewma_internal_mixture_loss=self.ewma_gate.mixture_loss,
            bayes_internal_mixture_loss=self.bayes.mixture_loss, actual_forward_calls=self.forward_calls)
        self.__dict__.update(states=next_states, margins=query_margins, ewma=query_ewma, closed=True)
        return response
