"""Original hidden-path oracle extended to independently obtain frame metadata."""
from fractions import Fraction as F

from frozen.path_oracle import posterior_from_paths


def original_history_metadata(material, history):
    """No prior-edit operation, posterior update or migration formula is called."""
    material.validate()
    if (type(history) is not tuple or len(history) > 8
            or any(type(x) is not int or x not in (-1, 1) for x in history)):
        raise ValueError("bounded original binary history required")
    model = material.model
    joint, evidence, visits = posterior_from_paths(model.atoms, model.weights, history)
    if evidence <= 0:
        raise ValueError("zero evidence in independent original-history oracle")
    if history:
        _, prefix_z, prefix_visits = posterior_from_paths(
            model.atoms, model.weights, history[:-1])
        _, positive_z, positive_visits = posterior_from_paths(
            model.atoms, model.weights, history[:-1] + (1,))
        conditional, forecast = evidence / prefix_z, positive_z / prefix_z
        visits += prefix_visits + positive_visits
    else:
        conditional, forecast = F(1), F(1, 2)
    return {"joint": joint, "evidence": evidence, "conditional": conditional,
            "forecast_before": forecast, "prior_sum": sum(material.raw_prior, F()),
            "cursor": len(history), "sequence": len(history),
            "hidden_path_visits": visits}
