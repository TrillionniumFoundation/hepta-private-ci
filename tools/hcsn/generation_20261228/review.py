"""Read only the original model, pinned schedule, and recorded actions to reconstruct the lineage."""
from argparse import ArgumentParser
from fractions import Fraction
from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

from ..standalone_20261228.hcsn import Model,encode,renewal,CONTRAST

ROOT = Path(__file__).resolve().parents[3]/"research/hcsn_generation_20261228"
PIN = "f95287fbe69ca6d53f65e71ab009d35384b479c63514f2291f638ae902891f28"
LANE = np.arange(1,5)
COST = 1<<58


def check(x,label):
    if not x:
        raise ValueError(label)


def serialize(obj):
    return (json.dumps(obj,sort_keys=True,indent=1,allow_nan=False)+"\n").encode()


def sha(raw):
    return sha256(raw).hexdigest()


def extract(physical):
    def rows(path):
        a = np.load(physical/(path+".npy"),allow_pickle=False)
        check(a.dtype=="i1" and np.all((a>=0)&(a<=4)),"choice archive")
        return ["".join(str(x) for x in r) for r in a.reshape(-1,a.shape[-1])]
    plan = json.loads((ROOT/"freeze.json").read_bytes())
    names = ["g%d/%s"%(i,k) for i in range(1,5) for k in ("feedback","old","new")]
    return {path:rows(path) for path in names+plan["arms"]}


def choices(rows,n,steps):
    check(len(rows)==n and all(len(r)==steps and set(r)<={"0","1","2","3","4"} for r in rows),
          "action digits")
    return np.frombuffer("".join(rows).encode("ascii"),dtype="i1").reshape(n,steps)-48


def draw(seed,n):
    rng = np.random.default_rng(seed)
    def rate(k):
        return np.array([rng.permutation([.12,.35,.65,.88]) for _ in range(k)])
    groups = n//3
    initial = rate(n)
    p = np.tile(initial[:,None,:],(1,48,1))
    p[groups:2*groups,24:] = initial[groups:2*groups,None,::-1]
    for start in range(8,48,8):
        p[-groups:,start:start+8] = rate(groups)[:,None]
    success = rng.random((n,48,4))<p
    cost = rng.uniform(.05,.6,(n,48,4))
    eligible = rng.random((n,48,4))<.86
    return p,success,cost,eligible


def evaluate(log,moves):
    p,hit,cost,legal = log
    n,T = moves.shape
    mask = moves[:,:,None]==LANE
    check(np.all(~mask|legal[:,:T]),"illegal action")
    reward = np.any(mask&hit[:,:T],axis=-1).astype("i1")
    charge = np.sum(np.where(mask,cost[:,:T],0.),axis=-1)
    score = [int(sum(r))*COST-sum(int(Fraction.from_float(float(c))*COST) for c in row)
             for r,row in zip(reward,charge,strict=True)]
    obs = np.zeros(mask.shape,dtype="f4")
    obs[:,1:] = mask[:,:-1]*(2*reward[:,:-1,None]-1)
    return score,reward,obs


