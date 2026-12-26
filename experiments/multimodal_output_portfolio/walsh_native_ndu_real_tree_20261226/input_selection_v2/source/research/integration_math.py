"""Exact two-atom reference and one fixed continuous extension at real saved leaves."""
from fractions import Fraction as Q
import math
import struct
import numpy as np
import ntrain_parameters as parameters
from natural400_common import owned
from integration_inputs import paths

H=2.**-13
ATOL,RTOL=1e-8,2e-5
EXACT_TOL=Q.from_float(2e-12)
STRENGTH=2.**-6

def q(x):
    x=float(x)
    if not math.isfinite(x):raise ValueError("Finite reference input")
    return Q.from_float(x)

def exact_record(actual,expected):
    delta=abs(q(actual)-expected)
    return {"actual":float(actual),"actual_f64_be":struct.pack(">d",float(actual)).hex(),
            "expected":expected,"absolute_error_exact":delta,
            "tolerance_exact":EXACT_TOL,"passed":delta<=EXACT_TOL}

def reference_primal(primal):
    q0,p0,x0,x1,y0,y1=(q(struct.unpack(">d",bytes.fromhex(w))[0])
                      for w in primal["input_words"])
    total=q0+p0
    if min(q0,p0)<=0 or total<=0 or x0==x1:raise ValueError("Fixed two-atom fullrank domain")
    p=q0/total;r=p0/total
    mu=p*x0+r*x1;nu=p*y0+r*y1
    c=p*(x0-mu)**2+r*(x1-mu)**2
    b=p*(y0-nu)*(x0-mu)+r*(y1-nu)*(x1-mu)
    z=b/c
    # Independent two-support interpolation identity; not the native Cholesky.
    if z!=(y1-y0)/(x1-x0):raise AssertionError("Exact two-atom identity")
    wanted={"mean_increment":mu,"mean_utility":nu,"covariance":c,"cross_moment":b,
            "z":z,"normalized_weight_minus":p,"normalized_weight_plus":r}
    return {"kind":"exact_saved_word_population_reference",
        "input_words":primal["input_words"],"law_digest":primal["law_digest"],
        "checks":{name:exact_record(primal[name],value) for name,value in wanted.items()},
        "computed_C_not_forced_one":True,"reference_native_solver_calls":0}

def reference_reverse(request,returned):
    step=request["step"];primal=dict(step["native_primal"])
    q0,p0,x0,x1,y0,y1=(q(struct.unpack(">d",bytes.fromhex(w))[0])
                       for w in primal["input_words"])
    total=q0+p0;p=q0/total;r=p0/total
    nu=p*y0+r*y1;dx=x1-x0;dy=y1-y0
    mn=q(request["mean_utility_seed"]);zz=q(request["z_seed"])
    wanted={"weight_minus":mn*(y0-nu)/total,"weight_plus":mn*(y1-nu)/total,
            "increment_minus":zz*dy/dx**2,"increment_plus":-zz*dy/dx**2,
            "utility_minus":mn*p-zz/dx,"utility_plus":mn*r+zz/dx,
            "duration_seconds":Q()}
    actual=returned["returned"]["native_return"]
    if (actual["law_digest"]!=primal["law_digest"] or
            actual["estimate_digest"]!=primal["estimate_digest"]):
        raise ValueError("Reverse/reference same primal binding")
    return {"kind":"exact_two_atom_interpolation_vjp_reference",
        "law_digest":primal["law_digest"],"estimate_digest":primal["estimate_digest"],
        "mean_seed":mn,"z_seed":zz,
        "checks":{name:exact_record(actual[name],value) for name,value in wanted.items()},
        "raw_weight_normalization_derivative":True,"reference_native_solver_calls":0}

