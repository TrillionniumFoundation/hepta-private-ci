from collections import Counter
from fractions import Fraction as F
from ..direct_repeated.study import check
from ..direct_compose_patch.panel import workload
from ..direct_compose_exit.schedule import cohort
from .codec import Codec,MODES,FORMATS,schema,agreement


def inputs(archive,d,engine,rank,plans,targets,reverse):
    groups = cohort(archive,d,engine,False,reverse)
    payloads,control = workload(groups,rank,plans,targets,"state_normal")
    return payloads,control,schema(engine.base)


def analyze(job,old):
    items,fees,public = job
    encode,decode = Codec(public),Codec(public)
    base = old["rules"]["state_normal"]["modes"]
    fixed = fees["bytes"]-fees["delta"]+len(items)
    out = {}
    for mode in MODES:
        counter = Counter()
        for item in items:
            frame = encode.encode(item,mode)
            check(decode.decode(frame,mode,len(item))==item,"reconstruction")
            actual = FORMATS[frame[0]] if mode=="mixed" else mode
            counter["payload"] += len(frame)
            counter["peak"] = max(counter["peak"],len(frame))
            counter["larger"] += len(frame)>len(item)
            counter["inner/"+actual] += 1
            counter["headers"] += int(mode=="mixed")+4*int(actual!="raw")
        prepare = 4+len(public) if mode.startswith("fields") or mode=="mixed" else 0
        check(agreement(mode,True,True)==mode and agreement(mode,True,False) is None,"version")
        check(not prepare or agreement(mode,False,True)=="zlib","fallback")
        sizes = {n:dict(warm=F((fixed+counter["payload"])*n+15,n),
                        cold=F((fixed+counter["payload"])*n+15+prepare,n))
                 for n in (1,10,100)}
        out[mode] = dict(frames=counter,install=prepare,averages=sizes)
        if mode in ("raw","zlib"):
            check(sizes[1]["warm"]==base[mode]["first"],"earlier control")
    return dict(activations=fees["replies"],count=len(items),fixed=fixed,setup=15,
                book=len(public),fields=len(encode.book),modes=out)
