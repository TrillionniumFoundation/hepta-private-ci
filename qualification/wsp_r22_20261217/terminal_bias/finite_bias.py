"""Predeclared finite F64 bias family and matched scalar BCE controls."""
from fractions import Fraction as F
import hashlib,math,struct,time
from projection import need
from route_t6 import first_legal,DEADLINE_MASK

def word(b):
    need(type(b) is float and math.isfinite(b),"finite scalar bias")
    return struct.pack("<d",b)
def unsigned(b):return struct.unpack("<Q",word(b))[0]
def domain(np,base):
    lo=float(F(base)-4);hi=float(F(base)+4)
    if F(lo)<F(base)-4:lo=float(np.nextafter(np.float64(lo),np.float64(math.inf)))
    if F(hi)>F(base)+4:hi=float(np.nextafter(np.float64(hi),np.float64(-math.inf)))
    need(F(base)-4<=F(lo)<=F(base)<=F(hi)<=F(base)+4,"inward exact bias domain")
    return lo,hi
def legal(base,b):
    return math.isfinite(b) and abs(F(b)-F(base))<=4

def candidate_pool(np,base,terminal_prefixes):
    lo,hi=domain(np,base)
    byword={}
    def add(b,source):
        b=float(b)
        if legal(base,b):
            byword.setdefault(word(b),{"bias":b,"sources":[]})["sources"].append(source)
    offsets=sorted({F(k,16) for k in range(-64,65)}|{F(k,256) for k in range(-16,17)})
    need(len(offsets)==159,"fixed dyadic grid size")
    for delta in offsets:
        b=base if delta==0 else float(np.float64(base)+np.float64(float(delta)))
        add(min(hi,max(lo,b)),"grid:"+str(delta))
    values=sorted({float(v[3]) for v in terminal_prefixes.values()})
    need(0<len(values)<=4986 and all(math.isfinite(z) for z in values),"finite feature-only threshold input")
    for j in range(65):
        i=j*(len(values)-1)//64
        b=float(-values[i])
        add(b,"threshold:"+str(j))
        add(float(np.nextafter(np.float64(b),np.float64(-math.inf))),"threshold_minus:"+str(j))
        add(float(np.nextafter(np.float64(b),np.float64(math.inf))),"threshold_plus:"+str(j))
    rows=sorted(byword.values(),key=lambda r:(r["bias"],unsigned(r["bias"])))
    need(1<=len(rows)<=354 and word(base) in byword,"complete bounded family includes unchanged projected")
    for i,row in enumerate(rows):
        row.update(index=i,word_le=word(row["bias"]).hex(),
                   delta_exact=str(F(row["bias"])-F(base)),unsigned_word=unsigned(row["bias"]))
    return {"rows":rows,"count":len(rows),"grid_offsets":159,"threshold_quantiles":65,
            "distinct_T6_prebias_values":len(values),"absolute_domain":[lo,hi],
            "uses_targets_or_law_or_outcomes":False}

def output(np,t4,base_b2,bias):
    b2=base_b2.copy(order="C");b2[3]=np.float64(bias)
    out=t4+b2
    need(out.shape==(4,) and np.isfinite(out).all(),"finite full4 addition")
    p=float(1/(1+np.exp(-np.clip(out[3],-700,700))))
    return p,float(out[3])

def policy(np,prefixes,base_b2,bias,cost):
    actions={};probs={}
    for cid,t4 in prefixes.items():
        p,z=output(np,t4,base_b2,bias)
        # Original T6 decoder; all three continuation positions are masked.
        a=first_legal([0.0,0.0,0.0,0.0,1-2*p,2*p-1],DEADLINE_MASK)
        actions[cid]=a;probs[cid]=p
        cost["scalar_class_sigmoid_calls"]+=1
    return actions,probs

def training_measure(worlds):
    mass={};target={}
    for w in worlds:
        for law in ("learned","independent"):
            d=w["laws"][law]
            for i,s in enumerate(w["states"]):
                if s["tick"]!=6:continue
                cid=w["class_ids"][i]
                p=F(d["occupancy"][i]);q=F(float(d["posteriors"][i]))
                mass[cid]=mass.get(cid,F(0))+p
                target[cid]=target.get(cid,F(0))+p*q
    total=sum(mass.values(),F(0))
    need(total>0,"positive original T6 mass")
    # Equal weighting of the64 complete laws cancels in the normalization.
    return mass,target,total

