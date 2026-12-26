"""Quarantine and repair diagnostics for a fixed archival E6 model.

Authority is the external pinned E6 digest and code, never model consensus.
"""
from copy import deepcopy
from hashlib import sha256
import json
from math import atanh
import numpy as np
from scipy.special import logit
if __package__:
    from . import flux
else:
    import flux

PIN="da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"
EPS=2e-11
KEYS=[(t,d) for t in (.25,.5,.75,1.5) for d in (-1,0,1)]
DERIVED=("physical","generators","tables")


def validate(a,shape):
    x=np.asarray(a)
    if x.dtype.kind not in "fiu" or x.shape!=shape or not np.isfinite(x).all():
        raise ValueError("unexpected tensor")
    return x


def schema(model):
    core=model["core"]
    if (model["family"]!="renewal" or model["n_grid"]!=31 or
        core["kind"]!="full_distribution_ctmc" or
        set(core)!={"raw","kind","optimizer_constraint",*DERIVED}):
        raise ValueError("unsupported model")
    validate(core["raw"],(8,))
    expected={"boundary","diffusion","gain","drift_bias","reset_plus","reset_minus",
              "recovery_rate","reset_sd"}
    if set(core["physical"])!=expected or set(core["generators"])!={"-1","0","1"}:
        raise ValueError("invalid physical fields")
    validate(list(core["physical"].values()),(8,))
    for a in core["generators"].values():
        validate(a,(33,33))
    if len(core["tables"])!=len(KEYS):
        raise ValueError("wrong number of blocks")
    for row,(t,d) in zip(core["tables"],KEYS):
        if (set(row)!={"dt","drive","matrix"} or type(row["drive"]) is not int or
                type(row["dt"]) is not float or (row["dt"],row["drive"])!=(t,d)):
            raise ValueError("incorrect table order or duplicated key")
        validate(row["matrix"],(33,33))


def outside(model):
    x=deepcopy(model)
    for k in ("raw",*DERIVED):
        del x["core"][k]
    return json.dumps(x,allow_nan=False,sort_keys=True,separators=(",",":"))


def regenerate(model,context):
    x=deepcopy(model)
    c=x["core"]
    law=context.load_independent(c["raw"],31)
    c["physical"]={k:float(v) for k,v in law.physical.items()}
    c["generators"]={str(d):law.generator(d).tolist() for d in (-1,0,1)}
    c["tables"]=[dict(dt=t,drive=d,matrix=law.transition(t,d).tolist()) for t,d in KEYS]
    return x


def differences(x,y):
    a,b=x["core"],y["core"]
    raw=np.flatnonzero(np.asarray(a["raw"])!=np.asarray(b["raw"])).tolist()
    phys=sorted(k for k in a["physical"] if abs(a["physical"][k]-b["physical"][k])>EPS)
    gen=[int(d) for d in a["generators"] if
         flux.maxabs(np.asarray(a["generators"][d])-b["generators"][d])>EPS]
    changed=[]
    for pos,(left,right) in enumerate(zip(a["tables"],b["tables"],strict=True)):
        if flux.maxabs(np.asarray(left["matrix"])-right["matrix"])>EPS:
            changed.append(pos)
    return dict(raw=raw,physical=phys,generators=gen,tables=changed)


def table_semantics(model):
    c=model["core"]
    residual=[]
    for row in c["tables"]:
        q=np.asarray(c["generators"][str(row["drive"])])
        try:
            _,_,p=flux.first(q,row["dt"])
        except ValueError:
            return "invalid_generator"
        residual.append(flux.maxabs(p-row["matrix"]))
    return "absorbing_first_hit" if max(residual)<=EPS else "not_absorbing_first_hit"


def diagnose(model, context, codec, authority=None):
    """Returns (report, replacement or None). A rejected case has no replacement."""
    try:
        schema(model)
        own=regenerate(model,context)
        errors=differences(model,own)
        observed=table_semantics(model)
        rest=outside(model)
    except (ValueError, KeyError, TypeError, ArithmeticError, IndexError):
        return dict(status="reject_schema"),None
    report=dict(self_mismatch=errors,table_pattern=observed)
    if authority is None:
        return dict(report,status="quarantine_no_authority"),None
    if sha256(authority).hexdigest()!=PIN:
        return dict(report,status="reject_bad_authority"),None
    parent=codec.decode(authority)
    schema(parent)
    expected=regenerate(parent,context)
    if any(differences(parent,expected).values()):
        raise ArithmeticError("reference generator does not match the trusted archive")
    if rest!=outside(parent):
        return dict(report,status="reject_other_fields"),None
    changed=differences(model,parent)
    report["against_pin"]=changed
    layers=[field for field in ("raw",*DERIVED) if changed[field]]
    if not layers:
        if codec.canonical(model)==codec.canonical(parent):
            return dict(report,status="unchanged"),None
        # Sub-tolerance differences need separate provenance before accepting bytes.
        return dict(report,status="reject_unrecognized_revision"),None
    if "raw" in layers:
        if not any(errors.values()):
            return dict(report,status="reject_coherent_revision"),None
        if layers!=["raw"]:
            return dict(report,status="reject_multiple_sources"),None
    # The parent raw is trusted even when the current raw disagrees. Recompute,
    # do not copy derived arrays. Exact parent bytes remain the rollback source.
    fixed=deepcopy(model)
    fixed["core"]["raw"]=deepcopy(parent["core"]["raw"])
    fixed=regenerate(fixed,context)
    if outside(fixed)!=rest or any(differences(fixed,parent).values()):
        raise ArithmeticError("rebuild failed")
    return dict(report,status="rebuilt",localized_fields=layers),fixed


def scaled_raw(physical, raw, scale):
    """An equivalent law using a different physical unit, inside the raw domain."""
    x=np.array(raw,dtype=float)
    a=(scale*physical["boundary"]-.8)/.4
    b=(scale*physical["diffusion"]-.35)/.45
    if not (0<a<1 and 0<b<1):
        raise ValueError("outside physical envelope")
    x[:4]=[logit(a),logit(b),atanh(scale*physical["gain"]/.9),
           atanh(scale*physical["drift_bias"]/.2)]
    return validate(x,(8,)).tolist()


def inject(parent,context):
    """Deterministic research faults confined to in-memory clones."""
    shifted=deepcopy(parent)
    shifted["core"]["raw"][2]*=-1
    z=regenerate(shifted,context)
    reset=deepcopy(parent)
    reset["core"]["raw"][4:6]=[-.95,.95]
    reset=regenerate(reset,context)
    scaled=deepcopy(parent)
    c=scaled["core"]
    c["raw"]=scaled_raw(c["physical"],c["raw"],1.025)
    scaled=regenerate(scaled,context)
    faults={"raw_only":shifted,"coherent_revision":z,"scale_alias":scaled}
    for label in ("physical_only","generator_only","stale_gain","stale_reset","absorbing","wrong_tag"):
        faults[label]=deepcopy(parent)
    faults["physical_only"]["core"]["physical"]["gain"]*=-1
    faults["generator_only"]["core"]["generators"]["1"]=deepcopy(z["core"]["generators"]["1"])
    faults["stale_gain"]["core"]["tables"]=deepcopy(z["core"]["tables"])
    faults["stale_reset"]["core"]["tables"]=deepcopy(reset["core"]["tables"])
    for row in faults["absorbing"]["core"]["tables"]:
        q=parent["core"]["generators"][str(row["drive"])]
        row["matrix"]=flux.first(q,row["dt"])[2].tolist()
    faults["wrong_tag"]["bank_semantics"]="absorb at first passage"
    return faults,reset
