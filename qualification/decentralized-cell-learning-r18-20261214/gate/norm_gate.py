"""Cached exact two-norm prefilter with the unchanged R17 Engine A row fallback."""
from collections import Counter
from math import isqrt
import sys
import time

import numpy as np
import fast_guard as frozen

COUNTERS = Counter()
DETAIL_CPU_NS = Counter()
CLOCK = time.process_time_ns
I64_MAX = (1 << 63) - 1


def reset_counters():
    COUNTERS.clear()
    DETAIL_CPU_NS.clear()


def _column_norms(residual):
    r = np.asarray(residual)
    if r.ndim != 2 or r.dtype.kind not in "iuO":
        raise ValueError("exact integer residual matrix required")
    if r.dtype.kind == "O" and any(
        not isinstance(v, (int, np.integer)) or isinstance(v, (bool, np.bool_))
        for v in r.flat
    ):
        raise ValueError("object residual entries must be integers")
    maximum = frozen._max_abs(r)
    if r.shape[0] * maximum * maximum <= I64_MAX:
        safe = r.astype(np.int64, copy=False)
        norms = (safe * safe).sum(axis=0, dtype=np.int64)
        COUNTERS["norm_build_i64_columns"] += r.shape[1]
    else:
        values = [sum(int(v) * int(v) for v in column) for column in r.T]
        norms = np.asarray(values, dtype=np.int64 if max(values, default=0) <= I64_MAX else object)
        COUNTERS["norm_build_python_columns"] += r.shape[1]
        if norms.dtype == np.int64:
            COUNTERS["norm_build_exact_i64_casts"] += 1
    norms.flags.writeable = False
    return norms


class CachedNormWitness:
    __slots__ = ("_base", "_u", "_u_max")

    def __init__(self, base):
        self._base = base
        self._u = None
        self._u_max = 0
        COUNTERS["wrapped_witnesses"] += 1
        if base.zero_rhs:
            COUNTERS["zero_rhs_witnesses"] += 1
            return
        started = CLOCK()
        self._u = _column_norms(base._residual)
        self._u_max = max((int(v) for v in self._u), default=0)
        storage = sys.getsizeof(self) + sys.getsizeof(self._u) + sys.getsizeof(self._u_max)
        if self._u.dtype.kind == "O":
            storage += sum(sys.getsizeof(v) for v in self._u)
        COUNTERS["norm_cache_builds"] += 1
        COUNTERS["norm_cache_array_bytes_built"] += self._u.nbytes
        COUNTERS["norm_cache_python_storage_bytes_built"] += storage
        COUNTERS["norm_cache_python_storage_bytes_peak"] = max(
            COUNTERS["norm_cache_python_storage_bytes_peak"], storage)
        DETAIL_CPU_NS["norm_build_ns"] += CLOCK() - started

    def __getattr__(self, name):
        return getattr(self._base, name)

    def decide(self, rows):
        if self._base.zero_rhs:
            COUNTERS["zero_rhs_delegations"] += 1
            return self._base.decide(rows)
        started = CLOCK()
        x = frozen.reference._binary_rows(rows, self._base._q.shape[0])
        if len(x) == 0:
            COUNTERS["empty_delegations"] += 1
            return self._base.decide(x)
        scores = self._base.scores(x)
        winners = scores.argmax(axis=1)
        h = x.sum(axis=1, dtype=np.int64)
        gaps = scores[np.arange(len(x)), winners, None] - scores
        bound_max = 4 * max(1, int(h.max())) * self._u_max
        ridge = self._base.ridge
        if bound_max <= I64_MAX:
            COUNTERS["coarse_i64_rows"] += len(x)
            norms = self._u.astype(np.int64, copy=False)
            bounds = 2 * h[:, None] * (norms[winners, None] + norms[None, :])
            threshold = isqrt(bound_max) // ridge
            valid = gaps > threshold
            small = (gaps > 0) & ~valid
            scaled = gaps[small] * ridge
            valid[small] = scaled * scaled > bounds[small]
            valid[np.arange(len(x)), winners] = True
            accepted = valid.all(axis=1)
        else:
            COUNTERS["coarse_python_rows"] += len(x)
            accepted = np.zeros(len(x), dtype=bool)
            for row, (best, row_h, row_gaps) in enumerate(zip(winners, h, gaps)):
                best, row_h = int(best), int(row_h)
                ua = int(self._u[best])
                valid = True
                for other, gap in enumerate(row_gaps):
                    if other == best:
                        continue
                    gap = int(gap)
                    if gap <= 0 or (gap * ridge) ** 2 <= 2 * row_h * (ua + int(self._u[other])):
                        valid = False
                        break
                accepted[row] = valid
        COUNTERS["coarse_examined_rows"] += len(x)
        COUNTERS["coarse_accepted_rows"] += int(accepted.sum())
        unresolved = np.flatnonzero(~accepted)
        DETAIL_CPU_NS["coarse_gate_ns"] += CLOCK() - started
        decisions = [None] * len(x)
        for row in np.flatnonzero(accepted):
            best = int(winners[row])
            decisions[int(row)] = frozen.Decision(best, best, "residual_certified")
        if len(unresolved):
            COUNTERS["frozen_fallback_calls"] += 1
            COUNTERS["frozen_fallback_rows"] += len(unresolved)
            before = CLOCK()
            remainder = self._base.decide(x[unresolved])
            DETAIL_CPU_NS["frozen_fallback_ns"] += CLOCK() - before
            for row, decision in zip(unresolved, remainder):
                decisions[int(row)] = decision
        return decisions


class IntegerRidgeState(frozen.IntegerRidgeState):
    def witness(self, weights, profile="binary64_exact"):
        base = super().witness(weights, profile)
        if profile != "q24_exact" or base.use_blas:
            return base
        return CachedNormWitness(base)


class ShadowWitness:
    """Qualification-only duplicate baseline evaluation; never a timing arm."""
    __slots__ = ("_gate",)

    def __init__(self, gate):
        self._gate = gate

    def __getattr__(self, name):
        return getattr(self._gate, name)

    def decide(self, rows):
        actual = self._gate.decide(rows)
        before = CLOCK()
        original = self._gate._base.decide(rows)
        DETAIL_CPU_NS["shadow_original_ns"] += CLOCK() - before
        COUNTERS["shadow_calls"] += 1
        COUNTERS["shadow_decisions"] += len(actual)
        if len(actual) != len(original):
            raise AssertionError("gate changed decision count")
        for index, (a, b) in enumerate(zip(actual, original)):
            if (a.action, a.proposed, a.reason) != (b.action, b.proposed, b.reason):
                COUNTERS["shadow_mismatches"] += 1
                raise AssertionError(("gate changed original Decision", index, a, b))
        return actual


class AuditedIntegerRidgeState(IntegerRidgeState):
    def witness(self, weights, profile="binary64_exact"):
        witness = super().witness(weights, profile)
        return ShadowWitness(witness) if isinstance(witness, CachedNormWitness) else witness
