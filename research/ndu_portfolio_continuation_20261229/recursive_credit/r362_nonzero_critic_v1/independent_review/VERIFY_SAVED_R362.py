"""Independent R362 saved-data arithmetic audit.
Never imports/runs the candidate. No model/AD/training/sampling/root search.
Checks closed-form identities only at recorded iterates and saved interval endpoints.
"""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter, OrderedDict
from functools import lru_cache
import ast, hashlib, json, time
SRC=Path("/workspace/scratch/282018167c22/root_ndu_recovery/r362_critic_actual")
PROJECT=Path("/workspace/scratch/282018167c22/critic_certificate_peer_v1")
DST=Path(__file__).resolve().parent
COUNTS=Counter()
CONTEXT={}
START=time.monotonic()
P=192
GRID=1<<P
EPS=F(1,1<<128)
TERMS=40
SOURCE_PIN={"bytes":31199,"sha256":"a1c132d8b9b74906276fc53b10a51f1aa82e34eaebc653148467e3f8094af8a0"}
EXPECTED_PINS={
"STARTED.json":(994,"faff8b939fb8a37055401441cccd2659dcce0a290d457a144b7328e3161d2523"),
"TRAINING_TRACE.jsonl":(679304,"12cdbe093ead95c355856d22406f913dbb3a54e6ed2add9dcfe1b9d974447fb9"),
"CERTIFICATES.jsonl":(68832,"f6c169e0d4987569f91fccc514dbb6cdef49ef7cdc836ec56a80628af57d01e0"),
"NEGATIVE_CASES.jsonl":(5695,"f9489745b2db505e3e16865b70c55672a668c5683d9842d520af64775964976d"),
"RESULT.json":(404,"2eca08a252e00b84e1abd9bed9e0163ed6d0a19d785bd6e72ffdc4f18dc7501d"),
"FAILURE.json":(102,"e36c1c807667f51ac1faa9072b0c9df467005138003f5ff48968a834be5c3475"),
"WORK.json":(780,"65917b2d9b866c649fd719b42de3eee522126e3dde9e05272def32f616250e96"),
"FINAL_RECEIPT.json":(1035,"48d384edf69f82698d3b265052d589b471d650b86d287153383326fca23295b1"),
"stdout":(1088,"047b50c064fc72f736830524497d1833ec041cc2cbb3708a7467f5b50c6afcbf"),
"stderr":(0,"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855")}
def check(name,condition):
    COUNTS[name]+=1
    if not condition:raise AssertionError(json.dumps({"check":name,"context":CONTEXT},sort_keys=True))
    if sum(COUNTS.values())%256==0 and time.monotonic()-START>180:
        raise RuntimeError("saved-only arithmetic deadline")
