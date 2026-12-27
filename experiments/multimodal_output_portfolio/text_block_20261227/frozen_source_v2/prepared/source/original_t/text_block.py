"""Shared N=1 text residual; no targets, rewards, labels or Tree arguments.

This new profile is a source candidate. It does not change a legacy head owner,
Tree, tariff or target-release gate. The forward expression uses scalar F64
multiply/add operations, not a BLAS/FMA equivalence assumption. Its pullback
differentiates the real affine expression, not IEEE rounding or hard argmax.
"""
from dataclasses import dataclass
import math
import re
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_learned_composed as composed
import natural400_media as media
from natural400_common import checked, owned, seal, finite_all

PROFILE = "natural400.actual-state.shared-text-block.v1"
SLOTS, CLASSES, FEATURES = 4, 94, 16
PARAMETER_WORDS = 6392
PARAMETER_BOX = 4.0
POLICY = "first_min4_original_missing_byte_offsets"


def _sha(value):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError("Complete source/owner identity")
    return value


@dataclass(frozen=True)
class BlockOwner:
    base_owner_identity: str
    source_manifest_sha256: str
    weight: np.ndarray
    bias: np.ndarray
    beta: float
    identity: str

    def arrays(self):
        return (("weight", self.weight), ("bias", self.bias))

    def validate(self):
        _sha(self.base_owner_identity); _sha(self.source_manifest_sha256)
        checked(self.weight, (SLOTS, CLASSES, FEATURES), "shared T weight")
        checked(self.bias, (SLOTS, CLASSES), "shared T bias")
        if (type(self.beta) is not float or not math.isfinite(self.beta)
                or not 0 < self.beta <= 1):
            raise ValueError("One positive fixed beta in (0,1], not a trained fee")
        if np.any(np.abs(self.weight) > PARAMETER_BOX) or np.any(np.abs(self.bias) > PARAMETER_BOX):
            raise ValueError("Explicit shared residual parameter box")
        if sum(a.size for _, a in self.arrays()) != PARAMETER_WORDS:
            raise ValueError("All 6392 shared parameter words")
        if self.identity != _owner_id(self):
            raise ValueError("BlockOwner words or binding changed")
        return self


def _owner_id(owner):
    domain = ":".join((PROFILE, "owner", owner.base_owner_identity,
                       owner.source_manifest_sha256, POLICY, owner.beta.hex()))
    return seal(domain, owner.arrays())


def make_owner(base_owner, weight, bias, *, beta, source_manifest_sha256):
    if type(base_owner) is not core.Owner:
        raise TypeError("Exact frozen actor24 owner; never edited or resealed here")
    base_owner.validate()
    if type(beta) is not float or not math.isfinite(beta) or not 0 < beta <= 1:
        raise ValueError("One explicit positive fixed F64 beta")
    checked(weight, (SLOTS, CLASSES, FEATURES), "new T weight")
    checked(bias, (SLOTS, CLASSES), "new T bias")
    candidate = BlockOwner(base_owner.identity, _sha(source_manifest_sha256),
                           owned(weight), owned(bias), beta, "")
    object.__setattr__(candidate, "identity", _owner_id(candidate))
    return candidate.validate()


def positions(packet):
    media.validate_packet(packet)
    memory = packet.memories[0]
    missing = memory.missing
    if (type(missing) is not tuple or missing != tuple(sorted(set(missing)))
            or any(type(j) is not int or not 0 <= j < len(memory.values) <= 63 for j in missing)):
        raise ValueError("Original input-only ordered missing byte positions")
    return missing[:SLOTS]


def work_for_positions(selected):
    if type(selected) is not tuple or not 0 <= len(selected) <= SLOTS:
        raise ValueError("Bounded T slot inventory")
    k = len(selected)
    return {"T_block_calls": 1, "T_residual_multiplications": 1598*k,
            "T_residual_additions": 1598*k, "T_preview_comparisons": 93*k,
            "T_complete_text_copy_words": 64*257,
            "T_changed_window_assignments": 94*k,
            "active_shared_slots": k, "new_parameter_words": PARAMETER_WORDS}


def _state_id(source):
    state = source.readout_tape.state
    return seal(PROFILE+":physical-state", tuple((n, getattr(state, n)) for n in
                ("boundary", "active", "age", "escape")))


