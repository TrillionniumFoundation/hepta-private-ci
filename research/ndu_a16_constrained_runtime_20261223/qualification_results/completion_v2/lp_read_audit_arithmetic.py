"""Independent exact checks on saved observations; no solver import or execution."""
from fractions import Fraction as F
from functools import lru_cache
ACTIONS=("text","image","audio","video","STOP")
def need(ok,message):
    if not ok: raise ValueError(message)
def q(x):
    need(type(x) is list and len(x)==2 and all(type(a) is str for a in x),"Rational pair")
    y=F(int(x[0]),int(x[1]))
    need([str(y.numerator),str(y.denominator)]==x,"Canonical rational pair")
    return y
def v(x): return [q(a) for a in x]
def mat(x): return [v(row) for row in x]
def dot(a,b):
    need(len(a)==len(b),"Dot dimension")
    return sum((x*y for x,y in zip(a,b)),F())
def trans(a): return list(map(list,zip(*a)))
def mm(a,b): return [[dot(r,c) for c in trans(b)] for r in a]
def mv(a,x): return [dot(row,x) for row in a]
def dense(sparse,n):
    answer=[]
    for row in sparse:
        d=[F() for _ in range(n)];seen=set()
        for i,x in row:
            need(type(i) is int and 0<=i<n and i not in seen,"Sparse index")
            seen.add(i);d[i]=q(x)
        answer.append(d)
    return answer
@lru_cache(None)
def exponential(x):
    need(0<=x<=2,"Independent Taylor support [0,2]")
    term=F(1);total=term
    for k in range(1,202):
        term*=-x/k;total+=term
        if k==200: upper=total
    return total,upper
@lru_cache(None)
def negative_log(z):
    need(F(1,4)<=z<=1,"Independent logarithm support")
    t=(1-z)/(1+z);term=t;total=F();square=t*t
    for k in range(192):
        total+=term/F(2*k+1);term*=square
    return 2*total,2*total+2*term/(F(385)*(1-square))
def ce_bounds(saved,lower,upper):
    a,b=map(q,saved)
    lo=negative_log(upper)[0]-1;hi=negative_log(lower)[1]-1
    need(a<=lo<=hi<=b,"Saved CE contains independent rational logarithm bounds")
    return dict(saved_width=b-a,independent_contained=True)
def coefficient_check(model,typed):
    leaves={t["key"]:t for t in model["terminals"]}
    rows={k:(q(a),q(b)) for k,a,b in typed["coefficient_intervals"]}
    need(set(rows)==set(leaves),"Every terminal coefficient")
    for k,(a,b) in rows.items():
        lo,hi=exponential(1+q(leaves[k]["reward"]))
        need(0<a<=lo<=hi<=b<=1,"Shifted exponential enclosure")
    return rows

def matrix_check(model,typed,coefs,end):
    variables=typed["variables"];names=typed["row_names"]
    need(len(set(variables))==len(variables) and len(set(names))==len(names),"Unique LP names")
    n=len(variables);idx={name:i for i,name in enumerate(variables)}
    nodes={r["state_id"]:r for r in model["nodes"]};roots={h:q(p) for h,p in model["roots"]}
    leaves={t["key"]:t for t in model["terminals"]}
    kernels={(k["state_id"],k["action"]):k for k in model["kernels"]}
    need(set(kernels)=={(h,a) for h in nodes for a in ACTIONS},"Full actions")
    objective=[F() for _ in variables];expected={};used=set()
    def var(name):
        need(name in idx,"Expected variable");used.add(name);return idx[name]
    for h in nodes:
        d=[F() for _ in variables]
        for a in ACTIONS: d[var("x:"+h+":"+a)]+=1
        for (s,a),kernel in kernels.items():
            need(sum(q(atom["mass"]) for atom in kernel["atoms"])==1,"Conditional normalization")
            for atom in kernel["atoms"]:
                if atom["successor"]==h:d[var("x:"+s+":"+a)]-=q(atom["mass"])
        expected["flow:"+h]=(d,roots.get(h,F()))
        for a in ACTIONS:
            d=[F() for _ in variables]
            for aa in ACTIONS:d[var("x:"+h+":"+aa)]-=F(1,16)
            d[var("x:"+h+":"+a)]+=1;d[var("slack:floor:"+h+":"+a)]-=1
            expected["floor:"+h+":"+a]=(d,F())
    for (h,a),kernel in kernels.items():
        for atom in kernel["atoms"]:
            if atom["terminal"] is not None:
                objective[var("x:"+h+":"+a)]+=q(atom["mass"])*coefs[atom["terminal"]][end]
    constraints=typed["constraints"];specifications=[]
    if constraints["failure_budget"] is not None:
        specifications.append(("failure_upper",q(constraints["failure_budget"]),1,None))
    for i,minimum in enumerate(constraints["modal_lower"]):
        if minimum is not None: specifications.append(("modal_lower:"+ACTIONS[i],q(minimum),-1,i))
    for name,b,sign,modal in specifications:
        d=[F() for _ in variables]
        for (h,a),kernel in kernels.items():
            for atom in kernel["atoms"]:
                if atom["terminal"] is None:continue
                leaf=leaves[atom["terminal"]]
                value=int(not leaf["completed"]) if modal is None else q(leaf["quality"][modal])
                d[var("x:"+h+":"+a)]+=q(atom["mass"])*value
        d[var("slack:"+name)]=F(sign);expected[name]=(d,b)
    need(set(names)==set(expected) and used==set(variables),"Entire original matrix namespace")
    A=dense(typed["matrix"],n);b=v(typed["rhs"]);c=v(typed["objective_lower" if end==0 else "objective_upper"])
    need((A,b,c)==([expected[name][0] for name in names],[expected[name][1] for name in names],objective),
         "Full original matrix, RHS and objective independently rebuilt")
    return A,b,c

