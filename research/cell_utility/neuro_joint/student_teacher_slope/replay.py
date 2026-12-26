"""Recheck signed endpoints on the disclosed 104-period archive, with all unpaid inputs replaced."""
from hashlib import sha256
from pathlib import Path
import json
import sys

from . import device as d
from ..student_teacher_masks import replay as old

HERE,t,np,check=d.HERE,d.t,d.np,d.check
r,prior,archive=old.r,old.b,old.old
FILES=("PLAN.md","mass.json","selection.json","verified.json","device.cc","device.py","test_device.py",
       "replay.py","test_replay.py","generate.py","../student_teacher_reserve/results.json",
       "../student_teacher_masks/replay.py","../student_teacher_masks/results.json",
       "../student_teacher_recovery/device.py","../student_teacher_lag/device.cc",
       "../student_teacher_ambiguous/device.cc","../student_teacher_watch/monitor.cc",
       "../student_teacher_likelihood/device.cc")


def identity():
    return {q:sha256((HERE/q).read_bytes()).hexdigest() for q in FILES}


def label(y,s):
    return f"T{y}"+(f"@{s}" if s else "")


def params(word):
    base,_,s=word.partition("@")
    y,s=int(base[1:]),int(s or "0")
    check(label(y,s)==word)
    return d.g.unpack(d.g.pack(y,s))


def chosen(records,controls):
    # All fixed price probes, all first profitable policies, and disclosed constant controls.
    keys={(z,0) for z in controls}
    for price in records["results"].values():
        names=[x["label"] for x in price["survey"].values()]
        if price["first"]:
            names.append(price["first"][1])
        for name in names:
            if name.startswith("T"):
                keys.add(params(name))
            else:
                check(name in ("M0","M255"))
    return sorted(keys)


def checksum(path):
    return sha256(path.tobytes()).hexdigest()


def run(base,packet,raw,choices):
    start=t.start()
    files=identity()
    proved=prior.read("slope","selection")
    controls=prior.read("reserve","results")
    check(prior.read("slope","verified")["source"]==files["selection.json"])
    item=d.mass.h.prior.picks()["exact"]
    old_replay=prior.read("masks","results")
    check(old_replay["files"]==old.identity())
    low=d.baseline.config(item["first"],471)
    high=d.baseline.config(item["first"],471,"retired",item["second"])
    chosen_keys=chosen(proved,controls["thresholds"])
    cfg={"never":low,"all":high}
    cfg.update({label(*z):d.config(item["first"],471,item["second"],*z) for z in chosen_keys})
    first=r.prior.archive.t.a.TRAIN
    observed,letters,seed,_=r.group.visible(raw)
    observed,letters=observed[first:],letters[first:]
    keys=np.array([r.prior.archive.l.rank(np.bincount(row,minlength=4).tolist()) for row in letters])
    with d.compiled() as (kernel,meta):
        adapters,_,_=r.bind(kernel,base,packet,json.loads((r.HERE/"selection.json").read_bytes()))
        model=adapters["duo"]

        def decisions(ids):
            ranks,tags=observed[ids],letters[ids]
            labels=keys[ids]
            valid=np.ones_like(tags)
            local=d.baseline.reference(model,low,labels)
            full=d.baseline.reference(model,high,labels)
            codes=d.admission(model,local,labels)
            output={"never":local,"all":full}
            digest=sha256()
            for z in chosen_keys:
                settings=cfg[label(*z)]
                demand,actions=d.baseline.apply(model,settings,ranks,tags,valid)
                wanted=d.combine(local,full,codes,*z)
                check((demand==wanted[:,None]).all() and (actions==np.where(demand==2,2,0)).all())
                digest.update(wanted.tobytes())
                output[label(*z)]=wanted
                silence=demand==0
                test_rank,test_own=ranks.copy(),tags.copy()
                test_rank[silence]=65535
                test_own[silence]=255
                trial,use=d.baseline.apply(model,settings,test_rank,test_own,(~silence).astype(np.uint8))
                check(np.array_equal(trial,demand) and np.array_equal(actions,use))
            check(np.array_equal(output["T-1605"],local))
            return output,digest.hexdigest()

        begin=t.start()
        schedules,all_digest=decisions(np.arange(len(keys)))
        clocks=dict(all=t.elapsed(begin))
        check(all(checksum(schedules[x])==old_replay["receipts"][y]
                  for x,y in (("never","0"),("all","255"),("T535","3"))))
        valid=np.ones_like(letters)
        timings={tag:[] for tag in cfg}
        for step in range(9):
            for tag in (cfg if step%2==0 else reversed(cfg)):
                tick=t.start()
                need,_=d.baseline.apply(model,cfg[tag],observed,letters,valid)
                timings[tag].append(t.elapsed(tick))
                check((need==schedules[tag][:,None]).all())
        clocks["repeats"]=timings
        scores,index=archive.read_scores(choices,seed,first)

        def summarize(paths,ids):
            records=old.response(scores[ids],{0:paths["never"],**paths})
            check(records[0]==records.pop("never"))
            del records[0]
            return records

        stable={}
        for name,ids in index.items():
            subset={k:v[ids] for k,v in schedules.items()}
            stable[name]=summarize(subset,ids)
            check(all(stable[name][k]==v for k,v in controls["stable"][name].items()))
            check(stable[name]["T535"]==old_replay["stationary"][name]["delta"]["3"])
        shift={}
        for strong in archive.MAJOR:
            for weak in archive.OTHER:
                for a,b in ((strong,weak),(weak,strong)):
                    records={}
                    name=a+"_to_"+b
                    for cut in archive.CUT:
                        ids=archive.combine(index[a],index[b],cut)
                        paths,_=decisions(ids)
                        for tag,stops in paths.items():
                            prefix=schedules[tag][index[a][:len(ids)]].reshape(-1,64)[:,:cut+1]
                            check((prefix==stops.reshape(-1,64)[:,:cut+1]).all())
                        records[cut]=summarize(paths,ids)
                        check(all(records[cut][k]==v for k,v in controls["drift"][name][str(cut)].items()))
                        check(records[cut]["T535"]==old_replay["drift"][name][str(cut)]["delta"]["3"])
                    shift[name]=records
    check(identity()==files)
    clocks["total"]=t.elapsed(start)
    return dict(files=files,compiler=meta,thresholds=chosen_keys,all_digest=all_digest,
                windows=len(keys)*48,total=len(chosen_keys)*len(keys)*48,stable=stable,drift=shift,
                packets={x:t.metadata(packet+raw) for x,raw in cfg.items()}),clocks


if __name__=="__main__":
    result,clock=run(*(Path(v).read_bytes() for v in sys.argv[2:6]))
    with Path(sys.argv[1]).open("x") as out:
        print(json.dumps(clock,indent=2,sort_keys=True),file=out)
    print(json.dumps(result,sort_keys=True,separators=(",",":")))
