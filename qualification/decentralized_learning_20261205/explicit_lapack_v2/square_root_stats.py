"""Bounded QR statistics for one frozen coordinate system, without normal equations.

This is a numerical research implementation, not an authenticated contribution
protocol. Source identities prevent accidental double inclusion; they do not
establish consent, independent users, useful work, or resistance to Sybil attacks.
"""

from dataclasses import dataclass
import hashlib
import re

import numpy as np
from scipy.linalg.lapack import get_lapack_funcs


MAX_COLUMNS = 257
MAX_SOURCES = 65536
HEX = re.compile(r"[0-9a-f]{64}\Z")


def coordinate_id(encoder_digest, normalizer_digest, target_schema_digest):
    """Bind the actual feature map, its normalization and output meaning."""
    values = (encoder_digest, normalizer_digest, target_schema_digest)
    if any(not isinstance(v, str) or HEX.fullmatch(v) is None for v in values):
        raise ValueError("coordinate identities must be SHA256 hex digests")
    return hashlib.sha256(
        b"hepta.square-root-coordinates.v1\0"
        + b"".join(bytes.fromhex(v) for v in values)
    ).hexdigest()


def canonical_qr(values):
    """Use orthogonal transforms and a fixed sign convention; never form X.T@X."""
    arithmetic = np.asarray(values)
    if arithmetic.dtype not in (np.dtype("float32"), np.dtype("float64")):
        raise TypeError("QR arithmetic must be explicitly FP32 or FP64")
    geqrf = get_lapack_funcs("geqrf", (arithmetic,))
    expected = "s" if arithmetic.dtype == np.float32 else "d"
    if geqrf.typecode != expected:
        raise TypeError("LAPACK QR silently changed arithmetic")
    factored, _, _, info = geqrf(arithmetic, overwrite_a=False)
    if info != 0:
        raise ArithmeticError(f"LAPACK QR failed with info={info}")
    factor = np.triu(factored[: min(arithmetic.shape), :])
    signs = np.where(np.diag(factor) < 0, -1, 1).astype(factor.dtype)
    factor *= signs[:, None]
    if not np.isfinite(factor).all():
        raise ArithmeticError("nonfinite QR factor")
    return factor


@dataclass(frozen=True)
class SquareRootStats:
    coordinates: str
    source_ids: tuple
    factor: np.ndarray

    def __post_init__(self):
        if (
            not isinstance(self.coordinates, str)
            or HEX.fullmatch(self.coordinates) is None
        ):
            raise ValueError("invalid coordinate identity")
        ids = tuple(self.source_ids)
        if not 0 < len(ids) <= MAX_SOURCES or any(
            not isinstance(v, str) or HEX.fullmatch(v) is None for v in ids
        ):
            raise ValueError("invalid source identities")
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate source identity")
        values = np.asarray(self.factor)
        if (
            values.ndim != 2
            or values.dtype not in (np.dtype("float32"), np.dtype("float64"))
            or not 2 <= values.shape[1] <= MAX_COLUMNS
            or values.shape[0] != min(len(ids), values.shape[1])
            or not np.isfinite(values).all()
        ):
            raise ValueError("invalid square-root statistics")
        owned = values.copy()
        owned.flags.writeable = False
        object.__setattr__(self, "source_ids", tuple(sorted(ids)))
        object.__setattr__(self, "factor", owned)

    @classmethod
    def from_rows(cls, design, target, coordinates, source_ids, dtype=np.float64):
        x, y = np.asarray(design), np.asarray(target)
        ids = tuple(source_ids)
        if (
            x.ndim != 2
            or y.shape != (len(x),)
            or len(ids) != len(x)
            or not 1 <= x.shape[1] < MAX_COLUMNS
            or not 0 < len(x) <= MAX_SOURCES
            or not np.isfinite(x).all()
            or not np.isfinite(y).all()
            or np.dtype(dtype) not in (np.dtype("float32"), np.dtype("float64"))
        ):
            raise ValueError("invalid finite training rows")
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate source identity")
        with np.errstate(over="ignore"):
            augmented = np.column_stack((x, y)).astype(dtype)
        if not np.isfinite(augmented).all():
            raise ValueError("rows exceed arithmetic range")
        return cls(coordinates, ids, canonical_qr(augmented))

    def merge(self, other):
        if (
            self.coordinates != other.coordinates
            or self.factor.shape[1] != other.factor.shape[1]
            or self.factor.dtype != other.factor.dtype
        ):
            raise ValueError("incompatible coordinate system or arithmetic")
        if len(self.source_ids) + len(other.source_ids) > MAX_SOURCES:
            raise ValueError("source budget exceeded")
        if set(self.source_ids).intersection(other.source_ids):
            raise ValueError("overlapping contribution sources")
        return SquareRootStats(
            self.coordinates,
            self.source_ids + other.source_ids,
            canonical_qr(np.vstack((self.factor, other.factor))),
        )

    def solve(self, lam, relative_cutoff):
        """Minimize mean SSE + lam*||w_without_last_intercept||² in FP64.

        QR32 uses sgeqrf for local and merge factors; the final small SVD is FP64 in
        both protocols. This distinction is recorded by the experiment runner.
        The regularizer is introduced here once, after all data have merged.
        """
        if not np.isfinite(lam) or lam < 0 or not 0 < relative_cutoff < 1:
            raise ValueError("invalid penalty or singular-value cutoff")
        d = self.factor.shape[1] - 1
        penalty = np.diag(np.r_[np.ones(d - 1), 0.0])
        design = np.vstack(
            (
                self.factor[:, :d].astype(np.float64),
                np.sqrt(len(self.source_ids) * lam) * penalty,
            )
        )
        target = np.r_[self.factor[:, d].astype(np.float64), np.zeros(d)]
        weights, _, rank, singular = np.linalg.lstsq(
            design, target, rcond=relative_cutoff
        )
        if not np.isfinite(weights).all():
            raise ArithmeticError("nonfinite fitted head")
        return weights, int(rank), singular
