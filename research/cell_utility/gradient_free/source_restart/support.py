"""Count structural witnesses without exporting individual supports or identities."""
from collections import Counter

import numpy as np


def profile(rows, labels, size):
    if (rows.ndim != 2 or not 1 <= size <= len(rows) or len(rows) % size
            or len(rows) != len(labels) or not np.isin(rows, (0, 1)).all()
            or not rows[:, -1].all() or not np.issubdtype(labels.dtype, np.integer)):
        raise ValueError("invalid binary groups")
    classes = coordinates = either = most_likely = identical = 0
    for start in range(0, len(rows), size):
        x, y = rows[start:start+size], labels[start:start+size]
        by_coordinate = np.any(x[:, x.sum(axis=0) == 1], axis=1)
        _, positions, counts = np.unique(y, return_inverse=True, return_counts=True)
        by_label = counts[positions] == 1
        classes += int(np.sum(by_label))
        coordinates += int(np.sum(by_coordinate))
        either += int(np.sum(by_label | by_coordinate))
        for cls in range(len(counts)):
            packed = np.packbits(x[positions == cls], axis=1)
            repeats = Counter(row.tobytes() for row in packed)
            most_likely += max(repeats.values())
            if len(repeats) == 1:
                identical += len(packed)
    return dict(rows=len(rows), size=size, groups=len(rows)//size, class_witness=classes,
                coordinate_witness=coordinates, union_witness=either, constant_slot=identical,
                oracle_numerator=most_likely, oracle_bound=most_likely/len(rows))
