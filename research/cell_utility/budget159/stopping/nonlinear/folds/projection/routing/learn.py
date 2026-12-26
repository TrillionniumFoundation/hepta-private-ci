"""Train two local task detectors. Do not run the evaluation until these parameters are fixed."""
from pathlib import Path
import sys
import json
import numpy as np

from gates import accepts,fit,phrases
HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"variation"))
from represent import assignment,context,fingerprint,need,prepare,sha,tick,write
from trial import choose
sys.path.insert(0,str(HERE.parent/"shift"))
from plane import calibration,direction,solve


def calibration_text(net,tokens,training):
    keys,values = [],[]
    for s in phrases(training):
        z = tokens.encode(s)
        a,b = net.forward(z)
        keys.append((a,b))
        extra = tokens.encode(s+"\u200a")
        need(extra==z+[511])
        values.append(tuple(t[-1:] for t in net.forward(extra)))
    def pack(rows):
        return tuple(map(np.vstack,zip(*rows,strict=True)))
    return pack(keys),pack(values)


def malformed(root,net,bits,domain,build):
    path = root/("routing_"+domain+".npz")
    obs,codes = np.unique(bits,axis=0,return_inverse=True)
    if build:
        rows = []
        for row in obs:
            z = context(row,"vocab")
            ids = z[:2]+z[1:]
            rows.append(tuple(x[-1].copy() for x in net.forward(ids)))
        x,h = map(np.stack,zip(*rows,strict=True))
        with path.open("xb") as out:
            np.savez(out,x=x,h=h)
    with np.load(path,allow_pickle=False) as f:
        x,h = f["x"],f["h"]
    need(x.shape==(len(obs),172) and h.shape==(len(obs),64))
    return codes.ravel(),x,h


def train(root,folder,build):
    net,q,a,b,data = prepare(root,folder,False)
    from prefix import WIDTHS
    import tiny_story
    tokens = tiny_story.Tokens(folder/"input")
    ordinary,tail = calibration_text(net,tokens,True)
    baseline = json.loads((HERE.parent/"variation/var_train.json").read_bytes())
    specs = ("gates.py","learn.py","PLAN.md","../variation/var_train.json","../variation/var_features.json")
    doc = dict(inputs={p:sha(HERE/p) for p in specs},plain=fingerprint(ordinary[0]),hair=fingerprint(tail[0]))
    elapsed = {}
    table = {}
    for domain,(p,n,bits,modes,spec) in data.items():
        x,h = modes["vocab"]
        ids = spec["actions"]
        t = tick()
        code,invalid,rest = malformed(root,net,bits,domain,build)
        elapsed[domain] = dict(corrupt=(tick()-t).tolist(),training=[])
        rows = []
        doc[domain] = dict(corrupt=[fingerprint(v) for v in (code,invalid,rest)],parts=[])
        u,_ = solve(net.unembed,ids)
        print(domain,len(invalid),flush=True)
        for k in range(5):
            phase = assignment(n,k)[p.group]
            pos = (phase==0)&(p.source<3)
            dev = (phase==1)&(p.source<3)
            ref = baseline[domain]["parts"][k]["vocab"]["arms"]["direct"]
            fit_rows = (x[pos],h[pos],p.y[pos])
            d,record,_ = choose(fit_rows,(x[dev],h[dev],p.y[dev]),"protected_direct",net.unembed[ids].T,q)
            need(all(ref[key]==v for key,v in record.items()))
            vector = direction(x[pos],q)
            scale = calibration(h[pos]+x[pos]@d,net.unembed,ids,u,x[pos]@vector)
            w = d+scale["multiplier"]*np.outer(vector,u)
            need(fingerprint(w)==ref["final"])
            t = tick()
            plain = fit(x[pos],ordinary[0])
            middle = tick()
            unique = np.unique(code[pos])
            hard = fit(x[pos],ordinary[0],(tail[0],invalid[unique]))
            elapsed[domain]["training"].append([(middle-t).tolist(),(tick()-middle).tolist()])
            doc[domain]["parts"].append(dict(train=int(pos.sum()),mutants=len(unique),
                weights=[fingerprint(v) for v in (w,plain,hard)],fold=k))
            rows.append((phase==2,w,plain,hard))
        table[domain] = (p,bits,ids,x,h,code,invalid,rest,rows)
    return doc,elapsed,table,net,tokens,WIDTHS,(a,b)


if __name__=="__main__":
    root,folder = map(lambda s:Path(s).resolve(),sys.argv[1:])
    doc,elapsed,*_ = train(root,folder,True)
    write(root/"routes.json",doc)
    write(root/"routes_time.json",elapsed)
