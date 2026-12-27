"""Fixed supervised SSE terminal; pure output value/VJP, no data/model IO.

Text uses four explicit frozen labels. Numeric quality follows the continuous
extension of the original squared-error codec quality. Joint normalized
soft-min and text probabilities remain new declared smooth objectives.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction
import hashlib
import json
import math
import re
import numpy as np

PROFILE = "ndu.mm4.fixed-supervised-sse-terminal.v3"
SHAPES = ((64, 257), (3072,), (16000,), (12288,))
LENGTHS = (3072, 16000, 12288)
SCALES = (127.5, 32767.0, 127.5)
OFFSETS = (127.5, 0.0, 127.5)
DENOMINATORS = (255.0, 65535.0, 255.0)
CODE_RANGES = ((0, 255), (-32768, 32767), (0, 255))
TAU = 2.0 ** -5
TERMINAL_KEYS = (("static", 15),) + tuple(
    ("paid", m, s) for m in range(4) for s in (-1, 1))


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require_digest(value, label):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(label + " requires an exact lowercase SHA256")


def owned(value):
    result = np.array(value, dtype="<f8", order="C", copy=True)
    result.flags.writeable = False
    return result


def indices(value, length, label, *, count=None):
    if (type(value) is not tuple or not value or
        (count is not None and len(value) != count) or
        any(type(i) is not int or not 0 <= i < length for i in value) or
        tuple(sorted(set(value))) != value):
        raise ValueError(label + " requires fixed increasing unique indices")


@dataclass(frozen=True)
class TargetBinding:
    packet_identity: str
    target_artifact_sha256: str
    baseline_output_identity: str
    alignment_rule_sha256: str
    provenance: str
    text_positions: tuple
    text_labels: tuple
    numeric_missing: tuple
    numeric_target_codes: tuple

    def validate(self):
        for name in ("packet_identity", "target_artifact_sha256",
                     "baseline_output_identity", "alignment_rule_sha256"):
            require_digest(getattr(self, name), name)
        if self.provenance not in (
            "synthetic-terminal-qualification", "released-development-target"):
            raise ValueError("Explicit target provenance")
        indices(self.text_positions, 64, "text positions", count=4)
        if (type(self.text_labels) is not tuple or len(self.text_labels) != 4 or
            any(type(i) is not int or not 33 <= i <= 126 for i in self.text_labels)):
            raise ValueError("Four frozen labels in ASCII support")
        if (type(self.numeric_missing) is not tuple or len(self.numeric_missing) != 3
            or type(self.numeric_target_codes) is not tuple
            or len(self.numeric_target_codes) != 3):
            raise ValueError("Three numeric target bindings")
        for m, (positions, codes) in enumerate(zip(
                self.numeric_missing, self.numeric_target_codes, strict=True)):
            indices(positions, LENGTHS[m], "numeric missing")
            lo, hi = CODE_RANGES[m]
            if (type(codes) is not tuple or len(codes) != len(positions)
                or any(type(x) is not int or not lo <= x <= hi for x in codes)):
                raise ValueError("Original integer codec target range")
        return self

    @property
    def identity(self):
        self.validate()
        return digest({"profile": PROFILE + ".target-binding", **asdict(self)})


def joint_quality(qualities):
    if (type(qualities) is not np.ndarray or qualities.dtype != np.dtype("<f8")
        or qualities.shape != (4,) or not np.isfinite(qualities).all()
        or np.any(qualities < 0.0) or np.any(qualities > 1.0)):
        raise ValueError("Four finite F64 qualities in [0,1]")
    minimum = float(np.min(qualities))
    weights = np.exp((minimum - qualities) / TAU)
    total = float(np.sum(weights))
    tilted = weights / total
    soft_min = minimum - TAU * math.log(total / 4.0)
    value = 0.5 * float(np.mean(qualities)) + 0.5 * soft_min
    gradient = 0.125 + 0.5 * tilted
    if not (math.isfinite(value) and 0.0 <= value <= 1.0):
        raise FloatingPointError("Joint range admission; no clipping")
    return value, owned(gradient), owned(tilted)


@dataclass(frozen=True)
class SmoothTerminal:
    source_sha256: str
    bindings: tuple

    def validate(self):
        require_digest(self.source_sha256, "implementation source pin")
        if (type(self.bindings) is not tuple or len(self.bindings) != 2
            or any(type(x) is not TargetBinding for x in self.bindings)):
            raise ValueError("Two fixed target bindings")
        for row in self.bindings:
            row.validate()
        if self.bindings[0].packet_identity == self.bindings[1].packet_identity:
            raise ValueError("Distinct input rows")
        return self

    @property
    def definition(self):
        self.validate()
        return {
            "profile": PROFILE,
            "implementation_source_sha256": self.source_sha256,
            "shapes": SHAPES, "full_numeric_lengths": LENGTHS,
            "codec_scales": SCALES, "codec_offsets": OFFSETS,
            "codec_denominators": DENOMINATORS,
            "tau": "1/32",
            "text": "mean fixed-label softmax probability on ASCII 33..126",
            "numeric": "1-sum_missing(((scale*output+offset-target)/D)^2)/full_length",
            "joint": "mean(q)/2-tau*log(mean(exp(-q/tau)))/2",
            "no_clipping": True,
            "new_profile_not_L1_v1_or_v2": True,
            "not_hard_text_or_joint_min_gradient": True,
            "bindings": [asdict(row) for row in self.bindings],
        }

    @property
    def identity(self):
        return digest(self.definition)

    def evaluate(self, row_index, outputs, *, packet_identity, output_identity):
        self.validate()
        if type(row_index) is not int or row_index not in (0, 1):
            raise ValueError("Exact bound row index")
        target = self.bindings[row_index]
        if packet_identity != target.packet_identity:
            raise ValueError("Output/target packet identity")
        require_digest(output_identity, "complete output identity")
        if type(outputs) is not tuple or len(outputs) != 4:
            raise ValueError("Four complete output arrays")
        for m, (array, shape) in enumerate(zip(outputs, SHAPES, strict=True)):
            if (type(array) is not np.ndarray or array.dtype != np.dtype("<f8")
                or array.shape != shape or not np.isfinite(array).all()
                or (m and np.any(np.abs(array) > 1.0))):
                raise ValueError("Original finite output shapes and ranges")
        bars = [np.zeros(shape, dtype="<f8") for shape in SHAPES]
        selected = np.asarray(target.text_positions, dtype=np.int64)
        labels = np.asarray(target.text_labels, dtype=np.int64) - 33
        logits = outputs[0][selected, 33:127]
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            weights = np.exp(logits - np.max(logits, axis=1, keepdims=True))
            probabilities = weights / np.sum(weights, axis=1, keepdims=True)
        correct = probabilities[np.arange(4), labels]
        qualities = [float(np.mean(correct))]
        text_bar = -correct[:, None] * probabilities / 4.0
        text_bar[np.arange(4), labels] += correct / 4.0
        bars[0][selected, 33:127] = text_bar
        for k in range(3):
            positions = np.asarray(target.numeric_missing[k], dtype=np.int64)
            codes = np.asarray(target.numeric_target_codes[k], dtype="<f8")
            residual = ((SCALES[k] * outputs[k + 1][positions] + OFFSETS[k])
                        - codes) / DENOMINATORS[k]
            qualities.append(1.0 - float(np.sum(residual * residual)) / LENGTHS[k])
            bars[k + 1][positions] = (-2.0 * SCALES[k] /
                (DENOMINATORS[k] * LENGTHS[k])) * residual
        qualities = owned(qualities)
        value, quality_bar, tilted = joint_quality(qualities)
        gradients = tuple(owned(bar * quality_bar[m]) for m, bar in enumerate(bars))
        if any(not np.isfinite(bar).all() for bar in gradients):
            raise FloatingPointError("Complete finite output VJP")
        return {
            "kind": "declared_smooth_terminal",
            "value": Fraction.from_float(value),
            "output_gradient": gradients,
            "output_identity": output_identity,
            "packet_identity": packet_identity,
            "terminal_definition_identity": self.identity,
            "target_binding_identity": target.identity,
            "hard_gradient": False,
            "real_expression_gradient_evaluated_in_F64": True,
            "qualities": qualities,
            "quality_gradient": quality_bar,
            "joint_tilted_weights": tilted,
        }

    def provider(self, row_index, key, frame):
        if key not in TERMINAL_KEYS:
            raise ValueError("Fixed nine live endpoints")
        output = frame.output.validate()
        return self.evaluate(row_index, output.rows,
            packet_identity=output.packet_identity, output_identity=output.identity)
