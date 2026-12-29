"""Fixed block-normalized research proposals; no adaptive line search."""
import math
import struct
import numpy as np
import ntrain_parameters as old
import walsh_tree_parameters as parameters
from natural400_common import owned,checked
from integration_inputs import paths
from finite_step_checks import compare_saved_returns

STEPS=(2.**-7,2.**-8,2.**-9)
GAIN_MARGIN=2.**-24

def word(x):
    x=float(x)
    if not math.isfinite(x):raise ValueError("Finite completed root value")
    return struct.pack(">d",x).hex()

def direction(values,gradient):
    parameters.admit(values);parameters.admit(gradient,bounded=False)
    out={};diagnostics={}
    for name in parameters.NAMES:
        g=gradient[name]
        maximum=float(np.max(np.abs(g)))
        if maximum==0.:
            d=np.zeros_like(g);scaled=0.;active=False;norm=0.
        else:
            scaled=math.sqrt(float(np.sum((g/maximum)**2)))
            if not math.isfinite(scaled) or scaled<1.:raise ValueError("Finite scaled L2")
            active=maximum>=1./scaled
            d=(g/maximum)/scaled if active else g.copy()
            norm=maximum*scaled if maximum<=np.finfo(np.float64).max/scaled else None
        checked(d,g.shape,"finite proposal direction")
        out[name]=owned(d)
        diagnostics[name]={"max_abs":maximum,"scaled_l2":scaled,"l2_if_representable":norm,
          "normalization_active":active,"rounded_direction_zero_words":int(np.count_nonzero(d==0.))}
    return {"parameters":out,"diagnostics":diagnostics,
        "embedding_updated":False,"missing_updated":False,"parameters_only":True}

def proposal(values,directions,step):
    if type(step) is not float or step not in STEPS:raise ValueError("One fixed trial step")
    parameters.admit(values)
    out={};clipped={};pair=[]
    for name in parameters.NAMES:
        if name=="initial_gain":lo,hi=.25,4.
        elif name=="initial_mix":lo,hi=0.,1.
        else:hi=16. if name in old.CONTROL_NAMES else 4.;lo=-hi
        raw=values[name]+step*directions["parameters"][name]
        checked(raw,values[name].shape,"finite unprojected proposal")
        value=np.clip(raw,lo,hi);out[name]=owned(value)
        clipped[name]=int(np.count_nonzero(raw!=value))
        pair.append(float(np.sum((value-values[name])*directions["parameters"][name])))
    owner=parameters.make_owner(out)
    return {"owner":owner,"parameters":out,"step":step,"clipped_words":clipped,
       "rounded_direction_pairing":math.fsum(pair),"production_adopted":False}

def extension(tree,fixture,anchor):
    # Same arithmetic sequence as the qualified extension. Only the old Tree
    # accessor is replaced by its authenticated saved full-head arrays.
    gross={}
    for path in paths():
        now=tree.nodes[path].head_tape.outputs;old=anchor["head_anchor"][path]
        a=[]
        for row in range(2):
            change=math.fsum(float(np.sum(c[row]*(x[row]-y[row])))
               for c,x,y in zip(anchor["coefficients"][path],now,old))
            a.append(float(fixture["gross"][path][row])+change)
        gross[path]=owned(np.array(a,dtype="<f8"))
        if np.any(gross[path]<0) or np.any(gross[path]>1):
            raise ValueError("Fixed continuous extension left original domain")
    return gross

def compare_endpoint(baseline,objective,owner,fee_check,step):
    value=float(objective.recursive_ndu)
    comparison=compare_saved_returns(word(baseline),word(value),word(GAIN_MARGIN))
    return {"step":step,"owner":owner.identity,"tree":objective.tree.identity,
      "objective":objective.identity,"recursive_ndu":value,
      "independent_moment_diagnostic":float(objective.external_ce),
      "complete_finite_return":True,"fee_check_passed":fee_check["passed"],
      "saved_return_comparison":comparison,
      "eligible_research_checkpoint":bool(fee_check["passed"] and comparison["strict_saved_return_improvement"]),
      "actual_hard_CE_eligible":False,"production_adopted":False}

def select(baseline_owner,baseline_value,rows):
    if type(rows) is not tuple or len(rows)!=3 or tuple(r["step"] for r in rows)!=STEPS:
        raise ValueError("All three fixed endpoint reports")
    best=0;value=float(baseline_value);owner=baseline_owner
    for i,row in enumerate(rows,1):
        if not row["complete_finite_return"] or not row["fee_check_passed"]:
            raise ValueError("Incomplete candidate cannot enter success menu")
        if row["eligible_research_checkpoint"] and row["recursive_ndu"]>value:
            best=i;value=row["recursive_ndu"];owner=row["owner"]
    return {"selected_index":best,"selected_owner":owner,"selected_recursive_ndu":value,
       "baseline_owner":baseline_owner,"baseline_recursive_ndu":float(baseline_value),
       "all_three_paid_reports":rows,"training_updates_committed":0,
       "proposed_research_checkpoint_only":True,"automatic_adoption":False,
       "scope":"finite completed saved-return menu for one fixed continuous leaf extension"}
