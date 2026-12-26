"""Actual HCSNQ001 carry; only the decoder is outside the frozen cache."""
from dataclasses import dataclass
import numpy as np
from hq_dependencies import (DELTA, FrozenChannel, Ledger, OFFSET, TICKS, bayes,
                             digest, frozen, parent_api, q)
from hq_contracts import check_anchor, check_head


@dataclass(frozen=True, eq=False)
class Cache:
    anchor: object
    mode: str
    parent: object
    observation: object
    channel_raw: object
    channel_probability: object
    child_raw: tuple
    traces: tuple
    features: tuple
    beliefs: tuple
    seal: str = ""


def fingerprint(cache):
    entries = []
    for event, (trace, feature, belief) in enumerate(zip(cache.traces, cache.features, cache.beliefs)):
        tag = str(event)
        entries += [(tag + "feature", feature), (tag + "belief", belief),
                    (tag + "parameters", trace.parameters), (tag + "inputs", trace.inputs),
                    (tag + "initial", trace.initial.flat())]
        for tick, step in enumerate(trace.steps):
            entries += [(tag + str(tick) + "state", step.state.flat())]
            entries += [(tag + str(tick) + name, getattr(step, name))
                        for name in ("observations", "drive", "target", "velocity", "events")]
    if cache.observation is not None:
        entries += [("channel_raw", cache.channel_raw), ("channel_probability", cache.channel_probability),
                    ("event_probability", cache.observation.probabilities)]
        entries += [("child_raw" + str(i), x) for i, x in enumerate(cache.child_raw)]
    return digest("head-only-cache" + cache.anchor.seal + cache.parent.seal
                  + cache.mode + repr(None if cache.observation is None else cache.observation.laws), entries)


def check_cache(cache):
    if type(cache) is not Cache:
        raise ValueError("A retained head-only physical cache is required")
    check_anchor(cache.anchor)
    parent_api.check(cache.parent)
    if cache.parent.prior_model is not cache.anchor.prior:
        raise ValueError("The cached visible prior owner differs")
    for name in cache.anchor.model:
        if not np.array_equal(cache.parent.parameters[name], cache.anchor.model[name]):
            raise ValueError("The cached physical anchor differs")
    if cache.mode == "query":
        if cache.observation.owner is not cache.parent.owner:
            raise ValueError("The observation owner differs")
        for row in range(len(cache.parent.observed)):
            for event in (0, 1):
                bayes.observed_posterior(cache.observation, event, owner=cache.parent.owner,
                    request_id=cache.parent.request_id, parent_state=cache.parent.trace.state(TICKS), row=row)
    elif cache.mode != "static" or cache.observation is not None:
        raise ValueError("The absorbing static cache cannot have an observation")
    if fingerprint(cache) != cache.seal:
        raise ValueError("A retained physical state or belief changed")


def prepare(owner, mode, observed, *, request_id, ledger):
    check_anchor(owner)
    if mode not in ("static", "query") or type(ledger) is not Ledger:
        raise ValueError("The complete branch and ledger are required before physics")
    if type(owner.channel) is not FrozenChannel:
        raise ValueError("The fixed synthetic observation channel differs")
    parent = parent_api.prepare(dict(owner.model), observed, owner.mean, owner.prior,
                                request_id=request_id, ledger=ledger)
    observation = channel_raw = channel_probability = None
    raws, traces, features, beliefs = [], [], [], []
    if mode == "static":
        traces, features, beliefs = [parent.trace], [parent.features], [parent.normalized_prior]
    else:
        # One explicit fixed-route controller call; no learned gate or old actor.
        ledger.call("fixed_controller", "query37", lambda: "fixed_query37")
        channel_raw = parent.decision_features @ owner.channel.weight + owner.channel.bias
        channel_probability = ledger.call("channel_law", "query", lambda:
                                          1/16 + (7/8) * q.sigmoid(channel_raw))
        state = parent.trace.state(TICKS)
        observation = bayes.bind(parent.owner, request_id, state, parent.prior, channel_probability)
        ledger.sink.arrays("bayes", {"channel_raw": channel_raw, "K_plus": channel_probability,
            "event_probability": observation.probabilities,
            "posterior_minus": np.asarray(observation.posteriors[0]),
            "posterior_plus": np.asarray(observation.posteriors[1])})
        for event, sign in enumerate((-1, 1)):
            beta = np.asarray(observation.posteriors[event])
            raw = owner.model["driver_raw"] + beta @ owner.model["belief_driver"] + sign * DELTA
            held = parent.encoded + OFFSET * np.tanh(raw)
            trace = ledger.segment(owner.model["body"], held, state, TICKS, "child" + str(event))
            feature = 2 * (trace.state(TICKS).boundary - q.LOW) / q.SPAN - 1
            raws.append(raw); traces.append(trace); features.append(feature); beliefs.append(beta)
    cache = Cache(owner, mode, parent, observation, channel_raw, channel_probability, tuple(raws),
                  tuple(traces), tuple(frozen(x, x.shape, "features", 1.) for x in features),
                  tuple(frozen(x, x.shape, "belief", 1.) for x in beliefs))
    object.__setattr__(cache, "seal", fingerprint(cache))
    check_cache(cache)
    return cache


@dataclass(frozen=True, eq=False)
class Generation:
    cache: Cache
    head: object
    outputs: tuple
    seal: str


def generation_digest(cache, value, outputs):
    return digest(cache.seal + value.seal, [(str(i), x) for i, x in enumerate(outputs)])


def emit(cache, value, ledger):
    check_cache(cache)
    check_head(value, cache.anchor, cache.mode)
    if type(ledger) is not Ledger:
        raise ValueError("An explicit retained computation ledger is required")
    outputs = []
    for event, feature in enumerate(cache.features):
        result = ledger.call("head", str(event), lambda feature=feature:
                             feature @ value.weight + value.bias)
        outputs.append(frozen(result, (len(feature), 42), "head outputs", 16.))
    return Generation(cache, value, tuple(outputs), generation_digest(cache, value, outputs))


def check_generation(result):
    if type(result) is not Generation:
        raise ValueError("The exact generated head snapshot is required")
    check_cache(result.cache)
    check_head(result.head, result.cache.anchor, result.cache.mode)
    if result.seal != generation_digest(result.cache, result.head, result.outputs):
        raise ValueError("The generated head or output changed")