def diff(a,b,reported):
    v = [x-y for x,y in zip(a,b,strict=True)]
    w = list(map(str,v))
    n = len(v)
    check(sha(serialize(w))==reported["world_delta_sha256"],"paired worlds")
    check(sum(v)==int(reported["net_numerator"]) and 48*n*COST==int(reported["denominator"]),"net")
    check([sum(x>0 for x in v),v.count(0),sum(x<0 for x in v)]==reported["wins_ties_losses"],"signs")
    net = sum(v)
    check((net-max(v))/((n-1)*48*COST)==reported["worst_single_omission"],"omission")
    check(net/(n*48*COST)==reported["per_tick"],"per tick")
    tail = max(1,n//8)
    check(sum(sorted(v)[:tail])/(tail*48*COST)==reported["worst_eighth"],"tail")
    parts = {}
    for i,k in enumerate(("fixed","reverse","reshuffle")):
        part = sum(v[i*n//3:(i+1)*n//3])
        check(part/((n//3)*48*COST)==reported["by_family"][k],"stratum")
        parts[k] = part
    return all(net-x>0 for x in v),min(parts.values())>=0


def update(parent,feedback,mem,learn):
    actions,hits = feedback
    seen = int(np.count_nonzero(actions))
    prior = np.frombuffer(parent,"<f4")
    if not seen:
        return parent,(0,0,0)
    same = total = 0
    for a,b in zip(actions,hits,strict=True):
        for j in range(1,5):
            h = b[a==j]
            same += int(np.count_nonzero(h[:-1]==h[1:]))
            total += max(0,len(h)-1)
    corr = np.clip((2*same-total)/(total+8),-.5,.5)
    reach = (1+seen)/(4*(actions.size+1))
    ratio = (1-reach)/reach
    new = []
    for inc,clock,old in zip((1-corr,1+corr),(.91,.135),prior[-2:],strict=True):
        missing = .05+.95/(1+math.exp(4-math.log((clock-.05)/(1-clock))))
        extra = ratio*(1-math.exp(-.75*missing))/(1-math.exp(-.75*clock))
        new.append(np.float32((float(old)+.25*inc*(1+min(1,extra)))/2))
    fast,slow = np.array(new,float)-prior[-2:]
    shifts = learn*fast+mem*(fast+slow)
    heads = prior[:-2].reshape(2,4,1024)+shifts
    return heads.astype("<f4").tobytes()+np.asarray(new,"<f4").tobytes(),(seen,same,total)


class Independent(Model):
    """Replay entire sequences with the offline NumPy equations and known prefixes."""
    def __init__(self,models):
        super().__init__(models,None,"0.1B",mode="base")
        self.bank = {k:super(Independent,self).tensor(k) for k in self.tensors}
        self.base = np.stack([self.bank["heads."+r+".weight"] for r in ("CTRL","ACT")])
        self.initial = self.base.tobytes()+np.array([.25,.25],"<f4").tobytes()
        self.mem = self.bank["heads.MEM.weight"].astype(float)
        self.learn = self.bank["heads.LEARN.weight"].astype(float)

    def tensor(self,name):
        self.used.add(name)
        return self.bank[name]

    def dense(self,blob,obs,fee,legal,external):
        d = np.frombuffer(blob,"<f4")
        w = self.base if external else d[:-2].reshape(2,4,1024)
        self.bank["heads.CTRL.weight"],self.bank["heads.ACT.weight"] = w
        x = encode(np.concatenate([obs,np.abs(obs),fee,legal],axis=2).astype("<f4"))
        act,ctrl = [],[]
        for i in range(0,len(x),16):
            _,out,_ = self.forward(x[i:i+16])
            a,c = out["ACT"],out["CTRL"]
            if external:
                f,s = d[-2:]-.25
                delta = out["LEARN"]*f+out["MEM"]*(f+s)
                a,c = a+delta,c+delta
            act.append(a)
            ctrl.append(c)
        return np.vstack(act),np.vstack(ctrl)


def alternative(name,blob,obs,fee):
    count = np.cumsum(abs(obs),axis=1,dtype=float)
    if name=="ema":
        mean = np.full((len(obs),4),.5)
        history = []
        for v in obs.transpose(1,0,2):
            mean = np.where(v!=0,mean+.2*((v>0)-mean),mean)
            history.append(mean)
        return np.stack(history,axis=1)-fee
    if name=="beta":
        return (1+np.cumsum(obs>0,axis=1))/(2+count)-fee
    check(name in ("compact","compact_child","compact_bonus"),"unknown comparator")
    value = np.zeros_like(obs)
    coef = np.frombuffer(blob,"<f4")[-2:]
    for j,t in enumerate((.91,.135)):
        clock = np.float32(math.log((t-.05)/(1-t)))+4*(abs(obs)-1)
        for sign in [1,-1]:
            s,_ = renewal(sign*.4*obs,clock)
            value += sign*s*(coef[j] if name=="compact_child" else 1)
    net = .5+(.5 if name=="compact_child" else .125)*value/CONTRAST-fee
    return net+.4/np.sqrt(1+count) if name=="compact_bonus" else net


def replay(model,blob,obs,log,moves,arm,full):
    n,t = moves.shape
    fee,legal = [a[:,:t] for a in log[2:]]
    is_full = arm in ("physical","frozen","external")
    if is_full and not full:
        return dict(count=0)
    if is_full:
        net,ctrl = model.dense(blob,obs,fee,legal,arm=="external")
        check(np.isfinite(ctrl).all(),"CTRL")
    else:
        net = alternative(arm,blob,obs,fee)
    check(np.isfinite(net).all(),"ACT")
    active = np.where(legal,net,-np.inf)
    logits = np.concatenate([np.zeros((n,t,1)),active],axis=-1)
    chosen = logits.argmax(axis=-1)
    discrepancies = int((chosen!=moves).sum())
    check(discrepancies==0,f"{arm} action mismatch {discrepancies}")
    ordered = np.sort(logits,axis=-1)
    margins = ordered[:,:,-1]-ordered[:,:,-2]
    return dict(count=moves.size,differences=discrepancies,
                min_margin=float(margins.min()),dense=is_full)


def check_weights(model,lock,archive,records,raw=None,export=None,full=False):
    if export is not None:
        export.mkdir(exist_ok=False,parents=True)
    def physical(path,data):
        if raw is not None:
            check((raw/path).read_bytes()==data,"physical file "+path)
        if export is not None:
            (export/path).parent.mkdir(exist_ok=True,parents=True)
            with (export/path).open("xb") as fp:
                fp.write(data)

    deployed = model.initial
    physical("committed_0.f32",deployed)
    accepted = []
    checks = {}
    for i,((seed,accept),row) in enumerate(zip(lock["plan"],records["generations"],strict=True),1):
        stage = "g%d/"%i
        check(row["generation"]==i and row["ancestor"]==sha(deployed),"parent")
        n,k = lock["source"],lock["prefix"]
        archive_rows = choices(archive[stage+"feedback"],2*n,k).reshape(2,n,k)
        check(row["feedback_sha256"]==sha(archive_rows.tobytes()),"feedback digest")
        history = draw(seed,n)
        _,reward,obs = evaluate(history,archive_rows[0])
        check(np.array_equal(reward,archive_rows[1]),"unobserved feedback")
        checks[stage+"prefix"] = replay(model,deployed,obs,history,archive_rows[0],"physical",full)
        child,s = update(deployed,archive_rows,model.mem,model.learn)
        check(s==(row["observed"],row["equal_pairs"],row["repeated_pairs"]),"counts")
        check(sha(child)==row["proposal"],"weights")
        physical(stage+"proposed.f32",child)
        w,v = [np.frombuffer(x,dtype="<f4") for x in (deployed,child)]
        check(w[-2:].tolist()==row["coefficients_before"] and
              v[-2:].tolist()==row["coefficients_after"],"metadata")
        check(np.sum(w[:-2].reshape(2,-1)!=v[:-2].reshape(2,-1),axis=1).tolist()
              ==row["changed_scalars"],"changes")
        dif = v.astype(float)-w
        residual = dif[:-2].reshape(2,4,1024)-(model.learn*dif[-2]+model.mem*sum(dif[-2:]))
        check(float(abs(residual).max())==row["max_roundoff"],"roundoff")
        m = lock["validation"]
        trial = draw(accept,m)
        scores = []
        for name,blob in (("old",deployed),("new",child)):
            actions = choices(archive[stage+name],m,48)
            check(sha(actions.tobytes())==row["traces"][name]["choices"],"validation actions")
            score,_,obs = evaluate(trial,actions)
            scores.append(score)
            checks[stage+name] = replay(model,blob,obs,trial,actions,"physical",full)
        success,_ = diff(scores[1],scores[0],row["versus_parent"])
        if success:
            deployed = child
        accepted.append(success)
        check(row["accepted"]==success and sha(deployed)==row["committed"],"gate")
        physical("committed_%d.f32"%i,deployed)

    final = records["final"]
    check(final["committed"]==sha(deployed),"deployed")
    cohort = draw(*lock["final"])
    n = lock["final"][1]
    scores,actions = {},{}
    for name in lock["arms"]:
        rec = final["arms"][name]
        m = choices(archive[name],n,48)
        actions[name] = m
        check(sha(m.tobytes())==rec["choices"],"held-out actions")
        scores[name],rewards,obs = evaluate(cohort,m)
        metrics = rec["metrics"]
        check(metrics["active"]==np.count_nonzero(m) and metrics["successes"]==int(rewards.sum()),
              "held-out counts")
        check(sum(scores[name])/(m.size*COST)==metrics["realized"],"held-out score")
        p,_,cost,allowed = cohort
        expected = np.where(allowed,p-cost,-np.inf)
        best = np.maximum(0.,expected.max(axis=2))
        value = ((m[...,None]==LANE)*(p-cost)).sum(axis=2)
        check(abs(np.mean(best-value)-metrics["opportunity_regret"])<1e-15,"regret")
        blob = model.initial if name=="frozen" else deployed
        checks[name] = replay(model,blob,obs,cohort,m,name,full)
    gates = {}
    for name in lock["arms"][1:]:
        row = final["physical_minus"][name]
        check(np.count_nonzero(actions["physical"]!=actions[name])==row["choice_differences"],
              "decision gap")
        passed,robust = diff(scores["physical"],scores[name],row)
        gates[name] = passed and robust
    check(all(gates.values())==final["exclusive_final_pass"],"promotion")
    return dict(accepted=accepted,active=sha(deployed),eligible=gates,
                dense=sum(v["count"] for v in checks.values() if v.get("dense")),
                compact=sum(v["count"] for v in checks.values() if not v.get("dense")),
                actions=checks,conformance=full)


def main():
    p = ArgumentParser()
    p.add_argument("models",type=Path)
    p.add_argument("--raw",type=Path)
    p.add_argument("--export",type=Path)
    p.add_argument("--full",action="store_true")
    cfg = p.parse_args()
    plan = (ROOT/"freeze.json").read_bytes()
    check(sha(plan)==PIN,"plan")
    schedule = json.loads(plan)
    records = (ROOT/"results.json").read_bytes()
    record = json.loads(records)
    check(record["freeze_sha256"]==PIN and record["model"]==schedule["model"],"model")
    data = (ROOT/"actions.json").read_bytes()
    acts = json.loads(data)
    if cfg.raw:
        check((cfg.raw/"results.json").read_bytes()==records,"raw results")
        check(extract(cfg.raw)==acts,"recovered trajectories")
    result = check_weights(Independent(cfg.models),schedule,acts,record,cfg.raw,cfg.export,cfg.full)
    result.update(actions_sha256=sha(data),records_sha256=sha(records),program=sha(Path(__file__).read_bytes()))
    print(serialize(result).decode(),end="")


if __name__=="__main__":
    main()
