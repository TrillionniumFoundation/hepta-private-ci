"""Factor observed and generated evidence on the previously opened six-locale panel."""
import json
from pathlib import Path
import sys
import time
import numpy as np

from suffix_inputs import sha, body, LANG, check
from suffix_train import MASK, EOS
from tree_fit import Tree,levels
from tree_score import assimilate,load_panel,PANEL
from tree_native import Native,encode,IMAGE
from tree_native_trial import store


TRIAL = "19eebcffcb2a205130325f80e0c0add5d5f7aa0e924647182c19f08de69b51d2"
ARMS = ("posterior","freeze","discount","uniform","first")
LABELS = ("nll","brier","accuracy","greedy_symbol","greedy_exact")


def observe(cells,h,j):
    return np.stack([w[t.index(h,j)] for t,w in cells],axis=1)


def mix(mass,prob):
    q = mass[:,:,None]*prob
    p = (q[:,0]+q[:,1])+q[:,2]
    check(p.min()>0 and np.abs(p.sum(axis=1)-1).max()<1e-10,"simplex")
    return p


def prefix(cells,inputs):
    n = len(inputs)
    h = np.zeros(n,dtype=np.int64)
    mass = np.full((n,3),1./3)
    path = np.zeros(n,dtype=np.int64)
    for j,y in enumerate(inputs.T):
        mass = assimilate(mass,observe(cells,h,j),y)
        h = ((h<<5)|y)&MASK
        path = (path<<2)|(mass.argmax(axis=1)+1)
    return h,mass,path


def weights(key,seed):
    if key=="uniform":
        return np.full_like(seed,1./3)
    if key=="first":
        return np.eye(3)[seed.argmax(axis=1)]
    return seed.copy()


def update(key,initial,current,prob,token):
    if key in ("posterior","discount"):
        after = assimilate(current,prob,token)
        if key=="posterior":
            return after
        return 0.5*after+0.5*initial
    return current


def greedy(cells,seed,key):
    h,prior,trace = [v.copy() for v in seed]
    n = len(h)
    alive = np.ones(n,dtype=bool)
    mass = weights(key,prior)
    y = np.full((n,8),EOS,dtype=np.int64)
    history = [mass.copy()]
    valid = []
    for j in range(8):
        valid.append(alive.copy())
        i, = np.nonzero(alive)
        if len(i):
            prob = observe(cells,h[i],j+8)
            token = mix(mass[i],prob).argmax(axis=1)
            y[i,j] = token
            mass[i] = update(key,prior[i],mass[i],prob,token)
            trace[i] = (trace[i]<<2)|(mass[i].argmax(axis=1)+1)
            h[i] = ((h[i]<<5)|token)&MASK
            alive[i] &= token!=EOS
        history.append(mass.copy())
    return y,trace,np.stack(history,axis=1),np.stack(valid,axis=1)


def reference(cells,seed,answer):
    h,prior,_ = seed
    h = h.copy()
    active = {a:weights(a,prior) for a in ARMS}
    total = {a:np.zeros((len(h),3)) for a in ARMS}
    recorded = [prior.copy()]
    rows = np.arange(len(h))
    for j,y in enumerate(answer.T):
        prob = observe(cells,h,j+8)
        for key,mass in active.items():
            p = mix(mass,prob)
            target = p[rows,y]
            total[key][:,0] -= np.log(target)
            total[key][:,1] += (p*p).sum(axis=1)-2*target+1
            total[key][:,2] += p.argmax(axis=1)==y
            active[key] = update(key,prior,mass,prob,y)
        recorded.append(active["posterior"].copy())
        h = ((h<<5)|y)&MASK
    return {key:s/8 for key,s in total.items()},np.stack(recorded,axis=1)


