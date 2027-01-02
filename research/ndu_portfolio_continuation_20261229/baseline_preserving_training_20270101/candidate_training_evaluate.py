"""Selected development validation and final-only, previously exposed test."""
import torch
from training_models import KINDS
from training_passes import forward_dataset
from training_law import value, common_value, content_summary
from retention_gate import ATOL, RTOL


def initial_predictions(arm, predictions, cache):
    if arm == "original_mean":
        cache["original_validation_predictions"] = predictions
    reference = cache.get("original_validation_predictions")
    if reference is None or set(predictions) != set(KINDS):
        raise ValueError("complete original validation predictions must precede candidate arms")
    rows = {}
    for kind in KINDS:
        actual, expected = predictions[kind], reference[kind]
        if (actual.dtype != torch.float64 or actual.shape != expected.shape
                or not torch.isfinite(actual).all() or not torch.isfinite(expected).all()
                or not torch.allclose(actual, expected, atol=ATOL, rtol=RTOL)):
            raise ValueError("zero-context initial validation output tensor preservation failed")
        rows[kind] = dict(elements=actual.numel(),
            maximum_absolute_difference=float((actual - expected).abs().max()), passed=True)
    return dict(passed=True, modalities=rows, atol=ATOL, rtol=RTOL,
        scope="actual_initial_validation_output_tensors", test_used=False,
        all_inputs_or_all_gradients_claim=False)


def evaluate(predictors, dataset, split, beta, meter, trace, evidence, arm, phase,
             initial_cache=None):
    label = arm + "." + phase + "." + split
    initial_validation = phase == "initial" and split == "validation"
    result = forward_dataset(predictors, dataset, split, meter, evidence, label,
                             retain_predictions=phase == "final" or initial_validation)
    own_u, own = value(result["y"], beta, trace, evidence, label + ".own")
    _, common = common_value(result["y"], beta, own_u, own, trace, evidence, label)
    record = dict(label=label, generation=result["generation"], split=split, phase=phase,
        own_objective=own, common_ndu_objective=common,
        content=content_summary(result["y"], result["losses"]),
        heldout_kind=("selected_development_validation" if split == "validation"
                      else "previously_exposed_development_test_final_evaluation_only"),
        used_for_step_selection=split == "validation")
    if initial_validation:
        if initial_cache is None:
            raise ValueError("initial output preservation cache required")
        record["initial_output_tensor_preservation"] = initial_predictions(
            arm, result["predictions"], initial_cache)
    if phase == "final":
        artifacts = {}
        for index, kind in enumerate(KINDS):
            name = "FINAL." + arm + "." + kind + "." + split + ".pt"
            artifacts[kind] = evidence.tensors(name, dict(
                reconstruction=result["predictions"][kind],
                per_example_mse=result["losses"][kind],
                continuation=result["y"][index * 64:(index + 1) * 64],
                lengths=dataset[kind]["lengths"], rows=list(dataset[kind]["rows"]),
                generation=result["generation"]))
        record["private_predictions"] = artifacts
    evidence.document("EVALUATION." + label + ".json", record)
    return record
