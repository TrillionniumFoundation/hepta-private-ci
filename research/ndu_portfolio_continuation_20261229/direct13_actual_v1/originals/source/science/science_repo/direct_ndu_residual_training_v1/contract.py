"""Bounded fixed-feature inputs for binary64 NDU diagnostics; no model calls."""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
import math
import time
import numpy as np

RADIUS = 0.25
RHO, LAMBDA, BETA = 0.02, 0.005, 0.1


@dataclass(frozen=True)
class Modality:
    modality_id: str
    label_ids: tuple
    context_ids: tuple
    features: np.ndarray
    baseline_mass: np.ndarray


@dataclass(frozen=True)
class JointLeaf:
    contexts: tuple
    outcomes: tuple


@dataclass(frozen=True)
class Chance:
    children: tuple
    probabilities: tuple


@dataclass(frozen=True)
class Problem:
    task_id: str
    law_id: str
    utility_id: str
    model_ids: tuple
    modalities: tuple
    eta: tuple
    nodes: tuple
    fees: tuple
    epsilon: Fraction = Fraction(1, 16)
    root_edit_rate: Fraction = Fraction(0)


@dataclass(frozen=True)
class Prepared:
    signature: str
    problem: Problem
    features: tuple
    log_baselines: tuple
    eta: tuple
    laws: tuple
    fees: tuple
    epsilon: float
    root_edit_rate: float
    shapes: tuple


class DomainViolation(ValueError):
    pass


class BudgetStop(RuntimeError):
    pass


class Deadline(TimeoutError):
    pass


class Work:
    def __init__(self, max_evaluations, deadline_ns):
        if type(max_evaluations) is not int or not 0 <= max_evaluations <= 512:
            raise ValueError("evaluation cap must be an integer in [0,512]")
        now = time.monotonic_ns()
        if type(deadline_ns) is not int or deadline_ns - now > 120_000_000_000:
            raise ValueError("explicit monotonic deadline at most 120 seconds ahead required")
        self.limit, self.deadline_ns = max_evaluations, deadline_ns
        self.attempts = self.completed = self.inverse_steps = self.logit_macs = 0
        self.expired = False

    def check(self):
        if self.expired or time.monotonic_ns() >= self.deadline_ns:
            self.expired = True
            raise Deadline("persistent direct NDU deadline")

    def enter(self):
        self.check()
        if self.attempts >= self.limit:
            raise BudgetStop("direct NDU evaluation budget exhausted")
        self.attempts += 1

    def record(self):
        return dict(attempts=self.attempts, completed=self.completed,
                    inverse_steps=self.inverse_steps, logit_macs=self.logit_macs,
                    limit=self.limit, expired=self.expired,
                    numeric_semantics="BINARY64_DIAGNOSTIC",
                    model_calls=0, full_stem_gradients=0)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def axis(values, low, high):
    require(type(values) is tuple and low <= len(values) <= high, "bounded tuple axis required")
    require(all(type(x) is str and 0 < len(x) <= 64 and x.isascii() for x in values)
            and len(set(values)) == len(values), "distinct bounded ASCII identities required")


def ratio(x):
    require(type(x) is Fraction and abs(x.numerator).bit_length() <= 32
            and x.denominator.bit_length() <= 32, "exact <=32-bit Fraction required")
    return x


def array(x, shape):
    require(type(x) is np.ndarray and x.dtype == np.dtype("float64")
            and x.shape == shape, "exact float64 ndarray with declared shape required")
    require(bool(np.isfinite(x).all()), "nonfinite array")
    return x.copy(order="C")