def references(obj,native_rows):
    first=[]
    for key,step in obj.implicit_steps.items():
        for row,scalar in enumerate(step.steps):
            first.append({"path":key[0],"action":key[1],"row":row,
                          **reference_primal(dict(scalar.native_primal))})
    rev=[];pending=None
    for value in native_rows:
        if value.get("operation")!="native_c0_reverse":continue
        if value["phase"]=="request":
            if pending is not None:raise ValueError("Nested scalar reverse reference")
            pending=value
        elif value["phase"]=="returned":
            if pending is None:raise ValueError("Scalar reverse return without request")
            rev.append(reference_reverse(pending,value));pending=None
    if pending is not None or len(first)!=20 or len(rev)!=20:
        raise ValueError("Exactly twenty actual base scalar primal/reverse references")
    checks=[x for row in first+rev for x in row["checks"].values()]
    if len(checks)!=280:raise ValueError("Exact reference comparison count")
    return {"primal":tuple(first),"reverse":tuple(rev),"comparisons":len(checks),
            "passed":all(x["passed"] for x in checks),
            "maximum_absolute_error":max(float(x["absolute_error_exact"]) for x in checks),
            "no_old25_or10_tests_replayed":True}

def pattern(shape,offset):
    a=np.arange(math.prod(shape),dtype=np.int64).reshape(shape)
    return ((a+offset)%13-6).astype("<f8")/6.

def directions(fixture):
    p=parameters.from_owner(fixture["owner"]);out={}
    for j,name in enumerate(parameters.NAMES):
        a=p[name];d=pattern(a.shape,3*j+1)
        bound=16 if name in parameters.CONTROL_NAMES else 4
        d=np.where(np.abs(a)<=bound-2*H,d,0.)
        scale=math.sqrt(float(np.sum(d*d)))
        if scale==0:raise ValueError("Preregistered block direction has no interior support: "+name)
        out[name]=owned(d/max(1.,scale))
    embedding=fixture["embedding"];d=pattern(embedding.shape,11)
    # A fixed tangent to each supplied normalized embedding; no encoder call.
    dot=np.sum(d*embedding,axis=2,keepdims=True)
    norm=np.sum(embedding*embedding,axis=2,keepdims=True)
    if np.any(np.abs(norm-1)>5e-5):raise ValueError("Original embedding normalization margin")
    d-=dot/norm*embedding
    d/=max(1.,math.sqrt(float(np.sum(d*d))))
    missing=fixture["missing"];md=pattern(missing.shape,7)
    md=np.where((missing>=2*H)&(missing<=1-2*H),md,0.)
    md/=max(1.,math.sqrt(float(np.sum(md*md))))
    if not np.any(md):raise ValueError("No interior missing-fraction qualification direction")
    return {"parameters":out,"embedding":owned(d),"missing":owned(md),
        "word_count":sum(a.size for a in out.values()),"blocks":parameters.NAMES,
        "full_graph_missing_direction":False,
        "missing_direction_scope":"local admitted continuous input bridge, no visibility/mask edit"}

def shifted_owner(fixture,direction,t):
    p=parameters.from_owner(fixture["owner"])
    candidate={name:owned(p[name]+t*direction["parameters"][name]) for name in parameters.NAMES}
    parameters.admit(candidate)
    return parameters.make_owner(candidate)

def make_extension(base):
    out={}
    for j,path in enumerate(paths()):
        rows=[]
        for m,value in enumerate(base.nodes[path].head_tape.outputs):
            c=pattern(value.shape,j*7+m*3+1)
            for row in range(2):
                denom=float(np.sum(np.abs(c[row])))
                if denom<=0:raise ValueError("Nonzero complete head critic")
                c[row]*=STRENGTH/(4*denom)
            rows.append(owned(c))
        out[path]=tuple(rows)
    return out

