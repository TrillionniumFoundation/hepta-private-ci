"""Compile three learned contingent graphs to stock LoopedWSP network files."""
from hashlib import sha256
from importlib.util import spec_from_file_location, module_from_spec
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
RUN = "60e7d08c0af32049b94c259d2c6ca1ee1986b5edefe8f9ba044756812b61c3af"
GRAPHS = "87794eb52e50e4d5b3317fb695c8939107f1dffe971999531a677feefbe6da68"
KINDS = ("field", "message")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def checked(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, "pinned file")
    return raw


def executor(path, directory):
    checked(path,RUN)
    spec = spec_from_file_location("stock_wsp",path)
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.NETS = str(directory)
    return mod


def graphs():
    models = json.loads(checked(HERE/"pool_graphs.json",GRAPHS))["graphs"]
    return {name.removesuffix("_risk"):g for name,g in models.items() if name.endswith("_risk")}


def encode(data):
    return (json.dumps(data,sort_keys=True,separators=(",",":"))+"\n").encode()


def pack(messages, radix):
    require(len(messages)==6 and all(type(i) is int and 0<=i<6 and
            type(s) is int and 0<=s<radix for i,s in messages)
            and len({i for i,s in messages})==6, "six distinct observations")
    return [[i*radix+s] for i,s in messages]+[[6*radix],[6*radix+1]]


def tokens(obs, radix, kind):
    if kind == "message":
        return pack(list(enumerate(obs)),radix)
    require(kind=="field" and len(obs)==6 and all(
            type(s) is int and 0<=s<radix for s in obs),"field")
    return [list(obs)]


def shape(g):
    z = 2 if g["cut"] is None else 3
    nodes = g["nodes"]
    require(g["cut"] in (None,200) and nodes[0]==[6] and g["root"]==len(nodes)-1, "graph")
    def visit(j,seen,found):
        if j==0:
            require(found or len(seen)==6, "illegal stop")
            return
        row = nodes[j]
        require(len(row)==1+z and 0<=row[0]<6 and row[0] not in seen
                and all(0<=i<j for i in row[1:]), "graph step")
        for symbol,target in enumerate(row[1:],1):
            visit(target,seen|{row[0]},found or symbol>=2)
    visit(g["root"],set(),False)
    return z


def plain(g, obs):
    j = g["root"]
    while j:
        action = g["nodes"][j][0]
        s = obs[action]
        if not s:
            return action
        j = g["nodes"][j][s]
    return 6


def design(g, kind):
    require(kind in KINDS,"representation")
    z = shape(g)
    r = z+1
    message = kind == "message"
    n = len(g["nodes"])
    slots = 6*z
    width = n+slots+slots*message
    hidden = (n-1)*z+slots*message
    zeros = lambda *dims: np.zeros(dims,dtype="<f8")
    def slot(i,s):
        return z*i+s-1
    cfg = dict(d_model=width, layers=[[[1,slots]] if message else []], readout="last",
               fields=["mail"] if message else list("abcdef"), position_field=False, mask="none",
               loops=dict(n="input",const=6,lin=0,div=1,log2=0),end_id=None,max_new=1,
               max_tokens=8 if message else 1, out_token=None,io={})
    w = {}
    if message:
        e = zeros(6*r+2,width)
        for i in range(6):
            for s in range(1,r):
                e[i*r+s,n+slots+slot(i,s)] = 1.
        e[-1,g["root"]] = 1.
        w["emb.mail"] = e
        v,o = zeros(width,slots), zeros(slots,width)
        for i in range(slots):
            v[n+slots+i,i] = 1.
            o[i,n+i] = 8.
        w.update({"L0.Wq":zeros(width,1),"L0.Wk":zeros(width,1),"L0.Wv":v,"L0.Wo":o})
    else:
        for i,key in enumerate(cfg["fields"]):
            e = zeros(r,width)
            for s in range(1,r):
                e[s,n+slot(i,s)] = 1.
            if not i:
                e[:,g["root"]] = 1.
            w["emb."+key] = e
    win,b,wout = zeros(width,hidden), zeros(hidden), zeros(hidden,width)
    final = zeros(width,7)
    for j, row in enumerate(g["nodes"]):
        final[j,row[0]] = 1.
        for s,target in enumerate(row[1:],1):
            k = (j-1)*z+s-1
            win[j,k] = win[n+slot(row[0],s),k] = 1.
            b[k] = -1.
            wout[k,j],wout[k,target] = -1.,1.
    if message:
        for i in range(slots):
            k = (n-1)*z+i
            win[n+i,k], wout[k,n+i] = 1.,-1.
    w.update({"L0.W1":win,"L0.b1":b,"L0.W2":wout,"L0.b2":zeros(width),
              "out.W":final,"out.b":zeros(7)})
    return cfg,w


def save(folder,name,cfg,w):
    arrays = {}
    word_hash = sha256()
    for k, a in sorted(w.items()):
        idx = np.flatnonzero(a).astype("<i4")
        arrays[k+".idx"] = idx
        arrays[k+".val"] = a.ravel()[idx]
        arrays[k+".shape"] = np.asarray(a.shape,dtype="<i4")
        word_hash.update(encode([k,list(a.shape)]))
        word_hash.update(a.tobytes())
    path = folder/(name+".npz")
    cfgpath = folder/(name+".json")
    with cfgpath.open("xb") as target:
        target.write(encode(cfg))
    with path.open("xb") as target:
        np.savez_compressed(target,**arrays)
    return dict(words=word_hash.hexdigest(),config=sha256(encode(cfg)).hexdigest(),
                nnz=sum(int(np.count_nonzero(v)) for v in w.values()),
                dense=sum(v.size for v in w.values()),width=cfg["d_model"],hidden=len(w["L0.b1"]),
                bytes=path.stat().st_size+cfgpath.stat().st_size)
