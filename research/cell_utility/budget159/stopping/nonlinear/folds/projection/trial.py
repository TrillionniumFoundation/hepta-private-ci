"""Frozen prefix representation, deterministic choices, separated timing and scoring."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import numpy as np

from update import METHODS, candidates, logprobs, need, null_basis, predict, rms

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from train import assignment, load_data, sha, tick, verified, write

FORWARD = "46f75486b514b6262c978a0308809075c5ba577b5071d40e71c66530dfbbdd35"
VERIFY = "794ac54f5855b694cc2a60c2acac963c1613a088ad5b00f1efa1035e5abedc1c"


def fingerprint(a):
    return sha256(np.ascontiguousarray(a,dtype="<f8").tobytes()).hexdigest()


def pretrained(folder):
    need(sha(folder/"tiny_story.py")==FORWARD and sha(folder/"tiny_verify.json")==VERIFY)
    sys.path.append(str(folder))
    import tiny_story as net
    need(Path(net.__file__).resolve()==folder/"tiny_story.py")
    inputs = folder/"input"
    for filename in net.PINS:
        net.checked(inputs,filename)
    model,tokens = net.Network(inputs),net.Tokens(inputs)
    ids = [1]
    for _ in range(200):
        _,states = model.forward(ids)
        ids.append(int(model.logits(states[-1:]).argmax()))
    text = b"".join(tokens.piece(i) for i in ids[1:]).removeprefix(b" ")
    need(sha256(text).hexdigest()==json.loads((folder/"tiny_verify.json").read_bytes())[
        "expected_greedy_sha256"])
    a,b = model.forward(ids[:-1])
    need(np.array_equal(model.logits(b).argmax(axis=1),ids[1:]))
    return model,tokens,a,b


def encode(model,raw):
    from prefix import BASE
    rows = raw.x[:,1:BASE]
    need(rows.shape[1]<255 and np.all(rows<=1))
    table,order = np.unique(rows,axis=0,return_inverse=True)
    keys,states = [],[]
    for v in table:
        ids = [1,*(3+np.flatnonzero(v)).tolist(),258]
        x,h = model.forward(ids)
        keys.append(x[-1])
        states.append(h[-1])
    a,b = np.stack(keys),np.stack(states)
    return a[order.ravel()],b[order.ravel()],dict(unique=len(a),rows=len(rows),
            keys=fingerprint(a),states=fingerprint(b),input=fingerprint(rows))


def choose(train,dev,method,vectors,q):
    start = tick()
    steps,deltas,counts,times = [],[],[],[]
    wall = np.zeros(2,dtype=np.int64)
    for j,d in candidates(method,*train,vectors,q):
        wall += tick()-start
        steps.append(j)
        deltas.append(d)
        times.append(wall.tolist())
        start = tick()
    a = tick()
    x,h,y = dev
    for d in deltas:
        counts.append(int((predict(method,x,h,vectors,d)==y).sum()))
    validation = (tick()-a).tolist()
    i = int(np.argmax(counts))
    v = deltas[i]
    return v,dict(steps=steps,dev_hits=counts,chosen=steps[i],sha=fingerprint(v)),dict(
        until=times[i],all=times[-1],validation=validation)


def guard(model,a,b,d):
    p = logprobs(model.logits(b))
    q = logprobs(model.logits(b+a@d))
    def measure(s):
        gap = q[s]-p[s]
        return dict(rows=len(gap),changed=int(np.sum(p[s].argmax(axis=1)!=q[s].argmax(axis=1))),
                    kl=float(max(0.,np.mean(-np.sum(np.exp(p[s])*gap,axis=1)))),
                    max_logp_change=float(np.max(np.abs(gap))))
    return [measure(slice(0,64)),measure(slice(64,None))]


def fits(raw,n,x,h,vectors,model,a,b,q):
    rows,times,chosen = [],[],[]
    for k in range(5):
        phase = assignment(n,k)[raw.group]
        need(raw.success.all() and (raw.source<3).all())
        train = (x[phase==0],h[phase==0],raw.y[phase==0])
        dev = (x[phase==1],h[phase==1],raw.y[phase==1])
        results,params,passes = {},{},[]
        for j in (0,1):
            timing = {}
            for name in METHODS if (k+j)%2==0 else METHODS[::-1]:
                d,r,t = choose(train,dev,name,vectors,q)
                need(r==results.setdefault(name,r))
                params[name] = d
                timing[name] = t
            passes.append(timing)
        for name,d in params.items():
            if name!="head":
                check = guard(model,a,b,d)
                if name.startswith("protected"):
                    need(check[0]["max_logp_change"]<1.e-8)
                results[name]["retention"] = check
        chosen.append(params)
        times.append(passes)
        rows.append(dict(train=len(train[0]),dev=len(dev[0]),fits=results))
        print(k,"fit",flush=True)
    return rows,times,chosen


def study(root,folder):
    verified(root)
    from prefix import DOMAINS
    start = tick()
    model,tokens,a,b = pretrained(folder)
    log = {"model_and_greedy":(tick()-start).tolist()}
    start = tick()
    q = null_basis(a[:64])
    log["nullspace"] = (tick()-start).tolist()
    configs = {"inputs":{f:sha(HERE/f) for f in
                 ("PLAN.md","trial.py","test_update.py","update.py","../train.py","../../inputs.json")},
               "forward":FORWARD,"verification":VERIFY,"basis":fingerprint(q),"dim":q.shape[1]}
    calls = {}
    for dom in DOMAINS:
        raw,n,elapsed = load_data(root,dom)
        p = raw.subset(raw.success & (raw.source<3))
        start = tick()
        x,h,inputs = encode(model,p)
        ids = [tokens.id[bytes([65+i])] for i in range(p.actions)]
        vectors = model.unembed[ids].T
        data = (tick()-start).tolist()
        records,times,states = fits(p,n,x,h,vectors,model,a,b,q)
        configs[dom] = dict(representations=inputs,actions=ids,parts=records)
        log[dom] = dict(load=elapsed,encode=data,parts=times)
        calls[dom] = (raw,n,ids,states)
    return configs,log,calls,model


if __name__=="__main__":
    base,folder = map(lambda p:Path(p).resolve(),sys.argv[1:])
    configs,log,_,_ = study(base,folder)
    write(base/"projection.json",configs)
    write(base/"projection_time.json",log)
