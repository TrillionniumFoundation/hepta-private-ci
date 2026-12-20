"""Bounded direct LocalHead to HMCELL3; exact rational arithmetic, no owner API."""

from dataclasses import dataclass, field
from fractions import Fraction as F
import hashlib
import json
import math
from pathlib import Path
import struct

import numpy as np
import hepta_cells.semantic as semantic
from hepta_cells.semantic import LocalHead

Q = 4096
SEMANTIC_SHA = "f29de91a1e030a2e029cf94ddda5508f666b756d32866911e5e637abd807486c"
SCHEMA = "hepta.direct-affine-hmcell3.v1"
ADAPTER = "binary64-rational-box-half-positive-q12-q24.v1"
LIBRARIES = {
    "dot": "b10d1608e63ac6239e90aa35b16a4563a290617e59f132764db9075857f35d49",
    "clip": "7293b989207aacc712c049c420d164a5db0775abbdd28097ef51d93fa671d1bb",
    "logits": "b9abca2acb232b7a238c2a6a680b326ae1ea7c56e80e5292115dbd9c8f82c431",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("ascii")


def binary64(value):
    if type(value) not in (float, np.float64):
        raise TypeError("finite binary64 values are required; no implicit conversion")
    require(math.isfinite(value), "nonfinite binary64 value")
    return float(value)


def vector(values, size):
    if isinstance(values, np.ndarray):
        require(
            values.dtype == np.dtype("float64") and values.shape == (size,),
            "binary64 vector shape/dtype",
        )
    else:
        require(type(values) in (tuple, list) and len(values) == size, "vector shape")
    return tuple(binary64(value) for value in values)


def round_half_positive(value):
    """Exact floor(value + 1/2), including negative ties."""
    require(type(value) is F, "rounding requires an exact Fraction")
    return (2 * value.numerator + value.denominator) // (2 * value.denominator)


def quantize_i16(value):
    result = round_half_positive(value)
    require(-32768 <= result <= 32767, "quantized coefficient outside int16")
    return result


def fraction_pair(value):
    return [str(value.numerator), str(value.denominator)]


@dataclass(frozen=True)
class ParsedArtifact:
    n: int
    b: int
    w: tuple
    hidden_bias: tuple
    v: tuple
    c: tuple


def parse_export_artifact(raw):
    """Parse this export profile completely, including its identity first layer."""
    require(type(raw) is bytes and 24 <= len(raw) <= 558168, "artifact byte bounds")
    magic, version, n, h, b, scale, count = struct.unpack_from("<8sHHHHII", raw)
    require((magic, version, scale) == (b"HMCELL3\0", 1, Q), "artifact header")
    require(1 <= n <= 512 and h == n and 1 <= b <= 32, "export artifact shape")
    require(
        count == (n + 1) * n + (n + 1) * b and len(raw) == 24 + 2 * count,
        "artifact full count/length",
    )
    values = struct.unpack_from("<" + "h" * count, raw, 24)
    w, hidden_bias = values[: n * n], values[n * n : (n + 1) * n]
    v, c = values[(n + 1) * n : -b], values[-b:]
    require(
        all(w[i * n + j] == (Q if i == j else 0) for i in range(n) for j in range(n))
        and hidden_bias == (0,) * n,
        "export requires W=QI and hidden bias zero",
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
        require(
            type(self.manifest) is bytes and len(self.manifest) <= 4 * 1024**2,
            "manifest bounds",
        )
        record = json.loads(self.manifest)
        require(canonical(record) == self.manifest, "canonical bundle manifest")
        parsed = parse_export_artifact(self.artifact)
        require(
            record["schema"] == SCHEMA
            and record["shape"] == [parsed.n, parsed.n, parsed.b]
            and record["Q"] == Q
            and record["artifact_sha256"] == sha(self.artifact)
            and record["artifact_bytes"] == len(self.artifact)
            and record["adapter"]["profile"] == ADAPTER,
            "bundle artifact/adapter identity",
        )
        radii = record["adapter"]["radii_binary64_hex"]
        require(type(radii) is list and len(radii) == parsed.n, "bundle radii shape")
        exact = tuple(F.from_float(decode_hex(value)) for value in radii)
        require(all(radius > 0 for radius in exact), "bundle radii must be positive")
        object.__setattr__(self, "radii", exact)
        object.__setattr__(self, "n", parsed.n)
        object.__setattr__(self, "b", parsed.b)

    @property
    def binding_digest(self):
        return sha(self.manifest)

    def adapt(self, values, *, expected_binding):
        require(expected_binding == self.binding_digest, "adapter binding mismatch")
        inputs = vector(values, self.n)
        exact = tuple(F.from_float(value) for value in inputs)
        require(
            all(abs(value) <= radius for value, radius in zip(exact, self.radii)),
            "input outside declared coordinate box",
        )
        q12 = tuple(
            round_half_positive(Q * value / radius)
            for value, radius in zip(exact, self.radii)
        )
        require(all(-Q <= value <= Q for value in q12), "adapted Q12 range")
        q24 = tuple(Q * value for value in q12)
        require(
            tuple((value + Q // 2) // Q for value in q24) == q12,
            "Q24 conversion identity",
        )
        return AdaptedInput(
            self.binding_digest, tuple(value.hex() for value in inputs), q12, q24
        )


def export_head(head, radii):
    """Export only a direct, frozen LocalHead. No training or parameter mutation."""
    require(type(head) is LocalHead, "only the pinned LocalHead type is accepted")
    require(head.second is None, "low-rank second factor is unsupported")
    require(
        sha(Path(semantic.__file__).read_bytes()) == SEMANTIC_SHA, "LocalHead source"
    )
    n, b = head.first.shape
    require(1 <= n <= 512 and 1 <= b <= 32, "direct head shape bounds")
    radius_values = vector(radii, n)
    require(all(value > 0 for value in radius_values), "radii must be positive")
    before = head.digest
    first = tuple(tuple(binary64(value) for value in row) for row in head.first)
    bias = tuple(binary64(value) for value in head.bias)
    exact_a = tuple(tuple(F.from_float(value) for value in row) for row in first)
    exact_b = tuple(F.from_float(value) for value in bias)
    exact_r = tuple(F.from_float(value) for value in radius_values)
    v = tuple(
        quantize_i16(Q * exact_r[i] * exact_a[i][k]) for i in range(n) for k in range(b)
    )
    c = tuple(quantize_i16(Q * value) for value in exact_b)
    w = tuple(Q if i == j else 0 for i in range(n) for j in range(n))
    values = w + (0,) * n + v + c
    artifact = struct.pack("<8sHHHHII", b"HMCELL3\0", 1, n, n, b, Q, len(values))
    artifact += struct.pack("<" + "h" * len(values), *values)
    error_terms = []
    for k in range(b):
        bias_error = abs(exact_b[k] - F(c[k], Q))
        coefficient_error = sum(
            (abs(exact_r[i] * exact_a[i][k] - F(v[i * b + k], Q)) for i in range(n)),
            F(0),
        )
        input_error = sum((F(abs(v[i * b + k]), 2 * Q * Q) for i in range(n)), F(0))
        error_terms.append(
            {
                "bias": fraction_pair(bias_error),
                "coefficient_l1": fraction_pair(coefficient_error),
                "input_rounding": fraction_pair(input_error),
                "total": fraction_pair(bias_error + coefficient_error + input_error),
            }
        )
    manifest = {
        "schema": SCHEMA,
        "target": "exact-rational-interpretation-of-direct-binary64-affine-head",
        "shape": [n, n, b],
        "Q": Q,
        "source_head_digest": before,
        "first_binary64_hex": [[value.hex() for value in row] for row in first],
        "bias_binary64_hex": [value.hex() for value in bias],
        "adapter": {
            "profile": ADAPTER,
            "radii_binary64_hex": [value.hex() for value in radius_values],
            "domain": "inclusive-coordinate-box",
            "rounding": "exact-floor-t-plus-one-half",
            "q24": "Q-times-rounded-normalized-Q12",
        },
        "artifact_sha256": sha(artifact),
        "artifact_bytes": len(artifact),
        "error_terms": error_terms,
        "implementation": {
            "exporter_sha256": sha(Path(__file__).read_bytes()),
            "semantic_sha256": SEMANTIC_SHA,
            "native_libraries_sha256": LIBRARIES,
        },
        "work": {
            "source_dense_terms_without_bias": n * b,
            "native_dot_terms": n * n,
            "native_output_terms_without_bias": n * b,
            "native_output_bias_terms": b,
            "native_dense_terms_without_bias": n * n + n * b,
            "native_two_ops_convention_with_output_bias": 2 * (n * n + (n + 1) * b),
            "rational_adapter_export_io_included": False,
            "physical_total_cost_claim": False,
        },
        "production_manifest_integrated": False,
        "machine_blas_error_certified": False,
    }
    require(head.digest == before, "source head changed during export")
    return ExportBundle(artifact, canonical(manifest))


def decode_hex(value):
    require(type(value) is str and len(value) <= 32, "binary64 hex field")
    result = binary64(float.fromhex(value))
    require(result.hex() == value, "noncanonical binary64 hex field")
    return result


def load_bundle(artifact, manifest, *, expected_binding):
    """Require a caller-retained identity and rederive the entire math descriptor.

    This consistency check does not authenticate the caller's expected identity.
    """
    require(type(manifest) is bytes and len(manifest) <= 4 * 1024**2, "manifest bounds")
    require(sha(manifest) == expected_binding, "export binding mismatch")
    parsed = parse_export_artifact(artifact)
    record = json.loads(manifest)
    require(
        type(record) is dict and canonical(record) == manifest, "canonical manifest"
    )
    require(record["schema"] == SCHEMA, "export schema")
    first, bias = record["first_binary64_hex"], record["bias_binary64_hex"]
    radii = record["adapter"]["radii_binary64_hex"]
    require(
        type(first) is list
        and len(first) == parsed.n
        and all(type(row) is list and len(row) == parsed.b for row in first)
        and type(bias) is list
        and len(bias) == parsed.b
        and type(radii) is list
        and len(radii) == parsed.n,
        "manifest parameter shape",
    )
    head = LocalHead(
        np.array(
            [[decode_hex(value) for value in row] for row in first], dtype=np.float64
        ),
        np.array([decode_hex(value) for value in bias], dtype=np.float64),
    )
    restored = export_head(head, [decode_hex(value) for value in radii])
    require(
        restored.artifact == artifact and restored.manifest == manifest,
        "artifact, radii, source, adapter, or exact error descriptor mismatch",
    )
    return restored
