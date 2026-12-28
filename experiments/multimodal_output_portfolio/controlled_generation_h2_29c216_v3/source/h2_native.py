"""New H2 current-node binding and common child domain; original C0 arithmetic.

The original root-only module remains unchanged; all factors are fresh.
"""
from dataclasses import dataclass, fields
import hashlib
import json
import math
import sys
import weakref
from fractions import Fraction as F
import h2_contract as C
from modal_error_contract import whole_box
import hcsn_weighted_adapter as original
from native_c0_client import NativeClient, digest, fword

PROFILE="hepta.hcsn.modal4-native-c0.H2.v1"
_CLIENTS=weakref.WeakKeyDictionary()
_STEPS=weakref.WeakKeyDictionary()

def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode("ascii")

def _record(step):
    return {field.name:getattr(step,field.name) for field in fields(step)}

@dataclass(frozen=True)
class NativeScalarStep:
    value:float
    mean:float
    z:float
    denominator:float
    g_z:float
    residual:float
    weights:tuple
    coefficient_derivatives:tuple
    feature_derivatives:tuple
    monotonicity_margin:float
    probability_plus:float
    complement:float
    increments:tuple
    increment_probability_derivatives:tuple
    coefficients:tuple
    native_primal:tuple
    conditioning_digest:str
    whole_box:dict
    profile:str=PROFILE

def admit(adapter,qvi,*,live=False):
    if type(adapter) is not H2NativeAdapter or adapter not in _CLIENTS:
        raise TypeError("Live exact native research adapter required")
    client=_CLIENTS[adapter]
    if adapter.native_binding!=client.public_binding() or client.failed or (live and client.closed):
        raise ValueError("Native binding/session changed")
    original._module(adapter.q,original.QVI_SHA256)
    original._module(adapter.driver,original.DRIVER_SHA256)
    if adapter.q is not qvi:
        raise ValueError("Exact physical QVI module required")
    return adapter

