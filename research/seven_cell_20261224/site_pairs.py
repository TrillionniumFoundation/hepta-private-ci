"""Transfer the paid observation study and separate support and pooling effects."""
from collections import Counter
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import json
from pathlib import Path
import subprocess
import sys

from room_data import check, digest, encode, Q
from room_fit import X, Z, fit, native, rounded
from room_forecast import ARMS, evaluate
from site_data import HERE, read, write

FEE = Q//32
LIMIT = 16
EXTRA = ("force","pool","combined","pooled_first")
ALL = (*ARMS,*EXTRA)


def inputs(path):
    data = read(path)
    key = path.parent.name+"/"+path.name
    check(digest(path.read_bytes())==read(HERE/"site_views.json")["pins"][key],"input identity")
    return data


def build(rows,libs):
    counts = Counter(tuple(a+b) for a,b in zip(rows[::2],rows[1::2],strict=True))
    table = {k:1+256*counts[k] for k in product(X,Z,Z,X,Z,Z)}
    check(len(rows)==6528 and sum(counts.values())==3264,"pairs")
    base = fit(table,libs)
    p = native(libs,"room_risk",2)
    support = {}
    for x,z in product(X,Z):
        support[f"{x}{z}"] = sum(v for k,v in counts.items() if k[:2]==(x,z))
    force = [x for x in X if min(support[f"{x}{z}"] for z in Z)<LIMIT]
    # Two first-step marginals, 16 second-step marginals, all from the same prior.
    pool = {}
    for z in Z:
        for b in (None,*X):
            group = [(k[2 if b is None else 5],n) for k,n in table.items()
                     if k[1]==z and (b is None or k[3]==b)]
            n,s = sum(v for _,v in group),sum(y*v for y,v in group)
            word = p(n,s)
            check(word==(rounded(F(s*(n-s),n))<<23)|rounded(F(s,n)),"pool parity")
            pool[str(z)+("" if b is None else str(b))] = word&((1<<23)-1)
    return dict(base=base,support=support,forced=force,pool=pool,pool_calls=len(pool),
                table=digest(encode(sorted(table.items()))),
                counts=[[list(k),v] for k,v in sorted(counts.items())],price=FEE,
                protocol=digest((HERE/"SITE_PROTOCOL.md").read_bytes()))


def select(model,name):
    t = deepcopy(model["base"])
    if name in ("force","combined"):
        for x in model["forced"]:
            for kind in ("m","f"):
                t["rules"][str(FEE)][kind+str(x)] = 1
    if name in ("pool","combined","pooled_first"):
        for x,z in product(X,Z):
            if model["support"][f"{x}{z}"]>=LIMIT:
                continue
            t["probs"][f"b{x}{z}"] = model["pool"][str(z)]
            for b in X:
                t["probs"][f"e{x}{z}{b}"] = model["pool"][f"{z}{b}"]
    return t,("first" if name=="pooled_first" else "two" if name in EXTRA else name)


def run(rows,model):
    out = {}
    for name in ALL:
        t,arm = select(model,name)
        out[name] = evaluate(rows,t,FEE,arm)
    for a,b in (("force","combined"),("two","pool"),("first","pooled_first"),("two","forget")):
        check([r[1:3] for r in out[a]]==[r[1:3] for r in out[b]],"matched timing")
    return out


def freeze(path,model_file,folder):
    model = read(model_file)
    check(model["protocol"]==digest((HERE/"SITE_PROTOCOL.md").read_bytes()),"design")
    rows = inputs(path)
    check(len(rows)==3601,"feature count")
    split = 1800
    f = run(rows,model)
    before = run(rows[:split],model)
    cold = json.loads(subprocess.check_output(
        [sys.executable,"-B",Path(__file__).resolve(),"tail",path,model_file,str(split)]))
    files = {k:digest((HERE/k).read_bytes()) for k in
             ("site_data.py","room_data.py","site_pairs.py","site_score_pairs.py","room_fit.py",
              "room_build.json","room_forecast.py","room_score.py","site_views.json")}
    receipt = dict(policy=digest(model_file.read_bytes()),features=digest(path.read_bytes()),
                   stream={},split=split,sources=files)
    folder.mkdir(exist_ok=False)
    for a in ALL:
        raw = encode(f[a])
        check(raw==encode(before[a]+cold[a]),"cold")
        (folder/(a+".json")).write_bytes(raw)
        receipt["stream"][a] = dict(digest=digest(raw),reads=sum(q[1] for q in f[a]))
    return receipt


if __name__=="__main__":
    op = sys.argv[1]
    path = Path(sys.argv[2])
    if op=="train":
        sys.stdout.buffer.write(encode(build(inputs(path),sys.argv[3])))
    elif op=="tail":
        sys.stdout.buffer.write(encode(run(inputs(path)[int(sys.argv[4]):],read(sys.argv[3]))))
    elif op=="predict":
        print(json.dumps(freeze(path,Path(sys.argv[3]),Path(sys.argv[4])),sort_keys=True,indent=2))
    else:
        raise ValueError("mode")
