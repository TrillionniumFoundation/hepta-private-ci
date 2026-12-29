"""From action digits and public schedules rebuild all dynamic weights and decisions."""
from argparse import ArgumentParser
from pathlib import Path
import json
import tempfile

import numpy as np

from .environment import cohort,need,T,DEN,FAMILIES,DELAYS,LANES
from .run import SEEDS,ARMS,CONTROLS,ROOT,LOCK,encode,freeze
from .policy import Changes,deltas
from .physical import render,Readout,sha
from ..generation_20261228.review import Independent,alternative
from ..standalone_20261228.hcsn import encode as features

PIN = "2875fba7561ab57ed15daa133be1ad69b855cda50246bfa550910d727f127b9b"


def visible(c,moves):
    n = len(moves)
    check = moves[:,:,None]==LANES
    need(moves.shape==(n,T) and np.all(~check|c.legal),"action veto")
    obs = np.zeros((n,T,4),dtype="<f4")
    gross,fee = np.zeros(n,dtype=np.int64),np.zeros(n,dtype=np.int64)
    for i,t,j in zip(*np.nonzero(check),strict=True):
        bit = int(c.success[i,t,j])
        gross[i] += int(c.discount[i,j])*bit
        fee[i] += int(c.price[i,t,j])
        due = t+1+c.lag[i,j]
        if due<T:
            obs[i,due,j] = 2*bit-1
    return obs,gross,fee


def mixture(obs,lag):
    """Index by latest segment start, use prefix differences rather than recursive counts."""
    positive = np.cumsum(obs>0,axis=1,dtype=float)
    seen = np.cumsum(obs!=0,axis=1,dtype=float)
    hits = np.pad(positive,((0,0),(1,0),(0,0)))
    totals = np.pad(seen,((0,0),(1,0),(0,0)))
    w = np.ones((len(obs),1,4))
    estimates = np.empty_like(obs,dtype=float)
    for t in range(T):
        event = obs[:,t:t+1]
        before = (1+hits[:,t:t+1]-hits[:,:t+1])/(2+totals[:,t:t+1]-totals[:,:t+1])
        post = w*np.where(event>0,before,np.where(event<0,1-before,1.))
        post /= post.sum(axis=1,keepdims=True)
        after = (1+hits[:,t+1:t+2]-hits[:,:t+1])/(2+totals[:,t+1:t+2]-totals[:,:t+1])
        estimates[:,t] = .5+((post*after).sum(axis=1)-.5)*(15./16.)**(lag+1)
        w = np.concatenate([post*(15./16.),np.full((len(obs),1,4),1./16.)],axis=1)
    return estimates


def regenerate(c,obs,q):
    # Exact original arithmetic order to recover F32 words. Independently check belief values.
    f = Changes(len(obs))
    posterior = np.stack([f.predict(obs[:,t],c.lag) for t in range(T)],axis=1)
    discrepancy = float(np.max(np.abs(posterior-q)))
    need(discrepancy<1.e-13,"change-point posterior")
    fee = c.price/DEN
    d = c.discount/DEN
    values = np.stack([deltas(posterior[:,t],fee[:,t],d) for t in range(T)])
    return values,discrepancy


def small(kind,c,obs,q):
    z = np.zeros(obs.shape)
    if kind in ("beta","ema"):
        s = alternative(kind,b"",obs,z)
    else:
        s = alternative("compact",b"",obs,z)
    fee,d = c.price/DEN,c.discount[:,None]/DEN
    if kind=="compact":
        return s-fee
    if kind=="change":
        return q*d-fee
    if kind=="fixed_share":
        return (.25*s+.75*q)*d-fee
    if kind=="child":
        r = .25*np.maximum(d-fee,0)
        return d*q-fee+r*(s-q)
    return d*s-fee