def witness(problem,result):
    A,b,c=problem;status=result["status"]
    if status=="optimal":
        x=v(result["primal"]);y=v(result["dual"])
        need(len(x)==len(c) and len(y)==len(b) and min(x)>=0,"Primal dual layout")
        need(mv(A,x)==b and all(z<=t for z,t in zip(mv(trans(A),y),c)),"Primal dual feasibility")
        value=dot(c,x);need(value==dot(b,y)==q(result["objective"]),"Exact zero duality gap")
        return dict(status=status,value=value,primal_dual_gap=F())
    if status=="infeasible":
        y=v(result["farkas"]);need(len(y)==len(b),"Farkas shape")
        need(all(z>=0 for z in mv(trans(A),y)) and dot(b,y)<0,"Farkas contradiction")
        return dict(status=status,contradiction=dot(b,y))
    need(status=="resource_limit" and result.get("mathematical_feasibility_or_optimality_claimed") is False,
         "Resource limit is explicitly not proof")
    return dict(status=status,proof_available=False)

def reduced_check(original,reduction,raw,lift):
    A,b,c=original;stored=reduction["original"]
    need((mat(stored["matrix"]),v(stored["rhs"]),v(stored["objective"]))==original,"Exact original problem")
    red=reduction["reduced"];Ar,br,cr=mat(red["matrix"]),v(red["rhs"]),v(red["objective"])
    L=dense(reduction["lifting_rows"],len(cr));AL=mm(A,L)
    kept=reduction["kept_rows"];scales=v(reduction["row_scales"])
    need(Ar==[[x*s for x in AL[i]] for i,s in zip(kept,scales)]
         and br==[b[i]*s for i,s in zip(kept,scales)]
         and cr==mv(trans(L),c),"Exact reduction identities")
    need(all(b[i]==0 and all(x==0 for x in AL[i]) for i in set(range(len(b)))-set(kept)),
         "Removed original equations identically zero after lift")
    answer=witness((Ar,br,cr),raw)
    e=raw["execution"];R=mat(e["row_transform"]);table=mat(e["tableau"]);rhs=v(e["rhs"])
    need(mv(R,br)==rhs and all(x>=0 for x in rhs),"Saved tableau RHS identity")
    need([row[:len(cr)] for row in table]==mm(R,Ar),"Saved tableau original-column identity")
    need(len(e["pivot_trace"])==e["completed_pivots"],"Complete pivot trace count")
    need([p["pivot_number"] for p in e["pivot_trace"]]==list(range(1,e["completed_pivots"]+1)),
         "Consecutive recorded pivots")
    need(all(table[i][j]==int(i==k) for k,j in enumerate(e["basis"]) for i in range(len(table))),
         "Final basis identity columns")
    if raw["status"]!="resource_limit":
        answer["original_witness"]=witness(original,lift["original_result"])
        if raw["status"]=="optimal":
            need(mv(L,v(raw["primal"]))==v(lift["original_result"]["primal"]),"Lifted primal exact")
    else:need(lift["original_proof_available"] is False and lift["reduced_check"]["proof_available"] is False,"No lift proof on limit")
    answer["tableau_identity_verified"]=True
    answer["pivot_decision_replay_performed"]=False
    return answer
