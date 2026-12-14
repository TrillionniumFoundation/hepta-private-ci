"""Frozen constants and algebraic accounting for direct generator repair v1.

This module has no Torch dependency and never executes scientific training.
"""
import hashlib
import json

BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
BASE_SEEDS = (11, 23, 37)
MODES = ("hepta", "ordinary")
ARMS = ("decoder_only", "initial_full", "initial_full_factor")
LAMBDA = {"decoder_only": 0.0, "initial_full": 0.0, "initial_full_factor": 0.25}
DIMS = (32, 32, 36, 108)
BATCH = 256
EPOCHS = 20
CANDIDATES = (0, 5, 10, 15, 20)
SPLITS = {"train": (4096, 990101, False), "select": (1024, 990202, False),
          "test": (1024, 990303, False), "ood": (1024, 990404, True)}
OPTIMIZER = {"lr": 0.001, "weight_decay": 0.0001, "betas": (0.9, 0.999),
             "eps": 1e-8, "amsgrad": False, "foreach": False}
CLIP_NORM = 1.0
INITIAL_INFERENCE_MAC = 10368
AUX_MAC = 144
TRAIN_REQUEST_MAC = {"decoder_only": 21792, "initial_full": 28464,
                     "initial_full_factor": 28464}
TRAINABLE_PARAMETERS = {"decoder_only": 6604, "initial_full": 10396,
                        "initial_full_factor": 10396}


def aux_seed(base_seed):
    return 991000 + base_seed


def shuffle_seed(base_seed, epoch):
    if epoch not in range(1, EPOCHS + 1):
        raise ValueError("epoch outside frozen schedule")
    return 992000 + base_seed + epoch


def generator_trainable(name, arm):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    if name.startswith("heads."):
        return True
    if arm == "decoder_only":
        return False
    if name.startswith("refine.") or name.startswith("core.gates."):
        return False
    if name in {"core.recovery", "core.regeneration", "core.adaptation", "core.decay"}:
        return False
    return True


def planned_cost():
    requests = SPLITS["train"][0] * EPOCHS
    runs_per_arm = len(BASE_SEEDS) * len(MODES)
    runs = runs_per_arm * len(ARMS)
    steps_per_run = requests // BATCH
    train_forward = runs * requests * (INITIAL_INFERENCE_MAC + AUX_MAC)
    train_dense = runs_per_arm * requests * sum(TRAIN_REQUEST_MAC.values())
    eval_requests = runs * (len(CANDIDATES) * SPLITS["select"][0]
                           + SPLITS["test"][0] + SPLITS["ood"][0])
    eval_forward = eval_requests * (INITIAL_INFERENCE_MAC + AUX_MAC)
    baseline_requests = runs_per_arm * (SPLITS["test"][0] + SPLITS["ood"][0])
    baseline_forward = baseline_requests * INITIAL_INFERENCE_MAC
    train_calls = runs * steps_per_run * 19
    eval_calls = eval_requests // BATCH * 19
    baseline_calls = baseline_requests // BATCH * 18
    return {
        "training_forward_dense_macs": train_forward,
        "training_forward_backward_dense_macs": train_dense,
        "training_backward_dense_macs": train_dense - train_forward,
        "candidate_and_selected_evaluation_forward_macs": eval_forward,
        "original_heldout_baseline_forward_macs": baseline_forward,
        "all_forward_dense_macs": train_forward + eval_forward + baseline_forward,
        "all_forward_backward_dense_macs": train_dense + eval_forward + baseline_forward,
        "training_linear_calls": train_calls,
        "candidate_and_selected_evaluation_linear_calls": eval_calls,
        "original_heldout_baseline_linear_calls": baseline_calls,
        "all_linear_calls": train_calls + eval_calls + baseline_calls,
        "optimizer_steps": runs * steps_per_run,
        "parameter_update_entries": runs_per_arm * steps_per_run * sum(TRAINABLE_PARAMETERS.values()),
        "steps_per_run": steps_per_run,
        "requests_per_run": requests,
        "runs": runs,
    }


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def contract():
    return {
        "base_seeds": BASE_SEEDS, "modes": MODES, "arms": ARMS,
        "auxiliary_coefficients": LAMBDA, "dimensions": DIMS,
        "batch": BATCH, "epochs": EPOCHS, "candidates": CANDIDATES,
        "splits": SPLITS, "optimizer": OPTIMIZER, "clip_norm": CLIP_NORM,
        "aux_seed_formula": "991000 + base_seed",
        "shuffle_seed_formula": "992000 + base_seed + epoch",
        "selection": "maximum mean IID select native utility; earliest epoch exact tie",
        "primary_loss": "mean(1-U) + lambda * three-factor mean cross entropy",
        "trainable_parameters": TRAINABLE_PARAMETERS,
        "train_request_macs": TRAIN_REQUEST_MAC, "planned_cost": planned_cost(),
    }

