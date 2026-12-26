"""Recognize a checked family of six-round residual policies. No training graph input."""
import json
import numpy as np


def check(ok, what):
    if not ok:
        raise ValueError(what)


def parse(config, weights):
    cfg = json.loads(config.read_bytes())
    width = cfg["d_model"]
    check(type(width) is int and 25<=width<=146, "width")
    blueprint = dict(d_model=width,fields=list("abcdef"),position_field=False,readout="last",
                     layers=[[]],mask="none",max_new=1,max_tokens=1,out_token=None,end_id=None,
                     loops=dict(n="input",const=6,lin=0,div=1,log2=0),io={})
    check(json.dumps(cfg,sort_keys=True)==json.dumps(blueprint,sort_keys=True), "network contract")
    n = width-18
    hidden = 3*(n-1)
    shapes = {"emb."+f:(4,width) for f in cfg["fields"]}
    shapes.update({"L0.W1":(width,hidden),"L0.b1":(hidden,),"L0.W2":(hidden,width),
                   "L0.b2":(width,),"out.W":(width,7),"out.b":(7,)})
    result = {}
    with np.load(weights,allow_pickle=False) as z:
        check(sorted(z.files)==sorted(k+"."+a for k in shapes for a in ("idx","shape","val")),
              "array names")
        for key, dims in shapes.items():
            stored, idx, v = (z[key+"."+a] for a in ("shape","idx","val"))
            check(stored.dtype==idx.dtype==np.dtype("<i4") and v.dtype==np.dtype("<f8")
                  and stored.shape==(len(dims),) and tuple(stored)==dims
                  and idx.ndim==v.ndim==1 and idx.shape==v.shape and np.isin(v,(-1,1)).all()
                  and np.all((idx>=0)&(idx<np.prod(dims))) and np.all(idx[:-1]<idx[1:]),
                  "canonical sparse arrays")
            a = np.zeros(dims,dtype=np.int8)
            a.flat[idx] = v
            result[key] = a
    return reconstruct(n,result)


def reconstruct(n, w):
    f = w["out.W"]
    check(not f[n:].any() and not w["out.b"].any() and (f>=0).all() and
          (f[:n].sum(axis=1)==1).all() and f[0,6]==1 and not f[1:n,6].any(), "linear readout")
    action = f[:n].argmax(axis=1).tolist()
    for i,k in enumerate("abcdef"):
        expected = np.zeros((4,n+18),dtype=np.int8)
        expected[1:,n+3*i:n+3*i+3] = np.eye(3)
        if i==0:
            expected[:,n-1] = 1
        check(np.array_equal(expected,w["emb."+k]), "embedding")
    check((w["L0.b1"]==-1).all() and not w["L0.b2"].any(), "bias")
    successors = [[None]*3 for _ in range(n)]
    for x,y in zip(w["L0.W1"].T,w["L0.W2"],strict=True):
        current, feature = np.flatnonzero(x[:n]), np.flatnonzero(x[n:])
        plus, minus = np.flatnonzero(y==1),np.flatnonzero(y==-1)
        check(len(current)==len(feature)==len(plus)==len(minus)==1 and
              (x>=0).all() and not y[n:].any(),"single gate")
        j = int(current[0])
        a,s = divmod(int(feature[0]),3)
        check(action[j]==a and minus[0]==j and plus[0]<j and successors[j][s] is None,
              "directed transition")
        successors[j][s] = int(plus[0])
    check(all(k is not None for row in successors[1:] for k in row), "missing branch")
    seen = set()
    def visit(j,used,found):
        seen.add(j)
        if j==0:
            check(found or len(used)==6, "early no-answer")
            return
        a = action[j]
        check(a not in used, "repeated query")
        for s,child in enumerate(successors[j]):
            visit(child,used|{a},found or s!=0)
    visit(n-1,set(),False)
    check(len(seen)==n, "unreachable state")
    return [(6,)]+[(action[j],*successors[j]) for j in range(1,n)]


def choose(nodes,obs):
    j = len(nodes)-1
    while j:
        a = nodes[j][0]
        if not obs[a]:
            return a
        j = nodes[j][obs[a]]
    return 6
