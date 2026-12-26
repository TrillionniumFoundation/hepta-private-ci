"""Choose a deterministic activation table. Candidate recursion never supplies the guarantee."""
from fractions import Fraction as Q
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import upper as u

c,t,S,N,M,check,HERE=u.c,u.t,u.S,u.N,u.M,u.check,u.HERE
d,s,l=c.d,c.s,c.l
FILES=("PLAN.md","fit.py","test_fit.py","upper.py","upper.json","../student_teacher_watch/choose.py",
       "../student_teacher_watch/selection.json","../student_teacher_watch/life.py",
       "../student_teacher_likelihood/stress.py","../student_teacher_likelihood/selection.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def inputs(raw,packet):
    source=json.loads((c.HERE/"selection.json").read_bytes())
    check(source["files"]==c.identity() and source["primary"]==8 and source["scale"]==t.GRID)
    known=source["intervals"]["1"]["budgets"]["8"]
    check(known["threshold"]==571 and known["conditional_upper"]<=8*t.GRID)
    policy,k,laws=s.arrays(raw,packet)
    radius,points=t.g.lattice(128)
    check(k==radius)
    charge=[int(S*points[-j]) for j in range(-k,k+1)]
    survival={name:[tuple(Q(v,t.GRID) for v in pair) for pair in row["tail"]]
              for name,row in source["thresholds"]["571"].items()}
    upper=max(l.total(survival[name],N-1)[1] for name in c.CONDITIONS)
    check(upper<=u.B)
    # At t=0, immediate activation is infeasible. Extending with one possible extra
    # active panel is only an optimistic initial proposal for its duration.
    for tail in survival.values():
        tail.append((Q(0),Q(1)))
    H=[int(S*l.total(survival["hidden"],N-t0)[0]) for t0 in range(M+1)]
    I=[t.g.ceil(S*l.total(survival["independent"],N-t0)[1]) for t0 in range(M+1)]
    return dict(k=k,old=policy,visible=laws,survival=survival,prices=charge,h=H,i=I,
                reference=known["watch"],upper=upper)


def expected(kernel,k,values,high):
    check(len(kernel)==4*k+1 and len(values)==2*k+1)
    extended=[0]*(2*k)+values+[high]*(2*k)
    raw=d.mul(extended,kernel[::-1])
    return [y//S for y in raw[4*k:6*k+1]]


def propose(data,price):
    k,charges=data["k"],data["prices"]
    kernel=data["visible"]["hidden"]["digits"]
    fee=t.g.ceil(S*Q(price))
    policy=[]
    future=None
    for step in range(M,-1,-1):
        actions=[]
        scores=[]
        A=data["h"][step]
        W=data["i"][step]+fee
        if future is not None:
            child=expected(kernel,k,future,data["h"][step+1])
        for index,z in enumerate(charges):
            open_score=A-(W*z)//S
            act,value=(d.USE,open_score) if open_score>0 else (d.LOCAL,0)
            if future is not None and 0<index<2*k:
                ask=child[index]-z
                if ask>value:
                    act,value=d.ASK,ask
            if index==0:
                act,value=d.LOCAL,0
            elif index==2*k:
                act,value=d.USE,max(0,open_score)
            if step==0 and index==k:
                # An unconditional opening always violates both 5% caps.
                act,value=(d.ASK,child[index]-z) if child[index]>z else (d.LOCAL,0)
            actions.append(act)
            scores.append(value)
        policy.append(bytes(actions))
        future=scores
    result=b"".join(reversed(policy))
    check(result[k] in (d.ASK,d.LOCAL))
    return result


def evaluate(policy,data):
    k=data["k"]
    if policy[k]==d.LOCAL:
        zero={v:[0,0] for v in ("active","pilot","sent","declare")}
        return dict(laws={key:zero for key in data["visible"]},risk=0,resource=[0,0])
    check(policy[k]==d.ASK)
    doses={}
    for name,model in data["visible"].items():
        trace=d.trace(policy,k,[model["digits"]]*M)
        doses[name]=l.exposure(trace,data["survival"][name],N,1,c.EPS)
    risk=max(doses[key]["declare"][1] for key in c.CONDITIONS)
    return dict(laws={name:t.encode(v) for name,v in doses.items()},
                risk=t.hi(risk),resource=c.span(c.lower_j(doses)))


def search(try_it):
    eligible=[bool(try_it(Q(p))) for p in u.TRIALS]
    for j in range(len(eligible)-1):
        if eligible[j]!=eligible[j+1]:
            low=Q(u.TRIALS[j])
            high=Q(u.TRIALS[j+1])
            for _ in range(12):
                center=(low+high)/2
                if bool(try_it(center))==eligible[j]:
                    low=center
                else:
                    high=center
            return [str(low),str(high)]
    return None


def run(raw,packet):
    files=identity()
    bounds=json.loads((HERE/"upper.json").read_bytes())
    check(bounds["files"]==u.identity())
    full=t.start()
    data=inputs(raw,packet)
    known=data["reference"]
    check(known["resource"][0]==bounds["lower"])
    audit=evaluate(data["old"],data)
    for key,row in audit["laws"].items():
        for metric,(lo,hi) in row.items():
            ref=known["laws"][key][metric]
            check(lo<=ref[0]<=ref[1]<=hi)
    clock=dict(preparation=t.elapsed(full),trials={})
    trials=[]
    best=known["resource"][0]
    chosen=data["old"]
    winner=None
    winner_record=known
    tested={}
    def attempt(price):
        nonlocal best,chosen,winner,winner_record
        stamp=t.start()
        proposed=propose(data,price)
        if proposed not in tested:
            tested[proposed]=evaluate(proposed,data)
        score=tested[proposed]
        ok=score["risk"]*20<=t.GRID
        low=score["resource"][0]
        trials.append(dict(price=str(price),ok=ok,evaluation=score,digest=sha256(proposed).hexdigest()))
        if ok and low>best:
            best,chosen,winner,winner_record=low,proposed,price,score
        print(str(price),score["risk"],low,ok,file=sys.stderr,flush=True)
        clock["trials"][str(price)]=t.elapsed(stamp)
        return ok
    flip=search(attempt)
    gaps={name:row["upper"]-best for name,row in bounds["conditions"].items()}
    check(min(gaps.values())>=0 and files==identity())
    output=packet[:2*t.a.N]+chosen
    clock["all"]=t.elapsed(full)
    result=dict(files=files,grid=t.GRID,budget=u.B,threshold=571,conditional=t.hi(data["upper"]),
                control=known,baseline_check=audit,flip=flip,proposals=trials,unique=len(tested),
                selected=str(winner) if winner is not None else "unchanged",score=winner_record,
                improvement=best-known["resource"][1],gaps=gaps,packet=t.metadata(output),
                edits=sum(u1!=v1 for u1,v1 in zip(chosen,data["old"],strict=True)))
    return result,clock,output


if __name__=="__main__":
    result,timing,packet=run(*(Path(v).read_bytes() for v in sys.argv[2:4]))
    with Path(sys.argv[1]).open("x") as out,Path(sys.argv[4]).open("xb") as target:
        print(json.dumps(timing,sort_keys=True,indent=2),file=out)
        target.write(packet)
    print(json.dumps(result,sort_keys=True,indent=2))
