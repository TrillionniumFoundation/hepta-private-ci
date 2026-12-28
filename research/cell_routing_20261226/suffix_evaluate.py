"""Score six locked policies. No task label enters inference. Only the oracle sees locale."""
import sys
import time
from pathlib import Path
import json
import numpy as np

from suffix_inputs import check, sha, body, LANG, HELD
from suffix_train import EOS, RADIX
from suffix_merge import arrivals_from, catalog, collect
from suffix_route import Circuit, posterior, advance, withdrawals

NAMES = ("oracle","pool6","pool2","uniform","mixture","frozen")


def dataset(folder):
    root = Path(folder)
    plan = catalog(root/"suffix_inputs.json")
    raw = (root/"evaluation.json").read_bytes()
    check(sha(raw)==plan["test_sha256"],"panel")
    panel = json.loads(raw)
    check(len(panel)==plan["test_rows"]==len(set(v[0] for v in panel)),"distinct requests")
    lang = np.tile(np.arange(len(LANG)),len(panel))
    scenarios = np.repeat([s for i,s,z in panel],len(LANG))
    rows = [bytes.fromhex(text) for i,s,z in panel for text in z]
    check(len(rows)==len(lang) and min(map(len,rows))>=16 and max(map(max,rows))<EOS,"rows")
    labels = np.full((len(rows),1+max(map(len,rows))),-1,dtype=np.int64)
    for r,x in enumerate(rows):
        labels[r,:len(x)] = list(x)
        labels[r,len(x)] = EOS
    return plan,lang,scenarios,labels


def greedy(net,v,prefix,lang):
    # Keep generated histories independent, including the posterior's inputs.
    n = len(prefix)
    h,w = net.start(v,prefix)
    chosen = w.argmax(axis=1)
    history = np.tile(h,(len(NAMES),1))
    out = np.full((len(NAMES),n,8),-1,dtype=np.int64)
    live = np.ones((len(NAMES),n),bool)
    for step in range(8):
        first,middle,last,mean,mix,pick = history
        idx = np.arange(n)
        single = net.predict(v,first,8+step)[idx,lang]
        deep = net.pooled(v,middle,8+step)[0]
        small = net.pooled(v,last,8+step)[1]
        equal = net.predict(v,mean,8+step).mean(axis=1)
        sources = net.predict(v,mix,8+step)
        gate = (sources*w[:,:,None]).sum(axis=1)
        hard = net.predict(v,pick,8+step)[idx,chosen]
        actions = np.stack([single,deep,small,equal,gate,hard]).argmax(axis=2)
        live &= actions!=EOS
        out[:,:,step] = np.where(live,actions,-1)
        history = np.where(live,advance(history,actions),history)
        w = np.where(live[4,:,None],posterior(w,sources,actions[4])[0],w)
    return out,chosen


def measure(net,x,lang):
    v = net.version()
    start = time.perf_counter_ns()
    out,chosen = greedy(net,v,x[:,:8],lang)
    after = time.perf_counter_ns()
    hit = out==x[None,:,8:16]
    h,w = net.start(v,x[:,:8])
    check(np.array_equal(chosen,w.argmax(axis=1)),"prefix choice")
    prior = w.copy()
    loss = np.zeros((len(NAMES),len(h)))
    right = np.zeros_like(loss,dtype=np.int64)
    expert = np.zeros_like(w)
    total = (x[:,8:]>=0).sum(axis=1)
    for j in range(8,x.shape[1]):
        ids, = np.where(x[:,j]>=0)
        y = x[ids,j]
        ii = np.arange(len(ids))
        p = net.predict(v,h[ids],j)
        deep,small = net.pooled(v,h[ids],j)
        gate = (p*w[ids,:,None]).sum(axis=1)
        w[ids],norm = posterior(w[ids],p,y)
        check(np.max(abs(norm-gate[ii,y]))<1e-13,"observed probability")
        expert[ids] -= np.log2(p[ii,:,y])
        for k,a in enumerate((p[ii,lang[ids]],deep,small,p.mean(axis=1),
                              gate,p[ii,chosen[ids]])):
            check(np.max(abs(1-a.sum(axis=1)))<1e-12,"normalization")
            loss[k,ids] -= np.log2(a[ii,y])
            right[k,ids] += a.argmax(axis=1)==y
        h[ids] = advance(h[ids],y)
    end = time.perf_counter_ns()
    weighted = expert-np.log2(prior)
    best = weighted.min(axis=1)
    expected = best-np.log2(np.exp2(best[:,None]-weighted).sum(axis=1))
    err = float(np.abs(expected-loss[4]).max())
    check(err<1e-9 and np.max(loss[4]-best)<1e-9,"cumulative mixture bound")
    debug = dict(rollout_ns=after-start,conditioned_ns=end-after,max_mixture_error_bits=err,
                 completion=sha(out.astype(np.int8).tobytes()))
    return hit,loss,right,total,chosen,debug


def summarize(metrics,lang,scenarios):
    hit,loss,right,total,chosen,debug = metrics
    def view(ix):
        size = int(ix.sum())
        symbols = int(total[ix].sum())
        return dict(rows=size,symbols=symbols,
                    selected=np.bincount(chosen[ix],minlength=len(LANG)).tolist(),
                    by={name:[float(loss[k,ix].sum()/symbols),int(right[k,ix].sum()),
                              int(hit[k,ix].sum()),int(hit[k,ix].all(axis=1).sum())]
                        for k,name in enumerate(NAMES)})
    held = np.isin(scenarios,HELD)
    groups = {l+"-"+s:view((lang==i)&mask) for i,l in enumerate(LANG)
              for s,mask in (("held",held),("seen",~held))}
    detail = {l+"-"+s:view((lang==i)&(scenarios==s)) for i,l in enumerate(LANG)
              for s in sorted(set(scenarios))}
    return dict(debug=debug,groups=groups,all=view(lang>=0)),detail


def qualify(levels):
    last = levels[-1]["groups"]
    flags = {}
    for key,item in last.items():
        a,b = item["by"]["mixture"],item["by"]["pool6"]
        curve = [d["groups"][key]["by"]["mixture"][0] for d in levels]
        flags[key] = dict(loss=a[0]<b[0],positions=a[2]>=b[2],exact=a[3]>=b[3],
                          drops=[x>y for x,y in zip(curve,curve[1:])])
    joint = sum(f["loss"] and f["positions"] and f["exact"] for f in flags.values())
    drops = sum(sum(f["drops"]) for f in flags.values())
    return dict(flags=flags,joint=joint,drops=drops,all_pass=joint==6 and drops==18)


def main(folder,*paths):
    plan,lang,scenarios,x = dataset(folder)
    levels,detail = [],{}
    for n,sources in collect(plan,arrivals_from(paths)):
        net = Circuit(sources)
        data,detail[n] = summarize(measure(net,x,lang),lang,scenarios)
        data["size"] = n
        levels.append(data)
        print(n,data["all"],flush=True)
        del net
    results = dict(evaluation=plan["test_sha256"],levels=levels,qualification=qualify(levels),
                   withdrawals=withdrawals(sources,x[:,:8]),numpy=np.__version__)
    Path("suffix_scores.json").write_bytes(body(results))
    Path("suffix_scenarios.json").write_bytes(body(detail))
    print(results["qualification"],flush=True)


if __name__=="__main__":
    main(*sys.argv[1:])