def forward(model,c,obs,series=False):
    x = features(np.concatenate([obs,abs(obs),c.price/DEN,c.legal],axis=-1).astype("<f4"))
    hidden,act,pred = [],[],[]
    if series:
        prior = None
        for step in range(T):
            h,y,prior = model.forward(x[:,step:step+1],prior)
            hidden.append(h)
            act.append(y["ACT"])
            pred.append(y["PRED"])
        return tuple(np.concatenate(group,axis=1) for group in (hidden,act,pred))
    for i in range(0,len(obs),16):
        h,y,_ = model.forward(x[i:i+16])
        hidden.append(h)
        act.append(y["ACT"])
        pred.append(y["PRED"])
    return np.vstack(hidden),np.vstack(act),np.vstack(pred)


def basis(model):
    return np.stack([np.column_stack((model.bank["heads."+key+".weight"],
                                      model.bank["heads."+key+".bias"])) for key in ("CTRL","ACT","PRED")])


def replay_rows(w,recipes,meta,raw,output,core,hidden):
    need(sha(w.tobytes())==meta["base"] and sha(recipes.tobytes())==meta["recipes"],"physical order")
    if raw:
        need(np.array_equal(recipes,np.load(raw/"recipes.npy",allow_pickle=False)),"archive recipe")
    if output:
        output.mkdir(parents=True)
        np.save(output/"recipes.npy",recipes,allow_pickle=False)
    n = recipes.shape[1]
    active = np.empty((n,T,4),dtype="<f4")
    changed = 0
    for t,recipe in enumerate(recipes):
        layer = np.broadcast_to(w[:2],(n,2,4,1025)).copy()
        layer[...,:-1] += recipe[:,None,:,0,None]*w[None,None,2,:,:-1]
        layer[...,-1] += recipe[:,None,:,1]
        expected = layer.tobytes()
        changed += int(np.count_nonzero(layer!=w[None,:2]))
        need(sha(expected)==meta["tick_digests"][t],"independent matrix")
        name = f"head_{t:02d}.bin"
        if raw:
            need(expected==(raw/name).read_bytes(),"stored weights")
        if core:
            hia = render(core,w,recipe).tobytes()
            need(expected==hia,"native agree")
        if output:
            (output/name).write_bytes(expected)
        if hidden is not None:
            score = np.einsum("brkd,bd->brk",layer[...,:-1],hidden[:,t])+layer[...,-1]
            active[:,t] = score[:,1]
    need(meta["words"]==T*n*8200,"word count")
    return active,changed


