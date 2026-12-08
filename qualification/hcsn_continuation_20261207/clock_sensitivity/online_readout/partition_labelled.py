"""Read-only cache partition: remove all future and validation bytes from TRAIN."""
import argparse
import hashlib
import json
from pathlib import Path
import time

import numpy as np


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(args):
    began = time.perf_counter()
    if sha(args.features) != args.features_sha256:
        raise ValueError("full_feature_cache_pin")
    args.output.mkdir(parents=True, exist_ok=False)
    arrays = {}
    with np.load(args.features, allow_pickle=False) as source:
        for name in source.files:
            if name.endswith(("__initial_weight", "__initial_basis", "__scale", "__output_scale", "__old_train_x", "__old_train_y")):
                arrays[name] = source[name]
            elif name.startswith(("920811__", "920813__")) and name.endswith("__x"):
                arrays[name] = source[name][:, :64].copy()
            elif name.startswith(("920811__", "920813__")) and name.endswith("__y"):
                arrays[name] = source[name][:64].copy()
    np.savez_compressed(args.output / "LABELLED.npz", **arrays)
    record = {"schema": "hepta.label-exposure-partition.v1", "source_sha256": sha(__file__),
              "full_features_sha256": args.features_sha256, "labelled_sha256": sha(args.output / "LABELLED.npz"),
              "array_roster": sorted(arrays), "future_frames_excluded": [104, 168], "validation_excluded": True,
              "labelled_frames": [40, 104], "physical_frame_seconds": .025,
              "unique_new_labels_per_continuation": 64 * 4, "exposures_per_unique_label": 2,
              "fixed_exposure_order": "frame, coarse/fine dt, member",
              "equal_weight_per_exposure": True, "new_model_steps": 0, "new_fits": 0,
              "seconds": time.perf_counter() - began}
    (args.output / "PARTITION.json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--features", type=Path, required=True)
    parser.add_argument("--features-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    run(parser.parse_args())
