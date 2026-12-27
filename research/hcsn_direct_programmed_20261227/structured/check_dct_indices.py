"""Independent IDCT indexing comparison with bounded dense row blocks."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.fft import idct


def compare():
    rows = []
    for width in (64, 1024, 2048, 2560):
        indices = np.arange(width)
        values = np.random.default_rng(270101 + width).normal(size=(2, width))
        for layer in (0, 5):
            for amplitude, multiplier in ((.35, 3), (.125, 5), (.25, 7)):
                signs = np.where((indices + layer + multiplier) % 2 == 0, 1., -1.)
                transformed = np.roll(values * signs, (multiplier + 2) * (layer + 1), axis=-1)
                transformed = amplitude * np.roll(
                    idct(transformed, type=2, norm="ortho", axis=-1),
                    -multiplier * (layer + 1), axis=-1)
                columns = (indices + (multiplier + 2) * (layer + 1)) % width
                error = 0.0
                for start in range(0, width, 64):
                    positions = ((indices[start:start + 64] + multiplier * (layer + 1)) % width) + .5
                    dense = np.cos((np.pi / width) * positions[:, None] * columns[None, :]) * np.sqrt(2. / width)
                    dense[:, columns == 0] /= np.sqrt(2.)
                    dense *= amplitude * signs[None, :]
                    error = max(error, float(np.max(np.abs(
                        transformed[:, start:start + 64] - values @ dense.T))))
                if error >= 2e-12:
                    raise AssertionError("DCT direction or normalization differs")
                rows.append({"width": width, "layer": layer, "multiplier": multiplier, "max_error": error})
    return {"schema": "hcsn.structured.dct-index-review.v1",
            "reference": "independent SciPy orthonormal IDCT versus row-blocked explicit float64 matrix",
            "case_count": len(rows), "maximum_error": max(x["max_error"] for x in rows),
            "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = compare()
    with Path(args.output).open("x") as stream:
        stream.write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "cases"}))
