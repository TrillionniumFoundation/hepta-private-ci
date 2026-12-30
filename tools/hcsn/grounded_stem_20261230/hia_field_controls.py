"""Fixed-round host publication guard and adversarial tests on the same immutable HIA program."""
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import json
import sys
if __package__:
    from . import hia_field_eval as e
else:
    import hia_field_eval as e
f=e.f
need=e.need


@dataclass(frozen=True)
class State:
    alpha:tuple
    index:int
    tip:str


class Session:
    """Single owner, externally frozen count source. Only the host advances this cursor."""
    def __init__(self,core,plan):
        self.core=core
        self.digests=[e.hash_json(e.count_pair(item)) for item in plan["settings"]["main"]["log"]]
        self.groups=plan["settings"]["main"]["groups"]
        root=e.hash_json(["field.demo.v1",f.identity(core),self.digests])
        self.current=State((0,0,0),0,root)
        self.history=[]

    def issue(self,expected,op,counts):
        prev=self.current
        need(prev==expected and type(op) is int and op==prev.index and 0<=op<3
             and prev.alpha[op]==0,"only unvisited operation in this frozen round")
        need(e.hash_json(counts)==self.digests[op],"unrecognized counts")
        for rows,n in zip(counts,self.groups,strict=True):
            need(all(sum(row)<=4*n for row in rows),"oversubscribed phase")
        answer=f.edit(self.core,prev.alpha,op,*counts)
        next_alpha=answer["state"]
        need(next_alpha==list(prev.alpha[:op])+[answer["use"]]+list(prev.alpha[op+1:]),
             "scope mismatch")
        tip=e.hash_json([prev.tip,op,self.digests[op],answer,f.identity(self.core)])
        self.history.append(prev)
        self.current=State(tuple(next_alpha),op+1,tip)
        return self.current

    def undo(self,expected):
        need(expected==self.current and bool(self.history),"wrong undo point")
        self.current=self.history.pop()
        return self.current


def negative(fn):
    try:
        fn()
    except ValueError:
        return 1
    raise AssertionError("invalid operation accepted")


def host_checks(core,plan):
    session=Session(core,plan)
    start=session.current
    failures=negative(lambda:session.undo(start))
    trace=[]
    for j,entry in enumerate(plan["settings"]["main"]["log"]):
        prior=session.current
        counts=e.count_pair(entry)
        wrong=deepcopy(counts)
        wrong[1][12][2]+=1
        failures+=negative(lambda:session.issue(prior,j,wrong))
        failures+=negative(lambda:session.issue(prior,(j+1)%3,counts))
        next_state=session.issue(prior,j,counts)
        failures+=negative(lambda:session.issue(prior,j,counts))
        failures+=negative(lambda:session.undo(prior))
        need(next_state.tip!=prior.tip and next_state.index==prior.index+1,"sequence")
        if j==1:
            need(next_state.alpha==prior.alpha,"expected audited no-op")
        need(session.undo(next_state)==prior and session.issue(prior,j,counts)==next_state,"undo")
        trace.append(dict(origin=prior.tip,after=next_state.tip,alpha=list(next_state.alpha)))
    need(list(session.current.alpha)==plan["settings"]["main"]["alpha"],"profile")
    for _ in range(3):
        session.undo(session.current)
    need(session.current==start,"restored initial owner")
    return dict(genesis=start.tip,history=trace,rejected=failures,reset=True)


def tie_controls(core):
    initial=[[3,4,22] for _ in range(13)]
    # utility of baseline = 4. Entries below use only (wrong, unknown, good).
    out=[]
    rows=[
        ({1:[3,4,22]},{1:[3,4,24]},(0,0)),
        ({1:[4,4,42]},{1:[3,4,24]},(0,0)),
        ({1:[3,5,42]},{1:[3,4,24]},(0,0)),
        ({1:[3,4,24],2:[2,4,18]},{2:[2,4,18]},(2,2)),
        ({1:[2,4,18],2:[2,4,18]},{1:[2,4,18]},(1,1)),
        ({1:[3,4,24],2:[3,4,25]},{1:[3,4,24],2:[3,5,25]},(2,0)),
        ({12:[1,1,42]},{12:[1,1,42]},(12,12)),
        ({3:[3,4,28]},{3:[4,4,42]},(3,0)),
        ({3:[3,4,28]},{3:[3,4,22]},(3,0))]
    for train,audit,expected in rows:
        a=[train.get(i,x) for i,x in enumerate(initial)]
        b=[audit.get(i,x) for i,x in enumerate(initial)]
        r=f.edit(core,[3,0,7],1,a,b)
        e.verify_decision(r,(a,b))
        need((r["suggest"],r["use"])==expected and r["state"]==[3,expected[1],7],
             "policy edge case")
        out.append(list(expected))
    # Document the low-level, one-pass boundary. A rejected proposal emits zero at its target.
    reset=f.edit(core,[3,9,7],1,initial,initial)
    need(reset["state"]==[3,0,7],"primitive contract")
    return dict(cases=out,primitive_overwrites_visited_target=True)


def bounds(core):
    names=[]
    counts=[[2,1,1] for _ in range(13)]
    for x in (-1,13):
        for i in range(3):
            a=[0,0,0]
            a[i]=x
            names.append(("field"+str(i)+"_"+str(x),lambda a=a:f.read(core,a,[()])))
    for value in (-1,65537):
        altered=deepcopy(counts)
        altered[-1][1]=value
        names.append(("count_"+str(value),lambda altered=altered:f.edit(core,[0]*3,0,counts,altered)))
    for op in (-1,3):
        names.append(("operation_"+str(op),lambda op=op:f.edit(core,[0]*3,op,counts,counts)))
    seen=[]
    for label,fn in names:
        try:
            fn()
        except Exception as exc:
            need(type(exc).__name__=="HIAProgramTrap" and "BOUNDS" in str(exc),"VM rejection")
            seen.append(label)
        else:
            raise ValueError("missing bounds trap")
    return seen


def coverage(core):
    # Each of the three fields separately sees 0..12. This is not the 13^3 Cartesian product.
    samples=[]
    for j in range(13):
        profile=[j,(j+4)%13,(j+9)%13]
        rows,ticks=f.read(core,profile,[(n,) for n in range(946,982)])
        expected=e.b.b.extra(profile)
        need(e.np.array_equal(rows[:,:60],expected),"extent")
        samples.append(dict(alpha=profile,hash=e.fp(rows[:,:60]),ticks=ticks))
    return samples


def run(vm,folder):
    pins,plan,_=e.ancestor.pins(vm)
    w=e.b.e.physical(folder)
    program=f.v.verify_program(f.graph(w))
    code={n:e.ancestor.digest(e.HERE/n) for n in ("hia_field.py","hia_field_eval.py","hia_field_controls.py")}
    return dict(source=pins,code=code,core=f.identity(program),host=host_checks(program,plan),
                policy=tie_controls(program),bounds=bounds(program),coverage=coverage(program),
                production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
