"""Single-process NumPy reference for exact fixed-representation Cell CE.

No networking, model loading, optimizer, calibration, final test or benchmark.
Each Cell owns a disjoint logical shard and returns unnormalized sums. The
aggregator alone divides by global training/protection counts and adds ridge.
"""
from dataclasses import dataclass
import numpy as np


def _float_array(value, ndim, name):
    array = np.array(value, dtype=np.float64, copy=True)
    if array.ndim != ndim or not np.isfinite(array).all():
        raise ValueError(f"{name} must be finite and {ndim}-dimensional")
    array.setflags(write=False)
    return array


def _integers(value, name):
    original = np.asarray(value)
    if original.ndim != 1 or original.dtype.kind not in "iu":
        raise ValueError(f"{name} must be a one-dimensional integer array")
    array = np.array(original, dtype=np.int64, copy=True)
    array.setflags(write=False)
    return array


def _row_logsumexp(values):
    """Includes the empty outside-class set, whose log mass is -infinity."""
    if values.shape[1] == 0:
        return np.full(values.shape[0], -np.inf, dtype=np.float64)
    if values.shape[0] == 0:
        return np.empty(0, dtype=np.float64)
    peak = values.max(axis=1)
    return peak + np.log(np.exp(values - peak[:, None]).sum(axis=1))


@dataclass(frozen=True)
class CellSums:
    training_rows: int
    protection_rows: int
    ce_value_sum: float
    ce_gradient_sum: np.ndarray
    ce_hvp_sum: np.ndarray | None
    protection_half_squared_sum: float
    protection_gradient_sum: np.ndarray
    protection_hvp_sum: np.ndarray | None


@dataclass(frozen=True)
class Evaluation:
    value: float
    gradient: np.ndarray
    hvp: np.ndarray | None
    training_rows: int
    protection_rows: int
    local: tuple


class Cell:
    """Fixed parent logits and coordinates; update only ordered `classes`.

    `hidden` has n x d rows, `parent_logits` has n x vocabulary rows,
    `labels` contains n full-vocabulary ids, and `protected_hidden` has m x d
    rows. Local n and/or m may be zero. Copies are made before freezing arrays.
    Row disjointness, common model provenance and coordinate meaning are caller
    premises; this numerical reference cannot authenticate contributed data.
    """
    def __init__(self, hidden, parent_logits, labels, protected_hidden, classes):
        self.hidden = _float_array(hidden, 2, "hidden")
        self.parent_logits = _float_array(parent_logits, 2, "parent_logits")
        self.labels = _integers(labels, "labels")
        self.protected_hidden = _float_array(protected_hidden, 2, "protected_hidden")
        self.classes = _integers(classes, "classes")
        self.n, self.d = self.hidden.shape
        self.m = self.protected_hidden.shape[0]
        self.vocabulary = self.parent_logits.shape[1]
        self.c = len(self.classes)
        if self.d < 1 or self.vocabulary < 1 or self.c < 1:
            raise ValueError("positive feature, vocabulary and writable dimensions required")
        if (self.parent_logits.shape[0] != self.n or len(self.labels) != self.n
                or self.protected_hidden.shape[1] != self.d):
            raise ValueError("row counts or feature coordinates differ")
        if (len(np.unique(self.classes)) != self.c
                or np.any(self.classes < 0) or np.any(self.classes >= self.vocabulary)):
            raise ValueError("classes must be distinct full-vocabulary ids")
        if np.any(self.labels < 0) or np.any(self.labels >= self.vocabulary):
            raise ValueError("label outside the complete vocabulary")
        outside = np.ones(self.vocabulary, dtype=bool)
        outside[self.classes] = False
        self._selected_parent = self.parent_logits[:, self.classes].copy()
        self._outside_logsumexp = _row_logsumexp(self.parent_logits[:, outside])
        self._parent_target = self.parent_logits[np.arange(self.n), self.labels].copy()
        self._selected_target = (self.labels[:, None] == self.classes[None, :]).astype(np.float64)
        for array in (self._selected_parent, self._outside_logsumexp,
                      self._parent_target, self._selected_target):
            array.setflags(write=False)

    def _direction(self, value, name):
        array = np.asarray(value, dtype=np.float64)
        if array.shape != (self.d, self.c) or not np.isfinite(array).all():
            raise ValueError(f"{name} must be finite with shape {(self.d, self.c)}")
        return array

    def raw_grams(self):
        return self.hidden.T @ self.hidden, self.protected_hidden.T @ self.protected_hidden

    def sums(self, delta, direction=None):
        """Return sums only; do not apply N/M normalization, beta, or ridge."""
        delta = self._direction(delta, "delta")
        direction = None if direction is None else self._direction(direction, "direction")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            change = self.hidden @ delta
            selected_logits = self._selected_parent + change
            logz = np.logaddexp(_row_logsumexp(selected_logits), self._outside_logsumexp)
            q = np.exp(selected_logits - logz[:, None])
            # Targets outside C get no logit update. Their selected one-hot row is zero.
            target = self._parent_target + (change * self._selected_target).sum(axis=1)
            ce_value = float((logz - target).sum())
            ce_gradient = self.hidden.T @ (q - self._selected_target)
            protected_change = self.protected_hidden @ delta
            protected_value = 0.5 * float(np.sum(protected_change * protected_change))
            protected_gradient = self.protected_hidden.T @ protected_change
            ce_hvp = protected_hvp = None
            if direction is not None:
                projected = self.hidden @ direction
                covariance_product = q * (projected - (q * projected).sum(axis=1)[:, None])
                ce_hvp = self.hidden.T @ covariance_product
                protected_hvp = self.protected_hidden.T @ (self.protected_hidden @ direction)
        return CellSums(self.n, self.m, ce_value, ce_gradient, ce_hvp,
                        protected_value, protected_gradient, protected_hvp)


