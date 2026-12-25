"""Three actual full400 states; generation has no target values or realized Y."""
from dataclasses import dataclass
import numpy as np
import observation_bayes as bayes
from observation_contracts import (CAP, DELTA, FrozenChannel, FrozenPrior, MISSING, OFFSET,
    PREFIX_UNITS, PROFILE, TICKS, digest, frozen, observed_input, parameters)
from observation_dependencies import q
from observation_ledger import Ledger
from observation_terminal import softmax


@dataclass(frozen=True)
class Graph:
    owner: object
    request_id: str
    parameters: object
    observed: np.ndarray
    mean: np.ndarray
    prior_model: FrozenPrior
    channel_model: FrozenChannel
    encoder_raw: np.ndarray
    encoded: np.ndarray
    prior_raw: np.ndarray
    prior: np.ndarray
    initial: object
    parent_trace: object
    parent_features: np.ndarray
    query_features: np.ndarray
    channel_raw: np.ndarray
    channel_probability: np.ndarray
    observation: bayes.ObservationTape
    child_raw: tuple
    child_traces: tuple
    child_features: tuple
    child_outputs: tuple
    seal: str = ""
    profile: str = PROFILE


def readout(state):
    return 2*(state.boundary-q.LOW)/q.SPAN-1


def fingerprint(graph):
    entries = list(graph.parameters.items())
    entries += [(name, getattr(graph, name)) for name in (
        "observed", "mean", "encoder_raw", "encoded", "prior_raw", "prior", "parent_features",
        "query_features", "channel_raw", "channel_probability")]
    entries += [("prior_w", graph.prior_model.weight), ("prior_b", graph.prior_model.bias),
                ("channel_w", graph.channel_model.weight), ("channel_b", graph.channel_model.bias)]
    for index, trace in enumerate((graph.parent_trace, *graph.child_traces)):
        entries += [(str(index)+"_parameters", trace.parameters), (str(index)+"_inputs", trace.inputs),
                    (str(index)+"_initial", trace.initial.flat())]
        for tick, step in enumerate(trace.steps):
            tag = str(index)+":"+str(tick)+":"
            entries += [(tag+"state", step.state.flat())]
            entries += [(tag+name, getattr(step, name)) for name in ("observations", "drive", "target", "velocity", "events")]
    entries += [("initial", graph.initial.flat()), ("event_probability", graph.observation.probabilities),
                ("tape_prior", graph.observation.prior), ("tape_channel", graph.observation.channel_plus)]
    for event in (0, 1):
        entries += [("child_raw"+str(event), graph.child_raw[event]),
                    ("child_features"+str(event), graph.child_features[event]),
                    ("child_outputs"+str(event), graph.child_outputs[event]),
                    ("posterior"+str(event), np.asarray(graph.observation.posteriors[event]))]
    metadata = (graph.request_id, graph.prior_model.identity, graph.channel_model.identity,
                graph.observation.profile, graph.observation.parent_digest, graph.observation.laws)
    return digest(PROFILE+repr(metadata), entries)


def check(graph):
    if type(graph) is not Graph or graph.profile != PROFILE or fingerprint(graph) != graph.seal:
        raise ValueError("The exact retained immutable generation graph differs")
    if graph.observation.owner is not graph.owner or graph.observation.request_id != graph.request_id:
        raise ValueError("The observation belongs to a different request owner")
    if (not np.array_equal(graph.observation.prior, graph.prior)
            or not np.array_equal(graph.observation.channel_plus, graph.channel_probability)):
        raise ValueError("The retained observation was computed from different inputs")
    parent = graph.parent_trace.state(TICKS)
    for row in range(len(graph.observed)):
        for event in (0, 1):
            bayes.observed_posterior(graph.observation, event, owner=graph.owner,
                request_id=graph.request_id, parent_state=parent, row=row)


def generate(values, observed, mean, prior_model, channel_model, *, request_id, ledger):
    # Complete static admission precedes initialization and every q.step.
    p, observed = parameters(values), observed_input(observed)
    mean = frozen(mean, (64,), "visible normalizer", 1.)
    if np.any(mean < 0) or np.any(mean[MISSING] != 0):
        raise ValueError("The normalizer may contain only observed input coordinates")
    if type(prior_model) is not FrozenPrior or type(channel_model) is not FrozenChannel or type(ledger) is not Ledger:
        raise ValueError("Frozen public prior/channel models and an explicit computation ledger are required")
    if not isinstance(request_id, str) or not request_id or len(request_id) > 64:
        raise ValueError("Invalid request identity")
    if np.any(np.abs(p["head_w"]) > 1.) or np.any(np.abs(p["head_b"]) > 2.):
        raise ValueError("Head range must guarantee the declared terminal logit domain")
    owner, n = object(), len(observed)
    raw = ledger.call("encoder", "root", lambda: (observed-mean) @ p["encoder_w"]+p["encoder_b"])
    encoded = np.tanh(raw)
    prior_raw = observed @ prior_model.weight+prior_model.bias
    prior = ledger.call("prior_law", "root", lambda: softmax(prior_raw))
    initial = ledger.call("initial_state", "root", lambda: q.initial_state(p["body"], encoded, p["adapter"]))
    ledger.sink.arrays("initial_return", {"state": initial.flat(), "encoder_raw": raw, "encoded": encoded,
        "prior": prior, "prior_raw": prior_raw})
    parent_trace = ledger.segment(p["body"], encoded, initial, TICKS, "parent")
    parent = parent_trace.state(TICKS)
    features = readout(parent)
    # The last two entries are public clock and PRE-QUERY remaining budget.
    context = np.broadcast_to([.5, (CAP-PREFIX_UNITS)/CAP], (n, 2))
    query = np.concatenate((features, encoded, context), axis=1)
    channel_raw = query @ channel_model.weight+channel_model.bias
    k = ledger.call("channel_law", "query", lambda: 1/16+(7/8)*q.sigmoid(channel_raw))
    observation = bayes.bind(owner, request_id, parent, prior, k)
    ledger.sink.arrays("query_return", {"query_features": query, "channel_raw": channel_raw,
        "K_plus_given_target": k, "event_probability": observation.probabilities,
        "posterior_minus": np.asarray(observation.posteriors[0]),
        "posterior_plus": np.asarray(observation.posteriors[1])})
    raw_children, traces, child_features, outputs = [], [], [], []
    for event, sign in enumerate((-1, 1)):
        beta = np.asarray(observation.posteriors[event], dtype=np.float64)
        driver_raw = p["driver_raw"]+beta @ p["belief_driver"]+sign*DELTA
        held = encoded+OFFSET*np.tanh(driver_raw)
        trace = ledger.segment(p["body"], held, parent, TICKS, "child"+str(event))
        feature = readout(trace.state(TICKS))
        output = ledger.call("head", "child"+str(event), lambda: feature @ p["head_w"]+p["head_b"])
        ledger.sink.arrays("head_return"+str(event), {"outputs": output, "features": feature,
            "driver_raw": driver_raw, "belief": beta})
        raw_children.append(driver_raw); traces.append(trace); child_features.append(feature); outputs.append(output)
    graph = Graph(owner, request_id, p, observed, mean, prior_model, channel_model, raw, encoded,
        prior_raw, prior, initial, parent_trace, features, query, channel_raw, k, observation,
        tuple(raw_children), tuple(traces), tuple(child_features), tuple(outputs))
    object.__setattr__(graph, "seal", fingerprint(graph))
    check(graph)
    return graph
