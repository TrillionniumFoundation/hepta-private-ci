"""Ordered replay. Decide from public observation only, then release that action."""
from collections import defaultdict, Counter
import argparse
import hashlib
import json
import re
from clock import Clock, ARMS
from partition import episodes,field,digest,pack,HERE,SHA,check
from reader import observe, within


def verify_lock():
    raw=(HERE/"FREEZE.json").read_bytes()
    for name,expected in json.loads(raw).items():
        check(digest((HERE/name).read_bytes())==expected,"lock changed")
    return digest(raw)


def action(s):
    # This is called only after the prediction commitment.
    result=json.loads(s[s.index("{"):])
    name=re.split(r"[./:]",result["name"].casefold())[-1]
    data=result["parameters"]
    check(type(data) is dict,"action schema")
    ident=digest(json.dumps(result,sort_keys=True,separators=(",",":")).encode())
    if name in ("click","tap","single_click"):
        p=(data["x"],data["y"])
        check(all(type(v) is int for v in p),"coordinate encoding")
        return "click",p,ident
    check(name in ("long_press","long_click","long_tap") or not ({"x","y"}&set(data)),"unknown location")
    return name,None,ident


def alignment(row,earlier,t,c):
    # Diagnostics only, never used in deciding any action.
    apparent=[action(s)[2] for s in field(row,"previous_actions").splitlines() if s.strip()]
    check(len(apparent)==max(t-1,0),"prefix length")
    for u,a in earlier.items():
        check(u<t,"future")
        for offset in (0,1):
            if 0<=u-offset<len(apparent):
                c["available_at_index_t_minus_"+str(offset)]+=1
                c["same_at_index_t_minus_"+str(offset)]+=int(a==apparent[u-offset])


class Online:
    def __init__(self,m):
        self.model=m
        self.seal=hashlib.sha256()
        self.calls=0
        self.pending=False
        self.restart()

    def restart(self):
        check(not self.pending,"unscored previous decision")
        self.model.reset()
        self.previous=None
        self.prefix=""
        self.actions={}
        self.whole=True

    def commit(self,t,x):
        check(not self.pending and (self.previous is None or t>self.previous),"order")
        previous=self.previous
        adjacent=previous is not None and t==previous+1
        if not adjacent:
            self.model.reset()
        self.whole=self.whole and t==(0 if previous is None else previous+1)
        obs=digest(pack(x.representation()))
        keys={"static":obs,"adjacency":(obs,adjacent),
              "state":(obs,adjacent,digest(pack(self.model.signature()))),"prefix":(obs,adjacent,self.prefix)}
        proposed=self.model.decide(x,adjacent)
        check(all(i==-1 or 0<=i<len(x.nodes) and x.nodes[i].hit for i in proposed.values()),"not actionable")
        self.seal.update(pack([self.calls,t,obs,adjacent,self.prefix,list(proposed.values())]))
        self.calls+=1
        self.pending=True
        self.record=(t,x,obs)
        groups=["all","first" if previous is None else "observed"]
        if previous is not None:
            groups.append("adjacent" if adjacent else "gap")
            if self.whole:
                groups.append("complete_nonempty")
        return proposed,groups,keys

    def release(self,row,counts):
        check(self.pending,"no decision")
        t,x,obs=self.record
        kind,p,h=action(field(row,"assistant"))
        alignment(row,self.actions,t,counts)
        allowed={i for i,node in enumerate(x.nodes) if node.hit and within(node.box,p)} if p else {-1}
        self.model.feedback(x,kind,p)
        self.actions[t]=h
        self.prefix=digest(pack([self.prefix,t,obs,kind,p]))
        self.previous=t
        self.pending=False
        return allowed,p is not None


class Metrics:
    def __init__(self):
        self.den=Counter()
        self.results={k:Counter() for k in ARMS}
        self.transition={k:Counter() for k in ARMS}

    def add(self,answers,correct,positive):
        self.den.update(n=1,positive=int(positive),reachable=int(positive and bool(correct)))
        for arm,id_ in answers.items():
            state=("hit" if id_ in correct else "miss" if id_<0 else "wrong") if positive else (
                  "stayed" if id_<0 else "false_click")
            self.results[arm][state]+=1
            if arm=="clock":
                main=state
            self.transition[arm][main+"_vs_"+state]+=1

    def summary(self):
        n=self.den["n"]
        status={}
        for k,c in self.results.items():
            check(sum(c.values())==n,"group size")
            wrong=c["wrong"]+c["false_click"]
            status[k]={t:c[t] for t in ("hit","miss","wrong","stayed","false_click")}
            status[k]["utility"]={str(w):c["hit"]-w*wrong for w in (1,4,10)}
        check(status["clock"]==status["direct_same"],"clock identity")
        return dict(counts=dict(self.den),arms=status,pairs={k:dict(v) for k,v in self.transition.items()})


def ceilings(obs):
    totals=Counter()
    for rows in obs.values():
        c=Counter(i for r in rows for i in r)
        n=len(rows)
        feasible=sum(bool(r) for r in rows)
        best=max(c.values(),default=0)
        hit=max((v for i,v in c.items() if i!=-1),default=0)
        totals.update(classes=1,rows=n,repeat_classes=int(n>1),shared_rows=n*int(n>1),
                      uncovered=n-feasible,extra_conflicts=feasible-best,
                      conflict_classes=int(feasible>best),max_correct=best,max_utility=max(0,5*hit-4*n))
    return dict(totals)


def run(path):
    lock=verify_lock()
    machine=Online(Clock())
    cohorts=defaultdict(Metrics)
    audit=defaultdict(lambda:defaultdict(list))
    alignment_counts=Counter()
    for group in episodes(path):
        machine.restart()
        for t,row in group:
            proposal,names,contexts=machine.commit(t,observe(row))
            feasible,positive=machine.release(row,alignment_counts)
            for name in names:
                cohorts[name].add(proposal,feasible,positive)
            for ablation,key in contexts.items():
                audit[ablation][key].append(feasible)
    reports={k:v.summary() for k,v in cohorts.items()}
    bound={k:ceilings(v) for k,v in audit.items()}
    scores={k:v["utility"]["4"] for k,v in reports["all"]["arms"].items()}
    test=max(scores[k] for k in ("static_strict","static_rank","dictionary","new_only","repeat_only","stop"))
    check(machine.calls==8417 and not machine.pending,"premature stop")
    return dict(lock=lock,dataset=SHA,observations=machine.calls,decision_sha256=machine.seal.hexdigest(),
                score_calls=machine.model.products,clock_calls=machine.model.updates,
                alignment=dict(alignment_counts),bounds=bound,groups=reports,
                strongest_direct=test,success=scores["clock"]>test)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("path")
    print(json.dumps(run(p.parse_args().path),indent=2))
