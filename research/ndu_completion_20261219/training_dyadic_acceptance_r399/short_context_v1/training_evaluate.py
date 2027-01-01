"""Development-heldout evaluation with exact private input/output retention."""
import torch
from training_models import KINDS, tensor_identity
from training_passes import forward_dataset
from training_law import value, common_value, content_summary


def evaluate(predictors, dataset, split, beta, meter, trace, evidence, arm, phase,
             input_receipts=None):
    if phase not in ("initial", "final") or split not in ("validation", "test"):
        raise ValueError("fixed heldout phase and split")
    if ((phase == "initial" and input_receipts is not None)
            or (phase == "final" and (type(input_receipts) is not dict
                                     or set(input_receipts) != set(KINDS)))):
        raise ValueError("initial input retention precedes final heldout evaluation")
    label = arm + "." + phase + "." + split
    result = forward_dataset(predictors, dataset, split, meter, evidence, label,
                             retain_predictions=True)
    own_u, own = value(result["y"], beta, trace, evidence, label + ".own")
    _, common = common_value(result["y"], beta, own_u, own, trace, evidence, label)
    record = dict(label=label, generation=result["generation"], split=split, phase=phase,
        own_objective=own, common_ndu_objective=common,
        content=content_summary(result["y"], result["losses"]),
        heldout_kind="development_heldout", used_for_step_selection=False)
    artifacts, private_inputs = {}, {}
    for index, kind in enumerate(KINDS):
        item = dataset[kind]
        lengths = item["lengths"]
        mask = (torch.ones_like(item["target"], dtype=torch.bool) if lengths is None else
                torch.arange(item["target"].shape[1], device=item["target"].device)[None, :]
                < lengths[:, None])
        bindings = dict(source=tensor_identity(item["source"]),
            target=tensor_identity(item["target"]), mask=tensor_identity(mask),
            lengths=None if lengths is None else tensor_identity(lengths),
            rows=list(item["rows"]))
        input_name = "HELDOUT_INPUT." + arm + "." + kind + "." + split + ".pt"
        if phase == "initial":
            artifact = evidence.tensors(input_name, dict(
                target=item["target"], mask=mask, lengths=lengths, rows=list(item["rows"]),
                normalized_inputs=bindings, generation=result["generation"]))
            private_inputs[kind] = dict(artifact=artifact, bindings=bindings)
        else:
            saved = input_receipts[kind]
            if (saved["bindings"] != bindings or input_name not in evidence.private_files
                    or saved["artifact"] != dict(file=input_name, **evidence.private_files[input_name])):
                raise ValueError("heldout target/mask/source identity differs from the initial evaluation")
            private_inputs[kind] = saved
        name = phase.upper() + "." + arm + "." + kind + "." + split + ".pt"
        artifacts[kind] = evidence.tensors(name, dict(
            reconstruction=result["predictions"][kind],
            per_example_mse=result["losses"][kind],
            continuation=result["y"][index * 64:(index + 1) * 64],
            lengths=item["lengths"], rows=list(item["rows"]),
            generation=result["generation"]))
    record["private_predictions"] = artifacts
    record["private_inputs"] = private_inputs
    evidence.document("EVALUATION." + label + ".json", record)
    return record
