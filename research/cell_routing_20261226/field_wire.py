"""Receive fixed public shard outputs, reconstruct 16 ensembles and replay all arrival orders."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import sys

import numpy as np

from argument_eval import read,diagnose
from argument_model import pick
from field_message import message,extend
from field_planes import Native,edit,PLANES,CELLS
from field_fit import sparse
from method_data import sha
from method_stage import sources
from prefix import HERE,require

PINS = ("FIELD_WIRE_PLAN.md","field_wire.py","field_parts.json","field_peer.cc","field_planes.cc",
        "field_receipts.json","field_fit1.json","field_fit2.json","field_eval1.json","field_eval2.json",
        "field_pack.py","field_fit.py","field_eval.py","field_planes.py","field_message.py")
SIZE = PLANES*CELLS


def doc(name):
    return json.loads((HERE/(name+".json")).read_text())


def deserialize(raw):
    require(type(raw) is bytes and 0<len(raw)<=SIZE*12 and len(raw)%12==0,"sparse size")
    x = np.frombuffer(raw,dtype="<u4").reshape(-1,3).astype(np.int64)
    k,a,b = x.T
    require(np.all(np.diff(k)>0) and k[-1]<SIZE and np.all((a+b>0)&(a+b<=10000000)),"bucket")
    return x


class Round:
    """One frozen data version. Replays may arrive before or after the first copy."""
    def __init__(self,receipts):
        require(len(receipts)==4 and len(set(v["source"] for v in receipts))==4,"sources")
        self.sources = receipts
        self.accepted = {}

    def accept(self,rank,trial,source,body):
        require(type(rank) is type(trial) is int and 0<=rank<4 and trial in (0,1),"rank,trial")
        r = self.sources[rank]
        v = r["program"]["runs"][trial]
        require(r["rank"]==rank and r["source"]==source and type(body) is bytes and
                len(body)==v["size"] and sha256(body).hexdigest()==v["digest"],"identity")
        if rank in self.accepted:
            require(self.accepted[rank]==body,"conflicting replay")
            return False
        deserialize(body)
        self.accepted[rank] = body
        return True


def verify(folder,trial):
    receipts = doc("field_receipts")
    locked = doc("field_parts")
    require(sources(locked["code"])==locked["code"],"pack scripts")
    edit0 = doc("field_fit1")["models"]["both"]
    tx = Round(receipts)
    parts = []
    traffic = dict(binary=0,base64=0,raw_input=0,xz=0,script_bytes=0,stdout=0,stderr=0)
    for i in range(4):
        r,q = receipts[i],locked["parts"][i]
        z = r["program"]
        require(q["rank"]==r["rank"]==i and q["raw"]==r["source"] and
                sources(("field_peer.cc","field_planes.cc"))=={"field_peer.cc":z["peer"],
                "field_planes.cc":z["planes"]},"program")
        traffic["raw_input"] += q["size"]
        traffic["xz"] += q["xz"]
        for item in r["logs"]:
            require(item["rank"]==i,"dispatch")
            traffic["script_bytes"] += item["input"]
            for k in ("stdout","stderr"):
                traffic[k] += item[k]
        for loop in (trial,1-trial):
            packet = z["runs"][loop]
            raw = (folder/f"host{i}{loop}").read_bytes()
            require(tx.accept(i,loop,q["raw"],raw)==(loop==trial),"idempotence")
            require(not tx.accept(i,loop,q["raw"],raw),"same replay")
            layout = packet["report"]
            require(len(layout)==8 and layout[:4]==[q["fields"],q["values"],4036-int(i>1),len(raw)//12]
                    and packet["digest"]==edit0["replay"]["parts"][i]["body"],"reference")
            cursor = 0
            for v in r["chunks"][loop]:
                n = v["size"]
                require(0<n<=65536 and v["hash"]==sha256(raw[cursor:cursor+n]).hexdigest()
                        and v["enc"]==4*((n+2)//3),"chunk")
                traffic["base64"] += v["enc"]
                cursor += n
            require(cursor==len(raw),"trailing")
            traffic["binary"] += len(raw)
        part = deserialize(tx.accepted[i])
        expanded = np.zeros((PLANES,CELLS,2),np.int64)
        expanded.reshape(-1,2)[part[:,0]] = part[:,1:]
        require(sparse(expanded)==edit0["replay"]["parts"][i],"rebuild")
        parts.append(part)
    require(len(tx.accepted)==4,"missing owner")
    return parts,traffic


def project(parts):
    ids = np.unique(np.concatenate([v[:,0] for v in parts]))
    y = np.zeros((len(parts),len(ids),2),np.int64)
    for i,p in enumerate(parts):
        y[i,np.searchsorted(ids,p[:,0])] = p[:,1:]
    return ids,y


def movements(y,identity,rows):
    keys = ("exact","perfect","invalid")
    cases = []
    for order in permutations(range(4)):
        mask = 0
        z = np.zeros_like(y[0])
        gains = []
        for i in order:
            z += y[i]
            nextmask = mask|1<<i
            require(sha(z)==identity[nextmask],"ordered contribution")
            gains.append([rows[nextmask][k]-rows[mask][k] for k in keys])
            mask = nextmask
        for j,k in enumerate(keys):
            require(sum(v[j] for v in gains)==rows[15][k]-rows[0][k],"telescoping")
        cases.append(dict(order=order,delta=gains))
    counts = {}
    for k in keys:
        steps = [rows[m|1<<j][k]-rows[m][k] for j in range(4) for m in range(16) if m|1<<j!=m]
        require(len(steps)==32,"edge count")
        counts[k] = dict(up=sum(i>0 for i in steps),down=sum(i<0 for i in steps),same=steps.count(0),
                         low=min(steps),high=max(steps))
    return dict(columns=keys,orders=cases,edges=counts)


def run(folder,work,tape,lib,trial):
    parts,traffic = verify(folder,trial)
    ids,y = project(parts)
    native = Native(lib)
    d,route,_ = read(tape,work)
    codes = native.keys(extend(d,message(d.x,d.bound),"both").x)
    ref = doc("field_fit1")["models"]["both"]
    expected = doc("field_eval1")["models"]
    alpha = ref["selected"]["point"]
    rows,stamps = {},{}
    for mask in (reversed(range(16)) if trial else range(16)):
        z = sum((y[k] for k in range(4) if mask>>k&1),start=np.zeros_like(y[0]))
        stamps[mask] = sha(z)
        if mask:
            stats = np.zeros((PLANES,CELLS,2),np.int64)
            stats.reshape(-1,2)[ids] = z
            w = edit(stats,alpha)
            if mask==15:
                require(sparse(stats)==ref["counts"] and [sha(w)]==ref["selected"]["weights"],"all")
            if mask.bit_count()==3:
                j = (mask^15).bit_length()-1
                require(dict(rebuilt=sha(stats),weights=sha(w))==ref["replay"]["withdrawn"][j],"withdrawal")
            a,ties = pick(native.score(codes,w),d.bound)
        else:
            a,ties = d.default,0
        q,_ = diagnose(d,route,a)
        if mask in (0,15):
            require(dict(ties=ties,**q)==expected["both" if mask else "old_default"],"test")
        r = q["scores"]["routed"]
        rows[mask] = dict(exact=r["exact"],perfect=r["perfect"],invalid=q["emissions"]["invalid"],
                          given=q["scores"]["given"]["exact"],choices=q["choices"],stats=stamps[mask],
                          seen=q["requests"]["routed_seen"]["exact"],unseen=q["requests"]["routed_unseen"]["exact"])
    return dict(code=sources(PINS),traffic=traffic,rows=rows,movements=movements(y,stamps,rows),
                smoothing=alpha,unique_buckets=len(ids))


if __name__=="__main__":
    print(json.dumps(run(*(Path(p) for p in sys.argv[1:5]),int(sys.argv[5])),sort_keys=True,separators=(",",":")))