def pin(b):return {"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()}
def encode(v):
    if isinstance(v,F):return str(v)
    if isinstance(v,dict):return {k:encode(x) for k,x in v.items()}
    if isinstance(v,(tuple,list)):return [encode(x) for x in v]
    return v
def canonical(v):return (json.dumps(encode(v),ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n").encode()
def digest(v):return hashlib.sha256(canonical(v)).hexdigest()
def fs(xs):return [F(x) for x in xs]
def pair(x):
    if isinstance(x,dict):return F(x["lo"]),F(x["hi"])
    if isinstance(x,tuple):return x
    v=F(x);return v,v
def plus(a,b):
    a,b=pair(a),pair(b)
    return a[0]+b[0],a[1]+b[1]
def minus(a,b):
    a,b=pair(a),pair(b)
    return a[0]-b[1],a[1]-b[0]
def times(a,b):
    products=[x*y for x in pair(a) for y in pair(b)]
    return min(products),max(products)
def over(a,b):
    b=pair(b)
    check("positive_interval_denominator",b[0]>0)
    return times(a,(1/b[1],1/b[0]))
def contains(a,b):
    a,b=pair(a),pair(b)
    return a[0]<=b[0]<=b[1]<=a[1]
def absup(a):return max(abs(v) for v in pair(a))
def round192(a):
    lo,hi=pair(a)
    return F((lo.numerator*GRID)//lo.denominator,GRID),F(-((-hi.numerator*GRID)//hi.denominator),GRID)
def pmul(a,b):return round192(times(a,b))
def padd(a,b):return round192(plus(a,b))
def pdiv(a,b):return round192(over(a,b))
def affine_at_saved(w,z):return w[0]+w[1]*z
def finite_affine_errors(w,t,r):
    return [max(abs(affine_at_saved(w,z)-affine_at_saved(t,z)) for z in (-r,r)),
            abs(w[1]-t[1]),abs(w[2]-t[2])]
@lru_cache(maxsize=8)
def hyperbolic_endpoint_witness(x):
    check("saved_endpoint_domain",0<=x<=1)
    x2=round192((x*x,x*x))
    tc,ts=(F(1),F(1)),(x,x)
    c,s=tc,ts
    for k in range(1,TERMS):
        tc=pdiv(pmul(tc,x2),F(2*k*(2*k-1)))
        ts=pdiv(pmul(ts,x2),F((2*k+1)*2*k))
        c=padd(c,tc);s=padd(s,ts)
    nc=pdiv(pmul(tc,x2),F(80*79))
    ns=pdiv(pmul(ts,x2),F(81*80))
    c=round192((c[0],c[1]+nc[1]/(1-F(1,82*81))))
    s=round192((s[0],s[1]+ns[1]/(1-F(1,83*82))))
    return c,s
def H_at_saved_endpoint(x):
    c,unused=hyperbolic_endpoint_witness(x)
    z=pdiv(minus(c,1),plus(c,1))
    check("atanh_polynomial_domain",0<=z[0]<=z[1]<1)
    z2=pmul(z,z)
    term,total=z,z
    for k in range(1,TERMS):
        term=pmul(term,z2)
        total=padd(total,pdiv(term,F(2*k+1)))
    nxt=pmul(term,z2)
    tail=2*nxt[1]/(81*(1-z[1]*z[1]))
    logc=round192((2*total[0],2*total[1]+tail))
    return plus(2*x,times(F(1,4),logc))
def scalar_interval_residual(saved,w,interval,label):
    exact=absup(minus(w,interval))
    observed=F(saved)
    check(label,exact<=observed<=exact+EPS)
    return observed
def check_backup(saved,values,k,g,label):
    CONTEXT.clear();CONTEXT.update(component=label)
    mu=sum(values,F(0))/2
    variance=sum((u*u for u in values),F(0))/2-mu*mu
    check("nonlinear_population_moments",F(saved["mu"])==mu and F(saved["variance"])==variance>=0)
    check("nonlinear_population_value_box",all(-1<=u<=0 for u in values))
    # R endpoints imply r endpoints. Squaring certifies sqrt enclosure;
    # no sqrt algorithm or new search is run.
    rlo=1+4*(mu-pair(saved["R"])[1])
    rhi=1+4*(mu-pair(saved["R"])[0])
    check("risk_saved_endpoint_square_witness",0<rlo<=rhi and rlo*rlo<=1+variance<=rhi*rhi)
    check("nonlinear_raw_from_risk",pair(saved["raw"])==plus(saved["R"],1))
    raw=pair(saved["raw"])
    A=plus(saved["V"],1)
    check("saved_inverse_domain",0<raw[0]<=raw[1]<=1 and 0<=A[0]<=A[1]<=1)
    left,right=H_at_saved_endpoint(A[0]),H_at_saved_endpoint(A[1])
    check("saved_inverse_lower_endpoint",left[1]<=raw[0])
    check("saved_inverse_upper_endpoint",right[0]>=raw[1])
    check("saved_inverse_width",A[1]-A[0]<=F(1,1<<80))
    clo,slo=hyperbolic_endpoint_witness(A[0])
    chi,shi=hyperbolic_endpoint_witness(A[1])
    d_expected=(1/(2+F(1,4)*shi[1]/chi[0]),1/(2+F(1,4)*slo[0]/clo[1]))
    check("saved_slope_endpoint_witness",contains(saved["d"],d_expected))
    check("saved_slope_discount_range",0<pair(saved["d"])[0]<=pair(saved["d"])[1]<=F(1,2))
    omega=saved["omega"]
    for u,om in zip(values,omega):
        delta=(u-mu)/4
        if delta==0:
            check("omega_zero_center",contains(om,1))
            continue
        den=minus(1,om) if delta>0 else minus(om,1)
        check("omega_sign",den[0]>0)
        low,high=abs(delta)/den[1],abs(delta)/den[0]
        check("omega_saved_endpoint_square_witness",0<low<=high and low*low<=1+variance<=high*high)
        check("omega_strict_positive",pair(om)[0]>0)
    mean=times(F(1,2),plus(omega[0],omega[1]))
    check("omega_mean_enclosure",contains(saved["omega_mean"],mean) and contains(saved["omega_mean"],1))
    gamma_k=times(F(1,2),plus(times(omega[0],k),times(omega[1],2*k)))
    gamma_g=times(F(1,2),plus(times(omega[0],g),times(omega[1],g+k)))
    check("complete_spatial_path_backup",contains(saved["K"],times(saved["d"],gamma_k)))
    check("complete_parameter_path_future_backup",contains(saved["G"],times(saved["d"],gamma_g)))
    return {"risk_sqrt_interval_from_saved_endpoints":(rlo,rhi),"A":A}

def check_training(traces,fit_index):
    groups=OrderedDict()
    for row in traces:
        name=row["frozen"]["name"] if "frozen" in row else row["name"]
        groups.setdefault(name,[]).append(row)
    expected_order=[]
    for n in (1,8,64):expected_order.extend(["C1_steps_"+str(n)+"/stage1","C1_steps_"+str(n)+"/stage0"])
    expected_order.extend(["C2/terminal","C2/root","C3/correct_score","C3/omitted_score"])
    check("all_ten_fits_in_order",list(groups)==expected_order and set(groups)==set(fit_index))
    total_steps=total_updates=0
    summaries={}
    for name,rows in groups.items():
        CONTEXT.clear();CONTEXT.update(fit=name)
        saved=fit_index[name]
        frozen=saved["frozen"]
        t,d=fs(frozen["target"]),fs(frozen["diagonal"])
        ridge,eta=F(frozen["ridge"]),F(frozen["eta"])
        steps=frozen["steps"]
        h=[a+ridge for a in d]
        mu=min(h)
        check("fixed_ridge_eta",ridge==F(1,16) and eta==F(1,2))
        check("strict_hessian_stability",mu>0 and eta*max(h)<=1)
        check("physical_parameter_frozen",frozen["physical_parameter_frozen"] is True)
        check("frozen_full_identity",digest(frozen)==saved["freeze_sha256"])
        check("trace_complete_iterations",len(rows)==steps+1 and [r["iteration"] for r in rows]==list(range(steps+1)))
        check("trace_initial_frozen_object",rows[0]["frozen"]==frozen and fs(rows[0]["w"])==[F(0)]*len(t))
        previous=None
        for row in rows:
            CONTEXT["iteration"]=row["iteration"]
            w,grad=fs(row["w"]),fs(row["gradient_at_this_w"])
            check("trace_frozen_identity",row["freeze_sha256"]==saved["freeze_sha256"])
            check("trace_dimension",len(w)==len(grad)==len(t)==len(d))
            # Direct scalar polynomial identities at this saved w; no AD/model call.
            objective=sum((a*(x-y)**2+ridge*x*x for x,y,a in zip(w,t,d)),F(0))/2
            normal=[a*x-b*y for a,b,x,y in zip(h,d,w,t)]
            check("objective_at_same_saved_w",F(row["loss"])==objective)
            check("gradient_at_same_saved_w",grad==normal)
            if previous is not None:
                pw,pg,ploss=previous
                check("saved_optimizer_step_identity",all(x==old-eta*oldg for x,old,oldg in zip(w,pw,pg)))
                check("saved_objective_nonincrease",objective<=ploss)
                total_steps+=1;total_updates+=len(w)
            previous=w,grad,objective
        w,normal,objective=previous
        check("certificate_final_iterate_join",fs(saved["w"])==w and fs(saved["normal_gradient"])==normal and F(saved["loss"])==objective)
        check("coefficient_full_identity",digest(saved["w"])==saved["coefficient_sha256"])
        optimum=[a*y/b for a,b,y in zip(d,h,t)]
        check("ridge_optimum_identity",fs(saved["optimum_reference"])==optimum and all(a*x-b*y==0 for a,b,x,y in zip(h,d,optimum,t)))
        normal_l1=sum(map(abs,normal),F(0))
        distance=sum((abs(x-y) for x,y in zip(w,optimum)),F(0))
        optimum_objective=sum((a*(x-y)**2+ridge*x*x for x,y,a in zip(optimum,t,d)),F(0))/2
        gap=objective-optimum_objective
        algebraic_gap=sum((g*g/a for g,a in zip(normal,h)),F(0))/2
        check("optimization_gap_algebraic_identity",gap==algebraic_gap==F(saved["actual_opt_gap_algebraic"])>=0)
        check("optimization_mu_and_distance",F(saved["mu"])==mu and F(saved["coefficient_error_l1"])==distance)
        check("optimization_bound_not_critic_bound",F(saved["coefficient_error_bound"])==normal_l1/mu>=distance and F(saved["opt_gap_bound"])==normal_l1**2/(2*mu)>=gap)
        summaries[name]={"iterations":steps,"dimensions":len(w),"normal_l1":normal_l1,
                         "coefficient_error_bound":normal_l1/mu,"optimization_gap":gap,
                         "frozen_sha256":saved["freeze_sha256"],"coefficient_sha256":saved["coefficient_sha256"]}
    check("observed_training_counts",len(groups)==10 and total_steps==402 and total_updates==1078 and len(traces)==412)
    return groups,summaries

