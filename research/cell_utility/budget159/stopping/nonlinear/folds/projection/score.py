"""Only compare evaluation predictions after every development selection replays."""
from pathlib import Path
import json
import sys
import numpy as np

from trial import HERE, METHODS, assignment, encode, need, predict, sha, study, write

PAIRS = (("protected_direct","protected_bp"),("direct","bp"),("protected_direct","direct"),
         ("protected_direct","head"),("protected_direct","raw"))


def comparison(left,right):
    return [int(np.sum(left & ~right)),int(np.sum(right & ~left))]


def summary(obs,index):
    g,s,t,y = obs
    groups = np.unique(np.column_stack((g,s,t)),axis=0,return_inverse=True)[1].ravel()
    need(len(y)>0 and np.bincount(groups).sum()==len(y))
    def perfect(flags):
        return np.bincount(groups,weights=~flags)==0
    sizes = np.bincount(g)
    actions,traces = {},{}
    per_arm = {}
    for name,(p,f) in index.items():
        a = actions[name] = p==y
        z = traces[name] = perfect(a)
        per_arm[name] = dict(actions=int(a.sum()),exact=int(z.sum()),
            native=None if f is None else int(np.sum(f)),
            native_exact=None if f is None else int(np.sum(perfect(f))))
        if f is not None:
            need(np.all(~f|a))
    pairs = {}
    for left,right in PAIRS:
        l,r = actions[left],actions[right]
        deltas = np.bincount(g,weights=l.astype(int)-r.astype(int)).astype(int)
        pairs[left+"-"+right] = dict(actions=comparison(l,r),
            exact=comparison(traces[left],traces[right]),
            task_deltas=deltas[sizes>0].tolist())
    return dict(actions=len(y),trials=len(np.unique(groups)),tasks=int(np.sum(sizes>0)),
                methods=per_arm,paired=pairs)


def tested(domain,raw,n,ids,states,model):
    p = raw.subset(raw.success)
    x,h,inputs = encode(model,p)
    vectors = model.unembed[ids].T
    table = {}
    use = np.zeros(len(p.y),int)
    for k,params in enumerate(states):
        mask = assignment(n,k)[p.group]==2
        use[mask] += 1
        for name,d in params.items():
            if k==0:
                table[name] = (np.full(len(use),-1),None if name=="head" else np.zeros(len(use),bool))
            restricted,native = table[name]
            predicted = predict(name,x[mask],h[mask],vectors,d)
            restricted[mask] = predicted
            if name!="head":
                logits = model.logits(h[mask]+x[mask]@d)
                need(np.array_equal(logits[:,ids].argmax(axis=1),predicted))
                native[mask] = (logits.argmax(axis=1)==np.array(ids)[p.y[mask]])
    need(np.all(use==1) and all(np.all(z[0]>=0) for z in table.values()))
    def report(mask):
        return summary((p.group[mask],p.source[mask],p.trial[mask],p.y[mask]),
            {name:(z[mask],None if u is None else u[mask]) for name,(z,u) in table.items()})
    all_rows = report(use==1)
    need((all_rows["trials"],all_rows["actions"])==dict(airline=(431,4421),retail=(1324,16611))[domain])
    sources = [report(p.source==s) for s in range(4)]
    for name in METHODS:
        for field in ("actions","exact","native","native_exact"):
            actual = all_rows["methods"][name][field]
            if actual is not None:
                need(sum(q["methods"][name][field] for q in sources)==actual)
    return dict(inputs=inputs,all=all_rows,sources=sources,
                folds=[report(assignment(n,k)[p.group]==2) for k in range(5)])


def main(root,folder):
    settings,timing,table,model = study(root,folder)
    need(settings==json.loads((HERE/"projection.json").read_bytes()))
    out = dict(choices=sha(HERE/"projection.json"),scorer=sha(HERE/"score.py"))
    for domain,args in table.items():
        print(domain,"begin evaluation",flush=True)
        out[domain] = tested(domain,*args,model)
    write(root/"projection_eval.json",out)
    write(root/"projection_repeat.json",timing)


if __name__=="__main__":
    main(*[Path(p).resolve() for p in sys.argv[1:]])
