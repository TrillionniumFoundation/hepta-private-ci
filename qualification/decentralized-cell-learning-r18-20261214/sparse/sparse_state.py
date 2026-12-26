"""Exact binary support histograms; no authority, persistence or owner changes."""
import numpy as np

from fast_guard import IntegerRidgeState as DenseState, reference

PAIR_LIMIT = 262_144


class SparseIntegerRidgeState(DenseState):
    """Preserve the inherited numerical API with owned sparse live rows."""

    def _increments(self, records):
        gram = np.zeros(self.width * self.width, dtype=np.int64)
        rhs = np.zeros(self.width * self.outputs, dtype=np.int64)
        gram_parts, rhs_parts, count = [], [], 0

        def flush():
            if gram_parts:
                gram[:] += np.bincount(np.concatenate(gram_parts), minlength=gram.size)
                rhs[:] += np.bincount(np.concatenate(rhs_parts), minlength=rhs.size)
                gram_parts.clear()
                rhs_parts.clear()

        for support, label in records:
            size = len(support) ** 2
            if count + size > PAIR_LIMIT:
                flush()
                count = 0
            if size:
                gram_parts.append((support[:, None] * self.width + support).ravel())
                rhs_parts.append(support * self.outputs + label)
                count += size
        flush()
        return gram.reshape(self.width, self.width), rhs.reshape(self.width, self.outputs)

    def add(self, identities, rows, labels):
        ids = reference._identifiers(identities)
        x = reference._binary_rows(rows, self.width)
        y = np.asarray(labels)
        if (len(ids) != len(x) or len(ids) > 65_536 or y.shape != (len(ids),)
                or y.dtype.kind not in "iu" or np.any(y >= self.outputs)
                or np.any(y < 0)):
            raise ValueError("invalid bounded update shapes or labels")
        if len(self._rows) + len(ids) > reference.MAX_ROWS or any(i in self._rows for i in ids):
            raise ValueError("duplicate sample or row bound exceeded")
        row_indices, columns = np.nonzero(x)
        ends = np.cumsum(np.bincount(row_indices, minlength=len(ids)))
        records = []
        for support, label in zip(np.split(columns, ends[:-1]), y):
            owned = np.array(support, dtype=np.intp, copy=True)
            owned.flags.writeable = False
            records.append((owned, int(label)))
        gram, rhs = self._increments(records)
        self._gram += gram
        self._rhs += rhs
        self._rows.update(zip(ids, records))
        self.version += 1

    def remove(self, identities):
        ids = reference._identifiers(identities)
        if len(ids) > 65_536 or any(i not in self._rows for i in ids):
            raise ValueError("removal must reference current unique samples")
        gram, rhs = self._increments([self._rows[i] for i in ids])
        self._gram -= gram
        self._rhs -= rhs
        for i in ids:
            del self._rows[i]
        self.version += 1
