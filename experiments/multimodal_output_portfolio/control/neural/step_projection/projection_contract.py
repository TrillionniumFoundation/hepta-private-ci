"""Prospective constants; importing this file does not execute training."""
import hashlib
import json

BASE_SHA = "9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
BASE_RESULT = "4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138"
BASE_MANIFEST = "520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d"
REPAIR_SHA = "1b9fc429d1c57f712790f743b56057157ff509f80a3160d914ff30f8b6ab2563"
PREVIOUS_COMPACT_SHA = "cb388f6202b79f75036cc4a27170411ae67aa8faf49466ef9690c0be825f2aec"
BASE_SEEDS = (11, 23, 37)
MODES = ("hepta", "ordinary")
ARMS = ("native", "factor", "factor_projected")
APPLY = {"native": "primary", "factor": "mixed", "factor_projected": "projected"}
LAMBDA = 0.25
DIMS = (32, 32, 36, 108)
BATCH = 256
EPOCHS = 20
CANDIDATES = (0, 5, 10, 15, 20)
DIAGNOSTIC_STEPS = (1, 80, 160, 240, 320)
SPLITS = {"train": (4096, 12000101, False), "select": (1024, 12000202, False),
          "test": (1024, 12000303, False), "ood": (1024, 12000404, True)}
OPTIMIZER = {"lr": 0.001, "weight_decay": 0.0001, "betas": (0.9, 0.999),
             "eps": 1e-8, "amsgrad": False, "foreach": False}
CLIP_NORM = 1.0
TRAINABLE_PARAMETERS = 10396
INITIAL_INFERENCE_MAC = 10368
AUX_MAC = 144
PRIMARY_BACKWARD_MAC = 17952
AUXILIARY_BACKWARD_MAC = 5664
TRAIN_REQUEST_MAC = 34128


def aux_seed(seed):
    return 12001000 + seed


def shuffle_seed(seed, epoch):
    if epoch not in range(1, EPOCHS + 1):
        raise ValueError("epoch outside frozen schedule")
    return 12002000 + 1000 * seed + epoch


def generator_trainable(name):
    return not (name.startswith(("refine.", "core.gates.")) or name in {
        "core.recovery", "core.regeneration", "core.adaptation", "core.decay"})


def planned_cost():
    bases = len(BASE_SEEDS) * len(MODES)
    runs = bases * len(ARMS)
    steps = runs * EPOCHS * SPLITS["train"][0] // BATCH
    requests = runs * EPOCHS * SPLITS["train"][0]
    training_forward = requests * (INITIAL_INFERENCE_MAC + AUX_MAC)
    training_backward = requests * (PRIMARY_BACKWARD_MAC + AUXILIARY_BACKWARD_MAC)
    diagnostic_requests = runs * len(DIAGNOSTIC_STEPS) * 3 * BATCH
    diagnostic = diagnostic_requests * (INITIAL_INFERENCE_MAC + AUX_MAC)
    evaluation_requests = runs * (len(CANDIDATES) * SPLITS["select"][0]
                                  + SPLITS["test"][0] + SPLITS["ood"][0])
    evaluation = evaluation_requests * (INITIAL_INFERENCE_MAC + AUX_MAC)
    baseline_requests = bases * (SPLITS["test"][0] + SPLITS["ood"][0])
    baseline = baseline_requests * INITIAL_INFERENCE_MAC
    return {
        "training_forward_dense_macs": training_forward,
        "training_backward_dense_macs": training_backward,
        "training_forward_backward_dense_macs": training_forward + training_backward,
        "finite_step_diagnostic_forward_macs": diagnostic,
        "candidate_and_selected_evaluation_forward_macs": evaluation,
        "original_heldout_baseline_forward_macs": baseline,
        "all_forward_dense_macs": training_forward + diagnostic + evaluation + baseline,
        "all_forward_backward_dense_macs": training_forward + training_backward + diagnostic + evaluation + baseline,
        "all_linear_calls": steps * 19 + diagnostic_requests // BATCH * 19
                            + evaluation_requests // BATCH * 19 + baseline_requests // BATCH * 18,
        "actual_model_updates": steps,
        "shadow_adamw_steps": 2 * steps,
        "shadow_parameter_update_entries": 2 * steps * TRAINABLE_PARAMETERS,
        "actual_parameter_assignment_entries": steps * TRAINABLE_PARAMETERS,
        "projection_vectors": steps,
        "projection_dimension": TRAINABLE_PARAMETERS,
        "runs": runs, "steps_per_run": 320,
    }


def contract():
    return {"base_seeds": BASE_SEEDS, "modes": MODES, "arms": ARMS,
            "applied_candidate": APPLY, "shadow_mixed_lambda": LAMBDA,
            "splits": SPLITS, "epochs": EPOCHS, "batch": BATCH,
            "candidate_epochs": CANDIDATES, "finite_step_diagnostic_steps": DIAGNOSTIC_STEPS,
            "aux_seed_formula": "12001000 + base_seed",
            "shuffle_seed_formula": "12002000 + 1000 * base_seed + epoch",
            "optimizer": OPTIMIZER, "clip_norm": CLIP_NORM,
            "selection": "maximum mean select native U; earliest epoch exact tie",
            "ood_scope": "fresh samples from an already observed a=b=3 support hole",
            "scope": "fixed-budget synthetic mechanism test; no foundation-model or dynamic-NDU claim",
            "planned_cost": planned_cost()}


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()
