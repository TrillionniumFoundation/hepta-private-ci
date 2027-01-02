"""Two explicit observation templates with outward binary64 distance bounds."""
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path

import numpy as np

MEMORY_SHA = "b04c03aaf1584acf4e46eac6e8f3945c0522ef8cf00f16c618ab0034a7ce05cf"
RADIUS = .125
SQUARED_RADIUS = RADIUS * RADIUS
INITIAL = ((0., 0.), (0., 0.))


@dataclass(frozen=True)
class Parameters:
    observations: np.ndarray
    responses: tuple

    @classmethod
    def load(cls, path):
        raw = Path(path).read_bytes()
        if hashlib.sha256(raw).hexdigest() != MEMORY_SHA:
            raise ValueError("frozen local-memory parameter identity")
        with np.load(path, allow_pickle=False) as archive:
            if set(archive.files) != {"observations", "responses"}:
                raise ValueError("only observation templates and response parameters allowed")
            x, y = archive["observations"], archive["responses"]
            if (x.shape != (2, 64, 32) or x.dtype != np.dtype("<f8")
                    or not np.isfinite(x).all() or np.any(abs(x) > 1)
                    or not np.all(np.isin(x[:, :, 0], (-1., 1.)))
                    or y.shape != (2,) or y.dtype != np.dtype("int8")
                    or y.tolist() != [1, -1]):
                raise ValueError("frozen memory shape/domain")
            if np.array_equal(x[0, :, 0], x[1, :, 0]):
                raise ValueError("distinct binary histories guarantee disjoint local balls")
            return cls(np.frombuffer(x.tobytes(), dtype="<f8").reshape(x.shape), tuple(int(v) for v in y))


def validate(bounds, owner_cursor):
    if type(bounds) is not tuple or len(bounds) != 2:
        raise ValueError("two memory prefix enclosures required")
    for pair in bounds:
        if (type(pair) is not tuple or len(pair) != 2
                or any(type(v) is not float or not math.isfinite(v) for v in pair)
                or not 0 <= pair[0] <= pair[1]):
            raise ValueError("finite ordered nonnegative memory bounds required")
    if owner_cursor == 0 and bounds != INITIAL:
        raise ValueError("fresh owner requires zero prefix distances")


def squared_difference_interval(value, center):
    if value == center:
        return 0., 0.
    difference = value - center
    left = math.nextafter(difference, -math.inf)
    right = math.nextafter(difference, math.inf)
    near = 0. if left <= 0 <= right else min(abs(left), abs(right))
    far = max(abs(left), abs(right))
    return max(0., math.nextafter(near * near, -math.inf)), math.nextafter(far * far, math.inf)


def update(bounds, observation, owner_cursor, parameters):
    validate(bounds, owner_cursor)
    if not 0 <= owner_cursor < 64:
        raise ValueError("observation frontier required for distance update")
    result, coordinates, newly_pruned = [], 0, 0
    for index, (lower, upper) in enumerate(bounds):
        if lower <= SQUARED_RADIUS:
            for value, center in zip(observation, parameters.observations[index, owner_cursor]):
                lo, hi = squared_difference_interval(float(value), float(center))
                coordinates += 1
                if hi != 0:
                    lower = max(0., math.nextafter(lower + lo, -math.inf))
                    upper = math.nextafter(upper + hi, math.inf)
                if lower > SQUARED_RADIUS:
                    newly_pruned += 1
                    break
        result.append((lower, upper))
    return tuple(result), coordinates, newly_pruned


def certified_response(bounds):
    """Inactive upper bounds cover their processed prefix only; lower bound excludes the ball."""
    matches = [i for i, (lower, upper) in enumerate(bounds)
               if lower <= SQUARED_RADIUS and upper <= SQUARED_RADIUS]
    if len(matches) > 1:
        raise ValueError("overlapping certified memory responses")
    return matches[0] if matches else None
