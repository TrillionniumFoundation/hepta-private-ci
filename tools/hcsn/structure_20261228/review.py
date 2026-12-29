"""Check archived digits and physical payloads. Reconstruct all actions without HIA at replay."""
from argparse import ArgumentParser
import base64
import json
from pathlib import Path
import zlib
import numpy as np
from .ordered import check,digest,Q
from .run import ROOT,LOCK,ARMS,TIERS,FULL,PANELS,freeze,encode
from .tasks import T,SCALE,TIMES,NAMES,latent
from .proof import compute
from ..generation_20261228.review import Independent,alternative,choices
from ..standalone_20261228.hcsn import encode as features

PIN = "ed2e5090b5d13a5965bbc11a2159a5b91f3bd2865f062d57bf39f0e9e446726c"
FILES = {"original":"original.f32","edited":"edited.f32","graph":"graph.i64","restored":"active.f32"}


def pack(raw):
    return {key:base64.b64encode(zlib.compress((raw/name).read_bytes(),9)).decode("ascii")
            for key,name in FILES.items()}


def weights(summary,archive,model=None,raw=None,export=None):
    identities = {**summary["parameters"],"restored":summary["restored"]}
    restored = {}
    check(not summary["approved"] and archive.keys()==FILES.keys()==identities.keys(),"keys")
    for key,name in FILES.items():
        data = zlib.decompress(base64.b64decode(archive[key],validate=True))
        check(digest(data)==identities[key],"identity "+key)
        if raw:
            check(data==(raw/name).read_bytes() and not (raw/"active.i64").exists(),"stored "+key)
        restored[key] = data
    check(restored["original"]==restored["restored"],"teardown")
    signs = (1,-1,1,-1)
    code = [Q*5//8,Q*7//8]+[i*j for i in signs for j in signs]+[1]*16
    code += [int(i==j) for i in range(4) for j in range(4)]
    check(np.array(code,"<i8").tobytes()==restored["graph"],"connectivity")
    base = np.frombuffer(restored["original"],"<f4").reshape(3,4,1025)
    if model is not None:
        for row,role in zip(base,("CTRL","ACT","PRED"),strict=True):
            key = "heads."+role
            check(row.tobytes()==np.column_stack((model.bank[key+".weight"],
                                                 model.bank[key+".bias"])).tobytes(),"original heads")
    target = np.frombuffer(restored["edited"],"<f4").reshape(3,4,1029)
    partial = np.delete(target,np.s_[1024:1028],axis=2)
    check(np.array_equal(partial[:2],base[:2]-base[2]) and
          np.array_equal(partial[2],base[2]-np.float32(.875)*base[2]),"physical heads")
    check(not target[:2,:,1024:1028].any() and
          np.array_equal(target[2,:,1024:1028],.875*np.eye(4)),"added links")
    if export:
        export.mkdir(parents=True,exist_ok=False)
        for key,name in FILES.items():
            with (export/name).open("xb") as f:
                f.write(restored[key])
            check((export/name).read_bytes()==restored[key],"export reread")
    return target,int((partial!=base).sum())


def visible(scene,moves):
    n = len(moves)
    obs = np.zeros((n,T,4),"<f4")
    fees = np.zeros(n,"<i8")
    gross = fees.copy()
    for i,s in zip(*np.nonzero(moves),strict=True):
        j = int(moves[i,s])-1
        check(scene.eligible[i,s,j],"veto")
        hit = int(scene.events[i,s,j])
        due = 1+s+scene.delay[i,j]
        if due<T:
            obs[i,due,j] = hit*2-1
        fees[i] += scene.charges[i,s,j]
        gross[i] += scene.discount[i,j]*hit
    return obs,gross,fees


def trunc(a,b):
    return a//b if a>=0 else -((-a)//b)


def scalar(events):
    """Exact fixed-point replay with two shared scalars and four independent ones."""
    z = [0]*6
    w = [Q//3]*3
    for event in events:
        if event:
            j = abs(event)-1
            u = (1 if event>0 else -1)*(Q*5//8)
            for h,r in enumerate((0,1,2+j)):
                value = -u if h==0 and j%2 else u
                evidence = Q*Q+z[r]*value
                w[h] *= evidence//Q
                z[r] = trunc((z[r]+value)*Q*Q,evidence)
            total = sum(w)
            w = [max(1,(v*Q+total//2)//total) for v in w]
        z = [trunc(m*7,8) for m in z]
    return [[z[0],-z[0],z[0],-z[0]],[z[1]]*4,z[2:]],w


def reconstruct(obs,delay):
    n = len(obs)
    q = np.empty((n,T,4))
    independent,static = np.empty_like(q),np.empty_like(q)
    for i in range(n):
        source = []
        for t in range(T):
            for j in np.flatnonzero(obs[i,t]):
                s = t-1-int(delay[i,j])
                check(s>=0 and source[s]==0,"source time")
                source[s] = int(obs[i,t,j])*(int(j)+1)
            z,mass = scalar(source)
            normal = Q*sum(mass)
            for j in range(4):
                v = sum([z[r][j]*mass[r] for r in range(3)])
                q[i,t,j] = .5+.3125*(v/normal)
                independent[i,t,j] = .5+.3125*z[2][j]/Q
                static[i,t,j] = .5+.3125*sum(x[j] for x in z)/(3*Q)
            source.append(0)
    return q,independent,static


def float_oracle(obs,delay):
    """Rebuild conditional state via two-state probabilities in source order."""
    n = len(obs)
    output = np.empty(obs.shape,dtype=float)
    for t in range(T):
        p = np.full((n,3,4),.5)
        evidence = np.ones((n,3))
        for s in range(t):
            for j in range(4):
                due = s+1+delay[:,j]
                i = np.flatnonzero(due<=t)
                y = obs[i,due[i],j]
                i,y = i[y!=0],y[y!=0]
                success = (.5+.3125*y)[:,None]
                denominator = p[i,:,j]*success+(1-p[i,:,j])*(1-success)
                update = p[i,:,j]*success/denominator
                evidence[i] *= denominator
                p[i,1] = update[:,1,None]
                p[i,2,j] = update[:,2]
                for h in range(4):
                    p[i,0,h] = update[:,0] if (h-j)%2==0 else 1-update[:,0]
            p = (1+14*p)/16.
        output[:,t] = .1875+.625*(p*evidence[:,:,None]).sum(axis=1)/evidence.sum(axis=1,keepdims=True)
    return output


def mixture(obs,delay):
    """Compute change-point posteriors by all suffix means with a constant hazard."""
    n,t,_ = obs.shape
    w = np.ones((n,1,4))
    out = np.empty_like(obs,dtype=float)
    for i in range(t):
        rev = obs[:,i::-1]
        count = np.cumsum(np.abs(rev),axis=1)
        success = np.cumsum(rev>0,axis=1)
        before = (1.+success-(rev[:,:1]>0))/(2.+count-np.abs(rev[:,:1]))
        w *= np.where(rev[:,:1]==0,1.,np.where(rev[:,:1]>0,before,1.-before))
        w /= w.sum(axis=1,keepdims=True)
        after = ((1.+success)/(2.+count)*w).sum(axis=1)
        out[:,i] = .5+(after-.5)*(.9375**(1+delay))
        w = np.concatenate((np.full((n,1,4),.0625),w*.9375),axis=1)
    return out


def dense(model,target,kind,scene,obs,q):
    x = features(np.concatenate([obs,abs(obs),scene.charges/SCALE,scene.eligible],axis=-1).astype("<f4"))
    d = scene.discount/SCALE
    state,values = None,[]
    for t in range(T):
        h,out,state = model.forward(x[:,t:t+1],state)
        old,pred = out["ACT"][:,0],out["PRED"][:,0]
        if kind=="physical":
            aug = np.column_stack((h[:,0],q[:,t])).astype("<f4")
            heads = np.einsum("ik,rjk->irj",aug,target[:,:,:-1])+target[None,:,:,-1]
            v = heads[:,1]+d*heads[:,2]
        elif kind=="readonly":
            v = old+(d*(.125*pred+.875*q[:,t])-pred)
        elif kind=="priced":
            v = old+d*pred-pred
        else:
            v = old
        values.append(v)
    return np.stack(values,axis=1)


def replay(model,target,kind,scene,moves,obs):
    if kind in FULL and model is None:
        return 0
    fee = scene.charges/SCALE
    d = scene.discount[:,None]/SCALE
    q = None
    if kind in ("physical","readonly","independent","static","ordered","compact_mix"):
        q,ind,static = reconstruct(obs,scene.delay)
    if kind in FULL:
        scores = dense(model,target,kind,scene,obs,q)
    else:
        if kind in ("compact","ema","beta","compact_mix"):
            k = "compact" if kind=="compact_mix" else kind
            p = alternative(k,b"",obs,np.zeros_like(fee))
            if kind=="compact_mix":
                p = p/8+q*.875
        elif kind=="change":
            p = mixture(obs,scene.delay)
        elif kind=="float_bayes":
            p = float_oracle(obs,scene.delay)
        else:
            p = {"independent":ind,"static":static,"ordered":q}[kind]
        scores = p*d-fee
    best = np.where(scene.eligible,scores,-np.inf)
    picked = np.maximum(best.max(axis=2),0.)
    check(np.array_equal(np.where(picked>0,1+best.argmax(axis=2),0),moves),"actions "+kind)
    return int(moves.size)


def robust(delta,k,reps,record):
    n = len(delta)
    groups = np.reshape(delta,(k,3,reps))
    scale = T*SCALE
    worst = min(sum(delta)-v for v in delta)/((n-1)*scale)
    check(sum(delta)/(n*scale)==record["per_tick"] and worst==record["worst_loo"],"sum / omission")
    family = {name:sum(map(int,row.flat))/(row.size*scale)
              for row,name in zip(groups,NAMES[:k],strict=True)}
    delays = {name:sum(map(int,row.flat))/(row.size*scale)
              for row,name in zip(groups.transpose(1,0,2),TIMES,strict=True)}
    check(family==record["family"] and delays==record["delay"],"strata")
    check(record["wins"]==sum(x>0 for x in delta) and record["ties"]==delta.count(0) and
          record["losses"]==sum(x<0 for x in delta),"paired signs")
    cut = 9*reps
    check(sum(delta[:cut])/(cut*scale)==record["matched"] and
          sum(delta[cut:])/((n-cut)*scale)==record["mismatched"],"aligned strata")
    return min(worst,*family.values(),*delays.values())>0


def review(data=ROOT,models=None,raw=None,export=None):
    check(PIN==digest(LOCK.read_bytes()) and LOCK.read_bytes()==freeze(),"freeze")
    check(json.loads((ROOT/"proof.json").read_bytes())==compute(),"analytic probe")
    summary = json.loads((data/"summary.json").read_bytes())
    check(summary["protocol"]==PIN and summary["base"]==json.loads(freeze())["base"],"summary")
    if raw is not None:
        observed = json.loads((raw/"summary.json").read_bytes())
        for key in ("protocol","base","parameters","approved","restored",*PANELS):
            check(observed[key]==summary[key],"fresh summary "+key)
        for key in ("editor","ordered"):
            check(observed[key]["source_sha256"]==summary[key]["source_sha256"],"HIA source")
        for name in PANELS:
            for suffix in (".json","_moves.json"):
                path = name+suffix
                check((raw/path).read_bytes()==(data/path).read_bytes(),"fresh panel "+path)
    model = Independent(models) if models else None
    archive = json.loads((data/"payloads.json").read_bytes())
    target,changed = weights(summary,archive,model,raw,export)
    result = dict(changed_parent_words=changed,new_nonzero_words=int(np.count_nonzero(target[:,:,1024:1028])),
                  source_graph_words=50,recovered_parent=summary["restored"],approval=False,
                  complete_forward=models is not None)
    for label,(seed,k,reps) in PANELS.items():
        scene = latent(seed,k,reps)
        record = json.loads((data/(label+".json")).read_bytes())
        digits = (data/(label+"_moves.json")).read_bytes()
        check(record["records"]==digest(digits) and record["seed"]==seed and
              record["worlds"]==k*3*reps and record["panel"]==label,"panel")
        values = json.loads(digits)
        actions,nets,decisions = {},{},{}
        for kind in ARMS:
            a = choices(values["actions"][kind],k*3*reps,T)
            actions[kind] = a
            obs,gross,fees = visible(scene,a)
            metric = record["arms"][kind]
            check(digest(a.tobytes())==metric["actions_sha256"],"digit hash")
            nets[kind] = (gross-fees).tolist()
            check(nets[kind]==values["net_q16"][kind] and
                  sum(nets[kind])/(a.size*SCALE)==metric["net"] and
                  int(sum(gross))/SCALE==metric["gross"] and
                  int(sum(fees))/SCALE==metric["fees"],"net")
            mask = a[:,:,None]==np.arange(1,5)
            value = (scene.p*scene.discount[:,None]-scene.charges)/SCALE
            opt = np.maximum(0,np.where(scene.eligible,value,-np.inf).max(axis=2))
            check(int(mask.sum())==metric["active"] and int(scene.events[mask].sum())==metric["success"] and
                  (opt.sum()-value[mask].sum())/a.size==metric["regret"],"utility")
            decisions[kind] = replay(model,target,kind,scene,a,obs)
        native = record["arms"]["physical"]["verified_native_words"]
        check(native==sum(min(t,6) for t in range(T))*k*3*reps*3*4*2,"word count")
        valid = {}
        for name in ARMS[:-1]:
            row = record["paired"][name]
            delta = [x-y for x,y in zip(nets["physical"],nets[name],strict=True)]
            valid[name] = robust(delta,k,reps,row)
            check(row["robust"]==valid[name] and
                  row["changed"]==int((actions["physical"]!=actions[name]).sum()),"comparison")
        tiers = {tier:all(valid[arm] for arm in subset) for tier,subset in TIERS.items()}
        check(tiers==record["passed"]==summary[label],"gates")
        result[label] = dict(replayed=sum(decisions.values()),world_returns=len(nets)*k*3*reps,
                             checks=tiers,native_words=native,differences=0)
    check(not all(all(result[k]["checks"].values()) for k in PANELS),"expected rejected edit")
    return result


if __name__=="__main__":
    parser = ArgumentParser()
    parser.add_argument("--data",type=Path,default=ROOT)
    parser.add_argument("--models",type=Path)
    parser.add_argument("--raw",type=Path)
    parser.add_argument("--export",type=Path)
    args = parser.parse_args()
    print(encode(review(**vars(args))).decode("utf-8"),end="")
