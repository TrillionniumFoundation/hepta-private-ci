"""Numerical write receipt for the collaborative method's supported solver API."""

import torch


class SolverWrites:
    def __init__(self, originals):
        self.expected = {id(parameter): before.detach().cpu().clone()
                         for parameter, before in originals.values()}
        self.records = []

    def write(self, parameter, index, delta, additive, result):
        if parameter.requires_grad:
            raise ValueError("closed-form assignment requires a frozen parameter")
        identity = id(parameter)
        observed = parameter.detach().cpu()
        expected = self.expected.get(identity)
        if expected is None:
            expected = torch.zeros_like(observed)
        if not torch.equal(observed, expected):
            raise ValueError("a parameter changed outside the shared closed-form writer")
        target = parameter if index is None else parameter[index]
        with torch.no_grad():
            if index is None:
                parameter.copy_(target + delta if additive else delta)
            else:
                parameter[index] = target + delta if additive else delta
        self.expected[identity] = parameter.detach().cpu().clone()
        self.records.append({
            "written_values": delta.numel(),
            "normal_residual_max_abs": result["normal_residual_max_abs"],
            "target_residual_l2": result["target_residual_l2"],
        })

    def verify(self, model):
        for name, parameter in model.named_parameters():
            actual = parameter.detach().cpu()
            expected = self.expected.get(id(parameter))
            if expected is None:
                expected = torch.zeros_like(actual)
            if not torch.equal(actual, expected):
                raise ValueError(f"parameter {name} differs from its audited solver value")
        return {
            "enforced": True,
            "all_model_parameters_match_recorded_writes": True,
            "solver_assignments": len(self.records),
            "assignments": self.records,
        }
