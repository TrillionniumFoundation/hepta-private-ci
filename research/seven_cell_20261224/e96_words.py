"""Independent read-only diagnostic of 24 stored-word displacements, without a model call."""
from fractions import Fraction as F
import gzip
import io
import json
import math
from pathlib import Path
import struct
import sys

from e96_witness import HERE,SEEDS,G,ratio
from room_data import check,digest,encode


def raw(xs):
    return b"".join(struct.pack("<d",v) for v in xs)


def baseline(root):
    pins=json.loads((root/"numeric_word_execution_v1/INPUT_PLAN.json").read_bytes())
    cases=[]
    for s in SEEDS:
        buf=(root/f"mixed96_saved_actual_v1/{s}/ORIGINAL_WORDS.json").read_bytes()
        p=pins["pins"][f"{s}/original_words"]
        check((p["bytes"],p["sha256"])==(len(buf),digest(buf)),"bias source")
        d=json.loads(buf)
        check(d["seed"]==s and d["original_checkpoint_pin"]==pins["original_checkpoint_pins"][str(s)],
              "checkpoint binding")
        for key,n in (("old",64),("new",32)):
            v=list(map(float.fromhex,d[key+"_bias_hex"]))
            check(len(v)==n and all(math.isfinite(x) for x in v) and
                  d[key+"_role"]==dict(dtype="torch.float64",shape=[n],sha256=digest(raw(v))),
                  "bias identity")
        cases.append(dict(seed=s,original=p["sha256"],checkpoint=d["original_checkpoint_pin"],
                          bias=d["old_bias_hex"]+d["new_bias_hex"]))
    return cases


def step(x,z,r):
    center=F(x)
    y=center+r*z
    stored=x if not z else float(y)
    for q in (math.nextafter(stored,-math.inf),math.nextafter(stored,math.inf)):
        a,b=abs(F(stored)-y),abs(F(q)-y)
        check(a<b or (a==b and not (raw([stored])[0]&1)),"nearest-even word")
    moved=abs(F(stored)-center)>r
    if moved:
        stored=math.nextafter(stored,x)
    diff=F(stored)-center
    check(abs(diff)<=r and abs(diff-r*z)<=(abs(center)+r)/2**52+F(1,2**1074),
          "outward rounding envelope")
    return stored,diff,moved


def prepare(model,source,proof):
    check(model["seed"]==source["seed"]==proof["seed"] and source["products"]==proof["products"],
          "same seed")
    x=list(map(float.fromhex,model["bias"]))
    z=[F(a,b) for a,b in source["point"]]
    cap=max(abs(F(t)) for t in x)
    check(len(x)==96 and cap<=1,"baseline envelope")
    result=[]
    for k in range(8):
        r=F(1,2**(4+k))
        triples=[step(a,b,r) for a,b in zip(x,z,strict=True)]
        words,delta,adjusted=map(list,zip(*triples,strict=True))
        envelope=(cap+r)/2**52+F(1,2**1074)
        error=max(abs(b-r*a) for a,b in zip(z,delta,strict=True))
        check(error<=envelope and all(v["slack"]*r>envelope*v["norm"]
              for v in proof["worst"].values()),"uniform storage test")
        result.append((dict(k=k,words=digest(raw(words)),inward=sum(adjusted),
                            changed=sum(bool(a) for a in delta),max_error=float(error),
                            upper_error=float(envelope),max_bias=float(cap)),
                       [(a.numerator,a.denominator) for a in delta]))
    return result


def scan(root,model,source,proof):
    cases=prepare(model,source,proof)
    path=root/str(model["seed"])/"VERTEX_ROWS.jsonl.gz"
    buf=path.read_bytes()
    check(source["data"]==dict(bytes=len(buf),sha256=digest(buf)),"identical input")
    costs=[[] for _ in cases]
    groups=[[None]*4 for _ in cases]
    with gzip.open(io.BytesIO(buf)) as f:
        for i in range(2049):
            row=json.loads(next(f))
            check(row["seed"]==model["seed"] and row["row_number"]==i,"same row order")
            c=[ratio(x) for x in row["coefficients"]]
            for j,(summary,delta) in enumerate(cases):
                low=high=0
                for (a,b),(t,u) in zip(c,delta,strict=True):
                    d,r=divmod((a*t)<<160,b*u)
                    low+=d
                    high+=d+int(r!=0)
                if i==0:
                    p=sum(F(a*t,b*u) for (a,b),(t,u) in zip(c,delta,strict=True))
                    check(0<low<=p*G<=high,"positive exact uniform prediction")
                    summary.update(objective=float(p),threshold=float(p/4),
                                   numerator=hex(p.numerator),denominator=hex(p.denominator))
                else:
                    m=(i-1)//512
                    slack=-high if m<3 else low
                    check(slack>0,"stored displacement sign")
                    if groups[j][m] is None or slack<groups[j][m][0]:
                        groups[j][m]=[slack,i]
                costs[j].append([low,high])
        check(next(f,None) is None and digest(path.read_bytes())==digest(buf),"complete original")
    return dict(seed=model["seed"],rows=8*2048,slots=[
        dict(**summary,worst=groups[j],intervals=digest(encode(costs[j])))
        for j,(summary,_) in enumerate(cases)])


def data():
    return zip(json.loads((HERE/"e96_baselines.json").read_bytes()),
               json.loads((HERE/"e96_inputs.json").read_bytes())["seeds"],
               json.loads((HERE/"e96_output.json").read_bytes()),strict=True)


if __name__=="__main__":
    if sys.argv[1]=="baseline":
        result=baseline(Path(sys.argv[2]))
    else:
        result=[scan(Path(sys.argv[1]),*r) for r in data()]
    sys.stdout.buffer.write(encode(result))