def calibrate(np,prefixes,b2,base,worlds,cost,check):
    lo,hi=domain(np,base);mass,target,total=training_measure(worlds)
    ids=sorted(cid for cid in prefixes if mass.get(cid,F(0))>0)
    z0=np.array([float(prefixes[cid][3]) for cid in ids],dtype="<f8")
    weights=[float(mass[cid]/total) for cid in ids]
    targets=[float(target[cid]/total) for cid in ids]
    need(all(-700<float(z)+b<700 for z in z0 for b in (lo,hi)),
         "unclipped BCE surrogate domain, no assumed derivative through clipping")
    rows=[];evaluations=0
    def evaluate(b):
        nonlocal evaluations
        check();grad_terms=[];loss_terms=[]
        for k,cid in enumerate(ids):
            p,z=output(np,prefixes[cid],b2,b)
            grad_terms.append(weights[k]*p-targets[k])
            loss_terms.append(weights[k]*float(np.logaddexp(0.0,z))-targets[k]*z)
            cost["calibration_sigmoid_calls"]+=1
        evaluations+=1
        return math.fsum(grad_terms),math.fsum(loss_terms)
    # Same target/measure/interval for direct convex scalar solving and Adam.
    t0=time.monotonic();c0=time.process_time()
    gl,ll=evaluate(lo);gh,lh=evaluate(hi);initial=(lo,hi,gl,gh)
    iterations=0
    if gl>=0:closed=lo
    elif gh<=0:closed=hi
    else:
        left,right=lo,hi
        for step in range(64):
            mid=float(F(left)+(F(right)-F(left))/2)
            if mid==left or mid==right:break
            gm,lm=evaluate(mid);iterations+=1
            if gm<=0:left=mid
            else:right=mid
        points=sorted({left,right,float(F(left)+(F(right)-F(left))/2)})
        scores=[]
        for b in points:
            g,l=evaluate(b);scores.append((l,abs(F(b)-F(base)),unsigned(b),b,g))
        closed=min(scores)[3]
    gc,lc=evaluate(closed)
    closed_result={"bias":closed,"word_le":word(closed).hex(),"delta_exact":str(F(closed)-F(base)),
        "loss":lc,"gradient":gc,"iterations":iterations,"objective_evaluations":evaluations,
        "initial_bracket":list(initial),"wall_seconds":time.monotonic()-t0,
        "cpu_seconds":time.process_time()-c0,
        "scope":"Numerical scalar solve of the convex real BCE surrogate; no exact all-F64 optimum claim"}
    before=evaluations;t0=time.monotonic();c0=time.process_time()
    b=base;m=0.0;v=0.0
    for step in range(1,257):
        g,l=evaluate(b)
        m=0.9*m+0.1*g;v=0.999*v+0.001*g*g
        mh=m/(1-0.9**step);vh=v/(1-0.999**step)
        b=float(b-(1/32)*mh/(math.sqrt(vh)+1e-8))
        b=min(hi,max(lo,b))
        need(legal(base,b),"every Adam step remains exact bias domain")
        cost["Adam_steps"]+=1
        if step in (1,2,4,8,16,32,64,128,256):
            rows.append({"step":step,"post_update_bias":b,"pre_update_gradient":g,"pre_update_loss":l})
    ga,la=evaluate(b)
    adam_result={"bias":b,"word_le":word(b).hex(),"delta_exact":str(F(b)-F(base)),
        "loss":la,"gradient":ga,"iterations":256,"objective_evaluations":evaluations-before,
        "wall_seconds":time.monotonic()-t0,"cpu_seconds":time.process_time()-c0,
        "trajectory_checkpoints":rows,"scope":"One-parameter analytic-backprop Adam, fixed hidden; not full-network training"}
    return {"measure_total_exact":str(total),"positive_mass_classes":len(ids),
            "closed":closed_result,"Adam":adam_result,"same_target_same_objective_same_interval":True,
            "training_measure_is_not_deployed_input":True}

def choose(candidates,base):
    passing=[r for r in candidates if r["gate"]["development_gate"]]
    if not passing:return None
    return min(passing,key=lambda r:(-F(r["gate"]["equal_weight64_mean_delta_exact"]),
                                     abs(F(r["bias"])-F(base)),unsigned(r["bias"])))
