"""Final-value reuse and parameter-movement checks."""
import torch
from training_models import parameters, value_identity, tensor_identity, group, configuration, canonical
from training_data import flat_tensors


def check_reusable_values(predictors, dataset, previous):
    fence = previous["fence"]
    if any(module.training for predictor in predictors.values() for module in predictor.modules()):
        raise ValueError("cached training values require deterministic eval mode")
    if (value_identity(predictors) != fence.values
            or {name: tensor_identity(p) for name, p in flat_tensors(dataset).items()} != fence.inputs
            or canonical(configuration(predictors)) != fence.configuration
            or not torch.equal(torch.get_rng_state(), fence.rng)):
        raise ValueError("cached training values no longer bind state/input/RNG")


def movements(predictors, initial):
    active, inactive = {}, {}
    for name, p in parameters(predictors).items():
        squared = float((p.detach() - initial[name]).square().sum())
        target, key = (active, group(name)) if p.requires_grad else (inactive, name)
        target[key] = target.get(key, 0.) + squared
    if any(value != 0. for value in inactive.values()):
        raise ValueError("inactive terminal gate/out changed")
    return dict(active_squared_l2_by_group=active, inactive_squared_l2_by_tensor=inactive,
                inactive_unchanged=True)
