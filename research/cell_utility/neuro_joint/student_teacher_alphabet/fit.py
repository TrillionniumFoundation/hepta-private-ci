"""Pick one extra boundary at a time on the first 512 old hidden panels only."""
import json
from pathlib import Path
import sys

from . import law as l

a,x,p,m,HERE,np,check = l.a,l.x,l.p,l.m,l.HERE,l.np,l.check
bit,g,b = a.bit,a.g,a.b
r,u,e = bit.r,bit.u,bit.i.previous
CATEGORY = g.t.HIDDEN
FILES = ("base.json","base.py","correction.json","correct.py","test_correct.py","rank.hpp","law.cc","law.py","test_law.py","fit.py","test_fit.py",
         "../student_teacher_bit/results.json","../student_teacher_exchange/selection.json",
         "../student_teacher_exchange/policies.py","../student_teacher_exchange/evaluate.py",
         "../student_teacher_response/selection.json","../student_teacher_response/policy.py")


def identity():
    return {name:x.digest((HERE/name).read_bytes()) for name in FILES}


def sources():
    previous=json.loads((bit.HERE/"selection.json").read_bytes())
    _,exchange,_,seed=bit.sources()
    check(previous["files"]==bit.identity() and previous["seed"]==exchange["seed"])
    return previous,exchange,seed


def features(prefix,table):
    hist = bit.i.profiles(prefix)
    words = np.asarray([int.from_bytes(b.q.c.pack(h),"little") for h in hist],dtype=np.int32)
    mass = np.stack([u.relative(h) for h in hist])*(np.asarray(l.BASE,dtype=l.F)/l.D)
    positions = [rows[words] for rows in table.words]
    answers = np.stack([t[j] for t,j in zip(table.answers,positions,strict=True)],axis=1)
    weighted = answers.astype(np.int64)*np.asarray(b.a.MARGINS,dtype=np.int64)
    prices = np.column_stack([t[j] for t,j in zip(table.prices,positions,strict=True)])
    return np.asarray([h[4] for h in hist],dtype=np.uint8),(mass,weighted),prices


def letters(counts,cuts):
    check(tuple(sorted(set(cuts)))==cuts and 6 in cuts and counts.max()<=m.B)
    return np.searchsorted(cuts,counts,side="right").astype(np.uint8)


def select(plan,peer=None):
    mass,weighted=plan
    joint=mass*peer if peer is not None else mass
    weights=b.rounded(joint/joint.sum(axis=1,keepdims=True))
    return np.asarray([b.best(row)[0] for row in u.amounts(weights,weighted)],dtype=np.int32)


def records(stops,arms):
    check(stops.shape==(*arms.shape,m.K) and arms.min()>=-1 and arms.max()<m.K)
    first=np.take_along_axis(stops,np.maximum(arms,0)[...,None],axis=-1)[...,0]
    return np.stack((np.where(arms<0,0,first),arms+1),axis=-1).astype("<u2")


def cutoff(parent,rows):
    check(all(list(sorted(parent+(key,)))==row["model"]["cuts"] for key,row in rows.items()))
    best=min(rows,key=lambda key:(-rows[key]["total"],key))
    return tuple(sorted(parent+(best,)))


def training_data(draw,law,seed,table):
    counts,plans,stops,people=[],[],[],[]
    for j in range(a.TRAIN):
        population = g.profiles(seed,CATEGORY,j)
        actor = g.initial(seed,CATEGORY,j)
        prefix,after = g.draw(draw,law,seed,CATEGORY,j,population,actor,g.PREFIX)
        color,features_j,prices = features(prefix,table)
        counts.append(color)
        plans.append(features_j)
        suffix,_ = g.draw(draw,law,seed,CATEGORY,j,population,after,g.CONTINUE)
        first,_ = b.decide(table.policy,prices,suffix[:,:-1])
        stops.append(first)
        people.append(population)
    return np.stack(counts),plans,np.stack(stops),e.gain_table()[np.stack(people)]


