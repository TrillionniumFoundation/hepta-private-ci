"""Independent receiver paths on 6,656 previously exposed panels with paired timing controls."""
from fractions import Fraction as Q
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import fit as f
from . import device as d
from ..student_teacher_discrete import replay as baseline

HERE,r,t,check,np=f.HERE,d.r,d.t,d.check,d.np
old=baseline.old
N=64
MAIN="adaptive_110"
FILES=("PLAN.md","selection.json","fit.py","device.cc","device.py","test_device.py","replay.py","test_replay.py",
       "../student_teacher_discrete/results.json","../student_teacher_discrete/replay.py",
       "../student_teacher_pilot/price.json","../student_teacher_duo/receiver.py",
       "../student_teacher_alphabet/selection.json","../student_teacher_decide/evaluate.py")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def variants(selection):
    check(selection["files"]==f.identity() and selection["main"]==f.a.PRIMARY)
    result={}
    for q in f.a.LEVELS:
        row=selection["levels"][str(q)]
        cap=row["cap"]
        for name,item in row["tiers"].items():
            check(item["pick"]["feasible"])
            result[name+"_"+str(q//10**6)]=d.spec(item["pick"]["rule"],cap)
        if q==f.a.PRIMARY:
            for name,item in row["ablation"].items():
                result[name]=d.spec(item["rule"],cap)
    return result


def receive(model,options,ranks,tags):
    ready=np.ones_like(tags)
    ids=[r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in tags]
    clock={key:[] for key in options}
    commands={}
    for key,cfg in options.items():
        needs,active=d.apply(model,cfg,ranks,tags,ready)
        expected=d.reference(model,cfg,ids)
        check((needs==expected[:,None]).all() and (active==np.where(needs==2,2,0)).all())
        commands[key]=expected
    for j in range(9):
        for name in (options if j%2==0 else reversed(options)):
            mark=t.start()
            needs,active=d.apply(model,options[name],ranks,tags,ready)
            clock[name].append(t.elapsed(mark))
            check((needs==commands[name][:,None]).all())
    incomplete={}
    for stage in (3,4):
        ready.fill(1)
        path=commands[MAIN]
        missing=path==stage
        ready[missing]=0
        needs,active=d.apply(model,options[MAIN],ranks,tags,ready)
        expected=path.copy()
        expected[np.cumsum(missing.reshape(-1,N),axis=1).ravel()>0]=0
        expected[missing]=stage
        check((needs==expected[:,None]).all() and (active==np.where(needs==2,2,0)).all())
        incomplete[stage]=int(missing.sum())
    return commands,clock,incomplete


def usage(vector):
    check(np.isin(vector,[0,1,2,3,4]).all())
    basic=r.prior.legacy.uses(np.where(vector>=3,1,vector),N)
    first=np.flatnonzero(vector==3)
    second=np.flatnonzero(vector==4)
    for phase,prior in ((first,1),(second,3)):
        check((phase%N>0).all() and (phase%N<16).all() and (vector[phase-1]==prior).all())
        check((vector[phase+1]!=1).all())
        check(len(set(phase//N))==len(phase))
    check(len(second)==int((vector[first+1]==4).sum()))
    return dict(**basic,pilot=int((vector==1).sum()),first=len(first),second=len(second),
                first_pass=int((vector[first+1]==2).sum()),second_pass=int((vector[second+1]==2).sum()),
                verification_bytes=145*(len(first)+len(second)))


def pairs(paths,rows,margins,limit):
    states={}
    stats={}
    ledgers={key:usage(seq) for key,seq in paths.items()}
    for name in ("local","four",*paths):
        answers=(np.where((paths[name]==2)[:,None,None],rows[:,:,0],rows[:,:,1])
                 if name in paths else rows[:,:,int(name=="local")])
        first,arm=answers[:,:,0],answers[:,:,1]
        score,details=r.e.evaluate(margins,first)
        states[name]=(score,first,arm)
        stats[name]=details
    comparisons=[(key,"local") for key in states if key!="local"]
    comparisons.extend((MAIN,key) for key in states if key not in ("local",MAIN))
    comparisons.append(("delay","immediate"))
    for label in ("100","200"):
        comparisons.extend(("adaptive_"+label,k+"_"+label) for k in ("single","double"))
    results={}
    for key,control in comparisons:
        diff=r.group.contrast(states[key],states[control],limit)
        delta=states[key][0]-states[control][0]
        groups=delta.reshape(-1,N*48).sum(axis=1)
        check(diff["delta"]==r.e.average(delta))
        diff.update(periods_up=int((groups>0).sum()),periods_same=int((groups==0).sum()),
                    periods_down=int((groups<0).sum()))
        results[key+"__"+control]=diff
    for key,control in comparisons:
        if control!="local":
            check(Q(results[key+"__"+control]["delta"])==
                  Q(results[key+"__local"]["delta"])-Q(results[control+"__local"]["delta"]))
    final=paths[MAIN]
    extra=final==4
    fallback=paths["delay"]
    check((extra==(fallback==4)).all())
    next_=np.flatnonzero(extra)+1
    waits=dict(repeat=len(next_),help=int(((final[next_]==2)&(fallback[next_]==0)).sum()),
               veto=int(((final[next_]==0)&(fallback[next_]==2)).sum()),
               net_wait=ledgers["immediate"]["active"]-ledgers["delay"]["active"],
               extra_signal=ledgers[MAIN]["active"]-ledgers["delay"]["active"])
    return dict(stats=stats,usage=ledgers,pairs=results,second=waits)


def run(base,body,raw,choices):
    files=identity()
    history=json.loads((baseline.HERE/"results.json").read_bytes())
    check(history["files"]==baseline.identity())
    options=variants(json.loads((HERE/"selection.json").read_bytes()))
    mark=t.start()
    ranks,tags,seed,_=r.group.visible(raw)
    cut=r.prior.archive.t.a.TRAIN
    clock=dict(prepare=t.elapsed(mark))
    with d.compiled() as (kernel,meta):
        adapters,_,_=r.bind(kernel,base,body,json.loads((r.HERE/"selection.json").read_bytes()))
        masks,clock["controls"],dropped=receive(adapters["duo"],options,ranks[cut:],tags[cut:])
    hashes={name:sha256(row.tobytes()).hexdigest() for name,row in masks.items()}
    check(hashes["single_100"]==history["masks"]["check"])
    stamp=t.start()
    fees=json.loads((HERE/"../student_teacher_pilot/price.json").read_bytes())
    selection=json.loads((r.prior.archive.HERE/"selection.json").read_bytes())
    check(selection["files"]==r.prior.archive.identity() and sha256(choices).hexdigest()==selection["choices"])
    data=np.frombuffer(choices,dtype="<u2").reshape(-1,48,4,2)[cut:,:,2:,:].astype(np.int64)
    check(len(data)==len(masks[MAIN])==6656)
    values=r.e.gain_table()
    limit=r.e.REMAINING*int(np.abs(values).max())
    results={}
    clock["prices"]={}
    for name,key,left,right,offset in r.prior.archive.t.slices():
        if name=="train":
            continue
        idx=slice(offset-cut,offset+right-left-cut)
        gains=values[np.stack([r.g.profiles(seed,key,j) for j in range(left,right)])]
        piece={tag:v[idx] for tag,v in masks.items()}
        report=pairs(piece,data[idx],gains,limit)
        check(report["pairs"]["single_100__local"]==history["results"][name]["pairs"]["check_local"])
        clock["prices"][name]=old.price(report["usage"],clock["controls"],fees,48*len(data))
        results[name]=report
    clock["score"]=t.elapsed(stamp)
    check(files==identity())
    return dict(files=files,compiler=meta,packet=t.metadata(body+options[MAIN]),main=MAIN,
                options={k:v.hex() for k,v in options.items()},masks=hashes,results=results,windows=48*len(data),
                incomplete=dropped),clock


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,indent=2))