class CellObjective:
    """Aggregate logical cells for one frozen objective, with positive global N/M."""
    def __init__(self, cells, beta, ridge):
        self.cells = tuple(cells)
        if not self.cells or not all(isinstance(cell, Cell) for cell in self.cells):
            raise ValueError("at least one Cell required")
        self.beta, self.ridge = float(beta), float(ridge)
        if not np.isfinite(self.beta) or self.beta < 0 or not np.isfinite(self.ridge) or self.ridge <= 0:
            raise ValueError("finite beta >= 0 and ridge > 0 required")
        first = self.cells[0]
        self.d, self.c = first.d, first.c
        for cell in self.cells:
            if ((cell.d, cell.vocabulary, cell.c) != (first.d, first.vocabulary, first.c)
                    or not np.array_equal(cell.classes, first.classes)):
                raise ValueError("all cells must share feature dimensions and ordered vocabulary/class ids")
        self.N = sum(cell.n for cell in self.cells)
        self.M = sum(cell.m for cell in self.cells)
        if self.N <= 0 or self.M <= 0:
            raise ValueError("this profile requires positive global training and protection counts")
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            raw = [cell.raw_grams() for cell in self.cells]
            gh = sum((x[0] for x in raw), np.zeros((self.d, self.d))) / self.N
            gp = sum((x[1] for x in raw), np.zeros((self.d, self.d))) / self.M
            q = self.beta * gp + self.ridge * np.eye(self.d)
        if not all(np.isfinite(array).all() for array in (gh, gp, q)):
            raise FloatingPointError("nonfinite global Gram or preconditioner")
        self.GH, self.GP, self.Q = gh, gp, q
        for array in (self.GH, self.GP, self.Q):
            array.setflags(write=False)

    def evaluate(self, delta, direction=None):
        delta = self.cells[0]._direction(delta, "delta")
        direction = None if direction is None else self.cells[0]._direction(direction, "direction")
        local = tuple(cell.sums(delta, direction) for cell in self.cells)
        zero = np.zeros((self.d, self.c))
        value = (sum(x.ce_value_sum for x in local) / self.N
                 + self.beta * sum(x.protection_half_squared_sum for x in local) / self.M
                 + 0.5 * self.ridge * float(np.sum(delta * delta)))
        gradient = (sum((x.ce_gradient_sum for x in local), zero.copy()) / self.N
                    + self.beta * sum((x.protection_gradient_sum for x in local), zero.copy()) / self.M
                    + self.ridge * delta)
        hvp = None
        if direction is not None:
            hvp = (sum((x.ce_hvp_sum for x in local), zero.copy()) / self.N
                   + self.beta * sum((x.protection_hvp_sum for x in local), zero.copy()) / self.M
                   + self.ridge * direction)
        if (not np.isfinite(value) or not np.isfinite(gradient).all()
                or hvp is not None and not np.isfinite(hvp).all()):
            raise FloatingPointError("nonfinite aggregate")
        return Evaluation(float(value), gradient, hvp, self.N, self.M, local)
