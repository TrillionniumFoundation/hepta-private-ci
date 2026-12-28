"""Independently evaluate the live policy on every old example; do not export text."""
from pathlib import Path
import sys
import numpy as np
from massive_panel import body,digest,require
from utf8_equal import prepare
from utf8_route_bench import plans
from utf8_route_switch import base,dataset,profile,rescue,vote
from utf8_switch_live import MAIN,ALT,evaluate,router


def replay(folder,prior,lib,archive,clinc,old,source):
    seq,_=prepare(lib,archive,old)
    network=router(seq)
    x=dataset(folder,prior)
    observed={cfg:[] for cfg in (MAIN,ALT)}
    for nets,part,words,records in plans(lib,archive,clinc,old,source):
        for cfg,rows in observed.items():
            for text,(_,r,_) in zip(words,records,strict=True):
                z=evaluate(nets,text,network,cfg)
                require(z.fallback==r["f"],"fallback")
                rows.append(z)
            print(part,cfg,len(rows),file=sys.stderr,flush=True)
    answers=[]
    for cfg,rows in observed.items():
        info=base(x,network[0],cfg.plan)
        selected=vote(x,network[1],cfg.width,cfg.minimum)
        result=rescue(x,info,selected,1/16,"all")
        stats,_,score,visits=profile(x,info,result,.5)
        deviation=float(np.abs(score-[z.switched for z in rows]).max())
        raw=float(np.abs(info[0][x["end"]]-[z.base for z in rows]).max())
        require(max(raw,deviation)<=1e-8 and np.array_equal(visits,[z.visits for z in rows]),"replay")
        require(np.array_equal(info[2],[z.visits-z.extra for z in rows]),"extra")
        answers.append(dict(config=vars(cfg),n=len(rows),visits=int(visits.sum()),
                            extra=sum(z.extra for z in rows),max_error=[raw,deviation],stats=stats,
                            rows=digest([vars(z) for z in rows])))
    return answers


if __name__=="__main__":
    sys.stdout.buffer.write(body(replay(*map(Path,sys.argv[1:])))+b"\n")
