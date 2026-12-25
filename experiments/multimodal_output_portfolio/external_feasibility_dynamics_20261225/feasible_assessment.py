"""Shared forward with separately identified external and NDU reverse sweeps."""
from assessment import Evaluator, AttemptFailure
from counting import trace_calls, public_counts
from external_objective import evaluate as external_objective
from external_adjoint import gradients as external_gradients, ABLATIONS as EXTERNAL_ABLATIONS

def merged_counts(first, second):
    if first["scope"] != second["scope"] or set(first["counts"]) != set(second["counts"]):
        raise ValueError("Call-ledger scopes differ")
    return {"scope":first["scope"],"counts":{name:{key:first["counts"][name][key]+second["counts"][name][key]
            for key in first["counts"][name]} for name in first["counts"]}}

class FeasibleEvaluator(Evaluator):
    def assess(self, parameters, *, gradient=False, objective_kind="external",
               gradient_targets=None, ablation="complete"):
        if objective_kind not in ("external","ndu"):
            raise ValueError("One named mathematical loss is required")
        targets = (objective_kind,) if gradient and gradient_targets is None else tuple(gradient_targets or ())
        if (len(set(targets)) != len(targets) or any(x not in ("external","ndu") for x in targets)
                or (targets and objective_kind not in targets) or (gradient and not targets)):
            raise ValueError("Gradient targets must be explicit, unique mathematical losses")
        allowed = {"external":EXTERNAL_ABLATIONS,"ndu":self.reference.adjoint.ABLATIONS}
        if any(ablation not in allowed[name] for name in targets) or (not targets and ablation != "complete"):
            raise ValueError("An ablation must belong to every requested mathematical loss")
        base = super().assess(parameters,gradient=False)
        self.operation_records[-1]["parameters_sha256"] = base.metrics["parameters_sha256"]
        original = {"scope":self.operation_records[-1]["scope"],
                    "counts":self.operation_records[-1]["counts"]}
        external = None
        fulls, inputs, diagnostics = {}, {}, {}
        with trace_calls(self.reference,len(self.observed)) as trace:
            try:
                external = external_objective(self.reference,base.tree,base.objective.law,
                                              shared_ndu=base.objective)
                if abs(external.external_ce-base.metrics["external_root_ce"]) > 3e-13:
                    raise AssertionError("Independent physical CE and external objective differ")
                for name in targets:
                    if name == "external":
                        full, input_bar, diag = external_gradients(self.reference,base.tree,
                            external,self.anchor.provider,ablation=ablation)
                    else:
                        full, input_bar, diag = self.reference.adjoint.gradients(
                            base.tree,base.objective,self.anchor.provider,ablation=ablation)
                    fulls[name],inputs[name],diagnostics[name] = full,input_bar,diag
                self.anchor.validate(parameters)
            except Exception as error:
                combined = merged_counts(original,public_counts(trace))
                self.operation_records[-1].update(status="failed",**combined,
                                                  gradient_targets=list(targets))
                failure_trace = {**combined,"last_completed_state":trace.get("last_completed_state")}
                if failure_trace["last_completed_state"] is None:
                    failure_trace["last_completed_state"] = next(reversed(base.tree.nodes.values())).state
                raise AttemptFailure(error,failure_trace,base.tree) from error
        combined = merged_counts(original,public_counts(trace))
        self.operation_records[-1].update(**combined,gradient_targets=list(targets))
        base.calls = {"assessment_id":base.metrics["assessment_id"],**combined}
        base.external_objective = external
        base.named_gradients = fulls
        base.named_input_bars = inputs
        base.named_gradient_diagnostics = diagnostics
        base.full_gradient = fulls.get(objective_kind)
        base.input_bar = inputs.get(objective_kind)
        base.gradient_diagnostics = diagnostics.get(objective_kind)
        base.free_gradient = (self.anchor.restricted_gradient(base.full_gradient)
                              if base.full_gradient is not None else None)
        base.metrics.update(external_loss=external.loss,external_log_moment=external.log_moment,
            external_ce_adjoint_value=external.external_ce,gradient_objective_kind=objective_kind,
            gradient_targets=list(targets),
            complete_terminal_risk_credit_mass=float(external.terminal_weights.sum()))
        return base

