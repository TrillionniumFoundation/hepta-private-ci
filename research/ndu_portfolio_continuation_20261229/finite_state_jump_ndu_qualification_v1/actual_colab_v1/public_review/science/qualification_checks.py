"""Fixed model-domain, order, finite-policy and coherent-error checks."""
import copy
from decimal import Decimal as D
from cases import MODEL_SPECS,MIXTURE_SPEC,GRID_COUNTS,NUMERIC_ALLOWANCE,model,delta_guard

def sup(values):return max(map(abs,values),default=D(0))

def run_probes(models,kernel,evidence):
    rows=[]
    for m in models:
        v=m["g"];points=[tuple([-m["M"]]*m["n"]),tuple((x-m["M"])/2 for x in v),
                         v,tuple(x/2 for x in v),tuple([D(0)]*m["n"])]
        delta=m["delta_max"];alpha=1/(1+m["kappa"]*delta);outputs=[]
        for i,x in enumerate(points):
            outputs.append(kernel.step(m,x,delta,m["name"]+":probe"+str(i))[0])
        ordered=all(all(x<=y+NUMERIC_ALLOWANCE for x,y in zip(a,b))
                    for a,b in zip(outputs,outputs[1:]))
        pairs=[]
        for i in range(5):
            for j in range(i+1,5):
                observed=sup([a-b for a,b in zip(outputs[i],outputs[j])])
                bound=alpha*sup([a-b for a,b in zip(points[i],points[j])])
                pairs.append({"i":i,"j":j,"observed":observed,"bound":bound,
                              "passed":observed<=bound+NUMERIC_ALLOWANCE})
        exact_boundary=(m["name"]!="risk_boundary" or outputs[0]==points[0])
        row={"model":m["name"],"points":points,"outputs":outputs,"alpha":alpha,
             "ordered":ordered,"pairwise_contraction":pairs,"lower_fixed_boundary":exact_boundary,
             "passed":ordered and exact_boundary and all(p["passed"] for p in pairs)}
        rows.append(row);evidence.emit("PROBES",row)
        if not row["passed"]:raise ArithmeticError("frozen order/contraction/boundary probe")
    return rows

def run_policy_enumeration(m,kernel,optimal,evidence):
    if m["name"]!="two_state_control" or m["n"]!=2:
        raise ValueError("declared sixteen finite Markov policies")
    rows=[];delta=m["T"]/2
    for mask in range(16):
        v=m["g"];policy=[]
        for layer in range(2):
            choices=tuple((mask>>(2*layer+i))&1 for i in range(2))
            policy.append(choices)
            v,_=kernel.step(m,v,delta,"policy"+str(mask)+":layer"+str(layer),choices)
        row={"mask":mask,"policy_by_remaining_layer":policy,"value":v,
             "passed":all(x<=y+NUMERIC_ALLOWANCE for x,y in zip(v,optimal["value"]))}
        rows.append(row);evidence.emit("POLICIES",row)
        if not row["passed"]:raise ArithmeticError("fixed policy exceeds dynamic-programming value")
    mask=sum(a<<(2*layer+i) for layer,row in enumerate(optimal["policy"]) for i,a in enumerate(row))
    if sup([a-b for a,b in zip(rows[mask]["value"],optimal["value"])])>NUMERIC_ALLOWANCE:
        raise ArithmeticError("the actually selected Markov policy attains the value")
    evidence.write("ATTAINING_POLICY.json",{"mask":mask,"actual_policy":rows[mask],"passed":True})
    return rows

