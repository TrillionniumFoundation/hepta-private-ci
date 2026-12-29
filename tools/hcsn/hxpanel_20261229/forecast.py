"""Freeze every reachable forecast before reading the evaluation set."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import sys
import tempfile
import numpy as np
from .native import U, Native
from .policy import Features, predict
from .encode import SIZES
from ..forward_panel_20261229.judge import read, BOUND
from ..forward_panel_20261229.commit import Q, windows, project, token, clip, require

FROZEN = "1545bbdd521bfd538a914b56ce8f5ee64a4fd856"
ARMS = ((True,True),(True,False),(False,True),(False,False))
NAMES = ("nested","inner","outer","fixed","last","prior","transition","theta","hx","recent",
         "parent","earlier","controller","readonly","half","one")


def sha(b):
    return sha256(b).hexdigest()


def cache(d,size,keys):
    with np.load(d/(size+".npz"),allow_pickle=False) as a:
        h,w = a["h"],a["w"]
        require(np.array_equal(a["keys"],keys) and h.shape==(len(keys),w.size),"cache order")
        meta = json.loads(str(a["manifest"]))
        require(meta["size"]==size and meta["identity"]==meta["receipt"]["full_forward_sha256"],"cache identity")
        return h,w,dict(batch=meta["batch"],model=meta["identity"],width=w.size,hidden=sha(h.tobytes()),
                        parent=sha(w.tobytes()))


def build(root,hidden,rows,out):
    original = read()
    keys = windows(original["panel"])
    fx = Features(root)
    matrices,identities={},{}
    for size in SIZES:
        h,w,meta = cache(hidden,size,keys)
        matrices[size]=(h,w)
        identities[size]=meta
    forecasts={}
    changed=Counter()
    rho=[]
    with tempfile.TemporaryDirectory() as tmp:
        native = Native(tmp)
        for i,y in enumerate(keys):
            x = fx.all(y)
            arms = [predict(native,x,y,*args) for args in ARMS]
            require(arms[2]["estimate"]==arms[3]["estimate"],"outer negative")
            installed=[]
            scales=[]
            for size in SIZES:
                h,w = matrices[size]
                v=h[i]
                scores=[]
                for j,a in enumerate(arms):
                    row=native.write(w,a["estimate"])
                    digest=sha(row.tobytes())
                    d=rows/size
                    d.mkdir(parents=True,exist_ok=True)
                    p=d/(digest+".f32")
                    if not p.exists():
                        p.write_bytes(row.tobytes())
                    buf=p.read_bytes()
                    require(sha(buf)==digest,"physical weight")
                    q=project(np.frombuffer(buf,dtype="<f4"),v)
                    scores.append(q)
                    installed.append(digest)
                base=project(np.r_[w,np.float32(.5)],v)
                require(scores[2]==scores[3],"outer projection")
                scales.append([base,*scores])
                changed[size]+=int(scores[0]!=scores[1])
            p=arms[0]["estimate"]
            base,*s=scales[0]
            prior=original["forecasts"][token(y)]
            require(prior[1]==base,"unchanged parent")
            blend=clip(base/(16*Q)+15*p/(16*U))
            ps=([clip(q/Q) for q in s]+[v/U for v in x[-1]]+
                [clip(base/Q),prior[5][0],p/U,blend,clip(scales[1][1]/Q),clip(scales[2][1]/Q)])
            require(len(ps)==len(NAMES) and all(0<=v<=1 for v in ps),"arity")
            rho.append(abs(ps[0]-blend))
            forecasts[token(y)] = [ps,scales,[a["estimate"] for a in arms],
                    arms[0]["inner"],arms[0]["outer"],sha(bytes.fromhex("".join(installed)))]
        program = native.report
    sources = {p.name:sha(p.read_bytes()) for p in (Path(__file__).with_name(k)
            for k in ("forecast.py","policy.py","native.py","adapt.hepta","encode.py"))}
    header=dict(protocol=FROZEN,context=BOUND,upstream=fx.commit,source=sources,methods=NAMES,models=identities,
                hia=program,theta_modes=fx.memory.size,outer_changed=changed,
                max_readonly_difference=max(rho),scales=SIZES,per_size=["parent",*NAMES[:4]],
                fields=["probability","q24","q20","inner_weights","outer_weights","installed_digest"],
                files={s:len(list((rows/s).glob("*.f32"))) for s in SIZES})
    out.write_text(json.dumps(dict(**header,forecasts=forecasts),allow_nan=False,separators=(",",":"))+"\n")
    print(len(forecasts),len(out.read_bytes()),sha(out.read_bytes()),changed,max(rho),header["files"])


if __name__=="__main__":
    build(*[Path(x).resolve() for x in sys.argv[1:]])
