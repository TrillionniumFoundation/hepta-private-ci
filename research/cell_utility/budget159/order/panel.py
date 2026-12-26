"""Every admission follows real predict on the candidate words, before the law is loaded."""
from collections import Counter
from hashlib import sha256
import numpy as np
from .resident import fast,head
from .solve import planes,solve,exclusion
from ..writeback.compile import design,solve as previous
from ..writeback.study import timed
from ..causal.tree import cut,expand
from ..reproduce import require

WRITES = ("dual","hinge","direct")
ARMS = ("e6","cut","target",*WRITES)


def assemble(ctx,actor,publics,radius,cost):
    panel,stats,witnesses = [],{k:Counter() for k in WRITES},[]
    digest = sha256()
    for i,pub in enumerate(publics):
        original,target,x,d = timed(cost,"design",design,ctx,actor,pub)
        plans = dict(e6=original,target=target,cut=cut(original))
        trials = {}
        for k in WRITES:
            plans[k] = original
        if original!=target:
            a,b = timed(cost,"planes",planes,ctx,actor,pub,target,x)
            for k in WRITES[i%3:]+WRITES[:i%3]:
                cnt = stats[k]
                lam = None
                cnt["proposals"] += 1
                if k=="direct":
                    delta = timed(cost,k+"_solve",previous,x,d,radius,k)
                else:
                    delta,steps,lam = timed(cost,k+"_solve",solve,a,b,radius,k)
                    cnt["sweeps"] += steps
                    if lam is not None:
                        require(exclusion(a,b,lam,radius),"dual witness")
                        witnesses.append(dict(index=i,weights={str(j):float(lam[j]).hex()
                                                              for j in np.flatnonzero(lam)}))
                        cnt["exclusions"] += 1
                saved,actual,n = timed(cost,k+"_resident",fast,ctx,actor,pub,delta,radius)
                ok = actual==target
                cnt["states"] += n
                cnt["accepted" if ok else "fallback"] += 1
                cnt["failed_with_witness" if not ok else "accepted_with_witness"] += int(
                    k=="dual" and lam is not None)
                cnt["all_margin"] += int(np.max(b-a@delta.ravel())<=0)
                cnt["half_margin"] += int(np.max(b-a@delta.ravel())<=1/2048)
                if ok:
                    require(saved!=head(actor),"unexpected equality")
                    plans[k] = target
                trials[k] = (delta,saved,actual,ok)
                digest.update(k.encode()+saved+ctx.canonical(actual).encode())
        digest.update(ctx.canonical([pub,plans]).encode())
        panel.append((plans,trials))
    return panel,stats,digest.hexdigest(),witnesses


def full_check(ctx,impl,raw,pub,trial,radius):
    delta,saved,actual,_ = trial
    new,receipt = impl.edit.apply(raw,delta,radius)
    actor = impl.real_actor.make_actor(ctx,raw,new)
    require(head(actor)==saved,"archive words differ")
    tree,_ = expand(ctx,actor,pub)
    require(tree==actual,"archive replay")
    require(impl.edit.restore(new,raw,receipt)==raw,"inverse")
    return actor,receipt["edited"]["sha256"]