def run_bias(m,kernel,evidence):
    if m["name"]!="decay_bias":raise ValueError("fixed coherent-error case")
    c=D("0.01");rows=[]
    limit=c/m["rho"]*(1-(-m["rho"]*m["T"]).exp())
    c_max=m["rho"]*m["M"]/(2*((m["rho"]*m["T"]).exp()-1))
    if not 0<c<c_max:raise ValueError("counterexample stays in the negative box")
    for power in (1,2):
        for count in GRID_COUNTS:
            delta=m["T"]/count;alpha=1/(1+m["rho"]*delta)
            eta=c*delta**power;v=m["g"];path=[v]
            for step in range(count):
                next_value,_=kernel.step(m,v,delta,"bias"+str(power)+":N"+str(count)+":"+str(step))
                v=tuple(x+eta for x in next_value);path.append(v)
                if any(x< -m["M"] or x>=0 for x in v):
                    raise ArithmeticError("coherent-error projection must remain inactive")
            observed=v[0]-alpha**count*m["g"][0]
            expected=eta*(1-alpha**count)/(1-alpha)
            ok=observed>0 and abs(observed-expected)<=NUMERIC_ALLOWANCE
            if power==2:ok=ok and observed<=c*m["T"]*delta+NUMERIC_ALLOWANCE
            row={"power":power,"N":count,"delta":delta,"eta":eta,"path":path,
                 "observed_bias":observed,"closed_discrete_bias":expected,
                 "nonzero_limit_for_power1":limit,"projection_activated":False,"passed":ok}
            rows.append(row);evidence.emit("COHERENT_ERRORS",row)
            if not ok:raise ArithmeticError("coherent per-step-error scaling")
    return rows

def set_path(spec,path,value):
    current=spec
    for key in path[:-1]:current=current[key]
    current[path[-1]]=value

REJECTIONS = [
 ("zero_M",("M",),"0","profile domain"),
 ("negative_beta",("beta",),"-0.1","profile domain"),
 ("negative_lambda",("lam",),"-0.1","profile domain"),
 ("rho_equal_lambda",("rho",),"0","profile domain"),
 ("negative_R",("R",),"-0.1","profile domain"),
 ("beta_M_too_large",("beta",),"1","profile domain"),
 ("rate_box_violation",("R",),"3","qualification sufficient box gate"),
 ("empty_states",("g",),[],"one to three states"),
 ("empty_actions",("actions",0),[],"nonempty finite action set"),
 ("negative_rate",("actions",0,0,"q",1),"-0.1","off-diagonal generator rates"),
 ("nonzero_diagonal",("actions",0,0,"q",0),"0.1","off-diagonal generator rates"),
 ("wrong_rate_width",("actions",0,0,"q"),["0"],"off-diagonal generator rates"),
 ("positive_reward",("actions",0,0,"r"),"0.1","running reward domain"),
 ("reward_below_bound",("actions",0,0,"r"),"-0.2","running reward domain"),
 ("terminal_outside",("g",0),"0.1","terminal box"),
 ("zero_T",("T",),"0","profile domain")
]

def run_rejections(budget,evidence):
    rows=[]
    for name,path,value,message in REJECTIONS:
        spec=copy.deepcopy(MODEL_SPECS[2]);set_path(spec,path,value)
        evidence.emit("REJECTION_INPUTS",{"name":name,"spec":spec})
        before=dict(budget.counts);error=None
        try:model(spec)
        except Exception as caught:error={"type":type(caught).__name__,"message":str(caught)}
        row={"name":name,"error":error,"expected_message":message,
             "counters_before":before,"counters_after":dict(budget.counts)}
        row["passed"]=error=={"type":"ValueError","message":message} and before==budget.counts
        rows.append(row);evidence.emit("REJECTIONS",row)
        if not row["passed"]:raise AssertionError("wrong model-domain refusal: "+name)
    m=model(MIXTURE_SPEC)
    for name,delta in (("zero_delta",D(0)),("delta_exceeds_probability_bound",D(1))):
        before=dict(budget.counts);error=None
        evidence.emit("REJECTION_INPUTS",{"name":name,"delta":delta,"delta_max":m["delta_max"]})
        try:delta_guard(m,delta)
        except Exception as caught:error={"type":type(caught).__name__,"message":str(caught)}
        row={"name":name,"error":error,"counters_before":before,"counters_after":dict(budget.counts),
             "passed":error=={"type":"ValueError","message":"positive subprobability Euler time step"}
                      and before==budget.counts}
        rows.append(row);evidence.emit("REJECTIONS",row)
        if not row["passed"]:raise AssertionError("wrong time-step refusal")
    if len(rows)!=18:raise AssertionError("fixed eighteen rejections")
    return rows
