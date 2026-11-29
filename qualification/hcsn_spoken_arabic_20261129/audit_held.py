"""Independent replay of saved held scores, historical source check and descriptive paired differences."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
from scipy.special import logsumexp


EXPECTED = {"Train_Arabic_Digit.txt": "cecd3ee9951658e5391f0342e9b6467ba7c0e7ecff5c9012b9c1ed9f81b97bc6",
            "Test_Arabic_Digit.txt": "de40eac66ce18fca8924bad592002ee7ef646fc84d48b065ce21ac9f88946922"}
ARMS = ("original", "finite_volume", "gru", "attention", "frozen_ridge", "frozen_adam", "mfcc_ridge")
SEEDS = (71, 137, 263)
PAIRS = (("finite_volume", "original"), ("finite_volume", "gru"), ("finite_volume", "attention"),
         ("original", "gru"), ("original", "attention"), ("frozen_ridge", "frozen_adam"),
         ("frozen_ridge", "mfcc_ridge"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_test_rows(archive):
    with zipfile.ZipFile(archive) as zf:
        payloads = {}
        for member, expected in EXPECTED.items():
            paths = [entry for entry in zf.namelist() if Path(entry).name == member]
            if len(paths) != 1:
                raise ValueError(paths)
            content = zf.read(paths[0])
            if digest(content) != expected:
                raise ValueError(f"Historical-UCI source hash disagreement for {member}")
            blocks = []
            pending = []
            for line in content.splitlines() + [b""]:
                if line.strip():
                    pending.append(line.strip())
                elif pending:
                    blocks.append(digest(b"\n".join(pending)))
                    pending = []
            payloads[member] = blocks
    train, test = payloads["Train_Arabic_Digit.txt"], payloads["Test_Arabic_Digit.txt"]
    assert (len(train), len(test)) == (6600, 2200)
    assert (len(set(train)), len(set(test)), len(set(train) & set(test))) == (6518, 2175, 0)
    seen = set()
    unique = []
    for i, value in enumerate(test):
        if value not in seen:
            unique.append(i)
            seen.add(value)
    return np.asarray(unique)


def audit(seed_dirs, archive=None):
    unique = unique_test_rows(archive) if archive else None
    summaries = {}
    contrasts = {}
    for seed, path in zip(SEEDS, seed_dirs):
        report = json.loads((path / "result.json").read_text())
        seal = json.loads((path / "pre_held_seal.json").read_text())
        assert report["seed"] == seed
        for member, s in EXPECTED.items():
            assert report["dataset"]["files"][member]["sha256"] == s
        ids_path = path / "training_ids.npy"
        ids = np.load(ids_path, allow_pickle=False)
        regenerated = np.random.default_rng(seed + 10000).integers(0, 6600, size=(48, 24), dtype=np.int64)
        assert np.array_equal(ids, regenerated)
        assert digest(ids_path.read_bytes()) == report["optimization"]["sha256"]
        correct, losses = {}, {}
        for arm in ARMS:
            row = report["arms"][arm]
            if row["status"] != "COMPLETE":
                summaries.setdefault(arm, []).append({"seed": seed, "status": row["status"]})
                continue
            assert seal[arm]["weights_sha256"] == row["weights_sha256"]
            weights = path / (arm + (".pt" if arm in ARMS[:4] else ".npz"))
            assert digest(weights.read_bytes()) == row["weights_sha256"]
            predictions = path / (arm + "_held.npz")
            assert digest(predictions.read_bytes()) == row["prediction_sha256"]
            with np.load(predictions, allow_pickle=False) as values:
                logits = values["logits"].astype(np.float64)
                y = values["label"]
                assert np.array_equal(y, np.repeat(np.arange(10), 220))
                assert np.array_equal(values["predicted"], logits.argmax(1))
            correct[arm] = (logits.argmax(1) == y)
            losses[arm] = logsumexp(logits, axis=1) - logits[np.arange(len(y)), y]
            assert abs(correct[arm].mean() - row["accuracy"]) < 2e-15
            assert abs(losses[arm].mean() - row["nll"]) < 1e-10
            assert row["per_class_correct"] == correct[arm].reshape(10, 220).sum(axis=1).tolist()
            out = {"seed": seed, "status": "COMPLETE", "accuracy": row["accuracy"], "nll": row["nll"],
                   "fit_seconds": row["fit_seconds"], "charged_wall": row["charged_with_corpus_seconds"]}
            if "train_quadratic" in row:
                out["train_quadratic"] = row["train_quadratic"]
            if unique is not None:
                out["accuracy_unique_2175"] = float(correct[arm][unique].mean())
                out["nll_unique_2175"] = float(losses[arm][unique].mean())
            summaries.setdefault(arm, []).append(out)
        for a, b in PAIRS:
            if a not in correct or b not in correct:
                continue
            deltas = correct[a].astype(int) - correct[b].astype(int)
            contrasts.setdefault(a + "_minus_" + b, []).append({
                "seed": seed, "accuracy_delta": float(deltas.mean()), "nll_delta": float((losses[a]-losses[b]).mean()),
                "a_only": int((deltas > 0).sum()), "b_only": int((deltas < 0).sum()),
                "per_digit_accuracy_delta": deltas.reshape(10, 220).mean(axis=1).tolist()})
    means = {arm: {key: float(np.mean([row[key] for row in rows])) for key in ("accuracy", "nll", "charged_wall")}
             for arm, rows in summaries.items() if all(row["status"] == "COMPLETE" for row in rows)}
    return {"sources_match_prior_7149": True, "seeds": list(SEEDS), "mean": means, "per_seed": summaries,
            "paired_descriptive": contrasts, "within_test_duplicates_checked": 25 if unique is not None else None,
            "uncertainty": "no per-speaker identifiers; seed-level differences are descriptive"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("seed_dirs", nargs=3, type=Path, metavar="SEED_OUTPUT_IN_71_137_263_ORDER")
    parser.add_argument("--corpus-zip", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.seed_dirs, args.corpus_zip), indent=2, allow_nan=False))
