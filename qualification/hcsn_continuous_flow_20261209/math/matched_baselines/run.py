"""Fixed-budget experiment for sequential PenDigits models."""
import os
for v in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[v] = "1"
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import time
import sys
import numpy as np
import scipy
from threadpoolctl import threadpool_info
from models import MODELS, FORWARD, COUNTS, initialize, loss

HERE = Path(__file__).resolve().parent
SEEDS = (123,456,789)
EPOCHS, UPDATES, WALL, BATCH = 32,1504,1_000_000_000,128


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, allow_nan=False)
        f.write("\n")


def inputs(root):
    hashes = re.findall("[a-f0-9]{64}",(HERE/"PROTOCOL.md").read_text())
    arrays, targets = [], []
    for i,(name,n) in enumerate((("training",7494),("public_test",3498))):
        group = root/name
        files = [group/k for k in ("inputs.bin","labels.u8")]
        assert [sha(p) for p in files] == hashes[i*2:i*2+2]
        raw = np.fromfile(files[0],dtype=np.uint8,offset=12).reshape(n,8,2)
        y = np.fromfile(files[1],dtype=np.uint8).reshape(n)
        assert raw.max()<=100 and y.max()<10
        arrays.append(raw)
        targets.append(y)
    x = np.concatenate(arrays,axis=0).astype(np.float64)/50.-1.
    y = np.concatenate(targets)
    split = np.r_[(np.arange(7494)%5==0).astype(int),np.full(3498,2)]
    assert np.bincount(split).tolist()==[5995,1499,3498]
    return x,y,split


def preflight():
    rng = np.random.default_rng(732419)
    x = rng.uniform(-1.,1.,(7,8,2))
    y = rng.integers(10,size=7)
    result = {}
    for name in MODELS:
        fn = FORWARD[name]
        p = initialize(name,334)
        logits, backward, anchor = fn(x,p)
        value, dy = loss(logits,y)
        g = backward(dy)
        assert set(p)==set(g)
        args = (anchor,) if name=="LIF" else ()
        assert np.array_equal(logits,fn(x,p,*args)[0])
        row = {"cross_entropy":float(value), "directions":[]}
        for k,param in p.items():
            assert param.shape==g[k].shape
            assert np.isfinite(g[k]).all() and np.linalg.norm(g[k])>1e-10
            for q in range(2):
                h = rng.standard_normal(param.shape)
                h /= np.linalg.norm(h)
                eps = 1e-5
                score = []
                for sign in (-1,1):
                    z = fn(x,{**p,k:param+eps*sign*h},*args)[0]
                    score.append(loss(z,y)[0])
                fd = float((score[1]-score[0])/(2*eps))
                actual = float(np.sum(g[k]*h))
                row["directions"].append(dict(block=k,draw=q,fd=fd,reverse=actual,
                                               abs_error=abs(fd-actual)))
        row["max_abs"] = max(a["abs_error"] for a in row["directions"])
        result[name] = row
    return result


def init_adam(p):
    return ({k:np.zeros_like(v) for k,v in p.items()},
            {k:np.zeros_like(v) for k,v in p.items()})


def step(name,p,moments,i,x,y):
    logits, backward, _ = FORWARD[name](x,p)
    value, dy = loss(logits,y)
    grad = backward(dy)
    norm = np.sqrt(sum(np.dot(g.ravel(),g.ravel()) for g in grad.values()))
    if not np.isfinite(value+norm):
        raise FloatingPointError("Nonfinite loss or norm")
    clip = 1./max(1.,norm)
    out = {}
    first, second = moments
    a, b = 1.-.9**i, 1.-.999**i
    for k,w in p.items():
        g = grad[k]*clip
        first[k] = .9*first[k]+.1*g
        second[k] = .999*second[k]+.001*g*g
        out[k] = w-.003*(first[k]/a)/(np.sqrt(second[k]/b)+1e-8)
    return out,float(value),float(norm)


def predict(name,p,x):
    pred = np.empty((len(x),10))
    spikes = 0
    for start in range(0,len(x),256):
        z, _, m = FORWARD[name](x[start:start+256],p)
        pred[start:start+len(z)] = z
        if m is not None:
            spikes += np.count_nonzero(m>=0.)
    assert np.isfinite(pred).all()
    rate = float(spikes/(len(x)*8*32)) if name=="LIF" else None
    return pred,rate


def metrics(z,y):
    pred = z.argmax(1)
    conf = np.bincount(y.astype(int)*10+pred,minlength=100).reshape(10,10)
    f1 = np.mean(2*conf.diagonal()/(conf.sum(1)+conf.sum(0)))
    return dict(n=len(y),correct=int((pred==y).sum()),accuracy=float((pred==y).mean()),
                cross_entropy=float(loss(z,y)[0]),macro_f1=float(f1))


