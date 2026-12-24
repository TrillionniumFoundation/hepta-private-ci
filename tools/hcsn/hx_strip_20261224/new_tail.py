"""A second common suffix, fixed amplitude and unchanged temporal masks."""

import itertools
import json
from pathlib import Path
import sys

import numpy as np
from all_messages import batched


def run():
    words = np.array(list(itertools.product([-1, 1], repeat=8)))
    rng = np.random.default_rng(78432)
    late = 0.4 * np.sin(0.071 * np.arange(2048)) + 0.55 * rng.standard_normal(2048)
    y, err = batched(words, late, 0.025)
    return dict(mass_error=err, outputs=y.tolist())


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(json.dumps(run(), indent=2, allow_nan=False) + "\n")
