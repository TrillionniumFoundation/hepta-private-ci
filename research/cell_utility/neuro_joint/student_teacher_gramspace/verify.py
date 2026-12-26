"""Independent integer checks and mirrored cost comparison after data and output freeze."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys

import numpy as np

from . import run as r

c,s,check=r.c,r.s,r.check
HERE=c.HERE
Q=s.Q


def dimensions(examples):
    x=np.zeros((len(examples),s.w.N),dtype=np.int64)
    y=np.zeros(len(examples),dtype=np.int64)
    for i,(features,target) in enumerate(examples):
        y[i]=target
        for j,value in features:
            x[i,j]=value
    g=x.T@x
    norms=np.gcd.reduce(x,axis=0)
    directions={(v//u).tobytes() for v,u in zip(x.T,norms,strict=True) if u}
    check(np.array_equal(norms>0,np.diag(g)>0))
    return np.r_[g[s.TRI],x.T@y],int((norms>0).sum()),len(directions)


def verify_rows(k,workers,slots,data,route):
    active=[0]*72
    origin=s.requests(slots)[1:]
    groups=[[i for i,who in enumerate(slots) if (who-1)%k==j] for j in range(k)]
    tables=np.zeros((k,s.w.SIZE),dtype=np.int64)
    widths=[]
    states=[]
    for j,who in enumerate(route[:k+432]):
        if j>=k:
            _,_,old,i,source,owner,_=origin[j-k]
            check(slots[i]==owner and active[i]==old)
            active[i]=source
        samples=[row for i in groups[who] for row in workers[slots[i]].rows[i,active[i]]]
        row,count,prototypes=dimensions(samples)
        tables[who]+=data[j]
        check(np.array_equal(tables[who],row))
        widths.append((count,prototypes))
        states.append(row.astype("<i2").tobytes())
    check(np.array_equal(tables,data[:k]))
    return states+states[k:]*3,np.asarray(widths+widths[k:]*3,dtype=np.int64)


def receipt(table,q,offset):
    # Coarse guard first. After this check the largest fixed-point residual fits signed 64 bits.
    h,b=s.unpack(np.frombuffer(table,dtype="<i2").astype(np.int64))
    q=q.astype(np.int64)
    f=offset.astype(np.int64)
    check(max(abs(q))<=8*Q and max(abs(f))<2**27)
    coarse=h@q-Q*b
    check(int(max(abs(coarse)))<2**26)
    residual=coarse*2**28+h@f
    gap=2**28-2*int(max(abs(f)))
    check(gap>0 and sum(int(x)**2 for x in residual)<4*gap**2)


def material(repo,source,archive,reference):
    info=json.loads((HERE/"results.json").read_bytes())
    check(info["files"]==r.files())
    raw=archive.read_bytes()
    check(sha256(raw).hexdigest()==info["archive"])
    records=np.frombuffer(raw,dtype=c.old.SUFFIX)
    check(len(records)==info["heads"])
    edits,_=s.load(source)
    oracle=json.loads((s.HERE/"oracle.json").read_bytes())
    known=reference.read_bytes()
    check(sha256(known).hexdigest()==oracle["target"])
    global_q=np.frombuffer(known,dtype="<i4").reshape(s.COUNT,s.w.N)
    _,workers,slots=s.t.dataset(repo)
    by_group={}
    begin=0
    for k in c.SIZES:
        size=k+432*c.BLOCKS
        end=begin+len(c.KINDS)*size
        by_group[k]=records[begin:end].reshape(len(c.KINDS),size)
        begin=end
    check(begin==len(records))
    return info,edits,workers,slots,global_q,by_group


def review(k,data,route,states,widths,records,info):
    known={}
    prior={}
    checked=set()
    codes=Counter()
    for method,rows in zip(c.KINDS,records,strict=True):
        check(np.array_equal(rows["q"],records[0]["q"]))
        known.clear()
        prior.clear()
        for who,state,row in zip(route,states,rows,strict=True):
            status=int(row["code"])
            codes[status]+=1
            qf=row["q"].tobytes()+row["f"].tobytes()
            key=int(who),state
            if status==0:
                if (state,qf) not in checked:
                    receipt(state,row["q"],row["f"])
                    checked.add((state,qf))
                known[key]=qf
            elif status==-2:
                check(prior.get(who)==(state,qf))
            elif status==-3:
                from transfer_domain.exact import exact_scaled
                gram,b=s.unpack(np.frombuffer(state,dtype="<i2"),0)
                result=exact_scaled(gram.tolist(),[b.tolist()],[[0]*s.w.N])[0]
                check(np.array_equal(row["q"],list(map(round,result))))
                known[key]=qf
            else:
                check(status==-4 and method=="history" and known.get(key)==qf)
            prior[who]=(state,qf)
    phases=r.observe(k,data,route)
    recorded=info["cohorts"][str(k)]["proportional"]["coverage"]
    for phase,subset in phases.items():
        test=widths[subset&data.any(axis=1)]
        check(test.sum(axis=0).tolist()==recorded[phase][3:5])
    unique=widths[phases["new"]]
    return dict(codes=codes,proofs=len(checked),heads=len(route)*len(c.KINDS),
                fresh=len(unique),active=int(unique[:,0].sum()),reduced=int(unique[:,1].sum()),
                low=unique.min(axis=0).tolist(),high=unique.max(axis=0).tolist())


def paired(timing):
    table={}
    for k in c.SIZES:
        board=timing["cohorts"][str(k)]
        metrics={}
        for phase in ("new","forward","reverse","life"):
            j=timing["phases"].index(phase)
            for clock in ("cpu","wall"):
                def sample(key):
                    return [int(seq[j]) for seq in board[key][clock]]
                base=sample("dense")
                key=phase+"/"+clock
                metrics[key]=[]
                for label in c.KINDS:
                    series=sample(label)
                    diff=[b-v for b,v in zip(base,series,strict=True)]
                    metrics[key].append([median(series),median(diff),sum(z>0 for z in diff)])
        table[k]=metrics
    return table


def run(repo,source,archive,reference):
    start=s.clock.now()
    info,edits,workers,slots,global_q,by_group=material(repo,source,archive,reference)
    prep=s.clock.timing(start)
    stamp=s.clock.now()
    proof={}
    for k,records in by_group.items():
        data,route=c.stream(k,workers,slots,edits)
        states,widths=verify_rows(k,workers,slots,data,route)
        if k==1:
            check(np.array_equal(records[0]["q"][:s.COUNT],global_q))
        proof[k]=review(k,data,route,states,widths,records,info)
    cost=paired(json.loads((HERE/"runtime.json").read_bytes()))
    report=dict(archive=info["archive"],terms=info["heads"]*s.w.N,different=0,proof=proof,
                methods=c.KINDS,columns=("median_ns","paired_saving_ns","faster_pairs"),time=cost)
    return report,dict(material=prep,verification=s.clock.timing(stamp),total=s.clock.timing(start))


if __name__=="__main__":
    check(len(sys.argv)==6)
    s.t.s.m.p.emit(*run(*map(Path,sys.argv[2:])),Path(sys.argv[1]))
