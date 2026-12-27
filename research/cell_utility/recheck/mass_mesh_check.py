"""Check captured wire replies against independent matrix calculations and pinned native scores."""
import json
import sys
from pathlib import Path
import numpy as np
from .mass_inputs import D,T,data,admit,code,need,checked
from .mass_cell import Q,q,reference
from .mass_clock import unit
from .mass_mesh import dec,enc,contribution,merge,main,CONTRACT,tag
from .mass_mesh_prepare import prepare
from .mass_score import HERE,decision


def bundle(root):
    sizes = checked(root,"m")["streams"]["features"]["stored_bytes"]
    chunks = [json.loads((Path(root)/f"massive_m_features_{j:02}.json").read_bytes())[2]
              for j in range((sizes+32999)//33000)]
    return "".join(chunks)


def active(sent,mask):
    return [v for j,v in enumerate(sent) if mask&(1<<j)]


def issue(sent,mask,panel,j):
    return dict(index=j,stage="train",panel=panel,messages=[enc(v) for v in active(sent,mask)],mask=mask)


def local(root):
    docs = prepare(root)
    out = {"send":[main(dict(index=j,stage="send",training=enc(b))) for j,b in enumerate(docs)]}
    sent = [dec(row["packet"]) for row in out["send"]]
    panel = bundle(root)
    for k,mask in [("full",15),("less",11)]:
        out[k] = [main(issue(sent,mask,panel,j)) for j in range(4)]
    return out


def combine(sent,mask,rows):
    need(len(rows)==4,"incomplete")
    tops = []
    for j,r in enumerate(rows):
        key = tag(CONTRACT+bytes([mask,j])+b"".join(active(sent,mask)))
        need((r["index"],r["mask"],r["key"])==(j,mask,key),"mixed generation")
        raw = dec(r["top"])
        need(len(raw)==5*T and r["receipt"]==tag(bytes.fromhex(key+r["weights"]+r["scores"])+raw),
             "binding")
        row = np.frombuffer(raw,dtype=[("i","u1"),("s","<i4")])
        need(np.all(row["i"]//15==j) and np.max(np.abs(row["s"].astype("i8")))<=8*Q,"top bounds")
        tops.append(row)
    table = np.array(tops)
    return table,table["i"][table["s"].argmax(0),np.arange(T)]


def inspect(root,out):
    x,y,lang,_,f,_ = data(root,True)
    z = unit(x)
    docs = prepare(root)
    panel = bundle(root)
    locked = json.loads((HERE/"mass_stats.json").read_bytes())
    def keep(r):
        return {k:v for k,v in r.items() if k not in ("top","packet")}
    sent = [dec(d["packet"]) for d in out["send"]]
    need(len(sent)==4,"sources")
    for j,(packet,row) in enumerate(zip(sent,out["send"])):
        need(packet==contribution(j,docs[j]),"source equality")
        need((j,tag(packet),len(packet))==(row["index"],row["digest"],row["bytes"]),"sender")
    answer = dict(send=list(map(keep,out["send"])),training_bytes=sum(map(len,docs)),
                  uploaded_bytes=sum(map(len,sent)),panel_bytes=len(dec(panel)))
    for key,mask in [("full",15),("less",11)]:
        rows = out[key]
        table,pick = combine(sent,mask,rows)
        i,t = admit(y,lang,f,peers=mask)
        a = q(z[i])
        b = np.eye(60,dtype="i8")[t]
        g,r,c = merge(active(sent,mask),mask)
        expected = a.T@a
        need(np.array_equal(g,expected[np.triu_indices(64)]),"Gram")
        need(np.array_equal(r,b.T@a) and np.array_equal(c,b.sum(0)),"RHS")
        w = np.linalg.solve(expected/float(Q*Q)+np.eye(64)/4,
                            (a.T@b/float(Q))/np.sqrt(np.maximum(1,c)))
        scores = reference(z,w)
        for j,d in enumerate(rows):
            sl = slice(j*15,j*15+15)
            need(tag(q(w[:,sl].T).tobytes())==d["weights"],"weights")
            need(tag(scores[:,sl].tobytes())==d["scores"],"scores")
            need(np.array_equal(scores[:,sl].max(1),table[j]["s"]),"values")
            need(np.array_equal(scores[:,sl].argmax(1)+j*15,table[j]["i"]),"columns")
        need(np.array_equal(pick,scores.argmax(1)) and
             decision(pick)==locked["subsets"][str(mask)]["actions"],"reassembled")
        digest = tag(scores.tobytes())
        if mask==15:
            need(digest==locked["native"]["scores"],"native scores")
        test = (np.arange(T)>=D)&(lang>=4)
        answer[key] = dict(peers=list(map(keep,rows)),scores=digest,actions=decision(pick),
                           test=int(np.sum(test&(pick==y))),rows=int(len(t)),
                           down_per_peer=sum(map(len,active(sent,mask))),up_top=4*T*5)
    mixed = out["less"][:]
    mixed[2] = out["full"][2]
    try:
        combine(sent,11,mixed)
    except ValueError as e:
        need(str(e)=="mixed generation","reason")
    else:
        raise ValueError("stale contribution")
    return answer


def static(d):
    if isinstance(d,list):
        return [static(v) for v in d]
    if isinstance(d,dict):
        return {k:static(v) for k,v in d.items() if k not in ("train","infer","cost")}
    return d


if __name__=="__main__":
    if len(sys.argv)==3:
        print(code(inspect(sys.argv[1],json.loads(Path(sys.argv[2]).read_bytes()))))
    else:
        replay = inspect(sys.argv[1],local(sys.argv[1]))
        need(static(replay)==static(json.loads((HERE/"mass_mesh.json").read_bytes())),"recorded run")
        print(code(static(replay)))
