"""Independent arithmetic readback of saved Optional first-run evidence.
No scientific-source import, fixture generation, graph/forward/reverse or solver.
Declared direction arithmetic is reconstructed from its pinned literal formula;
all function values, gradient arrays, terminal laws and physical traces are saved.
"""
import collections,hashlib,json,math,pathlib,struct,sys,time,traceback
from fractions import Fraction
import numpy as np
ROOT=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-recovery-29c21622-20261225/originals")
OUT=pathlib.Path("/home/qian-qi/work/ndu-optional-originals-audit-29c21622-20261225")
DATA=ROOT/"science/data"; ETA=4.; PRICE=.0005
START=time.monotonic(); report={"scope":"saved-evidence arithmetic audit; no model regeneration","checks":[]}
def check(label,ok,**details):
    report["checks"].append({"label":label,"passed":bool(ok),**details})
    if not ok:raise AssertionError(label)
def maxgap(a,b):return float(np.max(np.abs(np.asarray(a)-np.asarray(b))))
def norm(x):return math.sqrt(math.fsum(float(t)*float(t) for t in np.asarray(x).reshape(-1)))
def digest(raw):return hashlib.sha256(raw).hexdigest()
cache={}
def data(name):
    if name in cache:return cache[name]
    with np.load(DATA/name,allow_pickle=False) as f:a={k:f[k] for k in f.files}
    if "typed_tree_json" in a:
        tree=json.loads(a.pop("typed_tree_json").tobytes())
        def visit(x):
            if not isinstance(x,dict):return x
            if "array" in x:return a[x["array"]]
            if "binary64_le" in x:return struct.unpack("<d",bytes.fromhex(x["binary64_le"]))[0]
            if "dataclass" in x:return {"__class__":x["dataclass"],**{k:visit(v) for k,v in x["fields"].items()}}
            if "tuple" in x:return tuple(visit(v) for v in x["tuple"])
            if "list" in x:return [visit(v) for v in x["list"]]
            if "dict" in x:return {k:visit(v) for k,v in x["dict"].items()}
            raise ValueError("Unknown original typed node")
        a=visit(tree)
    cache[name]=a;return a
NAMES=sorted(p.name for p in DATA.glob("*.npz"))
def suffix(s):
    matches=[n for n in NAMES if n.endswith(s)]
    if len(matches)!=1:raise ValueError((s,matches))
    return data(matches[0])
J=[json.loads(x) for x in (DATA/"journal.jsonl").read_text().splitlines()]
R=json.loads((DATA/"RESULT.json").read_bytes())
def returned(scope,kind,label):
    rows=[x for x in J if x["phase"]=="returned_call" and x["scope"]==scope and x["kind"]==kind and x["label"]==label]
    if len(rows)!=1:raise ValueError((scope,kind,label,len(rows)))
    return data(rows[0]["original"]["path"])