class H2NativeAdapter(original.HcsnWeightedAdapter):
    """Same full-state preference map and cubic kernel, new numeric law profile.

    Only plain binding data are public. Popen, callbacks and live native
    factors remain outside the recorder-visible object graph.
    """
    def __init__(self,qvi_module,weighted_module,client):
        super().__init__(qvi_module,weighted_module)
        if type(client) is not NativeClient or client.failed or client.closed:
            raise TypeError("Already admitted bounded native session required")
        self.native_binding=client.public_binding()
        _CLIENTS[self]=client;_STEPS[self]={}

    def forward(self,state,children,probabilities_plus,*,bounds,current_fees,conditioning):
        admit(self,self.q,live=True)
        client=_CLIENTS[self]
        words=self._snapshot(state);n=len(words)
        if n!=1:raise ValueError("One current H2 node per native call")
        children=original._batch(children,n,"children")
        probabilities_plus=original._batch(probabilities_plus,n,"kernel probabilities")
        fees=tuple(original._finite(x,"current fee")
                   for x in original._batch(current_fees,n,"current fees"))
        if any(x<0 for x in fees):raise ValueError("Nonnegative outside fees")
        if (type(bounds) is not self.driver.ContinuationBox
                or (bounds.lower,bounds.upper)!=(-9/16,1.0)):
            raise ValueError("Explicit common H2 continuation box required")
        if type(conditioning) is not dict or set(conditioning)!={"tree_identity",
            "owner_identity","input_identity","node_identity","kernel_source_id","path","action",
            "probability_words","actuator_owner_identity","critic_owner_identity",
            "resource_policy_identity","modal_output_root_identity","recursion_profile","ce_reference"}:
            raise ValueError("Complete actual-tree conditioning binding")
        for name in ("tree_identity","owner_identity","input_identity",
                     "node_identity","kernel_source_id","actuator_owner_identity","critic_owner_identity",
                     "resource_policy_identity","modal_output_root_identity"):digest(conditioning[name])
        if (type(conditioning["path"]) is not tuple or len(conditioning["path"]) not in (0,1)
            or type(conditioning["action"]) is not int or conditioning["action"] not in (1,2,3,4)):
            raise ValueError("New H2 current-node conditioning required")
        C.path(conditioning["path"],terminal=False)
        if conditioning["recursion_profile"]!=C.PROFILE or conditioning["ce_reference"]!=C.CE_REFERENCE:
            raise ValueError("Explicit new recursion and normalization semantics")
        pvalues=tuple(original._finite(x,"kernel p") for x in probabilities_plus)
        if conditioning["probability_words"]!=tuple(fword(p) for p in pvalues):
            raise ValueError("Kernel probability words differ")
        features=tuple(tuple(2*(x-self.q.LOW)/self.q.SPAN-1 for x in row[:8]) for row in words)
        result=[]
        for row,(child,p,feature,fee) in enumerate(zip(children,pvalues,features,fees)):
            client.before_compute()
            if type(child) not in (tuple,list) or len(child)!=2 or not 1/16<=p<=15/16:
                raise ValueError("Two live interior branches required")
            ym,yp=tuple(bounds.value(x) for x in child)
            q=1.0-p
            # These are the declared unit-reference-clock increment words.
            # The native estimator still computes actual C; it never sets C=1.
            xm,xp=-math.sqrt(p/q),math.sqrt(q/p)
            slope=.5*(1/p+1/q)
            dx=(xm*slope,-xp*slope)
            coefficients=self.driver.coefficients_from_features(feature)
            margin=bounds.check(coefficients)
            exact_gate=whole_box(tuple(F.from_float(w) for w in (q,p)),
                tuple(F.from_float(x) for x in (xm,xp)),*C.COMMON_BOX,
                F.from_float(coefficients.rho),F.from_float(coefficients.cubic),
                F.from_float(coefficients.amplitude))
            binding=dict(conditioning,row=row,full_state_words=tuple(fword(x) for x in words[row]),
                         feature_words=tuple(fword(x) for x in feature),
                         child_words=(fword(ym),fword(yp)),
                         raw_weight_words=(fword(q),fword(p)),
                         increment_words=(fword(xm),fword(xp)),
                         current_fee_word=fword(fee),native_binding=self.native_binding,
                         duration_micros=1000000,clock_scope="h1_model_reference_not_QVI_or_wall")
            conditioning_digest=hashlib.sha256(_canonical(binding)).hexdigest()
            client.retain({"operation":"native_c0_scalar","phase":"request",
                "conditioning":binding,"conditioning_digest":conditioning_digest,
                "coefficients":(coefficients.rho,coefficients.cubic,coefficients.amplitude),
                "coefficient_raw":coefficients.raw,"increment_probability_derivatives":dx})
            primal=client.linearize(conditioning_digest,q,p,xm,xp,ym,yp)
            client.before_compute()
            mean,z=primal["mean_utility"],primal["z"]
            rho,kappa,amplitude=coefficients.rho,coefficients.cubic,coefficients.amplitude
            t=math.tanh(z);sech2=4*self.driver._sigmoid_derivative(2*z)
            rhs=mean-amplitude*t*t
            value,residual=self.driver._solve_cubic(rhs,rho,kappa)
            denominator=1+rho+3*kappa*value*value
            gz=-2*amplitude*t*sech2
            cb=(-value/denominator,-value**3/denominator,-t*t/denominator)
            rawbar=tuple(cb[j]*self.driver.SCALE[j]
                *self.driver._sigmoid_derivative(coefficients.raw[j]) for j in range(3))
            fb=tuple(math.fsum(rawbar[j]*self.driver.WEIGHT[i][j] for j in range(3))
                     for i in range(8))
            step=NativeScalarStep(value,mean,z,denominator,gz,residual,
                (primal["normalized_weight_minus"],primal["normalized_weight_plus"]),
                cb,fb,margin,p,q,(xm,xp),dx,(rho,kappa,amplitude),
                tuple(sorted(primal.items())),conditioning_digest,exact_gate)
            client.retain({"operation":"native_c0_scalar","phase":"returned",
                "step":_record(step),"outside_fee":fee,"net_value":value-fee,
                "old_closed_step_reused":False,"covariance_forced_to_one":False})
            scalars=(value,mean,z,denominator,gz,residual,*cb,*fb,value-fee)
            if (not all(math.isfinite(x) for x in scalars) or denominator<=0
                    or abs(residual)>32*sys.float_info.epsilon*(1+abs(rhs))):
                raise FloatingPointError("Native-profile cubic numerical admission")
            _STEPS[self][primal["handle"]]=step
            result.append(step)
        steps=tuple(result)
        return original.StateStep(self,words,features,steps,fees,
                                   tuple(s.value-fee for s,fee in zip(steps,fees)),profile=PROFILE)

    def pullback(self,step,value_bars):
        admit(self,self.q,live=True);client=_CLIENTS[self]
        if (type(step) is not original.StateStep or step.owner is not self
                or step.profile!=PROFILE or step.layout!=original.LAYOUT):
            raise ValueError("Actual native-profile StateStep required")
        bars=tuple(original._finite(x,"value bar")
                   for x in original._batch(value_bars,len(step.steps),"value bars"))
        children=[];probabilities=[];features=[];full=[]
        for scalar,bar in zip(step.steps,bars):
            if type(scalar) is not NativeScalarStep:
                raise ValueError("Native scalar type differs")
            primal=dict(scalar.native_primal)
            if _STEPS[self].get(primal["handle"]) is not scalar:
                raise ValueError("Exact issued native step required")
            mean_bar=bar/scalar.denominator
            z_bar=bar*scalar.g_z/scalar.denominator
            client.retain({"operation":"native_c0_reverse","phase":"request",
                "step":_record(scalar),"value_bar":bar,"mean_utility_seed":mean_bar,"z_seed":z_bar,
                "mean_increment_covariance_raw_cross_seeds":0,
                "old_closed_child_probability_vjp_called":False})
            returned=client.vjp(primal,mean_bar,z_bar)
            child=(returned["utility_minus"],returned["utility_plus"])
            inc=scalar.increment_probability_derivatives
            pbar=(returned["weight_plus"]-returned["weight_minus"]
                  +math.fsum((returned["increment_minus"]*inc[0],
                              returned["increment_plus"]*inc[1])))
            feature=tuple(bar*x for x in scalar.feature_derivatives)
            carry=tuple(2*x/self.q.SPAN for x in feature)+(0.0,)*392
            record={"native_return":returned,"children":child,"probability_plus":pbar,
                "features":feature,"full_state":carry,"current_fee":-bar,
                "coefficient_bars":tuple(bar*x for x in scalar.coefficient_derivatives),
                "duration_storage_bar":returned["duration_seconds"],
                "fixed_h1_no_physical_clock_derivative":True}
            client.retain({"operation":"native_c0_reverse","phase":"returned","returned":record})
            if (not all(math.isfinite(x) for x in (*child,pbar,*feature,*carry))
                    or (bar!=0 and any(x/bar<=0 for x in child))
                    or (bar==0 and any(x!=0 for x in child))
                    or returned["duration_seconds"]!=0):
                raise FloatingPointError("Native-profile complete cotangent admission")
            children.append(child);probabilities.append(pbar);features.append(feature);full.append(carry)
        return original.StatePullback(self,tuple(full),tuple(children),tuple(probabilities),
                                      tuple(-b for b in bars),tuple(features),profile=PROFILE)