@dataclass(frozen=True)
class BlockTape:
    owner: BlockOwner
    packet_identity: str
    composed_identity: str
    state_identity: str
    selected_positions: tuple
    features: np.ndarray
    original_text: np.ndarray
    products: np.ndarray
    partial_sums: np.ndarray
    affine: np.ndarray
    scaled: np.ndarray
    text_output: np.ndarray
    predicted_ascii: tuple
    identity: str

    def arrays(self):
        return tuple((n, getattr(self, n)) for n in ("features", "original_text",
            "products", "partial_sums", "affine", "scaled", "text_output"))


def _tape_id(tape):
    domain = ":".join((PROFILE, "tape", tape.owner.identity, tape.packet_identity,
        tape.composed_identity, tape.state_identity, repr(tape.selected_positions),
        repr(tape.predicted_ascii)))
    return seal(domain, tape.arrays())


def _source(base_owner, owner, packet, source):
    if type(base_owner) is not core.Owner or type(owner) is not BlockOwner:
        raise TypeError("Published base owner plus separate T BlockOwner")
    base_owner.validate(); owner.validate(); media.validate_packet(packet)
    if owner.base_owner_identity != base_owner.identity:
        raise ValueError("Residual belongs to this exact complete base owner")
    composed.validate(base_owner.head_owner, base_owner.readout_weights, source)
    checked(source.head_tape.features, (1, 16), "Actual current N=1 features")
    checked(source.head_tape.outputs[0], (1, 64, 257), "Actual complete text head")
    return positions(packet)


def forward(base_owner, owner, packet, source, *, retain_partial):
    """Consume the actual current composed tape, not caller-supplied features.

    Call through the existing Meter. The complete return is retained before
    validate_return is called. A partial prefix is attempted on an exception;
    retainer failure never produces a successful scientific result.
    """
    selected = _source(base_owner, owner, packet, source)
    if not callable(retain_partial):
        raise TypeError("Explicit prefix retainer required")
    k = len(selected)
    features = owned(source.head_tape.features[0])
    # Read-only view of the source tape, not a second complete text copy.
    # validate_return rechecks its exact binding after retention.
    original = source.head_tape.outputs[0][0]
    products = np.zeros((k, CLASSES, FEATURES), dtype="<f8")
    partial = np.zeros_like(products)
    affine = np.zeros((k, CLASSES), dtype="<f8")
    scaled = np.zeros_like(affine)
    text = np.array(original, dtype="<f8", order="C", copy=True)
    ascii_codes = []
    progress = {"completed_slots": 0, "slot": 0, "class": 0,
                "completed_products_in_class": 0, "completed_classes_in_slot": 0}
    try:
        for slot, offset in enumerate(selected):
            progress.update(slot=slot, completed_classes_in_slot=0)
            for c in range(CLASSES):
                progress.update(**{"class": c, "completed_products_in_class": 0})
                # 16 multiplications,15 summation additions,1 bias addition.
                total = float(owner.weight[slot, c, 0]) * float(features[0])
                products[slot, c, 0] = partial[slot, c, 0] = total
                progress["completed_products_in_class"] = 1
                for j in range(1, FEATURES):
                    product = float(owner.weight[slot, c, j]) * float(features[j])
                    products[slot, c, j] = product
                    total = total + product
                    partial[slot, c, j] = total
                    progress["completed_products_in_class"] = j + 1
                value = total + float(owner.bias[slot, c])
                affine[slot, c] = value
                change = owner.beta * value
                scaled[slot, c] = change
                text[offset, 33+c] = float(original[offset, 33+c]) + change
                progress["completed_classes_in_slot"] = c + 1
            # Same first-maximum tie semantics as original ASCII np.argmax.
            best = 0
            for c in range(1, CLASSES):
                if float(text[offset, 33+c]) > float(text[offset, 33+best]):
                    best = c
            ascii_codes.append(33+best)
            progress["completed_slots"] = slot + 1
    except BaseException as error:
        retain_partial({"profile": PROFILE, "phase": "failed_internal_prefix",
            "owner_identity": owner.identity, "packet_identity": packet.identity,
            "source_composed_identity": source.identity, "progress": dict(progress),
            "products": products, "partial_sums": partial, "affine": affine,
            "scaled": scaled, "text_output_prefix": text,
            "completed_ascii": tuple(ascii_codes),
            "error": {"type": type(error).__name__, "message": str(error)},
            "remaining_zero_entries_are_placeholders_not_computed_results": True})
        raise
    # No post-result finite/range assertion before the enclosing Meter saves it.
    for value in (products, partial, affine, scaled, text):
        value.flags.writeable = False
    tape = BlockTape(owner, packet.identity, source.identity, _state_id(source), selected,
        features, original, products, partial, affine, scaled, text, tuple(ascii_codes), "")
    object.__setattr__(tape, "identity", _tape_id(tape))
    return tape