def extension(tree,base,fixture,coefficients):
    gross={}
    for path in paths():
        now=tree.nodes[path].head_tape.outputs;old=base.nodes[path].head_tape.outputs
        a=[]
        for row in range(2):
            change=math.fsum(float(np.sum(c[row]*(x[row]-y[row])))
                for c,x,y in zip(coefficients[path],now,old))
            a.append(float(fixture["gross"][path][row])+change)
        gross[path]=owned(np.array(a,dtype="<f8"))
        if np.any(gross[path]<0) or np.any(gross[path]>1):
            raise ValueError("Fixed continuous leaf extension left original quality domain")
    return gross

def attach_leaf_bars(bars,coefficients):
    out=dict(bars);head={}
    for path in paths():
        g=bars["terminal_quality_bars"][path]
        head[path]=tuple(owned(g.reshape((2,)+(1,)*(c.ndim-1))*c) for c in coefficients[path])
    out["head_bars"]=head
    out["head_bar_scope"]="frozen_continuous_extension_of_saved_leaf_words_for_qualification_only"
    out["hard_codec_total_gradient_claimed"]=False
    return out

def pair_gradient(flat,upstream,direction):
    rows={n:float(np.sum(flat[n]*direction["parameters"][n])) for n in parameters.NAMES}
    embedding=float(np.sum(upstream["embedding"]*direction["embedding"]))
    return {"parameter_contributions":rows,"embedding_contribution":embedding,
            "analytic":math.fsum((*rows.values(),embedding)),
            "missing_bar_returned_but_no_discrete_mask_direction":True,
            "parameter_words":sum(x.size for x in flat.values())}

def finite_difference(plus,minus,analytic,h):
    v=(float(plus)-float(minus))/(2*h)
    bound=ATOL+RTOL*max(abs(v),abs(float(analytic)))
    return {"plus":float(plus),"minus":float(minus),"h":h,"central":v,
        "analytic":float(analytic),"absolute_error":abs(v-float(analytic)),
        "bound":bound,"passed":math.isfinite(v) and math.isfinite(analytic)
                              and abs(v-float(analytic))<=bound}

def saved_base_comparison(tree,fixture,obj):
    rows=[]
    def compare(label,a,b):
        if a.shape!=b.shape or a.dtype!=b.dtype:raise ValueError("Saved/base comparison shape")
        err=float(np.max(np.abs(a-b))) if a.size else 0.
        bound=1e-10+1e-10*float(np.max(np.abs(b))) if b.size else 1e-10
        rows.append({"label":label,"words":a.size,"maximum_error":err,"bound":bound,"passed":err<=bound})
    compare("input5",tree.input_tape.output,fixture["input_output"])
    for p in paths():
        node=tree.nodes[p];expected=fixture["expected"][p]
        for name,a in zip(("boundary","active","age","escape"),node.state.arrays()):
            compare(repr(p)+":"+name,a,expected["state"][name])
        compare(repr(p)+":readout16",node.readout_tape.output,expected["features"])
        compare(repr(p)+":policy",node.policy,expected["policy"])
        for m,a in enumerate(node.head_tape.outputs):
            compare(repr(p)+":head"+str(m),a,expected["head_outputs"][m])
        for action,step in node.signals.items():
            compare(repr(p)+":innovation"+str(action),step.probability_plus,expected["signal_plus"][action])
    old=[]
    for key,step in obj.implicit_steps.items():
        for row,scalar in enumerate(step.steps):
            for name in ("value","mean","z","denominator"):
                a=float(getattr(scalar,name));b=float(fixture["old_c0"][key][row][name])
                delta=abs(a-b)
                old.append({"path":key[0],"action":key[1],"row":row,"field":name,
                    "new_native_profile":a,"saved_original_closed_profile":b,
                    "absolute_error":delta,"bound":2e-12,"passed":delta<=2e-12})
    return {"physical":tuple(rows),"saved_c0":tuple(old),
            "same_words_claimed":False,"N8_to_N2_tolerance_not_new_head_qualification":True,
            "saved_c0_comparisons":len(old),"passed":all(x["passed"] for x in rows+old)}
