"""Only after rebuilding the sealed choices can the simulator derive full goals."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json

from . import act as a

check,p=a.check,a.pop
METHODS=a.peer.NAMES
GRID=10**6
TESTS=("untrained","gpt","claude","o4","local")
COST=F(2,25)


def open_goals(dry,repo):
    seed,_,_=a.sample(dry)
    env=p.u.environment(repo)
    def complete(group,turn,who,index):
        req=p.new(seed,group,turn,who,index==1,env)
        label=req.text.split(" using ",1)[1].split(" in the ",1)[0]
        cue=req.text.split()[-2]
        check(cue==p.code(seed,group))
        [key]=[v.plan_id for v in req.db.plans if v.name==label]
        required="Active" if (cue in ("cancel","change"))!=(index==1) else "Suspended"
        order=req.db.customers[0].line_ids
        target=sum(1<<order.index(row.line_id) for row in req.db.lines
                   if row.plan_id==key and row.status.value==required)
        check(target.bit_count() in (1,2))
        return cue,target
    return complete


def threshold(hist):
    # Scores in one group are integer multiples of 1/36.
    check(hist and all(abs(k)<=36 and v>0 for k,v in hist.items()))
    n=sum(hist.values())
    denom=108*GRID
    rhs=120*pow(denom,n)
    def above(m):
        product=1
        for k,nk in hist.items():
            product*=pow(denom+k*GRID-36*m,nk)
        return product>=rhs
    lo,hi=-GRID,GRID
    if not above(lo):
        return lo
    while hi-lo>1:
        trial=(hi+lo)//2
        if above(trial):
            lo=trial
        else:
            hi=trial
    check(above(lo) and not above(lo+1))
    return lo


def paired(hist,charge):
    n=sum(hist.values())
    point=F(sum(k*v for k,v in hist.items()),n*36)
    bound=threshold(hist)
    return dict(groups=n,histogram=dict(hist),wins=sum(v for k,v in hist.items() if k>0),
        ties=hist.get(0,0),losses=sum(v for k,v in hist.items() if k<0),
        average=point,lower_grid=bound,strictly_positive=bound>0,
        per_group_price_limit=point*12,extra_sync_bytes=charge,
        per_byte_limit=(point*12/charge if charge else None))


def difference(score,baseline):
    main=sum(score[k] for k in ("mix0","mix1","mix2"))
    alt=sum(score[k] for k in ("local0","local1","local2")) if baseline=="local" else 3*score[baseline]
    return main-alt


def evaluate(lock,raw,complete):
    n,w=lock["groups"],lock["width"]
    hits=[Counter() for _ in p.MODES]
    ceilings=Counter()
    by_term=[{k:Counter() for k in a.cell.TERMS} for _ in p.MODES]
    by_time=[[Counter() for _ in range(4)] for _ in p.MODES]
    hist={k:Counter() for k in (*TESTS,"reversed")}
    i=0
    groups=Counter()
    above=Counter()
    for start in range(0,n,w):
        paired_goals={}
        for index,mode in enumerate(p.MODES):
            scores=[Counter() for _ in range(w)]
            for turn in range(4):
                for j in range(w):
                    for user in range(3):
                        cue,goal=complete(start+j,turn,user,index)
                        if index==0:
                            paired_goals[j,turn,user]=goal
                            if not turn and not user:
                                groups[cue]+=1
                        else:
                            check(paired_goals[j,turn,user]==goal)
                        answer=raw[i:i+len(METHODS)]
                        i+=len(METHODS)
                        check(len(answer)==len(METHODS) and 0<min(answer)<=max(answer)<=7)
                        available=int(goal<8)
                        ceilings[mode]+=available
                        above[mode]+=int(goal.bit_count()==2)
                        for name,selected in zip(METHODS,answer,strict=True):
                            correct=int(selected==goal)
                            scores[j][name]+=correct
                            by_term[index][cue][name]+=correct
                            hits[index][name]+=correct
                            by_time[index][turn][name]+=correct
                        if index==0:
                            check(int(answer[METHODS.index("hand")]==goal)==available)
                        if index==2:
                            check(len(set(answer[:6]+answer[12:13]))==1)
            if index<2:
                for x in scores:
                    if index==0:
                        for key in TESTS:
                            hist[key][difference(x,key)]+=1
                    else:
                        hist["reversed"][difference(x,"untrained")]+=1
    check(i==len(raw)==lock["actions"] and sum(groups.values())==n)
    trials={k:paired(v,18 if k=="local" else 0) for k,v in hist.items()}
    check(all(v["groups"]==n for v in trials.values()))
    rows={}
    for mode,totals,terms,turns in zip(p.MODES,hits,by_term,by_time,strict=True):
        methods={name:dict(hits=num,mean=F(num,12*n),net=F(num,12*n)-COST) for name,num in totals.items()}
        mean=F(sum(totals[k] for k in ("mix0","mix1","mix2")),36*n)
        rows[mode]=dict(methods=methods,mix=mean,mix_net=mean-COST,ceiling=F(ceilings[mode],12*n),
             two_targets=above[mode],term_hits=terms,turn_hits=turns)
    return dict(groups=groups,panel=rows,comparisons=trials,grid=GRID,
                pass_all=all(v["strictly_positive"] for v in trials.values()))


def score(dry,repo):
    begin=a.clock()
    frozen=(a.HERE/("dry.json" if dry else "actions.json")).read_bytes()
    rebuilt,choices,metrics=a.run(dry,repo)
    check(json.dumps(rebuilt,sort_keys=True)==json.dumps(json.loads(frozen),sort_keys=True))
    check(sha256(choices).hexdigest()==rebuilt["digest"])
    stage=a.clock()
    complete=open_goals(dry,repo)
    result=evaluate(rebuilt,choices,complete)
    result.update(reference=sha256(frozen).hexdigest(),action_digest=rebuilt["digest"])
    return result,dict(replay=metrics,score=a.elapsed(stage),total=a.elapsed(begin))


if __name__=="__main__":
    dry,dest,repo=a.inputs()
    report,runtime=score(dry,repo)
    print_report=json.loads(json.dumps(report,default=str))
    a.emit(dest,print_report,runtime)
