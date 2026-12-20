"""Bounded column-scaled affine export; no identity artifact is constructed."""

from dataclasses import dataclass, field
from fractions import Fraction as F
import json
from pathlib import Path
import struct

import numpy as np
import hepta_cells.semantic as semantic
from hepta_cells.semantic import LocalHead
import affine_identity_helpers as base

Q = 4096
HELPER_SHA = "f78ee0eddda69599f8dd3ca2a5d600bd534138326d14461954f31e4d9afb2a1b"
SCHEMA = "hepta.column-affine-hmcell3.v1"
SCALES = tuple(F(1 << j) if j >= 0 else F(1, 1 << -j) for j in range(-12, 3))


@dataclass(frozen=True)
class ParsedArtifact:
    n: int
    b: int
    w: tuple
    hidden_bias: tuple
    v: tuple
    c: tuple


def parse_export_artifact(raw):
    base.require(type(raw) is bytes and 24 <= len(raw) <= 34968, "artifact byte bounds")
    magic, version, n, h, b, scale, count = struct.unpack_from("<8sHHHHII", raw)
    base.require((magic, version, scale) == (b"HMCELL3\0", 1, Q), "artifact header")
    base.require(1 <= n <= 512 and 1 <= b <= 32 and h == b, "column artifact shape")
    base.require(
        count == (n + 1) * b + (b + 1) * b and len(raw) == 24 + 2 * count,
        "artifact full count/length",
    )
    values = struct.unpack_from("<" + "h" * count, raw, 24)
    w, hidden_bias = values[: n * b], values[n * b : (n + 1) * b]
    v, c = values[(n + 1) * b : -b], values[-b:]
    base.require(
        all(-Q <= value <= Q for value in w) and hidden_bias == (0,) * b,
        "column input weights/bias",
    )
    base.require(
        all(
            (1 <= v[j * b + k] <= 16384 and v[j * b + k] & (v[j * b + k] - 1) == 0)
            if j == k
            else v[j * b + k] == 0
            for j in range(b)
            for k in range(b)
        ),
        "dyadic positive diagonal output weights",
    )
    return ParsedArtifact(n, b, w, hidden_bias, v, c)


@dataclass(frozen=True)
class AdaptedInput:
    binding_digest: str
    input_binary64_hex: tuple
    q12: tuple
    q24: tuple

    @property
    def q24_le_i32(self):
        return struct.pack("<" + "i" * len(self.q24), *self.q24)


