"""Plot one preselected synthetic example using its actual saved numeric arrays."""

import argparse
from hashlib import sha256
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def render(source, output):
    raw = Path(source).read_bytes()
    example = json.loads(raw)
    if (example["seed"], example["mode"], example["split"], example["example_index"]) != (11, "hepta", "test505", 0):
        raise ValueError("preview must use the predeclared seed 11 Hepta test505 example 0")
    values = [[np.asarray(v) for v in example[key]] for key in ("input", "target", "prediction")]
    logits = values[2][0].reshape(4, 8)
    probabilities = np.exp(logits - logits.max(axis=1, keepdims=True))
    values[2][0] = (probabilities / probabilities.sum(axis=1, keepdims=True)).reshape(-1)
    labels = ["Noisy input", "Clean target", "Neural output"]
    titles = ["Symbols: 4 positions, 8 classes", "Waveform: 32 samples", "Image: 6 x 6 pixels", "Video: three 6 x 6 frames"]
    figure, axes = plt.subplots(3, 4, figsize=(15, 7.7))
    for column in range(4):
        low = min(float(row[column].min()) for row in values)
        high = max(float(row[column].max()) for row in values)
        for row in range(3):
            axis = axes[row, column]
            data = values[row][column]
            if column == 1:
                axis.plot(np.arange(32), data, color="#166b98", linewidth=1.5)
                margin = .05 * max(1., high - low)
                axis.set_ylim(low - margin, high + margin)
                axis.set_xlim(0, 31)
                axis.grid(alpha=.18)
                axis.set_xlabel("Sample index")
            else:
                if column == 0:
                    data = data.reshape(4, 8)
                elif column == 2:
                    data = data.reshape(6, 6)
                else:
                    frames = data.reshape(3, 6, 6)
                    gap = np.full((6, 1), np.nan)
                    data = np.concatenate([frames[0], gap, frames[1], gap, frames[2]], axis=1)
                axis.imshow(data, cmap="viridis", vmin=low, vmax=high,
                            interpolation="nearest", aspect="auto")
                axis.set_yticks([])
                if column == 0:
                    axis.set_xticks(range(8))
                    if row in (1, 2):
                        tokens = np.asarray(values[row][column]).reshape(4, 8).argmax(axis=1)
                        axis.set_xlabel("Class IDs: " + " ".join(map(str, tokens)))
                elif column == 3:
                    axis.set_xticks([2.5, 9.5, 16.5], ["Frame 0", "Frame 1", "Frame 2"])
                else:
                    axis.set_xticks([])
            if row == 0:
                axis.set_title(titles[column], fontsize=10)
            if column == 0:
                axis.set_ylabel(labels[row], fontsize=11)
    figure.suptitle("Frozen Hepta generator with causal control: predetermined example", fontsize=15)
    figure.text(.5, .035,
                "Synthetic reconstruction only. Text output is a symbolic probability map; no natural-language or realistic media claim.\n"
                "Per-column scales are shared across input, target and prediction. Test noise 505, seed 11, example 0; no example selection.",
                ha="center", fontsize=10)
    figure.subplots_adjust(left=.08, right=.98, top=.90, bottom=.15, hspace=.52, wspace=.28)
    figure.savefig(output, dpi=150, metadata={"SourceSHA256": sha256(raw).hexdigest()})
    plt.close(figure)
    return {"source_sha256": sha256(raw).hexdigest(), "image_sha256": sha256(Path(output).read_bytes()).hexdigest(),
            "selected_example": {k: example[k] for k in ("seed", "mode", "split", "example_index")}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(render(args.source, args.output)))
