"""Read-only replay from weight and score archives, independent of the training code."""
import os
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[key] = "1"
from pathlib import Path
from hashlib import sha256
import json
import argparse
from collections import Counter
import numpy as np
from scipy.special import logsumexp
from scipy.special import softmax

HERE = Path(__file__).resolve().parent
MODELS = {"Transformer":3642,"LIF":3690,"GRU":3644,"MLP":3682}
SEEDS = [123,456,789]
PINS = "122c93e768f40fc44fd9c761455425d04f584b43013073a10614637efb86884a"
FILES = {
    "training/inputs.bin":"d4866dc8681193e065c25e065059455cf07fa7c78d6165668d9b2602acb23bc8",
    "training/labels.u8":"05ba508605b9900deff899fc2589107537449f7f4c091cbdf868cf77725603b7",
    "public_test/inputs.bin":"6d1a47dcee9ee65376e3b46b621250de4ea71ae548405531311ab67ee82eca81",
    "public_test/labels.u8":"d7e93d40cd885e86e38e52c18499fb2395f5eb870f49e91b56ab48a0e73c6bb1",
}


def digest(f):
    return sha256(f.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_text())


def load_data(root):
    for file,h in FILES.items():
        assert digest(root/file)==h, file
    a = [np.frombuffer((root/k/"inputs.bin").read_bytes()[12:],dtype="uint8").reshape(-1,8,2)
         for k in ("training","public_test")]
    y = np.concatenate([np.frombuffer((root/k/"labels.u8").read_bytes(),dtype="uint8")
                        for k in ("training","public_test")]).astype(np.int64)
    x = np.concatenate(a).astype(float)/50-1
    split = np.zeros(10992,dtype=int)
    split[:7494:5] = 1
    split[7494:] = 2
    assert y.shape == (10992,) and x.shape==(10992,8,2)
    return x,y,split


def forward(name, w, x):
    rate = None
    n = len(x)
    if name=="Transformer":
        def normalize(a,i):
            z = (a-a.mean(-1,keepdims=True))/np.sqrt(np.var(a,axis=-1,keepdims=True)+1e-5)
            return z*w[f"gain{i}"]+w[f"shift{i}"]

        x0 = np.einsum("bti,id->btd",x,w["embed"])+w["pos"][None,:,:]
        a = normalize(x0,1)
        qkv = [a@M for M in np.split(w["qkv"],3,axis=1)]
        heads = []
        for j in (slice(0,8),slice(8,16)):
            q,k,v = [m[...,j] for m in qkv]
            dots = np.einsum("bti,bui->btu",q,k)/np.sqrt(8.)
            heads.append(softmax(dots,axis=2)@v)
        skip = x0+np.concatenate(heads,axis=-1)@w["proj"]
        s = normalize(skip,2)@w["up"]+w["c"]
        z = normalize(skip+(s/(1.+np.exp(-s)))@w["down"]+w["b"],3)
    elif name=="LIF":
        membrane = np.zeros((n,32))
        s = np.zeros_like(membrane)
        spikes = []
        for a in x.transpose(1,0,2):
            membrane = .8*membrane+s@(w["rec"]-.8*np.eye(32))+a@w["w"]+w["b"]
            s = np.heaviside(membrane-1.,1.)
            spikes.append(s.copy())
        z = np.stack(spikes,axis=1)
        rate = float(z.mean())
    elif name=="GRU":
        h = np.zeros((n,23))
        sequence = []
        wz,wr,wc = np.split(w["ingate"],3,axis=1)
        uz,ur = np.split(w["recurrent"],2,axis=1)
        bz,br,bc = np.split(w["bias"],3)
        for a in x.transpose(1,0,2):
            keep = 1./(1.+np.exp(-a@wz-h@uz-bz))
            reset = 1./(1.+np.exp(-a@wr-h@ur-br))
            c = np.tanh(a@wc+(h*reset)@w["candidate"]+bc)
            h = c+keep*(h-c)
            sequence.append(h)
        z = np.stack(sequence,axis=1)
    else:
        z = np.tanh(np.reshape(x,(n,16))@w["w"]+w["b"])
    return np.reshape(z,(n,-1))@w["out"]+w["intercept"],rate


def metrics(z,y,recorded):
    inferred = z.argmax(1)
    correct = int(np.sum(y==inferred))
    f1 = float(np.mean([2*np.sum((y==i)&(inferred==i))/
                        (np.sum(y==i)+np.sum(inferred==i)) for i in range(10)]))
    ce = float(np.mean(logsumexp(z,axis=1)-z[np.arange(len(z)),y]))
    expected = dict(n=len(y),correct=correct,accuracy=correct/len(y),macro_f1=f1,cross_entropy=ce)
    for k,v in expected.items():
        assert abs(v-recorded[k])<2e-12,(k,v,recorded[k])
    return inferred


