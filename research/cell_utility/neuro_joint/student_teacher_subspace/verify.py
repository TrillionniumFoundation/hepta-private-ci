"""Post-lock exact and independent certificate checks. Count information and timing separately."""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

from . import run as r
from ..student_teacher_span.basis import Basis
from ..student_teacher_cert import core as v

c,s,check=r.c,r.s,r.check
HERE=c.HERE


def update_space(edits,tables):
    # The kernel of a sum of squares is the common kernel. No floating rank threshold.
    h,b=s.unpack(tables[0],0)
    initial=Basis(h.tolist()+[b.tolist()])
    out={"initial":len(initial.rows)}
    z=np.zeros((s.w.N,s.w.N),dtype=np.int64)
    check(216*(s.w.N+1)*32768**2<2**63)
    for i,edit in enumerate(edits[1:217],1):
        d,y=s.unpack(edit,0)
        z+=d@d.T+np.outer(y,y)
        if i in (72,144,216):
            out[str(i)]=len(Basis(z.tolist()).rows)
    out["joined"]=len(Basis(z.tolist()+list(initial.rows.values())).rows)
    return out


def records(path,head,raw):
    info=json.loads((HERE/"results.json").read_bytes())
    check(info["files"]==r.files())
    data=path.read_bytes()
    check(sha256(data).hexdigest()==info["archive"] and len(data)==info["bytes"])
    ref=json.loads((s.HERE/"oracle.json").read_bytes())
    truth=head.read_bytes()
    check(sha256(truth).hexdigest()==ref["target"] and sha256(raw.read_bytes()).hexdigest()==ref["stream"])
    values=np.frombuffer(data,dtype=c.SUFFIX)
    return info,values,np.frombuffer(truth,dtype="<i4").reshape(s.COUNT,s.w.N)


def audit(items,labels,tables):
    position=0
    tested=set()
    results={}
    for name in c.MODES:
        for policy in r.SCOPES:
            accepted={}
            counts=Counter()
            prior=None
            for j in range(r.BLOCKS):
                first=1 if j and policy=="retain" else 0
                if not first:
                    accepted.clear()
                    prior=None
                for t in range(first,s.COUNT):
                    row=items[position]
                    position+=1
                    status=int(row["code"])
                    counts[status]+=1
                    check(np.array_equal(row["q"],labels[t]))
                    state=tables[t].tobytes()
                    proposal=row["q"].tobytes()+row["f"].tobytes()
                    if status==0:
                        if (t,proposal) not in tested:
                            h,b=s.unpack(tables[t])
                            gap,norm=v.proof(h.tolist(),b.tolist(),row["q"].tolist(),row["f"].tolist(),28)
                            check(gap>0 and norm<4*gap**2)
                            tested.add((t,proposal))
                        accepted[state]=proposal
                    elif status==-3:
                        accepted[state]=proposal
                    elif status==-2:
                        check(prior==(state,proposal))
                    else:
                        check(status==-4 and name=="history" and accepted.get(state)==proposal)
                    prior=(state,proposal)
            results[name+"/"+policy]=counts
    check(position==len(items))
    return dict(events=position,terms=position*s.w.N,certificates=len(tested),
                different=0,counts=results)


def payback(delta):
    # Strict improvement. The linear projection holds only for a constant subsequent saving.
    first=median(map(int,delta[:,0]))
    later=median(F(int(v),r.BLOCKS-1) for v in delta[:,1:].sum(axis=1))
    paid=1 if first>0 else None if later<=0 else int(F(-first)/later)+2
    cum=delta.cumsum(axis=1)
    improving=[median(map(int,x))>0 for x in cum.T]
    observed=next((i+1 for i,x in enumerate(improving) if x),None)
    sustained=next((i+1 for i in range(len(improving)) if all(improving[i:])),None)
    return [str(first),str(later),paid,observed,sustained]


def meter():
    prices=json.loads((HERE/"runtime.json").read_bytes())["methods"]
    out={}
    for label in ("cpu","wall"):
        data={k:np.array(v[label],dtype=np.int64) for k,v in prices.items()}
        rows={}
        for key,grid in data.items():
            check(grid.shape==(r.PASSES,r.BLOCKS))
            cols=[grid[:,0],grid[:,1:].sum(axis=1)/(r.BLOCKS-1),grid.sum(axis=1)]
            med=[float(median(values)) for values in cols]
            policy=key.split("/")[1]
            basis=("chol/"+policy,"woodbury/"+policy,"history/"+policy,key.split("/")[0]+"/reset")
            rows[key]=dict(median=med,comparisons={name:payback(data[name]-grid)
                            for name in basis if name!=key})
        out[label]=rows
    return out


def run(source,results,reference):
    start=s.clock.now()
    edits,tables=s.load(source)
    info,items,labels=records(results,reference,source)
    spaces=update_space(edits,tables)
    compute=s.clock.timing(start)
    stamp=s.clock.now()
    verified=audit(items,labels,tables)
    return dict(archive=info["archive"],spaces=spaces,verified=verified,
                medians=["first_ns","mean_later_ns","eight_ns"],
                fields=["first_saving","later_saving","projected_first","observed_first","through_eight_from"],
                pricing=meter()),dict(preparation=compute,verify=s.clock.timing(stamp),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==5)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
