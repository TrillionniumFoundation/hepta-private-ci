"""Export fixed external terminal laws without opening external targets."""
import argparse
from pathlib import Path

import numpy as np

from contract import (ARMS, SEEDS, BATCH, models, cohort, sha, checkpoint,
                      read_npz, write_npz, require, finish)
from frozen_generator import FrozenGenerator
from linear_actor import action_probabilities, visible_features
from law_codec import PAYLOAD, pack


def export(args):
    bundle, trained, out = map(Path, (args.bundle, args.training, args.output))
    prior, selected = models(bundle, trained, args.selection)
    data, _ = cohort(args.cohort, "inputs")
    cohort_hash = sha(Path(args.cohort) / "manifest.json")
    out.mkdir(parents=True, exist_ok=False)
    (out / "selection.json").write_bytes(Path(args.selection).read_bytes())
    (out / "evaluator.npz").write_bytes((bundle / "run/external_evaluator.npz").read_bytes())
    chunks = {}
    for seed in SEEDS:
        generator = FrozenGenerator(checkpoint(bundle, seed))
        parameters = {arm: read_npz(trained / f"{seed}_{arm}.npz") for arm in ARMS[:3]}
        chunks[str(seed)] = []
        for start in range(0, len(data["id"]), BATCH):
            end = min(start + BATCH, len(data["id"]))
            tree = generator.tree(data["x"][start:end])
            probabilities = {}
            for arm in ARMS[:3]:
                p = parameters[arm]
                probabilities[arm] = action_probabilities(visible_features(tree, arm),
                                                          (p["weight"], p["bias"]), greedy=True)
            original = generator.tree(data["x"][start:end], actor_macs=1536)
            require(all(np.array_equal(tree[key], original[key]) for key in PAYLOAD),
                    "Shared generator payload depends on actor fee")
            probabilities["original"] = generator.original_probabilities(original, greedy=True)
            arrays = pack(tree, probabilities, data["id"][start:end], data["x"][start:end, :64])
            name = f"{seed}_{start:06d}.npz"
            write_npz(out / name, **arrays)
            chunks[str(seed)].append(name)
        print(f"Exported seed {seed}: {len(data['id'])} inputs", flush=True)
    models(bundle, trained, args.selection)
    require(cohort_hash == sha(Path(args.cohort) / "manifest.json"), "Cohort changed during export")
    cohort(args.cohort, "inputs")
    finish(out, dict(schema="hepta.external-writers.law-export.v1", chunks=chunks,
        retained_rows=len(data["id"]), cohort_manifest_sha256=cohort_hash,
        training_manifest_sha256=sha(trained / "manifest.json"), train_sha256=prior["train_sha256"],
        selection_sha256=sha(args.selection), selected=selected["choices"],
        evaluation_targets_read=False, terminal_tree_enumerated=True, parameter_updates=0,
        payload_format="shared F64 images and generator/selected-actor probabilities; exact 320-leaf reconstruction",
        batch_size=BATCH, numpy_version=np.__version__))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("bundle", "training", "selection", "cohort", "output"):
        parser.add_argument("--" + name, required=True)
    export(parser.parse_args())
