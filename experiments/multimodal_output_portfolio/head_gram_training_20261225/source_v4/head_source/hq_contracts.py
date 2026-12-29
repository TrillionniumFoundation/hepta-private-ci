"""Frozen 847-word anchor and separate, owner-bound 378-word heads."""
from dataclasses import dataclass
import numpy as np
from hq_dependencies import (FrozenChannel, FrozenPrior, SHAPES, digest, frozen, parameters)

KINDS = ("baseline", "static", "query")
HEAD_SHAPES = {"weight": (8, 42), "bias": (42,)}
PROFILE = "hepta.full400.head-only.query37.static19.v1"


@dataclass(frozen=True, eq=False)
class Anchor:
    model: object
    mean: np.ndarray
    prior: FrozenPrior
    channel: FrozenChannel
    seal: str


def anchor_digest(model, mean, prior, channel):
    return digest(PROFILE + prior.identity + channel.identity,
                  [*model.items(), ("mean", mean), ("prior_w", prior.weight),
                   ("prior_b", prior.bias), ("channel_w", channel.weight), ("channel_b", channel.bias)])


def anchor(values, mean, prior, channel):
    model = parameters(values)
    mean = frozen(mean, (64,), "normalizer", 1.)
    if type(prior) is not FrozenPrior or type(channel) is not FrozenChannel:
        raise ValueError("The fixed visible prior and observation channel are required")
    if np.any(np.abs(model["head_w"]) > 1.) or np.any(np.abs(model["head_b"]) > 2.):
        raise ValueError("The immutable anchor head exceeds the terminal box")
    if sum(value.size for value in model.values()) != 847:
        raise ValueError("The anchor layout must contain exactly 847 F64 words")
    return Anchor(model, mean, prior, channel, anchor_digest(model, mean, prior, channel))


def check_anchor(value):
    if (type(value) is not Anchor or anchor_digest(value.model, value.mean,
            value.prior, value.channel) != value.seal):
        raise ValueError("The exact immutable anchor changed")


@dataclass(frozen=True, eq=False)
class Head:
    anchor: Anchor
    kind: str
    weight: np.ndarray
    bias: np.ndarray
    seal: str


def head(owner, kind, weight, bias):
    check_anchor(owner)
    if kind not in KINDS:
        raise ValueError("The declared head family differs")
    weight = frozen(weight, (8, 42), "head weight", 1.)
    bias = frozen(bias, (42,), "head bias", 2.)
    if kind == "baseline" and (weight.tobytes() != owner.model["head_w"].tobytes()
                               or bias.tobytes() != owner.model["head_b"].tobytes()):
        raise ValueError("BareBaseline19 cannot be trained or substituted")
    seal = digest(PROFILE + owner.seal + kind, (("weight", weight), ("bias", bias)))
    return Head(owner, kind, weight, bias, seal)


def initial_head(owner, kind):
    return head(owner, kind, owner.model["head_w"], owner.model["head_b"])


def check_head(value, owner, mode):
    check_anchor(owner)
    if (type(value) is not Head or value.anchor is not owner
            or mode not in ("static", "query")
            or value.kind not in (("baseline", "static") if mode == "static" else ("query",))
            or value.seal != digest(PROFILE + owner.seal + value.kind,
                                    (("weight", value.weight), ("bias", value.bias)))):
        raise ValueError("The head is not bound to this anchor and physical branch")


def arrays(value):
    return {"weight": value.weight, "bias": value.bias}


def shifted(value, direction, scale):
    if value.kind == "baseline":
        raise ValueError("The feasibility anchor is never an optimizer variable")
    return head(value.anchor, value.kind, value.weight + scale * direction["weight"],
                value.bias + scale * direction["bias"])


def projected(value, direction, step):
    if value.kind == "baseline":
        raise ValueError("The feasibility anchor cannot be projected")
    return head(value.anchor, value.kind,
                np.clip(value.weight + step * direction["weight"], -1., 1.),
                np.clip(value.bias + step * direction["bias"], -2., 2.))
