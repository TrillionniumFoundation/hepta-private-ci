"""Fixed development-heldout evaluation; never used to select an update."""
from training_models import KINDS
from training_passes import forward_dataset
from training_law import value, common_value, content_summary


def evaluate(predictors, dataset, split, beta, meter, trace, evidence, arm, phase):
    label = arm + "." + phase + "." + split
    result = forward_dataset(predictors, dataset, split, meter, evidence, label,
                             retain_predictions=phase == "final")
    own_u, own = value(result["y"], beta, trace, evidence, label + ".own")
    _, common = common_value(result["y"], beta, own_u, own, trace, evidence, label)
    record = dict(label=label, generation=result["generation"], split=split, phase=phase,
        own_objective=own, common_ndu_objective=common,
        content=content_summary(result["y"], result["losses"]),
        heldout_kind="development_heldout", used_for_step_selection=False)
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
