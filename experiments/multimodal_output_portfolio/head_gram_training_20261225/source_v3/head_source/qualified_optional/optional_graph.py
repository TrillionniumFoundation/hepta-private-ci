"""Complete counterfactual tree: one prefix, one paid gate, three real heads."""
from dataclasses import dataclass
import numpy as np
from optional_dependencies import (DELTA, FrozenChannel, Ledger, OFFSET, TICKS, bayes,
    digest, frozen, original_graph, q)
import optional_parent as parent_api


def gate_parameters(values):
    if type(values) is not dict or set(values) != {"gate_w", "gate_b"}:
        raise ValueError("Exactly the two independent gate parameter blocks are required")
    return {"gate_w": frozen(values["gate_w"], (15,), "gate weight", 2.),
            "gate_b": frozen(values["gate_b"], (1,), "gate bias", 2.)}


def gate_forward(features, gate):
    raw = features @ gate["gate_w"]+gate["gate_b"][0]
    return raw, q.sigmoid(raw)


@dataclass(frozen=True)
class OptionalGraph:
    parent: parent_api.Parent
    query: original_graph.Graph
    gate: dict
    gate_raw: np.ndarray
    query_probability: np.ndarray
    stop_outputs: np.ndarray
    seal: str = ""


def fingerprint(graph):
    return digest(parent_api.PROFILE+graph.parent.seal+graph.query.seal,
        [*graph.gate.items(), ("gate_raw", graph.gate_raw),
         ("query_probability", graph.query_probability), ("stop_outputs", graph.stop_outputs)])


def check(graph):
    if type(graph) is not OptionalGraph:
        raise ValueError("The exact optional graph is required")
    parent_api.check(graph.parent)
    original_graph.check(graph.query)
    if (graph.query.owner is not graph.parent.owner
            or graph.query.parent_trace is not graph.parent.trace
            or graph.query.initial is not graph.parent.initial
            or graph.query.parameters is not graph.parent.parameters
            or fingerprint(graph) != graph.seal):
        raise ValueError("The gate and query do not share the exact retained parent")
    normalized = np.array([[float(sum(atoms)) for atoms in law.masses]
                          for law in graph.query.observation.laws])
    if not np.array_equal(normalized, graph.parent.normalized_prior):
        raise ValueError("Stop and query use different represented normalized priors")


def query_children(parent, channel_model, ledger):
    parent_api.check(parent)
    if type(channel_model) is not FrozenChannel or type(ledger) is not Ledger:
        raise ValueError("Frozen channel and explicit query ledger required")
    p, state = parent.parameters, parent.trace.state(TICKS)
    channel_raw = parent.decision_features @ channel_model.weight+channel_model.bias
    k = ledger.call("channel_law", "query", lambda: 1/16+(7/8)*q.sigmoid(channel_raw))
    observation = bayes.bind(parent.owner, parent.request_id, state, parent.prior, k)
    ledger.sink.arrays("query_return", {"channel_raw": channel_raw, "K_plus": k,
        "event_probability": observation.probabilities,
        "posterior_minus": np.asarray(observation.posteriors[0]),
        "posterior_plus": np.asarray(observation.posteriors[1])})
    raw_children, traces, features, outputs = [], [], [], []
    for event, sign in enumerate((-1, 1)):
        beta = np.asarray(observation.posteriors[event])
        raw = p["driver_raw"]+beta @ p["belief_driver"]+sign*DELTA
        held = parent.encoded+OFFSET*np.tanh(raw)
        trace = ledger.segment(p["body"], held, state, TICKS, "child"+str(event))
        feature = original_graph.readout(trace.state(TICKS))
        output = ledger.call("head", "child"+str(event),
                             lambda: feature @ p["head_w"]+p["head_b"])
        raw_children.append(raw); traces.append(trace); features.append(feature); outputs.append(output)
    graph = original_graph.Graph(parent.owner, parent.request_id, p, parent.observed, parent.mean,
        parent.prior_model, channel_model, parent.encoder_raw, parent.encoded, parent.prior_raw,
        parent.prior, parent.initial, parent.trace, parent.features, parent.decision_features,
        channel_raw, k, observation, tuple(raw_children), tuple(traces), tuple(features), tuple(outputs))
    object.__setattr__(graph, "seal", original_graph.fingerprint(graph))
    original_graph.check(graph)
    return graph


def generate(values, gate_values, observed, mean, prior_model, channel_model, *, request_id, ledger):
    # Gate/channel admission must precede even prefix initialization.
    gate = gate_parameters(gate_values)
    if type(channel_model) is not FrozenChannel or type(ledger) is not Ledger:
        raise ValueError("Frozen channel and explicit computation ledger required")
    parent = parent_api.prepare(values, observed, mean, prior_model, request_id=request_id, ledger=ledger)
    # Gate gets only the historical root15. It executes before any channel/child.
    raw, probability = ledger.call("gate", "parent", lambda: gate_forward(parent.decision_features, gate))
    if not np.isfinite(probability).all() or np.any((probability <= 0) | (probability >= 1)):
        raise FloatingPointError("The finite gate must represent both actions without clipping")
    stop = parent_api.stop_head(parent, ledger)
    query = query_children(parent, channel_model, ledger)
    result = OptionalGraph(parent, query, gate, frozen(raw, raw.shape, "gate logits", 32.),
        frozen(probability, probability.shape, "gate probability", 1.),
        frozen(stop, stop.shape, "stop logits", 16.))
    object.__setattr__(result, "seal", fingerprint(result))
    check(result)
    return result

