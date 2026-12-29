"""Score locked trees causally. Writes no sample texts or generated strings."""
from collections import Counter
import json
from pathlib import Path
import sys
import time
import numpy as np
from suffix_inputs import LANG, SIZES, HELD, check, body, sha
from suffix_train import EOS, RADIX, MASK
from tree_panel import LOCALES
from tree_fit import Tree, levels


PANEL = "8e9301af6a9d5057db1d25ad7ae7f0824ccf336a7878af7b038e0c323425a50f"
ARMS = ("topdown","joint8","joint1","joint64","pool8","pooltop")
METRICS = ("nll","brier","accuracy","free_symbols","free_exact")


def load_panel(path):
    raw = Path(path).read_bytes()
    check(sha(raw)==PANEL,"wrong panel")
    doc = json.loads(raw)
    check(len(doc)==len(set(row[0] for row in doc))==1622,"IDs")
    held = np.array([s in HELD for i,s,z in doc])
    check(held.sum()==402 and all(len(z)==6 for i,s,z in doc),"slices")
    data = [bytes.fromhex(s) for i,sc,group in doc for s in group]
    check(min(map(len,data))>=16 and all(max(s)<EOS for s in data),"symbols")
    return held,data


def matrices(texts):
    lengths = np.array([len(s)+1 for s in texts])
    y = np.full((int(lengths.max()),len(texts)),EOS,dtype=np.int64)
    for i,s in enumerate(texts):
        y[:len(s),i] = np.frombuffer(s,dtype=np.uint8)
    return y,lengths


def predict(models,h,j,mass):
    probs = np.stack([w[t.index(h,j)] for t,w in models],axis=1)
    p = np.einsum("bc,bcy->by",mass,probs)
    check(np.all(p>0) and np.max(np.abs(p.sum(axis=1)-1))<1e-10,"normalization")
    return p,probs


def assimilate(mass,probs,y):
    q = mass*probs[np.arange(len(y)),:,y]
    den = q.sum(axis=1,keepdims=True)
    check(np.all(den>0),"lost probability")
    return q/den


def generate(models,h,mass):
    h = h.copy()
    mass = mass.copy()
    alive = np.ones(len(h),dtype=bool)
    answer = np.full((8,len(h)),EOS,dtype=np.int64)
    for j in range(8):
        i, = np.nonzero(alive)
        if not len(i):
            break
        p,prob = predict(models,h[i],j+8,mass[i])
        y = p.argmax(axis=1)
        answer[j,i] = y
        mass[i] = assimilate(mass[i],prob,y)
        h[i] = ((h[i]<<5)|y)&MASK
        alive[i] &= y!=EOS
    return answer


def score(models,texts):
    m = len(texts)
    y,lengths = matrices(texts)
    mass = np.full((m,len(models)),1./len(models))
    h = np.zeros(m,dtype=np.int64)
    result = np.zeros((m,5),dtype=np.float64)
    for j in range(len(y)):
        if j==8:
            generated = generate(models,h,mass)
            ok = generated==y[8:16]
            result[:,3] = ok.mean(axis=0)
            result[:,4] = ok.all(axis=0)
        i, = np.nonzero(lengths>j)
        token = y[j,i]
        p,prob = predict(models,h[i],j,mass[i])
        hit = p[np.arange(len(i)),token]
        result[i,0] -= np.log(hit)
        result[i,1] += np.sum(p*p,axis=1)-2*hit+1
        result[i,2] += p.argmax(axis=1)==token
        mass[i] = assimilate(mass[i],prob,token)
        h[i] = ((h[i]<<5)|token)&MASK
    result[:,:3] /= lengths[:,None]
    check(np.all(np.isfinite(result)) and result.min()>=-1e-14,"finite scores")
    return result,generated


def run(folder,refs,panel,root):
    target = Path(root)
    target.mkdir()
    held,texts = load_panel(panel)
    records = []
    for n,sources in levels(folder,refs):
        start = time.perf_counter_ns()
        cells = [Tree(g) for g in sources]
        parsed = time.perf_counter_ns()
        combined = Counter()
        for c in sources:
            combined.update(c)
        single = [Tree(combined)]
        del combined
        pooled = time.perf_counter_ns()
        print("trees",n,[t.size for t in cells+single],flush=True)
        for tag in ARMS:
            trees = single if tag.startswith("pool") else cells
            strength = dict(joint1=1.,joint8=8.,joint64=64.,pool8=8.).get(tag)
            t0 = time.perf_counter_ns()
            models = [(t,t.forward() if strength is None else t.solve(strength)) for t in trees]
            t1 = time.perf_counter_ns()
            residuals = [t.verify(w,strength) for t,w in models]
            t2 = time.perf_counter_ns()
            values,out = score(models,texts)
            t3 = time.perf_counter_ns()
            del models
            values = np.ascontiguousarray(values.reshape(len(held),6,5),dtype="<f8")
            fn = f"{n}-{tag}.bin"
            with (target/fn).open("xb") as f:
                f.write(values.tobytes())
            records.append(dict(size=n,arm=tag,nodes=[t.size for t in trees],
                          events=[int(t.n.sum()) for t in trees],residuals=residuals,
                          common_cells_graph_ns=parsed-start,pool_graph_ns=pooled-parsed,
                          fit_ns=t1-t0,verify_ns=t2-t1,score_ns=t3-t2,
                          score_digest=sha(values.tobytes()),free_digest=sha(out.astype("u1").tobytes())))
            print(n,tag,t3-t2,flush=True)
        del cells,single
    with (target/"run.json").open("xb") as f:
        f.write(body(dict(panel=PANEL,records=records,metrics=METRICS,locales=LOCALES)))


if __name__=="__main__":
    run(*sys.argv[1:])
