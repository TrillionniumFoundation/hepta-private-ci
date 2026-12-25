"""Only the frozen image_refiner output bias may differ between actual model roles."""
import numpy as np
import torch
from bias_fit import PIXELS, RADIUS, F, vector
from forward_ledger import need
from pinned_inputs import model_identity, raw

PARAMETER = "theta.image_refiner__2__bias"
KEY = "parameter::" + PARAMETER


class BiasEdit:
    def __init__(self, model, original_identity, proposed):
        self.model, self.original = model, dict(original_identity)
        need(model_identity(model) == self.original and KEY in self.original, "original_model_identity")
        self.parameter = dict(model.named_parameters())[PARAMETER]
        need(tuple(self.parameter.shape) == (PIXELS,) and self.parameter.dtype == torch.float64,
             "output_bias_shape")
        self.before = self.parameter.detach().clone()
        self.values = vector(proposed, "proposed_bias_f64")
        self.candidate = torch.tensor(self.values, dtype=torch.float64)
        self.assignments, self.candidate_identity, self.records = 0, None, []
        old = tuple(float(x) for x in self.before)
        need(all(abs(F.from_float(b) - F.from_float(a)) <= RADIUS
                 for a, b in zip(old, self.values)), "shared_parameter_radius")

    def __call__(self, role):
        need(role in ("baseline", "candidate") and not torch.is_grad_enabled()
             and not self.model.training
             and not any(p.requires_grad for p in self.model.parameters()), "frozen_role")
        current = model_identity(self.model)
        need(current == self.original or (self.candidate_identity is not None
             and current == self.candidate_identity), "no_unregistered_parameter_state")
        expected = self.before if role == "baseline" else self.candidate
        event = dict(index=self.assignments, role=role, copy_returned=False, validated=False)
        self.records.append(event)
        self.parameter.copy_(expected)
        event["copy_returned"] = True
        self.assignments += 1
        need(raw(self.parameter) == raw(expected), "exact_output_bias_copy")
        observed = model_identity(self.model)
        other = lambda table: {k: v for k, v in table.items() if k != KEY}
        need(other(observed) == other(self.original), "all_other_parameters_and_buffers_fixed")
        if role == "baseline":
            need(observed == self.original, "full_baseline_restoration")
        elif self.candidate_identity is None:
            self.candidate_identity = observed
        else:
            need(observed == self.candidate_identity, "same_single_proposal_each_time")
        event["validated"] = True
        return observed

    def candidate_array(self):
        need(self.candidate_identity is not None, "candidate_role_observed")
        return np.asarray(self.values, dtype=np.float64)

    def report(self):
        return dict(assignments=self.assignments, assignment_events=list(self.records),
                    original_identity=self.original, candidate_identity=self.candidate_identity,
                    current_identity=model_identity(self.model),
                    candidate_parameter=PARAMETER, optimizer_steps=0, analytic_proposals=1)
