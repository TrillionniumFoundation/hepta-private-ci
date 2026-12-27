"""Replay each independently fitted residual offer before combining any peers."""
from base64 import b64decode
from hashlib import sha256
from itertools import combinations
from pathlib import Path
import json
import sys
import numpy as np

from massive_cell import PEERS,demonstrations,respond
from massive_data import ROOT,N,FRONT,dataset
from massive_graph import GRAPHS,RING,combine,graph_mask,topology
from massive_panel import body,digest,require
from massive_prior import direct,external,measure,panels
from massive_residual_peer import LENGTH,SIZE,STEP,WORDS,verify
from massive_step import difference


def derive(task,data,demo,offers):
    require(len(offers)==4 and all(v["ref"]==offers[0]["ref"] for v in offers),"population")
    terms = json.loads((ROOT/"residual_terms.json").read_bytes())
    h = np.array(terms,dtype=float)
    require(digest(terms)==WORDS and np.max(abs(h/(4*np.linalg.norm(h,axis=1)[:,None])-
            data.p[:-1].T))<1e-14,"names")
    states = []
    for i,(peer,r) in enumerate(zip(PEERS,offers,strict=True)):
        raw = b64decode(r["data"],validate=True)
        require(r["peer"]==i and len(raw)==LENGTH and sha256(raw).hexdigest()==r["stamp"],"wire")
        state = verify(raw,i,r["ref"])
        idx,y = demo.admit(peer,7)
        x = data.x[idx]
        initial = 2*data.p
        g = x.T@x
        d = x.T@(np.eye(60)[y]-x@initial)
        delta = np.linalg.solve(g+64*np.eye(64),d)
        q = np.rint(delta*STEP)
        expected = np.clip(q,-127,127).astype(int).T.ravel().tolist()+np.bincount(y,minlength=60).tolist()
        require(expected==state and len(idx)==r["size"][0] and r["size"][1]==LENGTH and
                r["info"]["clip"]==int((np.abs(q)>127).sum()) and r["info"]["round_gap"]>1e-10,
                "independent solve")
        states.append((g,d,delta,np.array(state,dtype=np.int64)))
    return states


def records(states,stations):
    require(len(stations)==4,"receipts")
    native = {}
    for i,item in enumerate(stations):
        require(item["peer"]==i and item["calls"]==216 and item["elapsed_ns"]>0,"calls")
        local = {}
        for who in range(1,16):
            if not (who&PEERS[i]):
                continue
            u = sum(s[3] for j,s in enumerate(states) if who&PEERS[j])
            key = str(who)
            local[key] = digest(u.tolist())
            require(native.setdefault(key,local[key])==local[key],"agreement")
        require(local==item["states"],"HIA computed sums")
    require(len(native)==15,"coverage")
    return native


def policies(data,demo,states):
    initial = 2*data.p
    table = {}
    norms = {}
    for who in range(1,16):
        active = [s for j,s in enumerate(states) if who&PEERS[j]]
        idx,y = demo.admit(who,7)
        exact = direct(data.x[idx],y,data.p,"shift",64,2)
        local = sum(s[2] for s in active)
        u = sum(s[3] for s in active)
        r = u[:3840].reshape(60,64).T/STEP
        require(np.array_equal(u[-60:],np.bincount(y,minlength=60)),"retained actions")
        a = sum(s[0] for s in active)+64*np.eye(64)
        offdiag = sum((v[0]@w[2] for v in active for w in active if v is not w),np.zeros_like(initial))
        defect = a@(initial+local-exact)-offdiag
        require(np.max(abs(defect))<1e-10,"interaction identity")
        table[who] = (dict(exact=exact,local=initial+local,wire=initial+r),u[-60:]>0)
        norms[str(who)] = dict(nonadd=float(np.linalg.norm(initial+local-exact)),
                               cross=float(np.linalg.norm(offdiag)/64),
                               quantization=float(np.linalg.norm(r-local)),
                               total=float(np.linalg.norm(initial+r-exact)),
                               error=float(np.max(abs(defect))))
        require(norms[str(who)]["nonadd"]<=norms[str(who)]["cross"]+1e-12,"bound")
    return table,norms


def proposals(owner,x,table,p):
    prior = respond(x@p,owner)
    result = {}
    for mask,(models,live) in table.items():
        for k,w in models.items():
            value = respond(x@w,owner)
            change = live[prior]&live[value]
            result.setdefault(k,{})[mask] = value
            result.setdefault(k+"_gate",{})[mask] = np.where(change,value,prior)
    return prior,result