def flow(traj,valid):
    length = valid.sum(axis=1)
    check(np.all(valid==(np.arange(8)[None,:]<length[:,None])) and length.min()>=1,"lengths")
    leader = traj.argmax(axis=2)
    change = ((leader[:,1:]!=leader[:,:-1])&valid).sum(axis=1)
    entropy = -(traj*np.log(traj)).sum(axis=2)
    peak = traj.max(axis=2)
    i = np.arange(len(traj))
    def end(x):
        return float(np.mean(x[i,length]-x[:,0]))
    return dict(steps=int(valid.sum()),switches=int(change.sum()),any_change=int(np.count_nonzero(change)),
                mean_entropy_change=end(entropy),mean_peak_change=end(peak))


def summary(set_idx,observed,generated,valid,scores,decisions):
    index = np.asarray(set_idx)
    pick = index.ravel()
    official = decisions["posterior"][pick]
    result = dict(ids=len(index),rows=len(pick),arms={},
                  true_path=flow(observed[pick],valid[pick]),greedy_path=flow(generated[pick],valid[pick]))
    for key in ARMS:
        selected = scores[key][index]
        delta = selected-scores["posterior"][index]
        gain = delta*np.array([-1,-1,1,1,1])
        result["arms"][key] = dict(means=selected.mean(axis=1).mean(axis=0).tolist(),
                paired_id_change=delta.mean(axis=1).mean(axis=0).tolist(),
                improved=(gain>0).sum(axis=(0,1)).tolist(),declined=(gain<0).sum(axis=(0,1)).tolist(),
                changed_output_rows=int(np.any(decisions[key][pick]!=official,axis=1).sum()))
    return result


def run(image,folder,receipts,panel,previous,destination):
    target = Path(destination)
    target.mkdir()
    check(sha(Path(previous).read_bytes())==TRIAL,"trial")
    record = json.loads(Path(previous).read_bytes())["stages"][-1]
    check(record["size"]==8192,"comparison level")
    labels,texts = load_panel(panel)
    raw = np.frombuffer(b"".join(x[:16] for x in texts),dtype=np.uint8).astype(np.int64).reshape(-1,16)
    started = time.perf_counter_ns()
    trainer = Native(image)
    cells = []
    for n,group in levels(folder,receipts):
        if n!=8192:
            continue
        for lang,events,r in zip(LANG,group,record["trained"],strict=True):
            t = Tree(events)
            w = trainer.solve(encode(t,8))
            check(r["lang"]==lang and sha(w.tobytes())==r["digest"],"trained weights")
            cells.append((t,w))
            print("fit",lang,t.size,flush=True)
    seed = prefix(cells,raw[:,:8])
    observed = raw[:,8:16]
    metrics,real = reference(cells,seed,observed)
    scores,decisions,checks = {},{},{}
    for key in ARMS:
        y,path,dist,valid = greedy(cells,seed,key)
        digest = sha(y.astype("u1").tobytes())
        leaders = sha(path.astype("<u8").tobytes())
        if key=="posterior":
            old = record["passes"][0]
            check(old["result"]==digest and old["leaders"]==leaders,"generator binding")
            history,mask = dist,valid
        decisions[key] = y
        ok = y==observed
        result = np.column_stack([metrics[key],ok.mean(axis=1),ok.all(axis=1)])
        scores[key] = result
        checks[key] = dict(generated=digest,post_update_leaders=leaders,
                           metrics=sha(result.astype("<f8").tobytes()))
        with (target/(key+".bin")).open("xb") as f:
            f.write(result.astype("<f8").tobytes())
        print("arm",key,result.mean(axis=0),flush=True)
    grid = np.arange(len(raw)).reshape(-1,6)
    groups = {"all":summary(grid,real,history,mask,scores,decisions)}
    for col,tag in [(slice(0,3),"trained"),(slice(3,None),"transfer")]:
        for flag,name in ((False,"known"),(True,"held")):
            groups[tag+"_"+name] = summary(grid[labels==flag,col],real,history,mask,scores,decisions)
    store(target/"tree_feedback.json",dict(panel=PANEL,prior=TRIAL,training=IMAGE,
                scope="opened dev diagnostic",metrics=LABELS,checks=checks,groups=groups,
                elapsed_ns=time.perf_counter_ns()-started))


if __name__=="__main__":
    run(*sys.argv[1:])
