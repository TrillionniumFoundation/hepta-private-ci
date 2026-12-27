"""Bind returned columns to the recorded messages and recompute the decisions."""
import sys
import json
from pathlib import Path
import numpy as np
from .mass_inputs import need,data,code
from .mass_factor import dispatch
from .mass_mesh import enc,dec,tag
from .mass_mesh_prepare import prepare
from .mass_mesh_check import bundle,static
from .mass_cell import q,Q
from .mass_clock import unit
from .mass_score import HERE,decision


def local(root):
    send = [dispatch(dict(stage="send",index=i,training=enc(b))) for i,b in enumerate(prepare(root))]
    req = dict(stage="train",panel=bundle(root),packets=[r["packet"] for r in send])
    return dict(send=send,train=[dispatch(dict(req,index=j)) for j in range(4)])


def unpack(key,rows,locked):
    need(len(rows)==4,"peer count")
    weights = []
    for i,s in enumerate(rows):
        d = s[key]
        prev = locked[key]["peers"][i]
        need(i==s["index"] and all(d[k]==prev[k] for k in ("index","mask","key","weights")),
             "membership")
        w = np.frombuffer(dec(d["words"]),dtype="<i4").reshape(15,64).astype("<i8")
        need(tag(w.tobytes())==d["weights"] and np.max(np.abs(w))<=8*Q,"weights")
        weights.append(w)
    return np.vstack(weights)


def inspect(root,out):
    locked = json.loads((HERE/"mass_mesh.json").read_bytes())
    docs = prepare(root)
    send,train = out["send"],out["train"]
    need(len(send)==4,"senders")
    sizes = []
    for j,b in enumerate(docs):
        row = send[j]
        need(j==row["index"] and
             dispatch(dict(stage="send",index=j,training=enc(b)))["packet"]==row["packet"],"packet")
        sizes.append(len(dec(row["packet"])))
    x,*_ = data(root,True)
    z = q(unit(x))
    report = dict(messages=sizes,panel=len(dec(bundle(root))),send_cpu=[v["cost"] for v in send],
                  expansion=[v["expand"] for v in train])
    for key in ("full","less"):
        w = unpack(key,train,locked)
        need(int(np.abs(z).max())*int(np.abs(w).max())*64<2**63,"range")
        u = z@w.T
        scores = np.sign(u)*(np.abs(u)//Q)
        ref = locked[key]
        need(tag(scores.tobytes())==ref["scores"] and decision(scores.argmax(1))==ref["actions"],"panel")
        cost = []
        for j,v in enumerate(ref["peers"]):
            need(tag(scores[:,j*15:j*15+15].tobytes())==v["scores"],"group")
            cost.append(train[j][key]["cost"])
        report[key] = dict(cost=cost,columns=tag(w.tobytes()),scores=ref["scores"],actions=ref["actions"],
                           return_bytes=w.size*4)
    stale = train[:]
    stale[1] = dict(stale[1],less=train[1]["full"])
    try:
        unpack("less",stale,locked)
    except ValueError as e:
        need(str(e)=="membership","rejection")
    else:
        raise ValueError("accepted mixed rows")
    return report


def stable(v):
    return static({k:t for k,t in v.items() if k not in ("send_cpu","expansion")})


if __name__=="__main__":
    if len(sys.argv)==3:
        print(code(inspect(sys.argv[1],json.loads(Path(sys.argv[2]).read_bytes()))))
    else:
        r = stable(inspect(sys.argv[1],local(sys.argv[1])))
        need(r==stable(json.loads((HERE/"mass_factor.json").read_bytes())),"local replay")
        print(code(r))
