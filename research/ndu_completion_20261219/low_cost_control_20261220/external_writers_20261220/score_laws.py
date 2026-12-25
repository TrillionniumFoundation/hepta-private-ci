"""Score only completed external exports; no model inference or selection."""
import argparse
from pathlib import Path

import numpy as np

from contract import (SEEDS, cohort, completed, sha, require, read_npz,
                      write_npz, finish, frozen)
from law_codec import unpack
from metrics import load_evaluator, law_metrics, reference_metrics


def score(args):
    source, out = Path(args.export), Path(args.output)
    exported = completed(source, "hepta.external-writers.law-export.v1")
    require(exported["cohort_manifest_sha256"] == sha(Path(args.cohort) / "manifest.json")
            and exported["selection_sha256"] == frozen()["selection_sha256"],
            "Cohort or frozen selection changed after export")
    targets, _ = cohort(args.cohort, "targets")
    evaluator = load_evaluator(source, exported)
    out.mkdir(parents=True, exist_ok=False)
    for seed in SEEDS:
        gathered, start = {}, 0
        for name in exported["chunks"][str(seed)]:
            law = unpack(read_npz(source / name))
            end = start + len(law["id"])
            require(0 < end - start <= 64 and np.array_equal(law["id"], targets["id"][start:end]),
                    "Chunk/target identity or order mismatch")
            target = {key: value[start:end] for key, value in targets.items()}
            values = law_metrics(law, target, evaluator)
            values.update(reference_metrics(law["observed_pixels"], target, evaluator))
            for key, value in values.items():
                require(value.shape == (end - start,) and np.isfinite(value).all(), "Invalid score")
                gathered.setdefault(key, []).append(value)
            start = end
        require(start == len(targets["id"]), "Incomplete exported cohort")
        write_npz(out / f"{seed}.npz", id=targets["id"], label=targets["label"],
                  **{key: np.concatenate(values) for key, values in gathered.items()})
        print(f"Scored seed {seed}: {start} inputs", flush=True)
    require(exported["cohort_manifest_sha256"] == sha(Path(args.cohort) / "manifest.json"),
            "Cohort changed during scoring")
    cohort(args.cohort, "targets")
    finish(out, dict(schema="hepta.external-writers.scores.v1", scope="exact_320_leaf_expectation",
        retained_rows=len(targets["id"]), selected=exported["selected"],
        cohort_manifest_sha256=exported["cohort_manifest_sha256"],
        export_manifest_sha256=sha(source / "manifest.json"),
        targets_sha256=sha(Path(args.cohort) / "targets.npz"),
        model_inference_during_scoring=False, external_policy_selection=False,
        writer_ids_available=False, numpy_version=np.__version__))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("cohort", "export", "output"):
        parser.add_argument("--" + name, required=True)
    score(parser.parse_args())
