"""Paired retrospective diagnosis using the 6,656 exposed boards only."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import device as d
from ..student_teacher_duo import exposed as baseline

r,f,t,np,check,HERE=d.r,d.f,d.t,d.np,d.check,d.HERE
N,G,K=d.k.N,f.G,d.k.K
FILES=("PLAN.md","device.cc","device.py","test_device.py","fit.py","selection.json",
       "replay.py","test_replay.py","../student_teacher_pilot/price.json",
       "../student_teacher_duo/exposed.json","../student_teacher_duo/exposed.py",
       "../student_teacher_duo/receiver.py","../student_teacher_watch/replay.py",
       "../student_teacher_decide/evaluate.py","../student_teacher_alphabet/selection.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def options(record):
    main=record["results"][str(f.a.MAIN)]
    check(record["grid"]==G and record["files"]==f.identity() and main["selected"]=="check")
    check(main["duration"][1]<=8*G)
    direct=main["methods"]["direct"]["winner"]
    guard=main["methods"]["check"]["winner"]
    check(direct["risk"][1]*20<=G and guard["risk"][1]*20<=G)
    cap,n,h=main["threshold"],guard["timeout"],guard["threshold"]
    return dict(duo=d.spec(K,16,None,d.k.L),direct=d.spec(K,direct["timeout"],None,cap),
                unverified=d.spec(K,n,None,cap),delay=d.spec(K,n,-2*K,cap),
                check=d.spec(K,n,h,cap),hard=d.spec(K,n,h,8,True))


def receive(model,opts,ranks,tags):
    check(ranks.shape==tags.shape and len(ranks)%N==0 and tags.shape[1]==48)
    ids=[r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags]
    commands={}
    clocks={k:[] for k in opts}
    complete=np.ones_like(tags)
    for name,setting in opts.items():
        needs,actions=d.apply(model,setting,ranks,tags,complete)
        expected=d.reference(model,setting,ids)
        check((needs==expected[:,None]).all())
        check((actions==np.where(needs==d.d.USE,d.d.USE,d.d.LOCAL)).all())
        commands[name]=expected
    for j in range(9):
        for name in (opts if j%2==0 else reversed(opts)):
            start=t.start()
            needs,actions=d.apply(model,opts[name],ranks,tags,complete)
            clocks[name].append(t.elapsed(start))
            check((needs==commands[name][:,None]).all())
    # A common incomplete check cancels the rest of that period, including on rejected checks.
    missing=commands["check"]==d.VERIFY
    complete[missing]=0
    needs,actions=d.apply(model,opts["check"],ranks,tags,complete)
    expected=commands["check"].copy()
    expected[np.cumsum(missing.reshape(-1,N),axis=1).ravel()>0]=d.d.LOCAL
    expected[missing]=d.VERIFY
    check((needs==expected[:,None]).all() and (actions==d.d.LOCAL).all())
    return commands,clocks


def usage(commands):
    test=commands==d.VERIFY
    vector=np.where(test,d.d.ASK,commands)
    check(np.isin(vector,[d.d.ASK,d.d.LOCAL,d.d.USE]).all())
    summary=r.prior.legacy.uses(vector,N)
    j=np.flatnonzero(test)
    check((j%N>0).all() and (j%N<16).all())
    check((commands[j-1]==d.d.ASK).all() and (commands[j+1]!=d.d.ASK).all())
    check((test.reshape(-1,N).sum(axis=1)<=1).all())
    return dict(**summary,initial=int((commands==d.d.ASK).sum()),verify=len(j),
                rejected=int((commands[j+1]==d.d.LOCAL).sum()),verification_bytes=145*len(j))


def timing(masks):
    initial=masks["unverified"]
    delayed=masks["delay"]
    checked=masks["check"]
    check((delayed==d.VERIFY).tolist()==(checked==d.VERIFY).tolist())
    j=np.flatnonzero(checked==d.VERIFY)
    check((initial[j]==d.d.USE).all() and (delayed[j+1]==d.d.USE).all())
    active=lambda val:(val.reshape(-1,N)==d.d.USE).sum(axis=1)
    early,late,kept=map(active,(initial,delayed,checked))
    # Ignoring the first paid jump can extend a later lifetime.
    check(((kept==late)|(kept==0)).all())
    return dict(first_opportunities=len(j),net_wait_loss=int((early-late).sum()),
                extended=int((late>early).sum()),net_veto_loss=int((late-kept).sum()),
                accepted=int((kept>0).sum()),veto=int((kept<late).sum()))


def totals(rows,margins,commands,limit,old):
    check(rows.shape==(*margins.shape,2,2))
    paths={tag:usage(path) for tag,path in commands.items()}
    check(all(paths["duo"][k]==v for k,v in old["usage"]["duo"].items()))
    check(paths["hard"]["active"]<=8*paths["hard"]["openings"])
    methods={}
    states={}
    for tag in ("four","local",*commands):
        if tag in commands:
            data=np.where((commands[tag]==d.d.USE)[:,None,None],rows[:,:,0],rows[:,:,1])
        else:
            data=rows[:,:,int(tag=="local")]
        first,arm=data[:,:,0],data[:,:,1]
        score,detail=r.e.evaluate(margins,first)
        methods[tag]=detail
        states[tag]=(score,first,arm)
    paired={}
    pairs=[(tag,"local") for tag in states if tag!="local"]
    pairs.extend(("check",tag) for tag in states if tag not in ("local","check"))
    pairs.append(("delay","unverified"))
    for left,right in pairs:
        detail=r.group.contrast(states[left],states[right],limit)
        delta=states[left][0]-states[right][0]
        periods=delta.reshape(-1,N*48).sum(axis=1)
        detail.update(periods_up=int((periods>0).sum()),periods_down=int((periods<0).sum()),
                      periods_same=int((periods==0).sum()))
        check(detail["delta"]==r.e.average(delta))
        paired[left+"_"+right]=detail
    check(paired["duo_local"]==old["pairs"]["duo_local"])
    check(paired["four_local"]==old["pairs"]["four_local"])
    for tag in commands:
        if tag!="check":
            check(Q(paired["check_local"]["delta"])-Q(paired[tag+"_local"]["delta"])==
                  Q(paired["check_"+tag]["delta"]))
    return dict(stats=methods,usage=paths,pairs=paired,waiting=timing(commands))


def forecast(raw,base,body,record):
    _,_,laws,traces,thresholds=f.begin(raw,base,body)
    main=record["results"][str(f.a.MAIN)]
    winner=main["methods"]["check"]["winner"]
    m=winner["timeout"]
    tables=f.history(laws,traces,main["threshold"])
    one={name:f.ONE for name in f.KINDS}
    checked=f.account(tables[1,m],1,thresholds[winner["threshold"]])
    check(checked==winner["laws"])
    estimates=dict(unverified=f.account(tables[0,m],0,one),delay=f.account(tables[1,m],1,one),
                   check=checked,hard=winner["hard"]["laws"],direct=main["methods"]["direct"]["winner"]["laws"])
    def loss(first,second):
        return [first[0]-second[1],first[1]-second[0]]
    out={}
    for name in f.KINDS:
        a,b,c=[estimates[tag][name]["active"] for tag in ("unverified","delay","check")]
        out[name]=dict(net_wait_loss=loss(a,b),net_veto_loss=loss(b,c),total=loss(a,c))
    return dict(rows=estimates,loss=out)


def price(usage,clocks,fees,windows):
    data={}
    for tag,row in usage.items():
        cpu=sorted(v["cpu"] for v in clocks[tag])[4]
        switch=Q(cpu,windows*10**9)
        send=Q(row["wire"],145*row["periods"]*N)
        active=Q(row["active"],row["periods"]*N)
        tree=Q(fees["tree"])*send
        student=Q(fees["extra_choice"])*active
        data[tag]=dict(switch=str(switch),tree=str(tree),student=str(student),
                       cpu=str(switch+tree+student),wire=str(Q(145,48)*send))
    return data


def run(base,body,raw,choices,mass):
    files=identity()
    old=json.loads((r.HERE/"exposed.json").read_bytes())
    check(old["files"]==baseline.identity())
    record=json.loads((HERE/"selection.json").read_bytes())
    opts=options(record)
    mark=t.start()
    clock={}
    ranks,tags,seed,_=r.group.visible(raw)
    cut=r.prior.archive.t.a.TRAIN
    clock["prepare"]=t.elapsed(mark)
    with d.compiled() as (kernel,meta):
        adapters,_,_=r.bind(kernel,base,body,json.loads((r.HERE/"selection.json").read_bytes()))
        masks,clock["controls"]=receive(adapters["duo"],opts,ranks[cut:],tags[cut:])
    digest={tag:sha256(val.tobytes()).hexdigest() for tag,val in masks.items()}
    check(digest["duo"]==old["masks"]["duo"])
    stamp=t.start()
    costs=json.loads((HERE/"../student_teacher_pilot/price.json").read_bytes())
    selection=json.loads((r.prior.archive.HERE/"selection.json").read_bytes())
    check(selection["files"]==r.prior.archive.identity() and sha256(choices).hexdigest()==selection["choices"])
    data=np.frombuffer(choices,dtype="<u2").reshape(-1,48,4,2)[cut:,:,2:,:].astype(np.int64)
    check(len(data)==len(masks["check"])==6656)
    table=r.e.gain_table()
    limit=r.e.REMAINING*int(np.abs(table).max())
    results={}
    clock["prices"]={}
    for name,key,left,right,offset in r.prior.archive.t.slices():
        if name=="train":
            continue
        idx=slice(offset-cut,offset+right-left-cut)
        gains=table[np.stack([r.g.profiles(seed,key,j) for j in range(left,right)])]
        piece={tag:v[idx] for tag,v in masks.items()}
        report=totals(data[idx],gains,piece,limit,old["results"][name])
        clock["prices"][name]=price(report["usage"],clock["controls"],costs,48*len(data))
        results[name]=report
    clock["score"]=t.elapsed(stamp)
    stamp=t.start()
    estimates=forecast(mass,base,body,record)
    clock["forecast"]=t.elapsed(stamp)
    check(files==identity())
    return dict(files=files,compiler=meta,packet=t.metadata(body+opts["check"]),grid=G,
                options={k:v.hex() for k,v in opts.items()},masks=digest,results=results,windows=48*len(data),
                incomplete_verifications=int((masks["check"]==d.VERIFY).sum()),theory=estimates),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:7]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
