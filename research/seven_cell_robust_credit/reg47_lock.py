"""Freeze the four sample definitions, versioned predictors and whole query transcripts before C."""
from hashlib import sha256
from pathlib import Path
import sys

import numpy as np

from fremont_daily import IMAGE,NAMES,engine
from lineage_arithmetic import load
from lineage_rule import GRID,output,predict,unit
from lineage_source import GEN,check,digest,wire
from metro_codec import seal,lookup
import metro_mix as mix
from reg47_source import SITES,events,records,manifest
from nyc_lock import baseline
from nyc_update import INDEX,R,apply,learning,session

HERE=Path(__file__).resolve().parent
SOURCES=("lineage_source.py","lineage_rule.py","lineage_arithmetic.py","lineage_native.json",
         "linratio.hepta","linloss.hepta","fremont_daily.py","fremont_reference.py",
         "nyc_update.py","nyc_lock.py","nyc_source.py","nyc_clock.py","nyc_clock.json",
         "reg47_source.py","regmass.hepta","regquant.hepta","metro_native.json",
         "metro_codec.py","metro_mix.py","reg47_lock.py")
SETS={"full":(False,False),"fixed":(False,True),"masked":(True,False),"both":(True,True)}


def mapping(heads,idx,weighted,rounding=mix.quant):
    weights={k:GRID[j] for k,j in idx.items()}
    rows=[output(p,key[2],key[3],weights) for p,key in zip(heads,mix.SUPPORT,strict=True)]
    table={k:[z[k] for z in rows] for k in rows[0]}
    for name,(b,w) in weighted.items():
        check(name not in table)
        table[name]=mix.evaluate(heads,b,w,rounding)
    return table


def distributions(history,previous,used,fn):
    v=mix.distribute(history,fn)
    z=mix.distribute(previous,fn)
    a=mix.distribute(mix.ZERO,fn)
    return dict(new=mix.combine(v,used),previous=mix.combine(z,used),
                reset=mix.combine(a,used),shuffle=mix.combine(v,[used[j] for j in mix.ROTATE]))


def run(site,mode,source,module,rate,penalty,weight,rounding):
    log=[]
    live,other=learning(),learning()
    archive={}
    probes=0
    history=previous=mix.ZERO
    for g in GEN:
        part,keys=events(source[g],*SETS[mode])
        check(set(part)=={"A","B"})
        model,groups,case=session(part)
        model2,groups2,case2=session(part,rate,penalty)
        check(model2==model and groups==groups2)
        for k in ("folds","trace","empty","pure"):
            check(case[k]==case2[k])
        for k in ("used","train","inner"):
            check(np.array_equal(case[k],case2[k]))
        bank,ids=apply(live,case)
        check((bank,ids)==apply(other,case2))
        winner,ranked,engine_trace,charge=baseline(groups,module,case)
        members={k:INDEX[unit(k,NAMES)] for k in NAMES}
        idx=dict(members,E=members[winner],R=members[ranked],single=ids["free"],
                 strict=ids["new"],pure=ids["pure"])
        used=case["used"].tolist()
        check(history==tuple(int(x) for x in (live["free"].paid-case["inner"]-R)))
        weights=distributions(history,previous,used,weight)
        check(weights==distributions(history,previous,used,mix.mass))
        heads=[predict(model,k,rate) for k in mix.SUPPORT]
        check(heads==[predict(model,k) for k in mix.SUPPORT])
        maps=mapping(heads,idx,weights,rounding)
        check(maps==mapping(heads,idx,weights))
        audit=mix.validate(history,mix.distribute(history,weight),used,groups,case["trace"])
        updated=mix.advance(history,case)
        check(updated==mix.advance(history,case2))
        if not case["empty"]:
            previous,history=history,updated
        audit.update(exit=digest(history),actions=digest(used),charges=digest(case["inner"].tolist()))
        total={k:[len(day) for day in block] for k,block in part.items()}
        valid=all(min(v)>0 and sum(v)>=(252 if k=="A" else 378) for k,v in total.items())
        archive[g]={k:seal(v) for k,v in maps.items()}
        log.append(dict(site=site,g=g,mode=mode,ab=digest(part),keys=digest(keys),history=source[g][-1],
                        daily=total,blocks=list(map(len,groups)),valid=valid,empty=case["empty"],
                        actual=engine_trace,paid=charge,questions=case["trace"],folds=case["folds"],
                        bank={k:bank[k] for k in ("new","free")},choice=idx,mix=weights,audit=audit,
                        maps={k:digest(v) for k,v in maps.items()},
                        roots={k:v[0] for k,v in archive[g].items()}))
        for record in log:
            for k,packet in archive[record["g"]].items():
                check(digest(lookup(packet))==record["maps"][k])
                probes+=len(mix.SUPPORT)
    return log,probes


def freeze(folder,mask,wheel,native,extra,dest):
    registry=manifest(folder,"AB")
    module=engine(wheel)
    keep,rate,penalty=load(native)
    more,weight,rounding=mix.load(extra)
    check(keep and more)
    mix.edges(weight,rounding)
    files={}
    cover=dict.fromkeys(SETS,True)
    budget=dict.fromkeys(SETS,True)
    probes=0
    dest.mkdir(mode=0o700)
    for site in SITES:
        source={g:records(folder,mask,site,g) for g in GEN}
        for mode in SETS:
            log,n=run(site,mode,source,module,rate,penalty,weight,rounding)
            cover[mode]&=all(r["valid"] and not r["empty"] for r in log)
            budget[mode]&=all(r["paid"]["within"] for r in log)
            probes+=n
            file=f"metro_{mode}_{site}.json"
            raw=wire(log)
            with (dest/file).open("xb") as f:
                f.write(raw)
            files[file]=[len(raw),sha256(raw).hexdigest()]
    pins={p:sha256((HERE/p).read_bytes()).hexdigest() for p in SOURCES}
    lock=dict(modules=pins,registry=registry,wheel=IMAGE,files=files,coverage=cover,
              within=budget,probes=probes,names=NAMES,sets=SETS)
    with (dest/"reg47_lock.json").open("xb") as f:
        f.write(wire(lock))
    return lock


if __name__=="__main__":
    sys.stdout.buffer.write(wire(freeze(*map(Path,sys.argv[1:]))))