@dataclass(frozen=True)
class ExportBundle:
    artifact: bytes
    manifest: bytes
    radii: tuple = field(init=False)
    n: int = field(init=False)
    b: int = field(init=False)

    def __post_init__(self):
        base.require(
            type(self.manifest) is bytes and len(self.manifest) <= 4 * 1024**2,
            "manifest bounds",
        )
        record = json.loads(self.manifest)
        base.require(base.canonical(record) == self.manifest, "canonical manifest")
        parsed = parse_export_artifact(self.artifact)
        base.require(
            record["schema"] == SCHEMA
            and record["shape"] == [parsed.n, parsed.b, parsed.b]
            and record["Q"] == Q
            and record["artifact_sha256"] == base.sha(self.artifact)
            and record["artifact_bytes"] == len(self.artifact)
            and record["adapter"]["profile"] == base.ADAPTER,
            "bundle artifact/adapter identity",
        )
        raw_radii = record["adapter"]["radii_binary64_hex"]
        base.require(
            type(raw_radii) is list and len(raw_radii) == parsed.n, "radii shape"
        )
        radii = tuple(F.from_float(base.decode_hex(value)) for value in raw_radii)
        base.require(all(value > 0 for value in radii), "positive radii required")
        object.__setattr__(self, "radii", radii)
        object.__setattr__(self, "n", parsed.n)
        object.__setattr__(self, "b", parsed.b)

    @property
    def binding_digest(self):
        return base.sha(self.manifest)

    def adapt(self, values, *, expected_binding):
        base.require(
            expected_binding == self.binding_digest, "adapter binding mismatch"
        )
        inputs = base.vector(values, self.n)
        exact = tuple(F.from_float(value) for value in inputs)
        base.require(
            all(abs(value) <= radius for value, radius in zip(exact, self.radii)),
            "input outside box",
        )
        features = tuple(
            base.round_half_positive(Q * value / radius)
            for value, radius in zip(exact, self.radii)
        )
        base.require(all(-Q <= value <= Q for value in features), "adapted Q12 range")
        q24 = tuple(Q * value for value in features)
        base.require(
            tuple((value + Q // 2) // Q for value in q24) == features, "Q24 identity"
        )
        return AdaptedInput(
            self.binding_digest, tuple(value.hex() for value in inputs), features, q24
        )


def export_head(head, radii):
    base.require(
        type(head) is LocalHead and head.second is None, "direct LocalHead only"
    )
    base.require(
        base.sha(Path(base.__file__).read_bytes()) == HELPER_SHA,
        "identity pure helper source",
    )
    base.require(
        base.sha(Path(semantic.__file__).read_bytes()) == base.SEMANTIC_SHA,
        "LocalHead source",
    )
    n, b = head.first.shape
    base.require(1 <= n <= 512 and 1 <= b <= 32, "column shape bounds")
    r = base.vector(radii, n)
    base.require(all(value > 0 for value in r), "positive radii required")
    before = head.digest
    a = tuple(
        tuple(F.from_float(base.binary64(value)) for value in row) for row in head.first
    )
    beta = tuple(F.from_float(base.binary64(value)) for value in head.bias)
    exact_r = tuple(F.from_float(value) for value in r)
    scaled = tuple(tuple(exact_r[i] * a[i][k] for k in range(b)) for i in range(n))
    l1 = tuple(sum((abs(scaled[i][k]) for i in range(n)), F(0)) for k in range(b))
    base.require(
        all(value <= 4 for value in l1), "column L1 exceeds supported maximum 4"
    )
    scales = tuple(next(scale for scale in SCALES if scale >= value) for value in l1)
    w = tuple(
        base.quantize_i16(Q * scaled[i][k] / scales[k])
        for i in range(n)
        for k in range(b)
    )
    base.require(all(-Q <= value <= Q for value in w), "column W range")
    diagonal = tuple((Q * scale).numerator for scale in scales)
    v = tuple(diagonal[k] if j == k else 0 for j in range(b) for k in range(b))
    c = tuple(base.quantize_i16(Q * value) for value in beta)
    values = w + (0,) * b + v + c
    artifact = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, n, b, b, Q, len(values))
    artifact += struct.pack("<" + "h" * len(values), *values)
    error_terms, raw_sufficient = [], []
    for k in range(b):
        bias = abs(beta[k] - F(c[k], Q))
        weight = sum(
            (abs(scaled[i][k] / scales[k] - F(w[i * b + k], Q)) for i in range(n)), F(0)
        )
        inputs = sum((F(abs(w[i * b + k]), 2 * Q * Q) for i in range(n)), F(0))
        hidden = F(1, 2 * Q)
        scaled_hidden = scales[k] * (weight + inputs + hidden)
        total = bias + scaled_hidden
        error_terms.append(
            {
                key: base.fraction_pair(value)
                for key, value in (
                    ("bias", bias),
                    ("weight_quantization_pre_scale", weight),
                    ("input_rounding_pre_scale", inputs),
                    ("hidden_rounding_pre_scale", hidden),
                    ("scaled_hidden_total", scaled_hidden),
                    ("total", total),
                )
            }
        )
        raw_sufficient.append(abs(beta[k]) + l1[k] + total <= 8)
    manifest = {
        "schema": SCHEMA,
        "target": "exact-rational-direct-binary64-affine-head",
        "shape": [n, b, b],
        "Q": Q,
        "source_head_digest": before,
        "first_binary64_hex": [
            [float(value).hex() for value in row] for row in head.first
        ],
        "bias_binary64_hex": [float(value).hex() for value in head.bias],
        "adapter": {
            "profile": base.ADAPTER,
            "radii_binary64_hex": [value.hex() for value in r],
            "domain": "inclusive-coordinate-box",
            "rounding": "exact-floor-t-plus-one-half",
            "q24": "Q-times-rounded-normalized-Q12",
        },
        "column_l1": [base.fraction_pair(value) for value in l1],
        "column_scales": [base.fraction_pair(value) for value in scales],
        "scale_selection": "smallest-dyadic-power-minus12-through2-covering-column-l1",
        "artifact_sha256": base.sha(artifact),
        "artifact_bytes": len(artifact),
        "error_terms": error_terms,
        "raw_owner_no_clip_sufficient": raw_sufficient,
        "implementation": {
            "column_exporter_sha256": base.sha(Path(__file__).read_bytes()),
            "identity_pure_helper_sha256": HELPER_SHA,
            "semantic_sha256": base.SEMANTIC_SHA,
            "native_libraries_sha256": base.LIBRARIES,
        },
        "work": {
            "source_dense_terms_without_bias": n * b,
            "native_dot_terms": n * b,
            "native_output_terms_without_bias": b * b,
            "native_output_bias_terms": b,
            "native_dense_terms_without_bias": n * b + b * b,
            "native_two_ops_convention_with_output_bias": 2 * (n * b + (b + 1) * b),
            "identity_dense_terms_analytical_only": n * n + n * b,
            "identity_artifact_constructed": False,
            "physical_total_cost_claim": False,
        },
        "production_manifest_integrated": False,
        "machine_blas_error_certified": False,
    }
    base.require(head.digest == before, "source head changed during export")
    return ExportBundle(artifact, base.canonical(manifest))


def load_bundle(artifact, manifest, *, expected_binding):
    """Recompute scales, matrices and bounds; caller identity is not authenticated."""
    base.require(
        type(manifest) is bytes and len(manifest) <= 4 * 1024**2, "manifest bounds"
    )
    base.require(base.sha(manifest) == expected_binding, "column binding mismatch")
    parsed = parse_export_artifact(artifact)
    record = json.loads(manifest)
    base.require(
        type(record) is dict and base.canonical(record) == manifest,
        "canonical manifest",
    )
    base.require(record["schema"] == SCHEMA, "column schema")
    first, bias = record["first_binary64_hex"], record["bias_binary64_hex"]
    radii = record["adapter"]["radii_binary64_hex"]
    base.require(
        type(first) is list
        and len(first) == parsed.n
        and all(type(row) is list and len(row) == parsed.b for row in first)
        and type(bias) is list
        and len(bias) == parsed.b
        and type(radii) is list
        and len(radii) == parsed.n,
        "column manifest parameter shape",
    )
    head = LocalHead(
        np.array(
            [[base.decode_hex(value) for value in row] for row in first],
            dtype=np.float64,
        ),
        np.array([base.decode_hex(value) for value in bias], dtype=np.float64),
    )
    restored = export_head(head, [base.decode_hex(value) for value in radii])
    base.require(
        restored.artifact == artifact and restored.manifest == manifest,
        "column source/scales/adapter/matrices/error descriptor mismatch",
    )
    return restored
