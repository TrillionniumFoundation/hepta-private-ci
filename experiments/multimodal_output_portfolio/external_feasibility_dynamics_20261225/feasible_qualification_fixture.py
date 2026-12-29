"""Fixed linear optimization/continuation fixtures; no physical model calls."""
from types import SimpleNamespace
import numpy as np
from assessment import Assessment
from anchor import parameters_digest
from continuation_qualification_fixture import QuadraticEvaluator,fixture_reference

class LinearEvaluator(QuadraticEvaluator):
    constructors=0
    kind="linear"
    def assess(self,parameters,*,gradient=False,objective_kind="external",gradient_targets=None,ablation="complete"):
        self.anchor.validate(parameters)
        v=self.anchor.free_vector(parameters);delta=float(v[0]-self.anchor.free_vector()[0])
        ce=.001*delta-.00025;utility=.002*delta
        slope=.001 if objective_kind=="external" else .002
        if self.kind in ("veto","reject_then_zero"):
            ce=.001 if delta==0 else 0.;utility=0.
            slope=.002 if self.kind=="veto" else 3.75e-18
        full={k:np.zeros_like(a) for k,a in parameters.items()}
        full["body"][0]=-slope
        free=self.anchor.restricted_gradient(full)
        index=self.assessment_sequence;self.assessment_sequence+=1
        pid=parameters_digest(parameters)
        calls={"assessment_id":index,"status":"completed","fixture_only":True,
               "parameters_sha256":pid,"gradient":gradient,"objective_kind":objective_kind}
        self.operation_records.append(calls)
        metrics={"assessment_id":index,"parameters_sha256":pid,"root_recursive_utility":utility,
            "external_root_ce":ce,"fixture_only":True,"selected_gradient_loss":objective_kind}
        paths=[{"context":i,"path":[],"work_units":4,"cost":.002,"mass":1.,
                "external_net_terminal_ce":ce} for i in range(len(self.observed))]
        return Assessment(parameters,None,None,paths,metrics,calls,
            free if gradient else None,full if gradient else None,
            np.zeros_like(self.observed) if gradient else None,{"fixture_only":True} if gradient else None)

class VetoEvaluator(LinearEvaluator):
    kind="veto"

class RejectThenZeroEvaluator(LinearEvaluator):
    kind="reject_then_zero"

