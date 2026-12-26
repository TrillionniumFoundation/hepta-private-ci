"""Keep exactly the same available bits. The two encodings differ only by token IDs."""
import json
from pathlib import Path
import sys
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from trial import (assignment, fingerprint, load_data, need, null_basis,
                   pretrained, sha, tick, verified, write)

MODES = ("bytes","vocab")


def context(row,mode):
    need(mode in MODES and len(row)<251 and np.all((row==0)|(row==1)))
    offset,stop = (3,258) if mode=="bytes" else (259,511)
    return [1,*(offset+np.flatnonzero(row)).tolist(),stop]


def prepare(root,folder,build):
    verified(root)
    from prefix import BASE,DOMAINS
    spec = json.loads((HERE.parent/"projection.json").read_bytes())
    need(all(sha(HERE.parent/name)==v for name,v in spec["inputs"].items()))
    model,tokens,a,b = pretrained(folder)
    q = null_basis(a[:64])
    need(fingerprint(q)==spec["basis"])
    source = dict(program=sha(HERE/"represent.py"),baseline=sha(HERE.parent/"projection.json"))
    table,clock = {},{}
    for dom in DOMAINS:
        data,n,_ = load_data(root,dom)
        p = data.subset(data.success)
        observation = p.x[:,1:BASE]
        unique,inverse = np.unique(observation,axis=0,return_inverse=True)
        reverse = inverse.ravel()
        modes = {}
        for mode in MODES:
            key = dom+"_"+mode
            start = tick()
            path = root/("var_"+key+".npz")
            if build:
                x,h = zip(*(tuple(v[-1].copy() for v in model.forward(context(row,mode)))
                            for row in unique),strict=True)
                with path.open("xb") as f:
                    np.savez(f,keys=np.stack(x),states=np.stack(h))
            with np.load(path,allow_pickle=False) as z:
                x,h = z["keys"],z["states"]
            need(x.shape==(len(unique),172) and h.shape==(len(unique),64))
            source[key] = dict(rows=len(p.y),distinct=len(unique),positions=sum(map(sum,unique.tolist()))+2*len(unique),
                               observations=fingerprint(observation),keys=fingerprint(x),states=fingerprint(h))
            clock[key] = (tick()-start).tolist()
            modes[mode] = (x[reverse],h[reverse])
            for i in np.linspace(0,len(unique)-1,7,dtype=int):
                k,r = model.forward(context(unique[i],mode))
                need(np.array_equal(k[-1],x[i]) and np.array_equal(r[-1],h[i]))
            print(key,len(unique),flush=True)
        table[dom] = (p,n,observation,modes,spec[dom])
    if build:
        write(root/"var_features.json",source)
        write(root/"var_features_time.json",clock)
    else:
        need(source==json.loads((HERE/"var_features.json").read_bytes()))
    return model,q,a,b,table


if __name__=="__main__":
    prepare(*[Path(s).resolve() for s in sys.argv[1:]],True)
