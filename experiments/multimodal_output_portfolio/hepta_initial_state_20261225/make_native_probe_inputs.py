"""Eight fixed, label-free qualification inputs; no simulated phase outputs."""

import argparse
import json
import math
from pathlib import Path


def requests():
    features = ([0.17, -0.31, 0.48, 0.22, -0.63], [-0.7, 0.6, -0.2, 0.4, 0.1],
                [0.9, 0.8, 0.7, -0.6, -0.5], [0.0] * 5)
    for law in ("reset_deposit", "full_simplex"):
        for case, x in enumerate(features):
            model = [0.025 * (i % 17 - 8) for i in range(166)]
            adapter = [0.03 * (i % 13 - 6) for i in range(2400)]
            if law == "reset_deposit":
                adapter[48:] = [0.0] * 2352
            if case in (0, 3):
                adapter[:] = [0.0] * 2400
            if case == 3:
                for cell in range(8):
                    boundary = -0.425 + cell * 0.05
                    probability = (boundary + 0.45) / 0.4
                    model[68 + cell] = math.log(probability / (1.0 - probability))
            yield {"model_parameters": model, "encoder_parameters": adapter,
                   "law": law, "features": list(x),
                   "inputs": [[v + (0.0 if case == 0 else 0.03 * math.sin(t + j))
                               for j, v in enumerate(x)] for t in range(16)],
                   "initial_cotangent": [math.sin(i * 0.13) for i in range(400)]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("refusing to overwrite existing qualification inputs")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("".join(json.dumps(row, sort_keys=True, allow_nan=False) + "\n"
                                 for row in requests()))