def choose(task,x,table,p):
    dev = np.zeros((4,4),dtype=int)
    y = task.action[N:FRONT]
    _,pred = proposals(task.owner,x[N:FRONT],table,p)
    for i,a in enumerate(PEERS):
        sel = task.peer[N:FRONT]==i
        for j,b in enumerate(PEERS):
            dev[i,j] = np.count_nonzero((pred["wire_gate"][a|b]==y)&sel)
    return dev,topology(dev)


def arrange(route,y,pred):
    detail = []
    for i in range(4):
        sel = ((route==i)&(pred==y)).reshape(-1,10)
        detail.append([int(sel[:,:4].sum()),int(sel[:,4:].sum())])
    return detail


def evaluate(data,task,demo,states,selected,table):
    init,pred = proposals(task.owner,data.examples,table,data.p)
    source = np.repeat([k for k,_ in data.description["selection"]],10)
    route = np.where(data.language<4,data.language,source%4)
    local = PEERS
    all_peers = (15,)*4
    configs = dict(single=local,full=all_peers,fixed=graph_mask(RING),choice=graph_mask(selected))
    names = ["g"+"".join(map(str,g)) for g in GRAPHS]
    configs.update(dict(zip(names,map(graph_mask,GRAPHS),strict=True)))
    choices = {"prior":init}
    for model,values in pred.items():
        for k,assignment in configs.items():
            if k.startswith("g") and model!="wire_gate":
                continue
            choices[model+"_"+k] = combine(values,assignment,route)
    primary = "wire_gate_choice"
    comp = measure(task,data,panels(data,demo),choices,primary)
    totals = {}
    for name,action in choices.items():
        detail = arrange(route,data.y,action)
        totals[name] = [comp[name]["score"][k][1] for k in ("seen","new")]
        require(totals[name]==[sum(r) for r in zip(*detail,strict=True)],"receiver")
    select = [primary,"wire_gate_fixed","wire_gate_single","wire_gate_full","prior",
              "local_gate_choice","exact_gate_choice","exact_gate_full","wire_choice"]
    focus = {k:dict(comp[k],peers=arrange(route,data.y,choices[k])) for k in select}
    delta = {}
    for key in ("single","full","fixed","choice"):
        exact = choices["exact_gate_"+key]
        summed = choices["local_gate_"+key]
        wire = choices["wire_gate_"+key]
        delta[key] = [int(np.count_nonzero(u!=v)) for u,v in
                      ((exact,summed),(summed,wire),(exact,wire))]
    x,y = totals[primary]
    other = [totals["wire_gate_"+k] for k in ("fixed","single")]
    passed = all(x>=a and y>b for a,b in other)
    avg_num = [sum(t) for t in zip(*(totals["wire_gate_"+n] for n in names),strict=True)]
    return dict(sample=digest(data.description),count=len(data.y),assignment=digest(route.tolist()),
                totals=totals,focus=focus,passed=passed,graph_numerators=avg_num,disagree=delta,
                vs_mean=[9*x-avg_num[0],9*y-avg_num[1]])


def rebuild():
    task,bank = dataset()
    data = external(task)
    demo = demonstrations(task,bank)["center"]
    offers = json.loads((ROOT/"massive_residual_offers.json").read_bytes())
    stations = json.loads((ROOT/"massive_residual_checks.json").read_bytes())
    require(all(k["ref"]==offers[0]["ref"] for k in stations),"receipts")
    states = derive(task,data,demo,offers)
    native = records(states,stations)
    table,norms = policies(data,demo,states)
    dev,selected = choose(task,data.x,table,data.p)
    graph = []
    for g in GRAPHS:
        hits = [int(dev[i,j]) for i,j in enumerate(g)]
        graph.append([list(g),sum(hits),min(hits),hits])
    proof = dict(ref=offers[0]["ref"],native=native,norms=norms,development=dev.tolist(),
                 selected=list(selected),graphs=graph,frames=[r["size"] for r in offers])
    return proof,(task,demo,states,selected,table)


def panels12():
    from massive_match import third
    proof,args = rebuild()
    proof.update(v=evaluate(external(args[0]),*args),t=evaluate(third(args[0]),*args))
    return proof


if __name__=="__main__":
    if len(sys.argv)==1:
        sys.stdout.buffer.write(body(panels12())+b"\n")
    else:
        require(sys.argv[1:]==["fourth"],"mode")
        from massive_guard import fourth
        proof,args = rebuild()
        sys.stdout.buffer.write(body(evaluate(fourth(args[0]),*args))+b"\n")