def validate_return(base_owner, packet, source, tape):
    if type(tape) is not BlockTape:
        raise TypeError("Actual shared T return")
    selected = _source(base_owner, tape.owner, packet, source)
    if (tape.packet_identity != packet.identity or tape.composed_identity != source.identity
            or tape.state_identity != _state_id(source) or tape.selected_positions != selected):
        raise ValueError("Actual state/head/input source binding differs")
    k = len(selected)
    shapes = {"features": (16,), "original_text": (64,257),
        "products": (k,94,16), "partial_sums": (k,94,16),
        "affine": (k,94), "scaled": (k,94), "text_output": (64,257)}
    for name, shape in shapes.items():
        checked(getattr(tape, name), shape, "Returned T "+name)
    if (tape.features.tobytes() != source.head_tape.features[0].tobytes()
            or tape.original_text.tobytes() != source.head_tape.outputs[0][0].tobytes()):
        raise ValueError("Original actual feature/head words changed")
    editable = np.zeros((64,257), dtype=bool)
    for offset in selected:
        editable[offset,33:127] = True
    if tape.text_output[~editable].tobytes() != tape.original_text[~editable].tobytes():
        raise ValueError("Nonselected logits or observed positions changed")
    if (len(tape.predicted_ascii) != k or any(type(x) is not int or not 33 <= x <= 126
            for x in tape.predicted_ascii) or tape.identity != _tape_id(tape)):
        raise ValueError("Complete returned words or ASCII prefix changed")
    return {"profile": PROFILE, "passed": True, "identity": tape.identity,
            "selected_positions": selected, "work": work_for_positions(selected),
            "hard_payload_generated": False, "tariff_admitted": False}


def verify_emitted(packet, tape, emitted):
    """Check already returned original compose bytes; do not decode again."""
    media.validate_packet(packet)
    if type(tape) is not BlockTape or tape.packet_identity != packet.identity:
        raise TypeError("Bound block return")
    if (type(emitted) is not dict or emitted.get("observation_identity") != packet.identity
            or type(emitted.get("payloads")) is not tuple or len(emitted["payloads"]) != 4
            or emitted.get("complete_heads_consumed") != 4 or emitted.get("target_accesses") != 0):
        raise ValueError("Complete four-modality original compose return")
    decoded = emitted["decoded"][0]
    if decoded[0] is not True or not isinstance(decoded[1], (bytes, tuple, list)):
        raise ValueError("Actually returned successful text decoder value")
    if any(decoded[1][j] != c for j,c in zip(tape.selected_positions,tape.predicted_ascii)):
        raise ValueError("Actual hard ASCII differs from returned first-maximum")
    return {"profile": PROFILE, "passed": True, "selected_positions": tape.selected_positions,
            "actual_ascii": tuple(decoded[1][j] for j in tape.selected_positions),
            "original_compose_visible_checks_retained": emitted["visible"],
            "new_target_reads": 0, "new_decoder_calls": 0,
            "target_release_authorized": False}


def pullback_affine(tape, text_output_bar):
    """Ambient real-expression VJP, holding discrete positions/beta fixed.

    Original-head cotangents pass through unchanged. This returns only the
    ADDITIONAL feature bar plus the new weight/bias bars. It does not claim
    a derivative of the emitted bytes, a path draw or a target reward.
    """
    if type(tape) is not BlockTape or tape.identity != _tape_id(tape):
        raise ValueError("Complete actual T tape")
    tape.owner.validate()
    checked(text_output_bar, (1,64,257), "Complete continuous text cotangent")
    if np.any(np.abs(text_output_bar) > 2.0**20):
        raise ValueError("Explicit bounded research cotangent domain")
    wbar = np.zeros((4,94,16), dtype="<f8")
    bbar = np.zeros((4,94), dtype="<f8")
    xbar = np.zeros((1,16), dtype="<f8")
    for slot, offset in enumerate(tape.selected_positions):
        bar = tape.owner.beta * text_output_bar[0,offset,33:127]
        wbar[slot] = bar[:,None] * tape.features[None,:]
        bbar[slot] = bar
        xbar[0] += bar @ tape.owner.weight[slot]
    finite_all((wbar,bbar,xbar))
    return {"weight": owned(wbar), "bias": owned(bbar), "additional_features": owned(xbar),
        "base_head_output_bar_rule": "Complete incoming four-head cotangents pass through once",
        "beta_trained": False, "hard_codec_gradient_claimed": False}