def audit(models,research,physical,output,full,core):
    need(sha(freeze())==sha(LOCK.read_bytes())==PIN,"protocol")
    model = Independent(models)
    w = basis(model)
    summary = json.loads((research/"summary.json").read_bytes())
    need(summary["protocol"]==PIN and summary["initial"]==sha(w.tobytes()),"initial identity")
    if output:
        output.mkdir(parents=True)
        (output/"initial.bin").write_bytes(w.tobytes())
    reviews = {}
    checks = []
    for label,(seed,nfam,reps) in SEEDS.items():
        c = cohort(seed,nfam,reps)
        old = json.loads((research/(label+".json")).read_bytes())
        source = (research/(label+"_moves.json")).read_bytes()
        need(old["actions"]==sha(source),"actions")
        records = json.loads(source)
        n = len(c.lag)
        moves,utility = {},{}
        panel = {}
        control = label=="screen"
        for kind in (ARMS[:-3] if control else ARMS):
            rows = records[kind]
            need(len(rows)==n and all(len(r)==T and set(r)<={"0","1","2","3","4"} for r in rows),
                 "shape")
            chosen = np.array([[int(x) for x in row] for row in rows],dtype="i1")
            moves[kind] = chosen
            obs,gross,fees = visible(c,chosen)
            net = gross-fees
            utility[kind] = net
            stats = old["arms"][kind]
            need(stats["hash"]==sha(chosen.tobytes()) and gross.sum()/DEN==stats["gross"] and
                 fees.sum()/DEN==stats["charged"] and np.count_nonzero(obs)==stats["seen_before_end"]
                 and stats["per_tick"]==int(net.sum())/(n*T*DEN),"outcomes")
            q = mixture(obs,c.lag)
            item = {}
            logits = None
            if kind in ARMS[-3:]:
                if full:
                    hidden,act,pred = forward(model,c,obs)
                    logits = act
                if kind!="frozen":
                    recipe,item["max_posterior_gap"] = regenerate(c,obs,q)
                    if kind=="physical":
                        head,item["changed"] = replay_rows(w,recipe,stats["material"],
                                          physical/label if physical else None,output/label if output else None,
                                          core,hidden if full else None)
                        if full:
                            logits = head
                    elif full:
                        coeff = recipe.transpose(1,0,2,3)
                        logits = act+coeff[...,0]*(pred-.5)+coeff[...,1]
            else:
                logits = small(kind,c,obs,q)
            if logits is not None:
                rank = np.concatenate([np.zeros((n,T,1)),np.where(c.legal,logits,-np.inf)],axis=2)
                replay = rank.argmax(axis=-1)
                item["discrepancies"] = int((replay!=chosen).sum())
                if item["discrepancies"]:
                    need(kind in ARMS[-3:],"unexpected control mismatch")
                    item["batch_differences"] = [[int(i),int(t),int(chosen[i,t]),int(replay[i,t])]
                                                  for i,t in np.argwhere(replay!=chosen)]
                    h2,a2,p2 = forward(model,c,obs,series=True)
                    if kind=="physical":
                        exact,_ = replay_rows(w,recipe,stats["material"],None,None,None,h2)
                    elif kind=="external":
                        exact = a2+coeff[...,0]*(p2-.5)+coeff[...,1]
                    else:
                        exact = a2
                    rank2 = np.concatenate([np.zeros((n,T,1)),np.where(c.legal,exact,-np.inf)],axis=2)
                    item["original_layout_mismatches"] = int((rank2.argmax(axis=-1)!=chosen).sum())
                    item["layout_max_gap"] = float(abs(exact-logits).max())
                item["checked"] = n*T
            panel[kind] = item
        name = "child" if control else "physical"
        for kind,row in old["paired"].items():
            delta = utility[name]-utility[kind]
            table = delta.reshape(nfam,len(DELAYS),reps)
            total = int(sum(delta))
            worth = (total-int(max(delta)))/((n-1)*T*DEN)
            need(total==row["sum_units"] and worth==row["worst_loo"] and
                 int(np.count_nonzero(moves[name]!=moves[kind]))==row["changed"],"paired")
            for groups,values,data in [(FAMILIES[:nfam],table,row["families"]),
                                       (DELAYS,table.transpose(1,0,2),row["delay"])]:
                for k,u in zip(groups,values,strict=True):
                    need(data[k]==int(u.sum())/(u.size*DEN*T),"group")
            robust = worth>0 and min(row["families"].values())>=0 and min(row["delay"].values())>=0
            need(robust==row["robust"],"gate")
        if control:
            need(old["passed"]==summary["screened"]==all(old["paired"][k]["worst_loo"]>0
                 for k in ("compact","priced")),"screen")
        else:
            main = all(old["paired"][k]["robust"] for k in CONTROLS+("frozen",))
            separate = all(v["robust"] for v in old["paired"].values())
            need(old["passed"]==summary[label]["passed"]==main and
                 old["unique"]==summary[label]["unique"]==separate,"qualification")
            checks.append(separate)
        reviews[label] = panel
    need(all(checks)==summary["approved"],"decision")
    if not all(checks):
        need(summary["restored"]==summary["initial"] and summary["current"]=="initial","rollback")
        if physical:
            need((physical/"initial.bin").read_bytes()==w.tobytes()==(physical/"active.bin").read_bytes(),
                 "restored checkpoint")
        if output:
            (output/"active.bin").write_bytes(w.tobytes())
    return dict(verified=reviews,approved=all(checks),full=full,hia=core is not None,
                decisions=sum(x.get("checked",0) for p in reviews.values() for x in p.values()),
                support=sha(Path(__file__).read_bytes()))


if __name__=="__main__":
    p = ArgumentParser()
    p.add_argument("models",type=Path)
    p.add_argument("--research",default=ROOT,type=Path)
    p.add_argument("--raw",type=Path)
    p.add_argument("--export",type=Path)
    p.add_argument("--full",action="store_true")
    p.add_argument("--native",action="store_true")
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        data = audit(a.models,a.research,a.raw,a.export,a.full,Readout(tmp) if a.native else None)
    print(encode(data).decode(),end="")