def fit(fn,model,dataset,cuts,reference,baseline):
    counts,plans,stops,margin=dataset
    matrix,report,clock=l.compute(fn,model,cuts)
    start=x.source.timestamp()
    digits=letters(counts,cuts)
    index=l.indices(digits,len(cuts)+1)
    arms=np.stack([select(plan,matrix[row]) for plan,row in zip(plans,index,strict=True)])
    output=records(stops,arms)
    if cuts==a.START:
        check(np.array_equal(output,reference))
    utility,_=e.evaluate(margin,output[:,:,0].astype(np.int64))
    result=dict(model=report,choices=x.digest(output.tobytes()),total=int(utility.sum()),
                within=e.average(utility),delta=e.average(utility-baseline),
                changed=int((utility!=baseline).sum()),observed=int(len(np.unique(index))))
    return result,dict(table=clock,selection=p.interval(start))


def subset(source,records,width):
    raw=source.read()
    check(x.digest(raw)==records["choices"] and list(g.PANEL)[0]==CATEGORY)
    portion=raw[:g.PANEL[CATEGORY]*m.P*width*2]
    check(x.digest(portion)==records["conditions"][CATEGORY]["choices"])
    return np.frombuffer(portion,dtype="<u2",count=a.TRAIN*m.P*width).reshape(a.TRAIN,m.P,width)


def run(original,one):
    start=x.source.timestamp()
    files=identity()
    model=l.source()
    prev,older,seed=sources()
    local=subset(original,older,r.WIDTH)
    control=subset(one,prev,2)
    projection,response,(earlier,_,_)=r.sources()
    law=g.tables(projection)
    noted=x.source.timestamp()
    with g.library() as (draw,cc),g.a.library() as (compute,response_cc),b.c.library() as (dll,risk_cc),l.compiled() as (fn,cxx):
        check(cc==projection["compiler"] and response_cc==response["compiler"] and risk_cc==earlier["compiler"])
        clocks=dict(build=p.interval(noted))
        table,report,clocks["prepare"]=b.prepare(dll,compute,earlier)
        check(report==response["profiles"])
        noted=x.source.timestamp()
        dataset=training_data(draw,law,seed,table)
        _,plans,stops,margin=dataset
        own=np.stack([select(plan) for plan in plans])
        expected=records(stops,own)
        check(np.array_equal(expected[:,:,0],local[:,:,u.METHODS.index(u.SOLO)]))
        check(np.array_equal(expected[:,:,1],local[:,:,len(u.METHODS)+u.MODES.index(u.SOLO)]))
        baseline,_=e.evaluate(margin,expected[:,:,0].astype(np.int64))
        clocks["data"]=p.interval(noted)
        binary,clocks["binary"]=fit(fn,model,dataset,a.START,control,baseline)
        choices=[a.START]
        stages=[]
        for stage in (3,4):
            candidates={}
            times={}
            for k in a.CHOICES:
                if k in choices[-1]:
                    continue
                cuts=tuple(sorted(choices[-1]+(k,)))
                candidates[k],times[k]=fit(fn,model,dataset,cuts,control,baseline)
                print(cuts,round(times[k]["table"]["wall"]/1e9,3),file=sys.stderr,flush=True)
            choices.append(cutoff(choices[-1],candidates))
            stages.append(dict(candidates=candidates,winner=choices[-1]))
            clocks[str(stage)]=times
    check(files==identity() and len(choices)==3)
    clocks["all"]=p.interval(start)
    return dict(files=files,compiler=cxx,seed=prev["seed"],category=CATEGORY,train=a.TRAIN,
                own=e.average(baseline),binary=binary,unit=e.UNIT,stages=stages,chosen=choices),clocks


if __name__=="__main__":
    with Path(sys.argv[2]).open("rb") as old,Path(sys.argv[3]).open("rb") as one:
        result,times=run(old,one)
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(times,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,indent=2,sort_keys=True))
