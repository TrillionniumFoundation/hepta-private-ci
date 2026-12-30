"""Frozen small generator models. No candidate is run on import."""
from decimal import Decimal
import re
D = Decimal
GRID_COUNTS = (2, 4, 8, 16, 32, 64)
REFERENCE_STEPS = 4096
PRECISION = 96
NUMERIC_ALLOWANCE = D("1e-55")
ROOT_RESIDUAL_LIMIT = D("1e-70")
MODEL_SPECS = [
 {"name":"decay_bias","M":"1","beta":"0","rho":"1","lam":"0","R":"0","T":"1",
  "g":["-0.5"],"reference":"decay","actions":[[{"q":["0"],"r":"0"}]]},
 {"name":"scalar_nonlinear","M":"2","beta":"0.4","rho":"0.5","lam":"0.1","R":"0.2","T":"1",
  "g":["-1.5"],"reference":"euler","actions":[[{"q":["0"],"r":"-0.2"}]]},
 {"name":"two_state_linear","M":"2","beta":"0","rho":"0.3","lam":"0","R":"0.1","T":"1",
  "g":["-0.25","-1.75"],"reference":"two_state_linear",
  "actions":[[{"q":["0","0.5"],"r":"-0.1"}],[{"q":["1","0"],"r":"-0.1"}]]},
 {"name":"two_state_control","M":"2","beta":"0","rho":"0.5","lam":"0.1","R":"0.2","T":"1",
  "g":["-0.25","-1.75"],"reference":"euler",
  "actions":[[{"q":["0","0.1"],"r":"-0.05"},{"q":["0","0.9"],"r":"-0.2"}],
             [{"q":["0.2","0"],"r":"-0.1"},{"q":["0.8","0"],"r":"-0.15"}]]},
 {"name":"two_state_risk","M":"2","beta":"0.4","rho":"0.4","lam":"0.05","R":"0.1","T":"1",
  "g":["-0.05","-1.95"],"reference":"euler",
  "actions":[[{"q":["0","2"],"r":"-0.1"}],[{"q":["1","0"],"r":"-0.1"}]]},
 {"name":"three_state_control_risk","M":"2","beta":"0.3","rho":"0.4","lam":"0.05","R":"0.2","T":"1",
  "g":["-0.1","-1","-1.9"],"reference":"euler",
  "actions":[[{"q":["0","0.01","0.99"],"r":"-0.05"},{"q":["0","0.75","0.25"],"r":"-0.15"}],
             [{"q":["0.5","0","0.5"],"r":"-0.1"},{"q":["0.05","0","0.25"],"r":"-0.02"}],
             [{"q":["0.8","0.2","0"],"r":"-0.1"},{"q":["0.1","0.1","0"],"r":"-0.04"}]]},
 {"name":"risk_boundary","M":"1","beta":"1","rho":"0.5","lam":"0","R":"0.5","T":"1",
  "g":["-1","0"],"reference":"euler",
  "actions":[[{"q":["0","0"],"r":"-0.5"},{"q":["0","1"],"r":"-0.5"}],
             [{"q":["0","0"],"r":"-0.5"},{"q":["1","0"],"r":"-0.5"}]]},
 {"name":"three_state_zero_rates","M":"2","beta":"0.4","rho":"0.5","lam":"0.1","R":"0.2","T":"1",
  "g":["-2","-1","0"],"reference":"euler",
  "actions":[[{"q":["0","0","0"],"r":"-0.2"},{"q":["0","0","0"],"r":"-0.1"}],
             [{"q":["0","0","0"],"r":"-0.1"},{"q":["0","0","0"],"r":"-0.05"}],
             [{"q":["0","0","0"],"r":"-0.2"},{"q":["0","0","0"],"r":"-0.15"}]]}
]
def number(value):
    if type(value) is not str or len(value)>24 or re.fullmatch(r"-?\d+(?:\.\d+)?",value) is None:
        raise ValueError("bounded exact decimal literal")
    result=D(value)
    if not result.is_finite() or abs(result)>100:raise ValueError("bounded finite literal")
    return result

def model(spec):
    keys={"name","M","beta","rho","lam","R","T","g","reference","actions"}
    if type(spec) is not dict or set(spec)!=keys:raise ValueError("fixed model schema")
    z={k:number(spec[k]) for k in ("M","beta","rho","lam","R","T")}
    if (z["M"]<=0 or z["beta"]<0 or z["lam"]<0 or z["rho"]<=z["lam"] or z["R"]<0
            or z["T"]<=0 or z["beta"]*z["M"]>1):
        raise ValueError("profile domain")
    # This qualification uses a declared sufficient subset of the theorem's exact range condition.
    if z["R"]>(z["rho"]-z["lam"])*z["M"]:
        raise ValueError("qualification sufficient box gate")
    if type(spec["g"]) is not list or not 1<=len(spec["g"])<=3:
        raise ValueError("one to three states")
    g=tuple(map(number,spec["g"]));n=len(g)
    if any(v< -z["M"] or v>0 for v in g):raise ValueError("terminal box")
    if type(spec["actions"]) is not list or len(spec["actions"])!=n:
        raise ValueError("one action set per state")
    actions=[];rates=[]
    for i,choices in enumerate(spec["actions"]):
        if type(choices) is not list or not 1<=len(choices)<=2:
            raise ValueError("nonempty finite action set")
        row=[]
        for action in choices:
            if type(action) is not dict or set(action)!={"q","r"} or type(action["q"]) is not list:
                raise ValueError("action schema")
            q=tuple(map(number,action["q"]));r=number(action["r"])
            if len(q)!=n or any(x<0 for x in q) or q[i]!=0:
                raise ValueError("off-diagonal generator rates")
            if not -z["R"]<=r<=0:raise ValueError("running reward domain")
            row.append({"q":q,"r":r});rates.append(sum(q,D(0)))
        actions.append(tuple(row))
    if spec["reference"] not in ("decay","two_state_linear","euler","diagnostic"):
        raise ValueError("declared reference type")
    qbar=max(rates)
    z.update(name=spec["name"],g=g,n=n,actions=tuple(actions),qbar=qbar,
        delta_max=D(1) if qbar==0 else min(D(1),D(1)/qbar),
        kappa=z["rho"]-z["lam"],reference=spec["reference"])
    return z

def delta_guard(m,delta):
    if not isinstance(delta,D) or not delta.is_finite() or not 0<delta<=m["delta_max"]:
        raise ValueError("positive subprobability Euler time step")

MIXTURE_SPEC = {"name":"mixture_semantics","M":"1","beta":"1","rho":"1","lam":"0","R":"0","T":"1",
 "g":["-0.25","-0.75"],"reference":"diagnostic",
 "actions":[[{"q":["0","0"],"r":"0"},{"q":["0","2"],"r":"0"}],
            [{"q":["0","0"],"r":"0"}]]}
