"""Fixed-epoch supervised fitting with validation-only selection and a budget."""

import hashlib
import time

import numpy as np
import torch

from model import make_model
from runtime_common import (BudgetExceeded, fingerprint, increment, load_test, metrics,
                            new_ledger, predict, save_json, save_npz, selection_key, timed)


def checkpoint(path, classifier, optimizer, record):
    content = {"model": classifier.state_dict(), "seed": record["seed"],
               "epochs_completed": record["epochs_completed"],
               "in_progress": record.get("in_progress"),
               "torch_rng": torch.get_rng_state(), "cuda_rng": torch.cuda.get_rng_state_all()}
    if optimizer is not None:
        content["optimizer"] = optimizer.state_dict()
    temporary = path.with_suffix(".tmp")
    torch.save(content, temporary)
    temporary.replace(path)


def fit(kind, seed, data, protocol, budget, output):
    output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    specification = protocol["training"]
    ledger = new_ledger()
    record = {"model": kind, "seed": seed, "status": "running", "epochs_completed": 0,
              "ledger": ledger, "history": [], "best_epoch": None, "best_validation": None,
              "first_validation_thresholds": {str(v): None for v in specification["validation_f1_thresholds"]},
              "test": None, "test_evaluations_started": 0}
    classifier = optimizer = None
    torch.cuda.reset_peak_memory_stats()
    record["cuda_baseline_allocated_bytes"] = torch.cuda.memory_allocated()
    try:
        budget.check()
        with timed(ledger, "setup"):
            classifier = make_model(kind, seed).to("cuda")
            record["initial_encoder_sha256"] = fingerprint(classifier)
            record["parameter_count"] = sum(p.numel() for p in classifier.parameters())
            optimizer = torch.optim.Adam(classifier.parameters(), lr=specification["learning_rate"],
                                         betas=tuple(specification["betas"]), eps=specification["epsilon"],
                                         weight_decay=specification["weight_decay"])
        for epoch in range(1, specification["epochs"] + 1):
            budget.check()
            generator = np.random.default_rng(np.random.SeedSequence([seed, epoch, 731]))
            order = generator.permutation(len(data["train_y"]))
            record["in_progress"] = {"epoch": epoch, "batches_completed": 0, "examples": 0, "loss_sum": 0.0}
            before_train = ledger["seconds"].get("training", 0.0)
            with timed(ledger, "training"):
                classifier.train()
                for offset in range(0, len(order), specification["batch_size"]):
                    budget.check()
                    indices = torch.as_tensor(order[offset:offset + specification["batch_size"]], device="cuda")
                    optimizer.zero_grad(set_to_none=True)
                    scores = classifier(data["train_x"][indices])
                    increment(ledger, "training_forward_calls")
                    increment(ledger, "training_examples", len(indices))
                    loss = torch.nn.functional.cross_entropy(scores, data["train_y"][indices])
                    if not torch.isfinite(loss):
                        raise ArithmeticError("nonfinite training loss")
                    loss.backward()
                    increment(ledger, "backward_calls")
                    gradients_finite = torch.stack([torch.isfinite(p.grad).all()
                                                    for p in classifier.parameters() if p.grad is not None]).all()
                    if not gradients_finite:
                        raise ArithmeticError("nonfinite training gradient")
                    optimizer.step()
                    increment(ledger, "optimizer_updates")
                    current = record["in_progress"]
                    current["batches_completed"] += 1
                    current["examples"] += len(indices)
                    current["loss_sum"] += float(loss.detach()) * len(indices)
            before_validation = ledger["seconds"].get("validation", 0.0)
            with timed(ledger, "validation"):
                scores = predict(classifier, data["validation_x"], specification["batch_size"],
                                 budget, ledger, "validation")
                validation = metrics(scores, data["validation_y"])
                increment(ledger, "validation_passes")
            row = {"epoch": epoch, "training_loss_online_before_each_batch_update": current["loss_sum"] / current["examples"],
                   "training_seconds": ledger["seconds"]["training"] - before_train,
                   "validation_seconds": ledger["seconds"]["validation"] - before_validation,
                   "validation": validation,
                   "permutation_sha256": hashlib.sha256(order.astype("<i8").tobytes()).hexdigest()}
            record["history"].append(row)
            record["epochs_completed"] = epoch
            record["in_progress"] = None
            improved = record["best_validation"] is None or selection_key(validation) < selection_key(record["best_validation"])
            if improved:
                record["best_epoch"], record["best_validation"] = epoch, validation
            for threshold in specification["validation_f1_thresholds"]:
                key = str(threshold)
                if record["first_validation_thresholds"][key] is None and validation["macro_f1"] >= threshold:
                    record["first_validation_thresholds"][key] = {
                        "epoch": epoch, "training_plus_validation_seconds": ledger["seconds"]["training"] + ledger["seconds"]["validation"],
                        "science_elapsed_seconds": budget.elapsed(), "validation_macro_f1": validation["macro_f1"]}
            with timed(ledger, "checkpoint"):
                checkpoint(output / "latest_training_state.pt", classifier, optimizer, record)
                if improved:
                    checkpoint(output / "best_model.pt", classifier, None, record)
                    save_npz(output / "best_validation_predictions.npz", scores=scores,
                                        labels=data["validation_y"])
            record["elapsed_seconds"] = time.perf_counter() - started
            save_json(output / "record.json", record)
            print(f"HAR {seed} {kind} epoch={epoch} val_f1={validation['macro_f1']:.6f}", flush=True)
        budget.check()
        with timed(ledger, "selection"):
            selected = torch.load(output / "best_model.pt", map_location="cuda", weights_only=True)
            classifier.load_state_dict(selected["model"])
        with timed(ledger, "test_preparation"):
            budget.check()
            test_x, test_y, test_subjects = load_test(data, "cuda")
        with timed(ledger, "test"):
            record["test_evaluations_started"] += 1
            test_scores = predict(classifier, test_x, specification["batch_size"], budget, ledger, "test")
            record["test"] = metrics(test_scores, test_y)
            increment(ledger, "test_passes")
        with timed(ledger, "checkpoint"):
            save_npz(output / "test_predictions.npz", scores=test_scores, labels=test_y,
                                predictions=test_scores.argmax(1), subjects=test_subjects,
                                official_window_indices=np.arange(len(test_y)))
        record["status"] = "complete"
    except Exception as error:
        record["status"] = "budget-exhausted" if isinstance(error, BudgetExceeded) else "failed"
        record["error"] = {"type": type(error).__name__, "message": str(error)}
        if classifier is not None and record["epochs_completed"] < specification["epochs"]:
            try:
                with timed(ledger, "checkpoint"):
                    checkpoint(output / "latest_training_state.pt", classifier, optimizer, record)
            except Exception as save_error:
                record["partial_save_error"] = str(save_error)
    record["elapsed_seconds"] = time.perf_counter() - started
    record["full_training_completed"] = record["epochs_completed"] == specification["epochs"]
    record["cuda_peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
    record["cuda_peak_reserved_bytes"] = torch.cuda.max_memory_reserved()
    save_json(output / "record.json", record)
    return record
