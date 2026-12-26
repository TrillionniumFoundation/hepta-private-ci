"""Masked batched support pairs; validation and storage are inherited unchanged."""
import numpy as np

from sparse_state import PAIR_LIMIT, SparseIntegerRidgeState


class VectorSparseState(SparseIntegerRidgeState):
    """Replace only local histogram construction, retaining the state contract."""

    def _increments(self, records):
        gram = np.zeros(self.width * self.width, dtype=np.int64)
        rhs = np.zeros(self.width * self.outputs, dtype=np.int64)
        largest = max((len(support) for support, _ in records), default=0)
        if largest:
            rows_per_chunk = PAIR_LIMIT // (largest * largest)
            for start in range(0, len(records), rows_per_chunk):
                chunk = records[start:start + rows_per_chunk]
                lengths = np.fromiter((len(row) for row, _ in chunk), dtype=np.intp)
                width = int(lengths.max())
                if not width:
                    continue
                columns = np.concatenate([row for row, _ in chunk])
                row_index = np.repeat(np.arange(len(chunk), dtype=np.intp), lengths)
                offsets = np.repeat(np.cumsum(lengths) - lengths, lengths)
                padded = np.zeros((len(chunk), width), dtype=np.intp)
                padded[row_index, np.arange(len(columns), dtype=np.intp) - offsets] = columns
                valid = np.arange(width, dtype=np.intp) < lengths[:, None]
                pair_grid = padded[:, :, None] * self.width + padded[:, None, :]
                pair_mask = valid[:, :, None] & valid[:, None, :]
                gram += np.bincount(pair_grid[pair_mask], minlength=gram.size)
                del pair_grid, pair_mask
                labels = np.fromiter((label for _, label in chunk), dtype=np.intp)
                rhs += np.bincount(columns * self.outputs + np.repeat(labels, lengths), minlength=rhs.size)
        return gram.reshape(self.width, self.width), rhs.reshape(self.width, self.outputs)
