"""Exact-real QP descriptions only; no model, codec, data loader or solver."""
from dataclasses import dataclass
from fractions import Fraction as Q
import hashlib
import math
import struct

FEATURES = 16
AUGMENTED = 17
BOX = Q(4)
ASCII_FIRST, ASCII_STOP = 33, 127
ACTIVE_TEXT = ASCII_STOP - ASCII_FIRST
TEXT_POSITIONS = 64
MAX_ROWS = 512
MAX_INPUT_BITS = 4096
OUTPUT_LENGTHS = {1: 3072, 2: 16000, 3: 12288}


def rational(value, label):
    if type(value) is int:
        value = Q(value)
    if type(value) is not Q:
        raise TypeError(label + " requires an exact Fraction or non-bool int")
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_INPUT_BITS:
        raise ValueError(label + " exceeds the declared input bit bound")
    return value


def exact_f64_words(raw, count, label):
    if type(raw) is not bytes or len(raw) != 8 * count:
        raise ValueError(label + " requires complete little-endian F64 bytes")
    values = struct.unpack("<" + "d" * count, raw)
    if not all(math.isfinite(x) for x in values):
        raise ValueError(label + " has nonfinite words")
    # These exact reals keep the represented input value, not IEEE operations.
    return tuple(Q.from_float(x) for x in values)


@dataclass(frozen=True)
class FeatureRow:
    identifier: str
    words: bytes

    def exact(self):
        if type(self.identifier) is not str or not self.identifier or len(self.identifier) > 256:
            raise ValueError("Bounded explicit row identifier required")
        return exact_f64_words(self.words, FEATURES, "feature row") + (Q(1),)

    def binding(self):
        self.exact()
        return {"identifier": self.identifier,
                "f64le_sha256": hashlib.sha256(self.words).hexdigest(),
                "bytes": len(self.words)}


@dataclass(frozen=True)
class SparseRow:
    """sum(coeff*x[index]) <= rhs; label retains coordinate/row provenance."""
    terms: tuple
    rhs: Q
    label: str


@dataclass(frozen=True)
class QP:
    """Closed rational polytope and positive diagonal minimum-change metric."""
    kind: str
    variables: tuple
    anchor: tuple
    metric_diagonal: tuple
    lower: tuple
    upper: tuple
    constraints: tuple
    provenance: tuple
    certificates: tuple

    def validate(self):
        n = len(self.variables)
        if not 1 <= n <= ACTIVE_TEXT * AUGMENTED or len(set(self.variables)) != n:
            raise ValueError("Unique bounded variable layout required")
        if any(type(x) is not tuple or len(x) != n for x in
               (self.anchor, self.metric_diagonal, self.lower, self.upper)):
            raise ValueError("Complete objective and box arrays required")
        for j in range(n):
            a = rational(self.anchor[j], "anchor")
            d = rational(self.metric_diagonal[j], "metric")
            lo, hi = rational(self.lower[j], "lower"), rational(self.upper[j], "upper")
            if lo != -BOX or hi != BOX or not lo <= a <= hi or d <= 0:
                raise ValueError("Original box, in-box anchor and positive metric required")
        if type(self.constraints) is not tuple or len(self.constraints) > MAX_ROWS * 93:
            raise ValueError("Bounded immutable sparse constraints required")
        for row in self.constraints:
            if type(row) is not SparseRow or type(row.terms) is not tuple:
                raise TypeError("Exact sparse row required")
            rational(row.rhs, "constraint rhs")
            last = -1
            for index, coeff in row.terms:
                if type(index) is not int or not last < index < n:
                    raise ValueError("Unique sorted in-range variable indices required")
                if rational(coeff, "coefficient") == 0:
                    raise ValueError("Zero terms must be omitted")
                last = index
        return self


def admitted_rows(rows):
    if type(rows) is not tuple or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError("One to 512 explicitly selected missing-coordinate rows required")
    if any(type(row) is not FeatureRow for row in rows):
        raise TypeError("Exact FeatureRow objects required")
    identifiers = [row.identifier for row in rows]
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("Duplicate row identifiers")
    return tuple(row.exact() for row in rows)


def objective_words(raw_anchor, diagonal, n):
    anchor = exact_f64_words(raw_anchor, n, "original head parameter words")
    if any(abs(x) > BOX for x in anchor):
        raise ValueError("Original head parameter outside [-4,4]")
    if type(diagonal) is not tuple or len(diagonal) != n:
        raise ValueError("Explicit positive diagonal required")
    metric = tuple(rational(x, "metric diagonal") for x in diagonal)
    if any(x <= 0 for x in metric):
        raise ValueError("Strictly positive metric diagonal required")
    return anchor, metric


def packed_head_row(weight16, bias1):
    """Preserve original sixteen weight words followed by the original bias."""
    exact_f64_words(weight16, FEATURES, "weight row")
    exact_f64_words(bias1, 1, "bias word")
    return weight16 + bias1


def sparse(coefficients):
    return tuple((j, value) for j, value in enumerate(coefficients) if value)


def fractions_json(value):
    """Exact review/export format; never decimal-round a constraint."""
    if type(value) is Q:
        return {"numerator": str(value.numerator), "denominator": str(value.denominator)}
    if type(value) is bytes:
        return {"bytes_hex": value.hex()}
    if type(value) in (tuple, list):
        return [fractions_json(x) for x in value]
    if type(value) is dict:
        return {str(k): fractions_json(v) for k, v in value.items()}
    if type(value) in (FeatureRow, SparseRow, QP):
        return {"type": type(value).__name__,
                **{key: fractions_json(item) for key, item in vars(value).items()}}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError("Unsupported exact export type")
