"""Existing MM4 continuous-terminal ABI, with an exact hard-quality lower value.

Inputs are already generated arrays and already released development labels.
No new target read, codec, model, native session, alignment DP or optimizer.
The existing full reverse retains provider returns before inspecting kind.
"""
from dataclasses import asdict, dataclass
from fractions import Fraction as F
import hashlib
import json
import math
import re
import numpy as np
import lower_math as bounds

SHAPES = ((64, 257), (3072,), (16000,), (12288,))
TERMINAL_KEYS = (("static", 15),) + tuple(("paid", m, s) for m in range(4) for s in (-1, 1))
CODEC_PINS = {
    "memory_codec.py": {"bytes": 5971, "sha256": "179c91f3ebc4d64deaa11659b01780238ab3d01087a3a339fae5cb3de2d93ca3"},
    "neural_media_codecs.py": {"bytes": 7793, "sha256": "434853f1eee07fc0e66006516c7370045c3c4de9a62600c099bacefb773e744f"},
}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True, allow_nan=False).encode("ascii")


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def require_digest(value, label):
    if type(value) is not str or re.fullmatch(r"[0-9a-f]{64}", value) is None:
        raise ValueError(label + ": exact lowercase SHA256")


def owned(value):
    result = np.array(value, dtype="<f8", order="C", copy=True)
    result.flags.writeable = False
    return result


def _indices(value, length):
    if (type(value) is not tuple or any(type(i) is not int or not 0 <= i < length for i in value)
            or tuple(sorted(set(value))) != value):
        raise ValueError("All original increasing missing positions")


@dataclass(frozen=True)
class LowerBinding:
    packet_identity: str
    target_artifact_sha256: str
    target_law_identity: str
    baseline_output_identity: str
    release_binding_identity: str
    rule_identity: str
    provenance: str
    byte_length: int
    text_positions: tuple
    text_labels: tuple
    numeric_missing: tuple
    numeric_target_codes: tuple
    memory_identities: tuple

    def validate(self):
        for name in ("packet_identity", "target_artifact_sha256", "target_law_identity",
                "baseline_output_identity", "release_binding_identity", "rule_identity"):
            require_digest(getattr(self, name), name)
        if self.provenance not in ("released-development-target", "synthetic-lower-bound-qualification"):
            raise ValueError("No prospective target binding")
        if type(self.byte_length) is not int or not 1 <= self.byte_length <= 63:
            raise ValueError("Fixed nonempty observed byte extent")
        _indices(self.text_positions, self.byte_length)
        if (type(self.text_labels) is not tuple or len(self.text_labels) != len(self.text_positions)
                or any(type(c) is not int or not 33 <= c <= 126 for c in self.text_labels)):
            raise ValueError("All missing target bytes must be legal generated ASCII")
        if (type(self.numeric_missing) is not tuple or len(self.numeric_missing) != 3
                or type(self.numeric_target_codes) is not tuple or len(self.numeric_target_codes) != 3
                or type(self.memory_identities) is not tuple or len(self.memory_identities) != 4):
            raise ValueError("Complete four-modality binding")
        for pin in self.memory_identities:
            require_digest(pin, "memory source")
        for mode in (1, 2, 3):
            n, _, _, _, low, high, _ = bounds.NUMERIC[mode]
            positions, codes = self.numeric_missing[mode-1], self.numeric_target_codes[mode-1]
            _indices(positions, n)
            if (type(codes) is not tuple or len(codes) != len(positions)
                    or any(type(c) is not int or not low <= c <= high for c in codes)):
                raise ValueError("Full original missing integer codes")
        return self

    @property
    def identity(self):
        self.validate()
        return digest({"schema": bounds.PROFILE + ".binding", **asdict(self)})


