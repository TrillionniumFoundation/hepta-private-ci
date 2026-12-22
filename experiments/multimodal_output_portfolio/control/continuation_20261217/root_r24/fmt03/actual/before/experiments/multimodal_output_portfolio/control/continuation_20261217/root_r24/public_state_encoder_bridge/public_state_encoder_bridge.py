"""New, opt-in public-state and embedding-credit bridge.

No frozen J1/J2/J4/R1/R2/R3 module is patched. Module identity and the original
source/data closure must be verified by the outer caller before these APIs run.
A cached-embedding cotangent is not a foundation-encoder parameter gradient.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import math
import re
import struct

SCHEMA = "hepta.public-state-embedding-credit.v1"
SOURCE_BINDINGS = (
    ("model", "281650ab9c84f747bf87d44b771c5837e12ae51b"),
    ("codec", "1e6ede5207f0a41ab642e5d551460e025e1b5f97"),
    ("joint", "7df2baa1e8daac7fb930845b40462c78b96fcb2e"),
    ("allocation", "b3bc4f487cf3256f1013ea254d7a89b55850b57c"),
    ("R3", "27a83e4f1de683f6315143cc554983ebfd31b722"),
    ("historical_encoder", "07ba1c6ca18c173835879fe355edb44ce5f7bd21"),
)
MAX_PUBLIC_PAYLOAD = 32768


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def finite_words(raw, count, bound=None):
    need(type(raw) is bytes and len(raw) == 4 * count, "whole F32LE state words")
    values = struct.unpack("<%df" % count, raw)
    need(all(math.isfinite(v) for v in values), "finite public state words")
    if bound is not None:
        need(all(abs(v) <= bound for v in values), "bounded public state words")
    return values


def rational_pair(value):
    need(type(value) is tuple and len(value) == 2 and
         all(type(v) is int for v in value) and value[1] > 0,
         "exact integer rational pair")
    fraction = Fraction(*value)
    need((fraction.numerator, fraction.denominator) == value,
         "canonical reduced rational pair")
    return fraction


@dataclass(frozen=True)
class PlantBinding:
    checkpoint_sha256: str
    encoder_public_cache_sha256: str
    runtime_profile_sha256: str
    source_closure_sha256: str
    family: str
    beta: tuple
    price_scale: tuple

    def __post_init__(self):
        need(all(type(v) is str and re.fullmatch(r"[0-9a-f]{64}", v)
                 for v in (self.checkpoint_sha256, self.encoder_public_cache_sha256,
                           self.runtime_profile_sha256, self.source_closure_sha256)),
             "complete checkpoint, public-only cache, runtime and full source-closure identity")
        need(self.family in ("adaptive_vertex", "simultaneous_dyadic16"),
             "registered allocation family")
        need(0 <= rational_pair(self.beta) <= 1 and
             rational_pair(self.price_scale) >= 0, "declared nonnegative control context")

    def key(self):
        return (SCHEMA, SOURCE_BINDINGS, self.checkpoint_sha256,
                self.encoder_public_cache_sha256, self.runtime_profile_sha256,
                self.source_closure_sha256, self.family, self.beta, self.price_scale)


def binding_from_public_actors(core, model, actors, runtime_profile_sha256,
                               source_closure_sha256, family, beta, price_scale, check):
    """Hash only public actor inputs; never hash a target-bearing bank manifest."""
    need(type(actors) is tuple and len(actors) == 8 and not model.static,
         "complete public TRAIN8 actor collection")
    rows = []
    for actor in actors:
        check()
        need(set(actor) == {"inputs", "embedding", "mask"},
             "only the three original public actor fields")
        _unit_tensor(core.torch, actor["embedding"])
        raw = tuple(actor["inputs"])
        mask = core.original.tensor_words(actor["mask"])
        need(len(raw) == 4 and all(type(v) is bytes and len(v) <= MAX_PUBLIC_PAYLOAD for v in raw)
             and finite_words(mask, 4) == (1.0, 1.0, 1.0, 1.0),
             "bounded complete public inputs and mask")
        rows.append(raw + (core.original.tensor_words(actor["embedding"]), mask))
    digest = hashlib.sha256()
    digest.update((SCHEMA + "/public-cache-only\0").encode("ascii"))
    for name, sha in SOURCE_BINDINGS:
        digest.update((name + ":" + sha + "\n").encode("ascii"))
    for row in sorted(rows):
        for value in row:
            check()
            digest.update(len(value).to_bytes(8, "big"))
            digest.update(value)
    check()
    checkpoint, _ = model.checkpoint()
    check()
    beta, price_scale = Fraction(beta), Fraction(price_scale)
    return PlantBinding(
        core.codec.digest(checkpoint), digest.hexdigest(), runtime_profile_sha256,
        source_closure_sha256, family,
        (beta.numerator, beta.denominator),
        (price_scale.numerator, price_scale.denominator),
    )


@dataclass(frozen=True)
class PublicState:
    binding: PlantBinding
    root: tuple
    history: tuple
    remaining: int
    latent_words: bytes
    feedback_words: bytes
    mask_words: bytes
    current_payloads: tuple

    def __post_init__(self):
        need(type(self.binding) is PlantBinding and type(self.remaining) is int and
             self.remaining in (1, 2), "fixed two-decision public state")
        need(type(self.root) is tuple and len(self.root) == 6 and
             all(type(v) is bytes for v in self.root), "literal six-part public root")
        need(type(self.current_payloads) is tuple and len(self.current_payloads) == 4 and
             all(type(v) is bytes and len(v) <= MAX_PUBLIC_PAYLOAD
                 for v in self.current_payloads + self.root[2:]), "four bounded literal payloads")
        need(type(self.history) is tuple and
             len(self.history) == (6 if self.remaining == 2 else 11) and
             self.history[:6] == self.root, "complete bounded public history")
        finite_words(self.root[0], 16, 1)
        finite_words(self.latent_words, 16, 1)
        finite_words(self.feedback_words, 16, 1)
        need(self.mask_words == self.root[1] and
             finite_words(self.mask_words, 4) == (1.0, 1.0, 1.0, 1.0),
             "original completed-four mask")
        if self.remaining == 2:
            need(self.latent_words == self.root[0] and
                 self.current_payloads == self.root[2:], "root state retains original bytes")
        else:
            tag = self.history[6]
            need((type(tag) is int and tag in range(4)) or
                 (type(tag) is bytes and len(tag) <= 64), "public allocation tag only")
            need(self.current_payloads == self.history[-4:],
                 "current emitted bytes are part of the public history")

    def key(self):
        # Keep literal bytes: never replace a state by its 16-dimensional latent.
        # No private innovation, target, packet index or scorer field enters here.
        return (self.binding.key(), self.root, self.history, self.remaining,
                self.latent_words, self.feedback_words, self.mask_words,
                self.current_payloads)


def public_states_from_tree(core, tree, binding, check):
    """Read actual live producer output; invoke its existing full validator."""
    need(type(binding) is PlantBinding and tree["family"] == binding.family and
         core.frac(tree["beta"]) == rational_pair(binding.beta),
         "same actual producer family and residual gate")
    check()
    core.validate_tree(tree, binding.family, check)
    root = tuple(tree["root_key"])
    result = []
    for index, remaining in enumerate((2, 1, 1)):
        check()
        leaf = tree["leaves"][(0, 1, 4)[index]]
        raw = tuple(tree["payloads"][j]["raw"] for j in leaf["payload_ids"])
        history = root if index == 0 else tuple(tree["branches"][index - 1]["key"])
        node, control = tree["nodes"][index], tree["controls"][index]
        need(node["remaining_refines"] == remaining and
             control["remaining"] == remaining and
             control["input_state_f32_hex"] == node["state_f32_hex"],
             "same actual public latent and budget")
        state = PublicState(
            binding, root, history, remaining,
            bytes.fromhex(node["state_f32_hex"]),
            bytes.fromhex(control["feedback_f32_hex"]), root[1], raw,
        )
        result.append(state)
    check()
    return tuple(result)


def _unit_tensor(torch, unit):
    need(torch.is_tensor(unit) and unit.dtype == torch.float32 and
         unit.device.type == "cpu" and tuple(unit.shape) == (4, 768) and
         bool(torch.isfinite(unit).all()), "complete finite CPU F32 4x768 embedding")


def parameter_vjp_from_unit_graph(torch, original, unit_graph, expected_unit_words,
                                  cotangent, parameters, check):
    """A graph-to-parameter primitive; provider authentication belongs outside.

    It rejects a disconnected cache leaf. Nonleaf status alone is not proof of
    encoder origin: an actual fresh, source-qualified encoder tape is required
    before the caller may report this as a foundation-encoder VJP.
    """
    need(not torch.is_inference_mode_enabled(), "inference mode has no encoder tape")
    _unit_tensor(torch, unit_graph)
    _unit_tensor(torch, cotangent)
    need(unit_graph.requires_grad and not unit_graph.is_leaf and
         unit_graph.grad_fn is not None, "fresh differentiable unit graph required")
    need(type(expected_unit_words) is bytes and len(expected_unit_words) == 12288 and
         original.tensor_words(unit_graph) == expected_unit_words,
         "fresh forward must match the declared expansion embedding")
    need(type(parameters) is tuple and parameters and
         len({id(p) for p in parameters}) == len(parameters) and
         all(torch.is_tensor(p) and p.is_leaf and p.requires_grad and
             p.device.type == "cpu" and p.dtype == torch.float32 and p.grad is None
             for p in parameters), "explicit unique trainable parameter leaves")
    check()
    gradients = torch.autograd.grad(
        unit_graph, parameters, grad_outputs=cotangent.detach(),
        create_graph=False, retain_graph=False, allow_unused=False,
    )
    check()
    need(len(gradients) == len(parameters) and
         all(g is not None and tuple(g.shape) == tuple(p.shape) and
             bool(torch.isfinite(g).all()) and p.grad is None
             for g, p in zip(gradients, parameters)),
         "all selected parameters connected and finite; no accumulated grad mutation")
    return tuple(g.detach() for g in gradients)


def r3_cached_embedding_credit_train8(core, model, packets, expansion_bundle,
                                     family, check):
    """Differentiate the unchanged R3 shadow loss to its cached input boundary.

    This is a separate diagnostic, not a registered R3 probe/optimizer call.
    Its leaf-mass, allocation, alias and codec-feedback derivatives stay frozen,
    exactly as in r3_proxy_context. It returns no foundation-encoder gradients.
    """
    torch, original = core.torch, core.original
    need(not torch.is_inference_mode_enabled(), "explicit differentiable diagnostic context")
    scale = core.F(1)
    _, point, point_counts = core.r3_read_point(
        expansion_bundle, core.R3_EXPANSION_SHA256, family, core.R3_BETA,
        scale, False, check,
    )
    items = expansion_bundle["items"]
    need(len(packets) == len(items) == 8 and
         tuple(x["video_id"] for x in items) == core.joint.TRAIN_IDS and
         family in core.interface.FAMILIES and
         all(core.frac(x["beta"]) == core.R3_BETA for x in items),
         "complete same TRAIN8 positive-gate R3 expansion")
    need(len({x["nodes"][0]["public_history_sha256"] for x in items}) == 8,
         "only the frozen distinct-root regime; no per-member proxy for a mixed root")
    parameters = tuple(model.parameters())
    need(parameters and all(p.grad is None for p in parameters),
         "fresh model without preexisting accumulated gradients")
    flags = tuple(p.requires_grad for p in parameters)
    before, layout = model.checkpoint()
    need(core.codec.digest(before) == core.R3_EXPANSION_SHA256,
         "same actual frozen expansion checkpoint, not merely matching actor states")
    stage = core.joint.COUNTER_STAGE
    counters, rows, values_by_arm = {}, [], {arm: [] for arm in core.joint.ARMS}
    core.joint.COUNTER_STAGE = "proxy"
    try:
        with torch.enable_grad():
            for packet, item in zip(packets, items):
                check()
                actor = packet["actor"]
                need(set(actor) == {"inputs", "embedding", "mask"},
                     "strict original target-free actor packet")
                _unit_tensor(torch, actor["embedding"])
                need(not actor["embedding"].requires_grad and actor["embedding"].grad_fn is None,
                     "frozen cache input; this endpoint does not consume an encoder tape")
                original_unit = original.tensor_words(actor["embedding"])
                embedding = actor["embedding"].detach().clone().requires_grad_(True)
                new_actor = dict(actor)
                new_actor["embedding"] = embedding
                new_packet = dict(packet)
                new_packet["actor"] = new_actor
                objectives, margins, record = core.r3_proxy_context(
                    model, new_packet, item, family, scale, check, counters,
                )
                credit = {}
                for index, arm in enumerate(core.joint.ARMS):
                    core.joint.bump(counters, "backward")
                    gradient, = torch.autograd.grad(
                        objectives[arm] / 8, (embedding,),
                        retain_graph=index + 1 < len(core.joint.ARMS),
                        create_graph=False, allow_unused=False,
                    )
                    _unit_tensor(torch, gradient)
                    credit[arm] = original.tensor_words(gradient)
                    values_by_arm[arm].append(float(objectives[arm].detach()))
                    check()
                need(original.tensor_words(actor["embedding"]) == original_unit and
                     embedding.grad is None, "original cache unchanged; no accumulated leaf gradient")
                rows.append({
                    "public_root_sha256": item["nodes"][0]["public_history_sha256"],
                    "unit_words": original_unit,
                    "cotangent_words": credit,
                    "root_weight": (1, 8),
                    "proxy_record": record,
                })
                del objectives, margins, embedding, new_actor, new_packet
        after, after_layout = model.checkpoint()
        need(after == before and after_layout == layout and
             tuple(p.requires_grad for p in parameters) == flags and
             all(p.grad is None for p in parameters), "all shared model weights and flags unchanged")
        need(counters == {
            "initial": 8, "policy": 24, "pre_flow": 24, "post_flow": 16,
            "head": 144, "decode": 24, "backward": 16,
        }, "one unchanged R3 proxy forward and two input VJPs per root")
        check()
        return {
            "schema": SCHEMA, "rows": rows, "calls": counters,
            "checkpoint_sha256": core.codec.digest(before),
            "point_eligible": point["eligible"],
            "point_restoration_counts": point_counts,
            "expansion_is_not_an_accepted_update": True,
            "mean_proxy_objectives": {a: math.fsum(v) / 8 for a, v in values_by_arm.items()},
            "cached_embedding_VJP_calls": 16,
            "new_foundation_encoder_forwards": 0,
            "foundation_encoder_parameter_VJP_calls": 0,
            "optimizer_steps": 0,
            "scope": "R3 integer-anchored shadow; actual masses/history/allocation/feedback held fixed",
            "complete_actual_objective_gradient_claimed": False,
            "frozen_study_modified": False,
        }
    finally:
        core.joint.COUNTER_STAGE = stage