def replay(data, folder):
    manifest = HERE/"SOURCE_MANIFEST.json"
    assert digest(manifest)==PINS
    for f,h in read(manifest)["files"].items():
        assert digest(HERE/f)==h
    x,y,split = load_data(data)
    d = read(folder/"RESULT.json")
    assert d["manifest"]==PINS and all(n==1 for _,n in d["threads"])
    assert len(d["evidence"])==5
    for f,h in d["evidence"].items():
        assert digest(folder/f)==h
    weights = dict(np.load(folder/"WEIGHTS.npz",allow_pickle=False))
    scores = dict(np.load(folder/"SCORES.npz",allow_pickle=False))
    clocks = dict(np.load(folder/"CLOCKS.npz",allow_pickle=False))
    curves = read(folder/"CURVES.json")
    grads = read(folder/"GRADIENT.json")
    assert np.array_equal(scores["y"],y) and np.array_equal(scores["split"],split)
    stats = dict(executed_checkpoints=0, original_rows=0, reversed_rows=0, max_abs_logit=0.,
                 max_abs_firing=0., full_top1_errors=0, reversed_top1_errors=0,
                 gradient_directions=0,gradient_max_abs=0., clips={},results={},val95={})
    for model in MODELS:
        tests = grads[model]["directions"]
        n = Counter(k["block"] for k in tests)
        assert all(count==2 for count in n.values())
        stats["gradient_directions"] += len(tests)
        err = max(abs(g["fd"]-g["reverse"]) for g in tests)
        assert err<2e-7
        stats["gradient_max_abs"] = max(stats["gradient_max_abs"],err)
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        roster = sha256(b"".join(rng.permutation(5995).astype("<i8").tobytes() for _ in range(32))).hexdigest()
        for model,n_params in MODELS.items():
            tag = f"{model}_{seed}"
            record = d["models"][tag]
            assert record["parameters"]==n_params and record["stream_sha256"]==roster
            dt = clocks[tag]
            assert dt.ndim==2 and dt.shape[1]==2 and len(dt)>=1504 and dt.min()>=0
            t = dt.cumsum(0)
            k = int((t[:,0]<=1_000_000_000).sum())
            assert k>=1 and len(dt)==max(1504,k+1)
            assert len(curves[tag])==32
            stats["clips"][tag] = int(sum(a["clips"] for a in curves[tag]))
            stats["val95"][tag] = None
            for j,a in enumerate(curves[tag]):
                assert a["epoch"]==j+1 and a["updates"]==47*(j+1)
                assert t[a["updates"]-1].tolist()==[a["wall_ns"],a["cpu_ns"]]
                if a["val"]["accuracy"]>=.95 and stats["val95"][tag] is None:
                    stats["val95"][tag] = dict(epoch=j+1,wall_ns=a["wall_ns"])
            for cut,step in (("wall",k),("updates",1504)):
                key = f"{tag}_{cut}"
                row = record["stops"][cut]
                assert step==row["updates"] and t[step-1].tolist()==[row["wall_ns"],row["cpu_ns"]]
                if cut=="wall":
                    assert row["wall_ns"]<=1_000_000_000<row["next_ns"]==t[step,0]
                p = {k[len(key)+1:]:v for k,v in weights.items() if k.startswith(key+"_")}
                assert sum(m.size for m in p.values())==n_params
                assert {a["block"] for a in grads[model]["directions"]}==set(p)
                for idx,part in enumerate(("fit","validation","public","reversed_public")):
                    mask = split==min(idx,2)
                    X = x[mask]
                    target = scores[key][mask]
                    if idx==3:
                        X = X[:,::-1]
                        target = scores[key+"_reversed_public"]
                    pred = []
                    weighted_rate = 0.
                    for j in range(0,len(X),421):
                        zz, rate = forward(model,p,X[j:j+421])
                        pred.append(zz)
                        if rate is not None:
                            weighted_rate += rate*len(zz)
                    z = np.concatenate(pred)
                    err = float(abs(z-target).max())
                    assert err<1e-10,(key,part,err)
                    stats["max_abs_logit"] = max(stats["max_abs_logit"],err)
                    if model=="LIF" and idx<3:
                        derr = abs(weighted_rate/len(X)-row[part]["firing_fraction"])
                        stats["max_abs_firing"] = max(stats["max_abs_firing"],derr)
                        assert derr<1e-13
                    cls = metrics(z,y[mask],row[part])
                    if cut=="updates" and part=="validation":
                        metrics(z,y[mask],curves[tag][-1]["val"])
                    misses = int(np.sum(cls!=target.argmax(1)))
                    assert misses==0
                    stats["reversed_rows" if idx==3 else "original_rows"] += len(X)
                    stats["reversed_top1_errors" if idx==3 else "full_top1_errors"] += misses
                stats["executed_checkpoints"] += 1
    for cut in ("updates","wall"):
        stats["results"][cut] = {}
        for model in MODELS:
            rows = [d["models"][f"{model}_{seed}"]["stops"][cut] for seed in SEEDS]
            cols = {}
            values = {
              "updates":[r["updates"] for r in rows],
              "wall_ms":[r["wall_ns"]/1e6 for r in rows],
              "cpu_ms":[r["cpu_ns"]/1e6 for r in rows],
              "public_ce":[r["public"]["cross_entropy"] for r in rows],
              "public_macro_f1":[r["public"]["macro_f1"] for r in rows]}
            for part in ("validation","public","reversed_public","fit"):
                values[part] = [r[part]["accuracy"] for r in rows]
            for name,vv in values.items():
                cols[name] = dict(seeds=vv, mean=float(np.mean(vv)),std=float(np.std(vv)))
            stats["results"][cut][model] = cols
    stats["verified_result_sha256"] = digest(folder/"RESULT.json")
    stats["verified_evidence"] = d["evidence"]
    stats["passed"] = True
    return stats


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("data",type=Path)
    ap.add_argument("folder",type=Path)
    args = ap.parse_args()
    print(json.dumps(replay(args.data,args.folder),indent=2,allow_nan=False))