def fit(name,seed,x,y,valid,vlabels):
    warm = initialize(name,seed)
    warm_mom = init_adam(warm)
    for i in range(4):
        warm,_,_ = step(name,warm,warm_mom,i+1,x[:BATCH],y[:BATCH])
    start, cpu_start = time.perf_counter_ns(), time.process_time_ns()
    rng = np.random.default_rng(seed)
    p = initialize(name,seed)
    mom = init_adam(p)
    timing = []
    wall_ns, cpu_ns, iteration, epoch = 0,0,0,0
    stream, trajectory, snapshots = hashlib.sha256(), [], {}
    stops = {}
    while iteration<UPDATES or wall_ns<=WALL:
        epoch += 1
        order = rng.permutation(len(x))
        if epoch<=EPOCHS:
            stream.update(order.astype("<i8").tobytes())
        total, clipped = 0., 0
        for j in range(0,len(x),BATCH):
            if iteration>=UPDATES and wall_ns>WALL:
                break
            idx = order[j:j+BATCH]
            begin_cpu = time.process_time_ns()
            begin = time.perf_counter_ns()
            new, value, norm = step(name,p,mom,iteration+1,x[idx],y[idx])
            elapsed = time.perf_counter_ns()-begin
            elapsed_cpu = time.process_time_ns()-begin_cpu
            if wall_ns<=WALL<wall_ns+elapsed:
                snapshots["wall"] = p
                stops["wall"] = dict(updates=iteration,wall_ns=wall_ns,cpu_ns=cpu_ns,
                                     next_ns=wall_ns+elapsed)
            wall_ns += elapsed
            cpu_ns += elapsed_cpu
            timing.append((elapsed,elapsed_cpu))
            total += value*len(idx)
            clipped += int(norm>1.)
            p = new
            iteration += 1
            if iteration==UPDATES:
                snapshots["updates"] = p
                stops["updates"] = dict(updates=iteration,wall_ns=wall_ns,cpu_ns=cpu_ns)
        if epoch<=EPOCHS:
            z,rate = predict(name,p,valid)
            trajectory.append(dict(epoch=epoch, updates=iteration, wall_ns=wall_ns,
                                   cpu_ns=cpu_ns,train_ce=total/len(x),clips=clipped,
                                   val=metrics(z,vlabels),val_firing_fraction=rate))
    assert stops["updates"]["updates"]==UPDATES and stops["wall"]["updates"]>0
    metadata = dict(seed=seed,model=name,parameters=COUNTS[name],
                    stream_sha256=stream.hexdigest(),stops=stops,
                    session_ns=time.perf_counter_ns()-start,
                    session_cpu_ns=time.process_time_ns()-cpu_start)
    return snapshots,metadata,trajectory,np.array(timing,dtype=np.int64)


def run(root,out,pins):
    manifest = HERE/"SOURCE_MANIFEST.json"
    assert sha(manifest)==pins
    for rel,digest in json.loads(manifest.read_text())["files"].items():
        assert sha(HERE/rel)==digest
    out.mkdir(parents=True,exist_ok=False)
    available = os.sched_getaffinity(0)
    os.sched_setaffinity(0,{6 if 6 in available else min(available)})
    pools = threadpool_info()
    assert pools and all(q["num_threads"]==1 for q in pools)
    check = preflight()
    save(out/"GRADIENT.json",check)
    assert max(v["max_abs"] for v in check.values()) < 2e-7
    x,y,split = inputs(root)
    xf,yf = x[split==0],y[split==0]
    xv,yv = x[split==1],y[split==1]
    rows, curves, weights, clocks = {}, {}, {}, {}
    metadata = dict(schema="hepta.pendigits.matched.v1",manifest=pins,
                    python=sys.version.split()[0],numpy=np.__version__,scipy=scipy.__version__,
                    threads=[(p["internal_api"],p["num_threads"]) for p in pools],
                    processor=platform.machine(),affinity=sorted(os.sched_getaffinity(0)),
                    seed_order=list(SEEDS),models=rows)
    for pos,seed in enumerate(SEEDS):
        seen = set()
        for name in MODELS[pos:]+MODELS[:pos]:
            key = f"{name}_{seed}"
            snapped,row,curve,timing = fit(name,seed,xf,yf,xv,yv)
            rows[key] = row
            curves[key] = curve
            clocks[key] = timing
            for budget,p in snapped.items():
                for k,param in p.items():
                    weights[f"{key}_{budget}_{k}"] = param
            seen.add(row["stream_sha256"])
            print(key,curve[-1]["val"]["correct"],row["stops"]["wall"]["updates"],
                  row["stops"]["updates"]["wall_ns"]/1e9,flush=True)
        assert len(seen)==1
    save(out/"CURVES.json",curves)
    np.savez_compressed(out/"WEIGHTS.npz",**weights)
    np.savez_compressed(out/"CLOCKS.npz",**clocks)
    scores = dict(y=y,split=split)
    for key,row in rows.items():
        for mode,stop in row["stops"].items():
            prefix = key+"_"+mode+"_"
            p = {k[len(prefix):]:w for k,w in weights.items() if k.startswith(prefix)}
            z,_ = predict(row["model"],p,x)
            reverse,_ = predict(row["model"],p,x[split==2,::-1])
            scores[key+"_"+mode] = z
            scores[key+"_"+mode+"_reversed_public"] = reverse
            stop["reversed_public"] = metrics(reverse,y[split==2])
            for k,part in enumerate(("fit","validation","public")):
                stop[part] = metrics(z[split==k],y[split==k])
                if row["model"]=="LIF":
                    stop[part]["firing_fraction"] = predict(row["model"],p,x[split==k])[1]
    np.savez_compressed(out/"SCORES.npz",**scores)
    metadata["evidence"] = {f.name:sha(f) for f in sorted(out.iterdir()) if f.is_file()}
    save(out/"RESULT.json",metadata)
    print("RESULT_SHA256",sha(out/"RESULT.json"))


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--manifest",required=True)
    args = ap.parse_args()
    run(args.data,args.output,args.manifest)