def prepare(problem):
    require(type(problem) is Problem, "exact Problem required")
    axis((problem.task_id,), 1, 1); axis((problem.law_id,), 1, 1)
    axis((problem.utility_id,), 1, 1); axis(problem.model_ids, 1, 4)
    k = len(problem.model_ids)
    require(type(problem.modalities) is tuple and 1 <= len(problem.modalities) <= 4,
            "one to four modalities required")
    axis(tuple(m.modality_id for m in problem.modalities if type(m) is Modality), 1, 4)
    require(all(type(m) is Modality for m in problem.modalities), "exact Modality required")
    m_count = len(problem.modalities)
    require(type(problem.eta) is tuple and len(problem.eta) == m_count, "complete utility axis")
    require(all(0 <= ratio(x) <= 1 for x in problem.eta)
            and sum(problem.eta, Fraction(0)) <= 1, "nonnegative fixed utilities with sum<=1")
    require(0 < ratio(problem.epsilon) <= Fraction(1, k), "positive feasible simplex floor")
    require(0 <= ratio(problem.root_edit_rate) <= Fraction(1, 2), "root edit rate in [0,1/2]")
    features, log_baselines, shapes, array_pins = [], [], [], []
    for mod in problem.modalities:
        axis(mod.label_ids, 2, 256); axis(mod.context_ids, 1, 8)
        require(type(mod.features) is np.ndarray and mod.features.ndim == 3,
                "features need model/context/feature axes")
        d, c, labels = mod.features.shape[2], len(mod.context_ids), len(mod.label_ids)
        require(1 <= d <= 33, "feature width in [1,33]")
        phi = array(mod.features, (k, c, d))
        mass = array(mod.baseline_mass, (k, c, labels))
        require(bool((np.abs(phi) <= 1e6).all()), "bounded feature entries required")
        require(bool(((mass >= 0) & (mass <= 1)).all())
                and bool((mass.sum(axis=2) > 0).all()), "nonempty nonnegative baseline rows")
        phi /= np.maximum(1.0, np.linalg.norm(phi, axis=2, keepdims=True))
        baseline = (15.0 / 16.0) * (mass / mass.sum(axis=2, keepdims=True)) + 1.0 / (16 * labels)
        logs = np.log(baseline)
        phi.setflags(write=False); logs.setflags(write=False)
        features.append(phi); log_baselines.append(logs); shapes.append((k, labels, d))
        array_pins.append(dict(features=hashlib.sha256(phi.tobytes()).hexdigest(),
                               log_baseline=hashlib.sha256(logs.tobytes()).hexdigest()))
    require(type(problem.nodes) is tuple and 1 <= len(problem.nodes) <= 257, "bounded DAG")
    require(type(problem.fees) is tuple and len(problem.fees) == len(problem.nodes),
            "complete fee axis")
    laws, node_records, edges = [], [], 0
    for i, node in enumerate(problem.nodes):
        fee = ratio(problem.fees[i])
        require(0 <= fee <= Fraction(1, 64), "base node fee in [0,1/64]")
        if type(node) is JointLeaf:
            require(fee == 0, "leaf fees require an explicit internal charging node")
            require(type(node.contexts) is tuple and type(node.outcomes) is tuple
                    and len(node.contexts) == len(node.outcomes) == m_count, "complete paired leaf")
            for mod, context, outcome in zip(problem.modalities, node.contexts, node.outcomes):
                require(type(context) is int and type(outcome) is int
                        and 0 <= context < len(mod.context_ids)
                        and 0 <= outcome < len(mod.label_ids), "paired index outside declared axes")
            laws.append(None)
            node_records.append(["leaf", node.contexts, node.outcomes])
        elif type(node) is Chance:
            require(type(node.children) is tuple and 1 <= len(node.children) <= 256
                    and all(type(j) is int and 0 <= j < i for j in node.children)
                    and len(set(node.children)) == len(node.children), "ordered distinct child axis")
            edges += len(node.children); require(edges <= 512, "edge cap")
            require(type(node.probabilities) is tuple and len(node.probabilities) == len(node.children)
                    and all(0 <= ratio(p) <= 1 for p in node.probabilities)
                    and sum(node.probabilities, Fraction(0)) == 1, "complete exact conditional law")
            laws.append(tuple(float(p) for p in node.probabilities))
            node_records.append(["chance", node.children, [str(p) for p in node.probabilities]])
        else:
            raise TypeError("exact JointLeaf or Chance required")
    require(type(problem.nodes[-1]) is Chance, "explicit root charging node required")
    seen, pending = set(), [len(problem.nodes) - 1]
    while pending:
        i = pending.pop()
        if i not in seen:
            seen.add(i)
            if type(problem.nodes[i]) is Chance:
                pending.extend(problem.nodes[i].children)
    require(len(seen) == len(problem.nodes), "all nodes including zero-mass edges must be reachable")
    identity = dict(task=problem.task_id, law=problem.law_id, utility=problem.utility_id,
        models=problem.model_ids,
        modalities=[(m.modality_id, m.label_ids, m.context_ids) for m in problem.modalities],
        arrays=array_pins, shapes=shapes, eta=[str(x) for x in problem.eta],
        nodes=node_records, fees=[str(x) for x in problem.fees],
        epsilon=str(problem.epsilon), edit_rate=str(problem.root_edit_rate),
        profile=[RHO, LAMBDA, BETA, RADIUS])
    signature = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    return Prepared(signature, problem, tuple(features), tuple(log_baselines),
        tuple(float(x) for x in problem.eta), tuple(laws), tuple(float(x) for x in problem.fees),
        float(problem.epsilon), float(problem.root_edit_rate), tuple(shapes))