@dataclass(frozen=True)
class LowerTerminal:
    source_manifest_sha256: str
    codec_source_pins: dict
    bindings: tuple
    retain: object

    def validate(self):
        require_digest(self.source_manifest_sha256, "new source manifest")
        if not callable(self.retain):
            raise ValueError("A real durable typed-retention callback is required")
        if (type(self.codec_source_pins) is not dict
                or set(self.codec_source_pins) != {"memory_codec.py", "neural_media_codecs.py"}):
            raise ValueError("Exact original codec dependency pins")
        for item in self.codec_source_pins.values():
            if type(item) is not dict or set(item) != {"bytes", "sha256"} or type(item["bytes"]) is not int or item["bytes"] <= 0:
                raise ValueError("Complete immutable codec source pin")
            require_digest(item["sha256"], "codec source")
        if self.codec_source_pins != CODEC_PINS:
            raise ValueError("This proof applies only to the exact two reviewed original codec sources")
        if (type(self.bindings) is not tuple or len(self.bindings) != 2
                or any(type(b) is not LowerBinding for b in self.bindings)):
            raise ValueError("Exactly two development rows")
        for b in self.bindings:
            b.validate()
        if self.bindings[0].packet_identity == self.bindings[1].packet_identity:
            raise ValueError("Distinct original development observations")
        for name in ("target_law_identity", "release_binding_identity", "rule_identity", "provenance"):
            if getattr(self.bindings[0], name) != getattr(self.bindings[1], name):
                raise ValueError("One frozen two-row development target/definition contract")
        return self

    @property
    def definition(self):
        self.validate()
        return {"profile": bounds.PROFILE, "source_manifest_sha256": self.source_manifest_sha256,
            "codec_source_pins": self.codec_source_pins, "shapes": SHAPES,
            "text_scale": "256", "young": "1/1024", "RGB_arithmetic_error": "1/17592186044416",
            "PCM_arithmetic_error": "1/274877906944", "fixed_length_no_EOS": True,
            "all_input_only_missing_text_positions": True,
            "text": "max(0,1-sum(max(0,1+(max_other-target)/256))/observed_byte_length)",
            "numeric": "max(0,1-Young_upper_integer_squared_error/(full_N*D^2))",
            "joint": "sum(lower_q)/8+min(lower_q)/2", "ordinary_branch_required": True,
            "labels_refitted_per_candidate": False, "bindings": [asdict(b) for b in self.bindings]}

    @property
    def identity(self):
        return digest(self.definition)

    def _compute(self, label, function, *args, **kwargs):
        def emit(suffix, value):
            receipt = self.retain(label + suffix, value)
            if type(receipt) is not dict or receipt.get("durable") is not True:
                raise ValueError("No lower-terminal computation without durable retention")
        emit(".request", {"args": args, "kwargs": kwargs})
        try:
            value = function(*args, **kwargs)
        except BaseException as error:
            emit(".failure", {"type": type(error).__name__, "message": str(error)})
            raise
        emit(".return", value)
        return value

    def evaluate(self, row_index, outputs, *, packet_identity, output_identity):
        self.validate()
        if type(row_index) is not int or row_index not in (0, 1):
            raise ValueError("Bound row index")
        binding = self.bindings[row_index]
        if packet_identity != binding.packet_identity:
            raise ValueError("Same actual packet and fixed target")
        require_digest(output_identity, "complete output identity")
        if type(outputs) is not tuple or len(outputs) != 4:
            raise ValueError("Four complete arrays")
        for mode, (array, shape) in enumerate(zip(outputs, SHAPES, strict=True)):
            if (type(array) is not np.ndarray or array.dtype.str != "<f8"
                    or array.shape != shape or not np.isfinite(array).all()
                    or (mode and np.any(np.abs(array) > 1.0))):
                raise ValueError("Original finite F64 shapes and numeric range")
        text_words = tuple(tuple(F.from_float(float(v)) for v in outputs[0][position, 33:127])
            for position in binding.text_positions)
        numeric_words = tuple(tuple(F.from_float(float(outputs[mode][position]))
            for position in binding.numeric_missing[mode-1]) for mode in (1, 2, 3))
        prefix = "hard_lower." + output_identity
        text = self._compute(prefix + ".text", bounds.text_lower,
            text_words, tuple(c-33 for c in binding.text_labels),
            byte_length=binding.byte_length)
        numeric = tuple(self._compute(prefix + ".numeric%d" % mode,
            bounds.numeric_lower, mode, numeric_words[mode-1],
            binding.numeric_target_codes[mode-1]) for mode in (1, 2, 3))
        modalities = (text,) + numeric
        joint = self._compute(prefix + ".joint", bounds.joint_lower,
            tuple(item["value"] for item in modalities))
        ordinary = joint["ordinary_derivative"] and all(item["ordinary_derivative"] for item in modalities)
        bars = [np.zeros(shape, dtype="<f8") for shape in SHAPES]
        for index, position in enumerate(binding.text_positions):
            bars[0][position, 33:127] = [float(joint["gradient"][0]*x) for x in text["gradient"][index]]
        for mode in (1, 2, 3):
            for index, position in enumerate(binding.numeric_missing[mode-1]):
                bars[mode][position] = float(joint["gradient"][mode] * numeric[mode-1]["gradient"][index])
        if any(not np.isfinite(bar).all() for bar in bars):
            raise FloatingPointError("Finite output-gradient projection")
        return {"kind": ("declared_smooth_terminal" if ordinary else "declared_boundary_terminal_rejected"),
            "value": joint["value"], "output_gradient": tuple(owned(bar) for bar in bars),
            "output_identity": output_identity, "packet_identity": packet_identity,
            "terminal_definition_identity": self.identity, "target_binding_identity": binding.identity,
            "hard_gradient": False, "real_expression_gradient_evaluated_in_F64": True,
            "lower_bound_at_exact_saved_F64_inputs": True, "entire_IEEE_graph_bound_claimed": False,
            "ordinary_derivative": ordinary, "locally_C1_only_if_admitted": ordinary,
            "branch_return_must_be_retained_before_kind_gate": True,
            "modal_returns": modalities, "joint_return": joint,
            "numeric_input_words": numeric_words, "text_input_words": text_words,
            "qualities": tuple(item["value"] for item in modalities),
            "new_target_reads": 0, "new_model_codec_native_DP_calls": 0}

    def provider(self, row_index, key, frame):
        if key not in TERMINAL_KEYS:
            raise ValueError("Fixed static15 plus eight paid terminal keys")
        output = frame.output.validate()
        return self.evaluate(row_index, output.rows,
            packet_identity=output.packet_identity, output_identity=output.identity)
