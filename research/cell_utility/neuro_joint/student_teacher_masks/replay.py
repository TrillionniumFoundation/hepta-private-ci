"""Native replay of all eight-entry masks on the previously exposed simulator archive only."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import device as d
from ..student_teacher_continuation import replay as earlier

HERE=d.HERE
check,np,r,old,t=d.check,d.np,earlier.r,earlier.old,d.t
b,lag,stats=earlier.b,earlier.lag,earlier.prior.stats
FILES=("PLAN.md","history.py","history.json","prior.json","prior_audit.json","device.py","device.cc",
       "test_device.py","replay.py","test_replay.py","../student_teacher_continuation/selection.json",
       "../student_teacher_continuation/results.json","../student_teacher_continuation/replay.py",
       "../student_teacher_recovery/device.py","../student_teacher_recovery/replay.py",
       "../student_teacher_lag/device.cc","../student_teacher_pilot/price.json")


def identity():
    return {key:sha256((HERE/key).read_bytes()).hexdigest() for key in FILES}


def menu(record):
    # All four controls plus all primary and early-timing winners.
    masks=set(record["controls"])
    for row in record["results"]["main"].values():
        masks.update(row["hull"]["between"])
        masks.update(x for _,x in row["hull"]["points"])
    return sorted(masks)


def branch_counts(states):
    check(all(-1<=int(x)<=7 for x in states))
    return np.bincount(states.astype(np.int32)+1,minlength=9).tolist()


def response(scores,paths):
    out={}
    for key,path in paths.items():
        usage=earlier.prior.accounting(path)
        diff=lag.delta(scores,path,paths[0])
        check(diff["bytes"]==usage["retry_wire"] and diff["opportunity"]==usage["retry_active"])
        out[key]=dict(attempts=usage["retry"],openings=usage["retry_open"],
                      charged=usage["retry_charge"],**diff)
    return out


def run(base,packet,raw,choices):
    launched=t.start()
    files=identity()
    proof=json.loads((HERE/"prior.json").read_bytes())
    check(json.loads((HERE/"prior_audit.json").read_bytes())["source"]==files["prior.json"])
    reference=b.read("continuation","results")
    check(reference["files"]==earlier.identity())
    item=d.history.prior.picks()["exact"]
    cfg=[d.config(item["first"],471,item["second"],i) for i in range(256)]
    cut=r.prior.archive.t.a.TRAIN
    ranks,all_tags,seed,_=r.group.visible(raw)
    ranks,all_tags=ranks[cut:],all_tags[cut:]
    codes=np.asarray([r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in all_tags])
    included=menu(proof)
    timing={k:[] for k in included}
    with d.compiled() as (dll,meta):
        models,_,_=r.bind(dll,base,packet,json.loads((r.HERE/"selection.json").read_bytes()))
        engine=models["duo"]

        def predict(ids,selected,scrub=False):
            peer,tags=ranks[ids],all_tags[ids]
            valid=np.ones_like(tags)
            silent,full=[d.baseline.reference(engine,cfg[i],codes[ids]) for i in (0,255)]
            keep={}
            prev=None
            for i in selected:
                req,used=d.baseline.apply(engine,cfg[i],peer,tags,valid)
                plan,states=d.assemble(silent,full,i)
                check((req==plan[:,None]).all() and (used==np.where(req==2,2,0)).all())
                check(prev is None or np.array_equal(states,prev))
                prev=states
                if i in included:
                    keep[i]=plan
                if scrub:
                    absent=req==0
                    dark,empty=peer.copy(),tags.copy()
                    dark[absent]=65535
                    empty[absent]=255
                    masked=(~absent).astype(np.uint8)
                    trial,actions=d.baseline.apply(engine,cfg[i],dark,empty,masked)
                    check(np.array_equal(trial,req) and np.array_equal(actions,used))
            return keep,states

        projected,states=predict(np.arange(len(codes)),range(256),True)
        receipts={i:sha256(x.tobytes()).hexdigest() for i,x in projected.items()}
        check(receipts[0]==reference["masks"]["initial-exact"] and receipts[255]==reference["masks"]["exact"])
        valid=np.ones_like(all_tags)
        for j in range(9):
            for i in (included if j%2==0 else reversed(included)):
                clock=t.start()
                req,_=d.baseline.apply(engine,cfg[i],ranks,all_tags,valid)
                timing[i].append(t.elapsed(clock))
                check((req==projected[i][:,None]).all())
        measured,index=old.read_scores(choices,seed,cut)
        stationary={}
        for name,ids in index.items():
            paths={i:x[ids] for i,x in projected.items()}
            counts=branch_counts(states[ids[::64]//64])
            stationary[name]=dict(counts=counts,delta=response(measured[ids],paths))
            check(stats(measured[ids],paths[255])==reference["record"][name]["records"]["exact"])
        switches={}
        for strong in old.MAJOR:
            for weak in old.OTHER:
                for before,after in ((weak,strong),(strong,weak)):
                    word=before+"_to_"+after
                    archive={}
                    for tick in old.CUT:
                        ids=old.combine(index[before],index[after],tick)
                        paths,hits=predict(ids,included)
                        for i,path in paths.items():
                            same=projected[i][index[before][:len(ids)]]
                            check((path.reshape(-1,64)[:,:tick+1]==same.reshape(-1,64)[:,:tick+1]).all())
                        check(old.section(paths[255],measured[ids],tick,64)==reference["drift"][word][str(tick)]["exact"])
                        archive[tick]=dict(counts=branch_counts(hits),delta=response(measured[ids],paths))
                    switches[word]=archive
        overhead={key:t.metadata(packet+cfg[key]) for key in included}
    check(files==identity())
    return dict(files=files,compiler=meta,receipts=receipts,bytes=overhead,states=branch_counts(states),
                windows=all_tags.size,verified=256,stationary=stationary,drift=switches),dict(
                repeats=timing,total=t.elapsed(launched))


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
