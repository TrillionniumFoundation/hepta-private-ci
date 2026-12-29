"""Train all frozen arms, seal all checkpoints, then open the new book."""
import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

HERE = Path(__file__).resolve().parent
NATURAL = HERE.parent / "natural_inputs"
sys.path.insert(0, str(NATURAL))

import numpy as np
import torch

from corpus import SPLITS, bigram_metrics, fit_bigram, load_book, sample_batch
from text_models import gradient_receipt, hcsn_types, parameter_change
from train_text import evaluate, tensor_batch, token_losses, write_json
from profiles import ARMS, SEEDS, create, restore
from confirm import load_confirmation, prefix_utility


def verify_freeze(repo):
    freeze_path = HERE / "SOURCE_FREEZE.json"
    freeze = json.loads(freeze_path.read_text())
    for name, expected in freeze["scientific_sources"].items():
        data = (Path(repo) / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("scientific source mismatch: " + name)
    return freeze, hashlib.sha256(freeze_path.read_bytes()).hexdigest()


def train_one(classes, arm, seed, chapters, output):
    model, metadata = create(classes, arm, seed)
    initial = {key: value.detach().clone() for key, value in model.named_parameters()}
    optimizer = torch.optim.AdamW(model.parameters(), lr=.003, weight_decay=.001)
    rng = np.random.default_rng(seed+100000)
    stream = hashlib.sha256()
    history = []
    best, best_step, selected = float("inf"), None, None
    started = time.perf_counter()
    gradient = None
    for step in range(101):
        if step > 0:
            model.train()
            x, y = sample_batch(chapters, SPLITS["train"], rng, 8, 256)
            stream.update(x.astype("<i8").tobytes()); stream.update(y.astype("<i8").tobytes())
            loss = token_losses(model, *tensor_batch(x, y)).mean()
            if not bool(torch.isfinite(loss)):
                raise FloatingPointError("nonfinite training loss")
            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            if gradient is None:
                gradient = gradient_receipt(model)
                if not gradient["all_three_groups_receive_gradient"]:
                    raise AssertionError("all three groups need finite nonzero gradient")
            norm = torch.nn.utils.clip_grad_norm_(model.parameters(), 5., error_if_nonfinite=True)
            optimizer.step()
        if step % 25 == 0:
            scores = evaluate(model, chapters, SPLITS["validation"], 8, 256, 2.)
            row = dict(step=step, validation=scores)
            if step:
                row.update(training_nll=float(loss.detach()), gradient_norm_before_clipping=float(norm))
            history.append(row)
            if scores["nll_nats_per_byte"] < best:
                best, best_step = scores["nll_nats_per_byte"], step
                selected = {key: value.detach().clone() for key, value in model.state_dict().items()}
    model.load_state_dict(selected)
    checkpoint = output / f"{arm}_{seed}.pt"
    torch.save(selected, checkpoint)
    changes = parameter_change(model, initial)
    record = dict(arm=arm, seed=seed, metadata=metadata, selected_step=best_step,
        checkpoint=checkpoint.name, checkpoint_sha256=hashlib.sha256(checkpoint.read_bytes()).hexdigest(),
        selected_on="Alice chapters IX-X mean NLL only", first_gradient=gradient, parameter_change=changes,
        selected_trained=best_step > 0 and changes["all_three_groups_changed"],
        history=history, training_steps=100, target_updates=204800, batch_stream_sha256=stream.hexdigest(),
        elapsed_seconds=time.perf_counter()-started)
    write_json(output / f"{arm}_{seed}_training.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("repo", "source", "confirmation", "output"):
        parser.add_argument("--"+name, required=True)
    args = parser.parse_args()
    repo, output = Path(args.repo).resolve(), Path(args.output).resolve()
    if output == repo or repo in output.parents:
        raise ValueError("private checkpoints must stay outside the repository")
    output.mkdir(parents=True, exist_ok=False)
    freeze, freeze_sha = verify_freeze(repo)
    torch.set_num_threads(2)
    torch.use_deterministic_algorithms(True)
    chapters, training_source = load_book(args.source, freeze["training_source_sha256"])
    classes = hcsn_types(repo)
    started = time.perf_counter()
    result = dict(schema="hepta.useful-memory-confirmation.v1", source_freeze_sha256=freeze_sha,
        training_source=training_source, training=[], confirmation=[], completed=False,
        environment=dict(python=platform.python_version(), numpy=np.__version__, torch=torch.__version__, device="cpu"))
    for seed in SEEDS:
        for arm in ARMS:
            result["training"].append(train_one(classes, arm, seed, chapters, output))
            write_json(output / "TRAINING.partial.json", result)
            print(json.dumps(dict(event="trained", arm=arm, seed=seed)), flush=True)
        streams = {r["batch_stream_sha256"] for r in result["training"] if r["seed"] == seed}
        if len(streams) != 1:
            raise AssertionError("matched training stream changed")
    seal = dict(schema="hepta.useful-memory-seal.v1", source_freeze_sha256=freeze_sha,
                training=result["training"], confirmation_read=False)
    seal_path = output / "TRAINING_SEAL.json"
    write_json(seal_path, seal)
    seal_sha = hashlib.sha256(seal_path.read_bytes()).hexdigest()
    fresh, windows, case_manifest = load_confirmation(args.confirmation, freeze["confirmation_source_sha256"])
    result.update(confirmation_manifest=case_manifest, training_seal_sha256=seal_sha,
                  all_checkpoints_sealed_before_confirmation=True)
    result["exact_confirmation_window_matches_in_training_chapters"] = sum(
        any(row.astype(np.uint8).tobytes() in chapters[i].tobytes() for i in SPLITS["train"]) for row in windows)
    bigram = fit_bigram(chapters)
    result["confirmation_bigram"] = bigram_metrics(fresh, tuple(fresh), bigram)
    for trained in result["training"]:
        checkpoint = output / trained["checkpoint"]
        if hashlib.sha256(checkpoint.read_bytes()).hexdigest() != trained["checkpoint_sha256"]:
            raise ValueError("sealed checkpoint changed")
        model = restore(classes, trained["metadata"], torch.load(checkpoint, weights_only=True, map_location="cpu"))
        scores = evaluate(model, fresh, tuple(fresh), 8, 256, 2.)
        utility = prefix_utility(model, windows)
        result["confirmation"].append(dict(arm=trained["arm"], seed=trained["seed"],
            checkpoint_sha256=trained["checkpoint_sha256"], book_metrics=scores, prefix_utility=utility,
            long_lag_mean_benefit_positive=all(r["wrong_minus_correct_mean"] > 0 for r in utility if r["lag"] in (128, 256))))
        write_json(output / "CONFIRMATION.partial.json", result)
    result["hybrid_comparisons"] = []
    for seed in SEEDS:
        rows = {r["arm"]: r for r in result["confirmation"] if r["seed"] == seed}
        difference = rows["hybrid_fast_slow"]["book_metrics"]["nll_nats_per_byte"] - rows["fast_baseline"]["book_metrics"]["nll_nats_per_byte"]
        result["hybrid_comparisons"].append(dict(seed=seed, hybrid_minus_fast_nll=difference,
            nll_degradation_at_most_point_01=difference <= .01,
            long_lag_mean_benefit_positive=rows["hybrid_fast_slow"]["long_lag_mean_benefit_positive"]))
    if hashlib.sha256(seal_path.read_bytes()).hexdigest() != seal_sha:
        raise ValueError("training seal changed during confirmation")
    result.update(completed=True, elapsed_seconds=time.perf_counter()-started,
        all_selected_checkpoints_trained=all(r["selected_trained"] for r in result["training"]),
        interpretation="One new same-author book; all seeds, arms, cases and negative comparisons retained. No four-modal, semantic-quality, NDU-control or wall-time advantage inference.")
    write_json(output / "RESULT.json", result)
    print(json.dumps(dict(event="completed", runs=len(result["confirmation"]), comparisons=result["hybrid_comparisons"])), flush=True)


if __name__ == "__main__":
    main()
