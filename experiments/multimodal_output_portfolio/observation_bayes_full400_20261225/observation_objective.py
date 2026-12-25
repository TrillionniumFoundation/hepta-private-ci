"""Separate implicit NDU and complete external CE, on the same physical graph."""
from dataclasses import asdict, dataclass
import numpy as np
from observation_contracts import (CHILD_UNITS, ETA, PREFIX_UNITS, PRICE, QUERY_UNITS,
    ScoreSupport, TOTAL_UNITS, digest, frozen)
from observation_dependencies import driver
from observation_graph import check
from observation_terminal import terminal


def pooled(values):
    score = -ETA*np.asarray(values)
    peak = float(score.max())
    w = np.exp(score-peak)
    return -(peak+np.log(w.mean()))/ETA, w/w.sum()


@dataclass(frozen=True)
class Objective:
    graph: object
    support: ScoreSupport
    terminals: tuple
    steps: tuple
    ndu_rows: np.ndarray
    external_rows: np.ndarray
    ndu_value: float
    external_value: float
    ndu_root_weights: np.ndarray
    external_root_weights: np.ndarray
    external_event_weights: np.ndarray
    seal: str = ""


def fingerprint(objective):
    entries = [(name, getattr(objective, name)) for name in (
        "ndu_rows", "external_rows", "ndu_root_weights", "external_root_weights", "external_event_weights")]
    for event, leaf in enumerate(objective.terminals):
        entries.extend((str(event)+name, getattr(leaf, name)) for name in (
            "outputs", "image", "probabilities", "prior", "difference", "conditional", "component",
            "log_moment", "posterior", "value"))
    entries.append(("support", objective.support.missing_images))
    metadata = (objective.graph.seal, objective.support.identity, objective.support.labels,
                objective.ndu_value, objective.external_value, objective.steps)
    return digest("observation400.objective"+repr(metadata), entries)


def check_objective(objective):
    if type(objective) is not Objective or fingerprint(objective) != objective.seal:
        raise ValueError("The returned complete objective tape differs")
    for event, leaf in enumerate(objective.terminals):
        if (leaf.support is not objective.support
                or not np.array_equal(leaf.outputs, objective.graph.child_outputs[event])
                or not np.array_equal(leaf.prior, np.asarray(objective.graph.observation.posteriors[event]))):
            raise ValueError("The terminal belongs to a different generation or belief")


def evaluate(graph, support, ledger):
    check(graph)
    if type(support) is not ScoreSupport:
        raise ValueError("The target values belong only to the offline scorer")
    leaves = []
    for event in (0, 1):
        leaf = ledger.call("terminal", str(event), lambda event=event: terminal(
            graph.child_outputs[event], graph.observed,
            np.asarray(graph.observation.posteriors[event]), support))
        ledger.sink.arrays("terminal_return"+str(event), {name: getattr(leaf, name) for name in (
            "outputs", "image", "probabilities", "prior", "difference", "conditional", "component",
            "log_moment", "posterior", "value")})
        leaves.append(leaf)
    leaves = tuple(leaves)
    n = len(graph.observed)
    children = np.stack([leaf.value-CHILD_UNITS*PRICE for leaf in leaves], axis=1)
    steps, values = [], []
    for row in range(n):
        step = ledger.call("implicit", str(row), lambda row=row: driver.implicit_bernoulli(
            tuple(float(x) for x in children[row]), graph.observation.laws[row].marginal(1),
            driver.coefficients_from_features(tuple(float(x) for x in graph.parent_features[row])),
            driver.ContinuationBox(-.35, 1.)))
        ledger.sink.event("implicit_return", row=row, step=asdict(step))
        steps.append(step)
        values.append(driver.subtract_current_fee(step, (PREFIX_UNITS+QUERY_UNITS)*PRICE))
    ndu_rows = np.asarray(values)
    moments = np.stack([leaf.log_moment for leaf in leaves], axis=1)
    score = np.log(graph.observation.probabilities)+moments
    peak = score.max(axis=1)
    w = np.exp(score-peak[:, None])
    totals = w.sum(axis=1)
    external_rows = -(peak+np.log(totals))/ETA-TOTAL_UNITS*PRICE
    ndu, n_weights = pooled(ndu_rows)
    external, e_weights = pooled(external_rows)
    event_weights = w/totals[:, None]
    ledger.sink.arrays("objective_return", {"child_values_net_own_fee": children,
        "ndu_rows": ndu_rows, "external_rows": external_rows, "ndu_root_weights": n_weights,
        "external_root_weights": e_weights, "external_event_weights": event_weights,
        "terminal_log_moments": moments, "scalar_values": np.array([ndu, external])})
    if not all(np.isfinite(x).all() for x in (ndu_rows, external_rows, n_weights, e_weights, event_weights)):
        raise FloatingPointError("Nonfinite full graph objective")
    objective = Objective(graph, support, leaves, tuple(steps),
        frozen(ndu_rows, (n,), "ndu rows", 4.), frozen(external_rows, (n,), "external rows", 4.),
        float(ndu), float(external), frozen(n_weights, (n,), "ndu root weights", 1.),
        frozen(e_weights, (n,), "external root weights", 1.),
        frozen(event_weights, (n, 2), "external event weights", 1.))
    object.__setattr__(objective, "seal", fingerprint(objective))
    return objective
