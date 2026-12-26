"""Explicit root policy-lottery NDU and a separate complete external CE."""
from dataclasses import dataclass
import numpy as np
from optional_dependencies import ETA, Ledger, PRICE, ScoreSupport, digest, frozen, terminal
import observation_objective as original_objective
import optional_graph as generation

MODES = ("static_stop19", "charged_stop20", "fixed_query37", "gate")


def mix(rows, probabilities):
    score = np.full(rows.shape, -np.inf)
    positive = probabilities > 0
    score[positive] = np.log(probabilities[positive])-ETA*rows[positive]
    peak = float(score.max())
    weights = np.exp(score-peak)
    total = weights.sum()
    return -(peak+np.log(total/len(rows)))/ETA, weights/total


@dataclass(frozen=True)
class PolicyValue:
    mode: str
    ndu_value: float
    external_value: float
    ndu_action_weights: np.ndarray
    external_action_weights: np.ndarray
    external_atom_weights: np.ndarray


@dataclass(frozen=True)
class Evaluation:
    graph: generation.OptionalGraph
    support: ScoreSupport
    stop: object
    query: original_objective.Objective
    values: tuple
    seal: str = ""

    def policy(self, mode):
        if mode not in MODES:
            raise ValueError("Unknown optional-query policy contract")
        return self.values[MODES.index(mode)]


def fingerprint(evaluation):
    entries = [(name, getattr(evaluation.stop, name)) for name in ("outputs", "image", "probabilities",
        "prior", "difference", "conditional", "component", "log_moment", "posterior", "value")]
    entries.append(("support", evaluation.support.missing_images))
    scalars = []
    for value in evaluation.values:
        scalars.append((value.mode, value.ndu_value, value.external_value))
        entries += [(value.mode+name, getattr(value, name)) for name in (
            "ndu_action_weights", "external_action_weights", "external_atom_weights")]
    return digest("optional400.objective"+evaluation.graph.seal+evaluation.query.seal
                  +repr((scalars, evaluation.support.identity, evaluation.support.labels)), entries)


def check(evaluation, graph):
    generation.check(graph)
    if (type(evaluation) is not Evaluation or evaluation.graph is not graph
            or evaluation.query.graph is not graph.query
            or evaluation.query.support is not evaluation.support
            or evaluation.stop.support is not evaluation.support
            or not np.array_equal(evaluation.stop.outputs, graph.stop_outputs)
            or not np.array_equal(evaluation.stop.prior, graph.parent.normalized_prior)
            or fingerprint(evaluation) != evaluation.seal):
        raise ValueError("The complete optional objective belongs to a different owner or graph")
    original_objective.check_objective(evaluation.query)


def evaluate(graph, support, ledger):
    generation.check(graph)
    if type(support) is not ScoreSupport or type(ledger) is not Ledger:
        raise ValueError("The offline scorer and explicit computation ledger are required")
    stop = ledger.call("terminal", "stop", lambda: terminal.terminal(graph.stop_outputs,
        graph.parent.observed, graph.parent.normalized_prior, support))
    query = original_objective.evaluate(graph.query, support, ledger)
    values = []
    n = len(graph.parent.observed)
    for mode in MODES:
        probability = np.zeros((n, 2))
        if mode == "gate":
            probability[:, 1] = graph.query_probability
            probability[:, 0] = 1-graph.query_probability
        elif mode == "fixed_query37":
            probability[:, 1] = 1
        else:
            probability[:, 0] = 1
        units = 19 if mode == "static_stop19" else 20
        stop_value = stop.value-units*PRICE
        ndu, ndu_weights = mix(np.stack((stop_value, query.ndu_rows), axis=1), probability)
        external, external_weights = mix(np.stack((stop_value, query.external_rows), axis=1), probability)
        atoms = np.column_stack((external_weights[:, 0],
            external_weights[:, 1, None]*query.external_event_weights))
        value = PolicyValue(mode, float(ndu), float(external),
            frozen(ndu_weights, (n, 2), "NDU action weights", 1.),
            frozen(external_weights, (n, 2), "external action weights", 1.),
            frozen(atoms, (n, 3), "external complete branch weights", 1.))
        ledger.sink.arrays("policy_"+mode, {"probabilities": probability,
            "ndu_action_weights": ndu_weights, "external_action_weights": external_weights,
            "external_atom_weights": atoms, "values": np.array([ndu, external])})
        values.append(value)
    result = Evaluation(graph, support, stop, query, tuple(values))
    object.__setattr__(result, "seal", fingerprint(result))
    check(result, graph)
    return result


def complete_atoms(evaluation):
    """Data-only complete policy/observation/target/token law, not sampled output."""
    check(evaluation, evaluation.graph)
    graph, rows = evaluation.graph, []
    for row in range(len(graph.parent.observed)):
        probability = graph.query_probability[row]
        for branch, leaf in enumerate((evaluation.stop, *evaluation.query.terminals)):
            branch_mass = (1-probability if branch == 0 else
                probability*graph.query.observation.probabilities[row, branch-1])
            work = 20 if branch == 0 else 37
            for target in range(3):
                image_quality = 1-np.mean(leaf.difference[row, target]**2)
                for token in range(10):
                    mass = branch_mass*leaf.prior[row, target]*leaf.probabilities[row, token]
                    reward = .5*(token == leaf.labels[target])+.5*image_quality-work*PRICE
                    rows.append((row, branch, target, token, mass, work, reward))
    return np.asarray(rows, dtype=np.float64)

