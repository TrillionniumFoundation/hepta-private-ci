"""V6 synthetic semantic appends, preserving the public fit and artifact readers."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
import math,os,sys
import numpy as np
from reg93_plan import V6
from lineage_source import check,digest

HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get("HEPTA_V6_MEMORY_ROOT",HERE.parents[1]/"qualification/memory-cell-v6")).resolve()
for name,pin in V6.items():
    check(sha256((ROOT/"v6"/(name+".py")).read_bytes()).hexdigest()==pin)
sys.path.insert(0,str(ROOT))
from v6 import cells
from v6.cells import AssociativeCell as Cell,canonical,encode,key_digest
check(Path(cells.__file__).resolve()==ROOT/"v6/cells.py")


def rows(seed):
    rng=np.random.default_rng(seed)
    factors=rng.integers(1,9,size=40)
    return [(f"project-{seed}/entity-{sha256(f'{seed}:{i}'.encode()).hexdigest()[:12]}",
             dict(factor=int(v),label=f"group-{int(v)}"),f"semantic-{seed}-{i}") for i,v in enumerate(factors)]


def fit(group,seed,parent=None,catalog=None,steps=400):
    x,y,e=zip(*group,strict=True)
    return Cell.fit(x,y,seed,support_ids=[[s] for s in e],parent=parent,
                    catalog_values=catalog,steps=steps)


def start(group,seed,parent):
    # Align by catalog value even when one class is new.
    check(parent.kind=="semantic" and parent.threshold==0.5 and parent.acceptance_enabled)
    check(parent.dimension==64 and parent.hidden==32 and parent.calibration is None)
    check(len(group)==32 and len({x for x,y,e in group})==len({e for x,y,e in group})==32)
    known={key_digest(x):[e] for x,y,e in group[:24]}
    check(parent.supports==known and parent.lineage_sources==sorted(e for x,y,e in group[:24]))
    cell=deepcopy(parent)
    cell.catalog=sorted([dict(factor=k,label=f"group-{k}") for k in {v["factor"] for _,v,_ in group}],
                        key=canonical)
    check(all(v in cell.catalog for v in [y for x,y,e in group]))
    cell.supports.update({key_digest(x):[e] for x,y,e in group[24:]})
    cell.lineage_sources=sorted(e for x,y,e in group)
    rng=np.random.default_rng(seed)
    rng.normal(0,1,(64,32))
    cell.A=parent.A.astype(np.float64)
    cell.a=parent.a.astype(np.float64)
    cell.B=rng.normal(0,0.03,(32,len(cell.catalog)))
    cell.b=np.zeros(len(cell.catalog))
    for j,value in enumerate(parent.catalog):
        idx=cell.catalog.index(value)
        cell.B[:,idx]=parent.B[:,j]
        cell.b[idx]=parent.b[j]
    return cell


def finish(cell,group,seed,parent,initial,kind,steps,seen,clk):
    cell.A,cell.a,cell.B,cell.b=[p.astype(np.float32) for p in (cell.A,cell.a,cell.B,cell.b)]
    check(all(np.isfinite(p).all() for p in (cell.A,cell.a,cell.B,cell.b)))
    cell.training_receipt=dict(kind=kind,seed=seed,steps=steps,examples_seen=seen,rows=len(group),
                               initial_parameters=initial,parent_parameters=parent.parameters_digest(),
                               catalog_digest=sha256(canonical(cell.catalog)).hexdigest(),
                               records=digest(group),source_bound=True,append_only=True,
                               cpu_seconds=(process_time_ns()-clk)/1e9)
    return cell


def mixed(group,seed,parent,batches):
    clock=process_time_ns()
    c=start(group,seed,parent)
    initial=c.parameters_digest()
    data=encode([k for k,y,e in group],64)
    labels=np.array([c.catalog.index(y) for k,y,e in group])
    arrays=(c.A,c.a,c.B,c.b)
    m,v=[[np.zeros_like(w) for w in arrays] for _ in range(2)]
    for i,row in enumerate(batches,1):
        x,y=data[row],labels[row]
        z=np.tanh(x@c.A+c.a)
        scores=z@c.B+c.b
        d=np.exp(scores-scores.max(axis=1,keepdims=True))
        d/=d.sum(axis=1,keepdims=True)
        d[np.arange(len(y)),y]-=1
        d/=len(y)
        p=(d@c.B.T)*(1-z**2)
        grads=(x.T@p,p.sum(axis=0),z.T@d,d.sum(axis=0))
        norm=math.sqrt(sum(float((g**2).sum()) for g in grads))
        for j,(w,g) in enumerate(zip(arrays,grads,strict=True)):
            g*=min(1.,5./max(norm,1.e-12))
            m[j]=0.9*m[j]+0.1*g
            v[j]=0.999*v[j]+0.001*g**2
            w-=0.025*(m[j]/(1-0.9**i))/(np.sqrt(v[j]/(1-0.999**i))+1.e-8)
    return finish(c,group,seed,parent,initial,"v6-matched-adam",len(batches),sum(map(len,batches)),clock)


def restore(c):
    raw=c.to_bytes()
    copy=Cell.from_bytes(raw)
    check(copy.parameters_digest()==c.parameters_digest() and copy.supports==c.supports)
    check(copy.lineage_sources==c.lineage_sources and copy.catalog==c.catalog)
    check(copy.training_receipt==c.training_receipt)
    return copy


def score(cell,group):
    check(len(group)==32)
    raw=restore(cell)
    top=raw.probabilities([k for k,y,e in group]).argmax(axis=1)
    outcomes=[[],[],[]]
    for (k,y,e),t in zip(group,top,strict=True):
        hit=raw.read(k)
        check(hit["support_ids"] in ([],[e]))
        outcomes[0].append(int(raw.catalog[t]==y))
        served=hit["abstain"] is None
        if served:
            check(hit["support_ids"]==[e] and hit["value"]==raw.catalog[t])
        outcomes[1].append(int(served and hit["value"]==y))
        outcomes[2].append(int(served and hit["value"]!=y))
    check(raw.read("unwritten")["abstain"]=="outside-written-support")
    return [s for v in outcomes for s in (sum(v[:24]),sum(v[24:]))]
