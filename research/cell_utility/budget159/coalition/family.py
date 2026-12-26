"""Solve all conditional subset heads, then execute their policy trees in common prefixes."""
from collections import Counter
from pathlib import Path
import numpy as np

from hia_online.rn64.learn.core import frames
from ..causal.tree import END,observe,cut,dominates,proof,reschedule
from ..dominance.score import evaluations,preferred
from ..reproduce import read,require
from ..shared.fit import system,direct
from ..shared.train import HERE as SHARED
from ..shared.train import material

HERE = Path(__file__).parent
N = 8
ALL = (1<<N)-1


def solve_all(a,assets):
    ctx,actor,_,_,_,_,_,impl,_ = assets
    raw = a.checkpoint.read_bytes()
    rows,radius = frames(a,assets)
    g,h = system(rows)
    known = read(SHARED,"lock.json")["models"]
    actors,ids,scores = [actor],[],[0.]
    for key in range(1,ALL+1):
        part = [x for i,x in enumerate(rows) if key>>i&1]
        v = direct(part,radius)
        edited,identity = material(impl,ctx,raw,v,radius)
        if key in (1,3,15,255):
            require(identity==known["cells"+str(len(part))],"known checkpoint")
        # Decrease from the zero vector in the same full proxy, evaluated at saved coordinates.
        diff = {k:edited.network[k]-actor.network[k] for k in ("w2","b2")}
        x = np.column_stack((diff["w2"][:3],diff["b2"][:3]))
        scores.append(float((x*(2*h.T-x@g)).sum()))
        ids.append(identity["archive"]["sha256"])
        actors.append(edited)
        if key%32==0:
            print("serialized",key,flush=True)
    replica = float(np.max(np.abs(direct(rows*2,radius)-direct(rows,radius))))
    return actors,dict(edited=ids,proxy=scores,duplicate_max=replica,
                       frames=read(SHARED,"lock.json")["statistics"]["frames"])


def optimize(ctx,p,raw):
    small = cut(raw)
    plan = reschedule(p,small,Counter())
    if plan!=small:
        origin = proof(ctx,p,small)
        try:
            other = proof(ctx,p,plan)
        except (ValueError,IndexError):
            other = {}
        if not dominates(origin,other):
            plan = small
    return raw,small,plan


class Family:
    def __init__(self,ctx,actors):
        self.ctx,self.orig = ctx,actors[0]
        self.w = np.stack([a.network["w2"] for a in actors])
        self.b = np.stack([a.network["b2"] for a in actors])
        require(np.all(self.w[:,3]==self.w[0,3]) and np.all(self.b[:,3]==self.b[0,3]),"terminal")
        self.active = np.arange(len(actors))
        self.allocations = Counter()

    def trees(self,p):
        ctx,actor = self.ctx,self.orig
        trunk = actor.network
        def visit(state,ids):
            self.allocations["encoder"] += 1
            self.allocations["rows"] += len(ids)
            mass,bank,pub = actor.represent(p,state)
            h = np.tanh(trunk["w1"]@np.r_[pub,mass,bank]+trunk["b1"])
            out = self.w[ids]@h+self.b[ids]
            terminal = 2*float(actor.sigmoid(out[0,3]))-1
            a = np.empty((len(ids),6))
            a[:,1:4] = out[:,:3]
            a[:,0],a[:,4],a[:,5] = 0.,-terminal,terminal
            require(np.isfinite(a).all(),"finite")
            word = np.argmax(np.where(ctx.legal(p,state),a,-np.inf),axis=1)
            paths = {}
            for action in np.unique(word).tolist():
                group = ids[word==action]
                if action in END:
                    paths.update(dict.fromkeys(group.tolist(),(action,())))
                else:
                    _,children = observe(ctx,p,state,action)
                    tables = [visit(s,group) for s in children]
                    for j in group.tolist():
                        paths[j] = action,tuple(row[j] for row in tables)
            return paths
        raw = visit(ctx.initial(p),self.active)
        digest = {key:optimize(ctx,p,key) for key in set(raw.values())}
        self.allocations["unique_raw"] += len(digest)
        return [digest[raw[i]] for i in range(len(raw))]


def route(ctx,own,model,p,trees):
    # Each distinct program has one exact fitted law. The baseline is always present.
    table = {r[2]:r[2] for r in trees}
    pmf = evaluations(ctx,p,own,model,table)
    base = trees[0][2]
    accept = {k:preferred(pmf[base],v) for k,v in pmf.items()}
    final = [r[2] if accept[r[2]] else base for r in trees]
    return final,pmf