def run():
    raw=(ROOT/"source/SOURCE_MANIFEST.json").read_bytes()
    check("frozen_science_manifest",digest(raw)=="a6f58cfcfa6cae7a6663eb0673320ed436f2b0d6927337d4ccb8229fec7859ba")
    source=json.loads(raw)["files"]
    for name,want in source.items():
        b=(ROOT/"source"/name).read_bytes()
        check("source_member:"+name,len(b)==want["bytes"] and digest(b)==want["sha256"])
    check("result_commit",R["source_commit"]=="ba1e0b5b843bdb7927d05097bd46d0fd46ab06b7")
    full={k:suffix("_reverse_"+k+"_returned.npz") for k in ("ndu","external_ce")}
    keys=list(full["external_ce"]);params=[k for k in keys if k!="observed"]
    shapes={k:full["external_ce"][k].shape for k in keys}
    check("gradient_layout",len(params)==10 and sum(math.prod(shapes[k]) for k in params)==863 and shapes["observed"]==(2,64),shapes={k:list(v) for k,v in shapes.items()})
    groups=[("gate_w",),("gate_b",),("body","adapter"),("encoder_w","encoder_b"),("driver_raw","belief_driver"),("head_w","head_b"),("observed",)]
    directions=[]
    for i,group in enumerate(groups):
        vector={k:np.zeros(shapes[k],dtype=np.float64) for k in keys}
        for k in group:
            values=[math.cos(j*(.29 if k=="observed" else .31)+(.3 if k=="observed" else .17*i)) for j in range(math.prod(shapes[k]))]
            v=np.asarray(values).reshape(shapes[k])
            if k=="observed":
                for pixel in range(64):
                    if (pixel//8+pixel%8)%2:v[:,pixel]=0.
            vector[k]=v
        length=math.sqrt(math.fsum(float(x)*float(x) for k in keys for x in vector[k].reshape(-1)))
        directions.append(("+".join(group),{k:v/length for k,v in vector.items()}))
    def dot(gradient,direction):
        return math.fsum(float(a)*float(b) for k in keys for a,b in zip(gradient[k].reshape(-1),direction[k].reshape(-1)))
    comparisons=[]; central_map={}
    for i,(name,direction) in enumerate(directions):
        for h,tag in ((2e-5,"2em05"),(1e-5,"1em05")):
            minus=suffix("_fd_"+str(i)+"_"+tag+"_m1_returned_values.npz")["values"]
            plus=suffix("_fd_"+str(i)+"_"+tag+"_1_returned_values.npz")["values"]
            for j,kind in enumerate(("ndu","external_ce")):
                central=(float(plus[j])-float(minus[j]))/(2*h)
                pairing=dot(full[kind],direction)
                error=abs(central-pairing)/max(1.,abs(pairing),abs(central))
                old=next(x for x in R["differences"]["comparisons"] if (x["direction"],x["step"],x["objective"])==(name,h,kind))
                row={"direction":name,"step":h,"objective":kind,"saved_minus":float(minus[j]),"saved_plus":float(plus[j]),
                     "recomputed_central":central,"reconstructed_direction_pairing":pairing,"scaled_error":error,
                     "reported_central":old["central"],"reported_pairing":old["analytic"],
                     "pairing_rounding_difference":abs(pairing-old["analytic"])}
                comparisons.append(row);central_map[(name,h,kind)]=(central,old)
                check("FD:"+name+":"+str(h)+":"+kind,central==old["central"] and abs(pairing-old["analytic"])<=5e-15 and error<=3e-7)
    report["finite_differences"]=comparisons
    report["direction_scope"]="Original directions were not separately stored. Their pinned literal cos formulas/shapes/checkerboard mask are independently reconstructed with math.cos/math.fsum; no contexts, model parameters, outputs or gradients are regenerated."
    omissions=[]
    for old in R["differences"]["omissions"]:
        name=old["omission"];bad=suffix("_"+name+"_returned_bad_gradient.npz")
        gap=max(maxgap(bad[k],full["external_ce"][k]) for k in keys)
        rows=[]
        for dname,direction in directions:
            pairing=dot(bad,direction)
            for h in (2e-5,1e-5):
                central,good=central_map[(dname,h,"external_ce")]
                scale=max(1.,abs(good["analytic"]),abs(central))
                error=abs(pairing-central)/scale
                threshold=max(10*good["scaled_error"],1e-10)
                stated=next(x for x in old["saved_fd_witnesses"] if (x["direction"],x["step"])==(dname,h))
                row={"direction":dname,"step":h,"recomputed_bad_pairing":pairing,"recomputed_bad_scaled_error":error,
                    "required_threshold":threshold,"exceeds_threshold":error>threshold,
                    "reported_bad_pairing":stated["bad_pairing"],"reported_bad_scaled_error":stated["bad_scaled_error"]}
                rows.append(row)
                check("omission_witness:"+name+":"+dname+":"+str(h),
                    abs(pairing-stated["bad_pairing"])<=5e-15 and abs(error-stated["bad_scaled_error"])<=5e-15
                    and threshold==stated["required_threshold"] and (error>threshold)==stated["exceeds_threshold"])
        omissions.append({"omission":name,"maximum_gradient_difference":gap,"witnesses":rows})
        check("omission_detected:"+name,gap==old["max_absolute_gradient_difference"] and len(rows)==14 and any(x["exceeds_threshold"] for x in rows))
    report["omissions"]=omissions
    parent=suffix("_base_parent_return.npz");query=suffix("_base_query_return.npz")
    qprob=returned("base","gate","parent")[1]
    leaves=[returned("base","terminal",label) for label in ("stop","0","1")]
    steps=[returned("base","implicit",str(i)) for i in range(2)]
    beta_exact=[];posterior_exact=[];event_exact=[]
    for i in range(2):
        rawprior=tuple(Fraction(float(x)) for x in parent["prior"][i]);total=sum(rawprior)
        beta=tuple(x/total for x in rawprior);K=tuple(Fraction(float(x)) for x in query["K_plus"][i])
        masses=[tuple(beta[y]*((1-K[y]) if e==0 else K[y]) for y in range(3)) for e in (0,1)]
        event=tuple(sum(v) for v in masses);posts=[tuple(v/event[e] for v in masses[e]) for e in (0,1)]
        beta_exact.append(beta);event_exact.append(event);posterior_exact.append(posts)
        check("exact_Bayes:"+str(i),np.array_equal(np.asarray([float(x) for x in beta]),parent["normalized_prior"][i])
            and np.array_equal(np.asarray([float(x) for x in event]),query["event_probability"][i])
            and all(np.array_equal(np.asarray([float(x) for x in posts[e]]),leaves[e+1]["prior"][i]) for e in (0,1)))
    saved=suffix("_complete_gate_atoms_before_assert.npz")["atoms"]
    atoms=[];max_mass=max_reward=0.
    for i in range(2):
        for branch,leaf in enumerate(leaves):
            bm=1-float(qprob[i]) if branch==0 else float(qprob[i])*float(query["event_probability"][i,branch-1])
            work=20 if branch==0 else 37
            for y in range(3):
                quality=1-math.fsum(float(x)*float(x) for x in leaf["difference"][i,y])/64
                for token in range(10):
                    mass=bm*float(leaf["prior"][i,y])*float(leaf["probabilities"][i,token])
                    reward=.5*(token==leaf["labels"][y])+.5*quality-work*PRICE
                    atom=[i,branch,y,token,mass,work,reward];original=saved[len(atoms)]
                    check("atom_identity:"+str(len(atoms)),np.array_equal(original[[0,1,2,3,5]],np.asarray(atom)[[0,1,2,3,5]]))
                    max_mass=max(max_mass,abs(mass-float(original[4])));max_reward=max(max_reward,abs(reward-float(original[6])))
                    atoms.append(atom)
    mass=[math.fsum(x[4] for x in atoms if x[0]==i) for i in range(2)]
    moment=math.fsum(x[4]*math.exp(-ETA*x[6]) for x in atoms)/2
    ce=-math.log(moment)/ETA
    ndu_terms=[(1-float(qprob[i]))*math.exp(-ETA*(float(leaves[0]["value"][i])-20*PRICE))
        +float(qprob[i])*math.exp(-ETA*(steps[i]["value"]-19*PRICE)) for i in range(2)]
    ndu=-math.log(math.fsum(ndu_terms)/2)/ETA
    check("complete_joint_law",len(atoms)==180 and max(abs(x-1) for x in mass)<=3e-14 and max_mass<=3e-16 and max_reward<=3e-15
          and abs(ce-R["gate_values"]["external_ce"])<=3e-14 and abs(ndu-R["gate_values"]["ndu"])<=3e-14)
    report["joint_law"]={"atoms":atoms,"mass":mass,"maximum_atom_probability_difference":max_mass,
         "maximum_atom_reward_difference":max_reward,"external_moment":moment,"external_ce":ce,"ndu":ndu}
    risk_terms=np.zeros((2,3))
    for row in atoms:risk_terms[row[0],row[1]]+=row[4]*math.exp(-ETA*row[6])
    risk_weights=risk_terms/math.fsum(float(x) for x in risk_terms.reshape(-1))
    policy=suffix("_base_policy_gate.npz")
    check("complete_external_risk_weights",maxgap(risk_weights,policy["external_atom_weights"])<=3e-15)
    static=suffix("_static_bypass_static_stop_return.npz")
    static_policy=suffix("_base_policy_static_stop19.npz")
    charged=suffix("_base_policy_charged_stop20.npz")
    query_policy=suffix("_base_policy_fixed_query37.npz")
    query_values=suffix("_base_objective_return.npz")["scalar_values"]
    recomputed_static=-math.log(math.fsum(math.exp(-ETA*(float(v)-19*PRICE)) for v in leaves[0]["value"])/2)/ETA
    check("static_and_query_values",abs(recomputed_static-float(static["value"][0]))<=3e-14
        and np.array_equal(query_policy["values"],query_values)
        and maxgap(static_policy["values"],np.repeat(static["value"],2))<=3e-14
        and abs(float(static_policy["values"][1]-charged["values"][1])-PRICE)<=3e-14)
    sg=suffix("_static_bypass_shared_reverse_return.npz")
    shared=suffix("_shared_stop_reverse_complete_optional_reverse.npz")
    vg=suffix("_static_and_shared_input_vjp.npz")
    common=[k for k in params if k not in ("gate_w","gate_b")]
    paramgap=max(maxgap(sg[k],shared[k]) for k in common);inputgap=maxgap(sg["observed"],shared["observed"])
    check("full_endpoint_input_parameter_gradients",paramgap==0 and inputgap==0
        and np.array_equal(vg["static"],sg["observed"]) and np.array_equal(vg["shared"],shared["observed"])
        and all(not np.any(shared[k]) for k in ("gate_w","gate_b")))
    for label in ("parent_tick15","parent_return"):
        a=suffix("_static_bypass_"+label+".npz");b=suffix("_base_"+label+".npz")
        check("static_parent_words:"+label,np.array_equal(a["state"],b["state"]))
    check("static_head_words",np.array_equal(returned("static_bypass","head","stop"),returned("base","head","stop")))
    check("static_prior_words",np.array_equal(suffix("_static_bypass_parent_return.npz")["normalized_prior"],parent["normalized_prior"]))
    report["endpoints"]={"static19":recomputed_static,"charged_stop20":charged["values"].tolist(),"query37":query_values.tolist(),
        "gate_external_ce":ce,"gate_ndu":ndu,"gate_minus_static_external_ce":ce-recomputed_static,
        "gate_minus_static_ndu":ndu-recomputed_static,"parameter_gradient_gap":paramgap,"input_gradient_gap":inputgap,
        "baseline_input_gradient_norm":norm(sg["observed"]),"compared_parameter_words":sum(sg[k].size for k in common),"compared_input_words":sg["observed"].size}
    cancel=suffix("_same_output_complete_cancellation_before_assert.npz")
    event_calc=np.zeros((2,3));belief_calc=np.zeros((2,3))
    for i in range(2):
        for y in range(3):
            event_calc[i,y]=math.fsum((1. if e else -1.)*float(beta_exact[i][y])*float(cancel["event_credit"][i,e]) for e in (0,1))
            terms=[]
            for e in (0,1):
                center=math.fsum(float(posterior_exact[i][e][j])*float(cancel["belief_credit"][i,e,j]) for j in range(3))
                terms.append((1. if e else -1.)*float(beta_exact[i][y])*(float(cancel["belief_credit"][i,e,y])-center)/float(event_exact[i][e]))
            belief_calc[i,y]=math.fsum(terms)
    eventgap=maxgap(event_calc,cancel["event_gradient"]);beliefgap=maxgap(belief_calc,cancel["belief_gradient"])
    complete=event_calc+belief_calc
    tower=max(abs(math.fsum(float(query["event_probability"][i,e])*float(cancel["moments"][i,e]) for e in (0,1))-float(cancel["stop_moment"][i])) for i in range(2))
    ratios=[]
    for i in range(2):
        stop=(1-float(qprob[i]))*math.exp(ETA*20*PRICE)*float(cancel["stop_moment"][i])
        querysum=math.fsum(float(qprob[i])*math.exp(ETA*37*PRICE)*float(query["event_probability"][i,e])*float(cancel["moments"][i,e]) for e in (0,1))
        ratios.append((stop+querysum)/(math.exp(ETA*19*PRICE)*float(cancel["stop_moment"][i])))
    check("complete_Bayes_event_belief_cancellation",eventgap<=3e-15 and beliefgap<=3e-15
        and maxgap(complete,cancel["complete_channel"])<=3e-15 and tower<=3e-14
        and norm(complete)<=3e-13 and min(norm(event_calc),norm(belief_calc))>1e-10
        and maxgap(ratios,cancel["ratios"])<=3e-15 and min(ratios)>1)
    report["cancellation"]={"independent_event_norm":norm(event_calc),"independent_belief_norm":norm(belief_calc),
        "independent_complete_norm":norm(complete),"saved_complete_norm":norm(cancel["complete_channel"]),
        "event_gradient_difference":eventgap,"belief_gradient_difference":beliefgap,"tower_moment_error":tower,
        "ratios":ratios,"saved_ratio_gap":maxgap(ratios,cancel["ratios"])}
    report["all_28_and_84_witnesses_recomputed"]=True
    report["maximum_FD_scaled_error"]=max(x["scaled_error"] for x in comparisons)
    report["maximum_pairing_rounding_difference"]=max(x["pairing_rounding_difference"] for x in comparisons)
    report["scientific_imports_detected"]=[x for x in sys.modules if x.startswith(("optional_","observation_","_hepta_observation"))]
    check("zero_scientific_imports",not report["scientific_imports_detected"])
    report["passed"]=True
try:run()
except BaseException as error:
    report["passed"]=False;report["failure"]={"type":type(error).__name__,"message":str(error),"traceback":traceback.format_exc()}
finally:
    report["readonly_seconds"]=time.monotonic()-START
    with (OUT/"SAVED_NUMERICAL_READBACK_V1.json").open("x") as f:json.dump(report,f,sort_keys=True,ensure_ascii=False,indent=2,allow_nan=False);f.write("\n")
summary={k:v for k,v in report.items() if k not in ("checks","finite_differences","omissions","joint_law")}
summary["checks_count"]=len(report["checks"]);summary["failed_checks"]=[x for x in report["checks"] if not x["passed"]]
if "joint_law" in report:summary["joint_law"]={k:v for k,v in report["joint_law"].items() if k!="atoms"}
print(json.dumps(summary,sort_keys=True))
sys.exit(0 if report["passed"] else 1)
