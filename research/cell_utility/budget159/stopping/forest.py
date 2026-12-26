"""Register parent paths and all stopping changes. No evaluation law or optimization."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from ..causal.tree import expand
from ..dominance.replay import models
from ..reproduce import read,require
from ..shared.train import parse,save
from .events import capture,tree,limit,distance,scalar

HERE = Path(__file__).parent


def collect(a,assets):
    ctx,actor,_,_,_,_,_,_,worlds = assets
    radius = F(read(a.v3,"PROTOCOL.json")["radius"])
    b = actor.network["b2"][:3]
    top,n = limit(b,radius)
    stats = Counter()
    digest = sha256()
    roots = []
    events = defaultdict(list)
    knots = set()
    for i,p in enumerate(worlds):
        root,cuts = capture(ctx,actor,p,top,digest,stats)
        base = tree(root,0)
        require(base==expand(ctx,actor,p)[0],"parent tree")
        roots.append(base)
        knots.update(cuts)
        for k in sorted(cuts):
            nxt = tree(root,k)
            if nxt!=base:
                events[k].append((i,nxt))
                base = nxt
        if i%64==63:
            print("collected",i+1,len(knots),len(events),flush=True)
    require(len(roots)==256 and distance(b,scalar(top))<=radius**2<distance(b,scalar(top+1)),"boundary")
    schedule = sha256(ctx.canonical([roots,sorted(events.items())]).encode()).hexdigest()
    return dict(rows=stats,words=digest.hexdigest(),trees=schedule,events=len(events),knots=len(knots),
                updates=sum(map(len,events.values())),radius=str(radius),top=top,max_t=scalar(top),steps=n,
                squared=str(distance(b,scalar(top))),beyond=str(distance(b,scalar(top+1)))),roots,events


if __name__=="__main__":
    a = parse()
    with models(a) as (assets,_):
        out,*_ = collect(a,assets)
        save(a.out,"forest.json",out)
        print(out["rows"])
