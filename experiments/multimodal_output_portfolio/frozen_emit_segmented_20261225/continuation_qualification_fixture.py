"""Fixed quadratic wiring fixture; no Hepta physical model calls."""
import hashlib
from types import SimpleNamespace
import numpy as np
from anchor import parameters_digest
from assessment import Assessment
from continuation_state import FlatStateWords

class QuadraticEvaluator:
    constructors=0
    def __init__(self,anchor,reference,observed):
        type(self).constructors+=1
        self.anchor,self.reference=anchor,reference
        self.observed=observed.copy()
        self.assessment_sequence=0;self.operation_records=[]
        n=len(observed)
        law=SimpleNamespace(content_digest=hashlib.sha256(observed.tobytes()).hexdigest(),
            probabilities=np.ones((n,1)),labels=np.zeros((n,1),dtype=np.int64),images=np.zeros((n,1,64)))
        self.emit=SimpleNamespace(
            state=FlatStateWords(np.zeros((n,400))),prepared=SimpleNamespace(encoded=np.zeros((n,5))),
            readout=np.zeros((n,8)),outputs=np.zeros((n,42)),law=law,
            leaf=SimpleNamespace(image=np.zeros((n,64)),probabilities=np.full((n,10),.1),value=np.zeros(n)),
            metrics={"root_recursive_utility":0.,"external_root_ce":0.,"mean_physical_work":3.},
            calls={"fixture_only":True,"physical_calls":0})
    def assess(self,parameters,*,gradient=False,ablation="complete"):
        self.anchor.validate(parameters)
        vector=self.anchor.free_vector(parameters)
        target=.9*self.anchor.free_vector()
        weights=np.geomspace(1e-4,.1,len(vector))
        delta=vector-target
        loss=float(.5*np.sum(weights*delta*delta));free=weights*delta
        index=self.assessment_sequence;self.assessment_sequence+=1
        pid=parameters_digest(parameters)
        calls={"assessment_id":index,"status":"completed","fixture_only":True,
               "parameters_sha256":pid,"gradient":gradient}
        self.operation_records.append(calls)
        metrics={"assessment_id":index,"parameters_sha256":pid,
                 "root_recursive_utility":-loss,"external_root_ce":-loss-.001,"fixture_only":True}
        paths=[{"context":i,"path":[],"work_units":4,"cost":.002,"mass":1.,
                "external_net_terminal_ce":-loss-.001} for i in range(len(self.observed))]
        full={k:np.zeros_like(v) for k,v in parameters.items()}
        full["body"][:68]=free[:68];full["driver_raw"][:]=free[68:].reshape(2,5)
        self.last_parameters=parameters
        return Assessment(parameters,None,None,paths,metrics,calls,
                          free if gradient else None,full if gradient else None,
                          np.zeros_like(self.observed) if gradient else None,
                          {"fixture_only":True} if gradient else None)

def fixture_reference(real_reference):
    def retain(arrays,prefix,parameters,tree,objective):
        arrays.update({prefix+"_fixture_parameter_"+k:v for k,v in parameters.items()})
    return SimpleNamespace(core=real_reference.core,support=SimpleNamespace(retain_model=retain))

class VetoEvaluator(QuadraticEvaluator):
    """Every actual candidate fails the declared external-value filter."""
    def assess(self,parameters,*,gradient=False,ablation="complete"):
        value=super().assess(parameters,gradient=gradient,ablation=ablation)
        delta=self.anchor.free_vector(parameters)-self.anchor.free_vector()
        value.metrics["external_root_ce"]=-float(np.sum(delta*delta))
        for row in value.paths:row["external_net_terminal_ce"]=value.metrics["external_root_ce"]
        return value
