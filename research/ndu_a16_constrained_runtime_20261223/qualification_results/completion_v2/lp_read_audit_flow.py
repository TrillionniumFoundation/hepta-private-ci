"""Independent physical forward flow and saved conditional path arithmetic."""
from collections import defaultdict
from fractions import Fraction as F
from lp_read_audit_arithmetic import ACTIONS,need,q,v

def metric(model,mass,stop):
    leaves={r["key"]:r for r in model["terminals"]}
    modal=[F()]*4;depth=[F()]*3;fee=F();quality=F();reward=F();failure=F()
    for key,p in mass.items():
        t=leaves[key];values=v(t["quality"]);g=sum(values)/8+min(values)/2
        need(g-q(t["fee"])==q(t["reward"]),"Per-leaf reward minus full fee once")
        need(q(t["fee"])==[F(10,64),F(15,64),F(19,64)][t["depth"]],"Depth fee")
        modal=[a+p*b for a,b in zip(modal,values)]
        depth[t["depth"]]+=p;fee+=p*q(t["fee"]);quality+=p*g;reward+=p*q(t["reward"])
        failure+=p*int(not t["completed"])
    return dict(modal_means=modal,joint_quality=quality,fee=fee,reward=reward,
        failure_mass=failure,depth_masses=depth,explicit_stop_mass=stop,phase_compute_in_fee=False)

def decoded(x):
    if type(x) is list and len(x)==2 and all(type(a) is str and a.lstrip("-").isdigit() for a in x):
        return q(x)
    if type(x) is list:return [decoded(a) for a in x]
    if type(x) is dict:return {k:decoded(a) for k,a in x.items()}
    return x

def flow(model,saved,identity):
    need(saved["model_identity"]==identity and saved["policy"]["model_identity"]==identity,"Flow model seal")
    nodes={r["state_id"]:r for r in model["nodes"]}
    kernels={(r["state_id"],r["action"]):r for r in model["kernels"]}
    policies={h:v(p) for h,p in saved["policy"]["rows"]}
    need(set(policies)==set(nodes),"All public policy rows")
    need(all(len(p)==5 and sum(p)==1 and min(p)>=F(1,16) for p in policies.values()),"Continuous floor simplex")
    visits=defaultdict(F,{h:q(p) for h,p in model["roots"]});occupancy={};mass=defaultdict(F);stop=F()
    for h in sorted(nodes,key=lambda x:(-nodes[x]["remaining"],x)):
        occupancy[h]=[visits[h]*p for p in policies[h]]
        for a,u in zip(ACTIONS,occupancy[h]):
            for atom in kernels[h,a]["atoms"]:
                p=u*q(atom["mass"])
                if atom["successor"] is None:
                    mass[atom["terminal"]]+=p
                    if a=="STOP":stop+=p
                else:
                    need(nodes[atom["successor"]]["remaining"]<nodes[h]["remaining"],"Acyclic remaining budget")
                    visits[atom["successor"]]+=p
    need(sum(mass.values())==1,"Complete terminal mass one")
    need({k:q(a) for k,a in saved["state_visits"]}==dict(visits),"Saved visits")
    need({k:v(a) for k,a in saved["action_occupancy"]}==occupancy,"Saved action occupancies")
    need({k:q(a) for k,a in saved["terminal_mass"]}==dict(mass),"Saved terminal mass")
    stats=metric(model,mass,stop);need(decoded(saved["metrics"])==stats,"Full physical metrics")
    expected=set();path_mass=defaultdict(F)
    def walk(h,path,root,p):
        for a,pa in zip(ACTIONS,policies[h]):
            for j,atom in enumerate(kernels[h,a]["atoms"]):
                steps=path+((h,a,j),);value=p*pa*q(atom["mass"])
                if atom["successor"] is None:
                    expected.add((root,steps,atom["terminal"]))
                else:walk(atom["successor"],steps,root,value)
    for h,p in model["roots"]:walk(h,(),h,q(p))
    observed=set()
    for path in saved["paths"]:
        root,rp=path["root"];need(dict(model["roots"])[root]==rp,"Path root original mass")
        value=q(rp);h=root;steps=[]
        for s,a,j,pa,ka in path["steps"]:
            need(s==h and q(pa)==policies[s][ACTIONS.index(a)],"Path policy probability")
            atom=kernels[s,a]["atoms"][j];need(q(ka)==q(atom["mass"]),"Path kernel probability")
            value*=q(pa)*q(ka);steps.append((s,a,j));h=atom["successor"]
        need(h is None and atom["terminal"]==path["terminal"] and value==q(path["mass"]),"Full path product")
        key=(root,tuple(steps),path["terminal"]);need(key not in observed,"Unique full path")
        observed.add(key);path_mass[path["terminal"]]+=value
    need(observed==expected and len(observed)==saved["path_count"] and path_mass==mass,"Full path coverage")
    return dict(paths=len(observed),terminals=len(mass),visits=dict(visits),
                occupancy=occupancy,mass=dict(mass),metrics=stats)
