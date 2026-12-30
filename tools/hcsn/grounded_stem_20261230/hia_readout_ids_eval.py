"""Evaluate a static V9 weight program on every row. Runtime inputs are IDs only."""
from hashlib import sha256
from pathlib import Path
from time import monotonic_ns as clock
import json
import sys
import numpy as np
if __package__:
    from . import hia_readout_ids as ids, hia_readout_eval as ev
else:
    import hia_readout_ids as ids, hia_readout_eval as ev

v,b,need=ids.v,ev.b,ids.need
HERE=Path(__file__).resolve().parent


def exercise(table,stream):
    costs=ids.lookup_costs(table)
    programs={}
    profiles={}
    start=clock()
    root=sha256()
    values=[]
    for i in range(0,len(stream),ids.LIMIT):
        packet=stream[i:i+ids.LIMIT]
        n=len(packet)
        if n not in programs:
            p=ids.program(table,n)
            programs[n]=p
            profiles[n]=dict(batch=n,size=len(p.canonical_bytes),digest=sha256(p.canonical_bytes).hexdigest(),
                             calls=0,ticks=0,vm_ns=0,peak_ticks=0)
        data=ids.arguments(packet)
        p=programs[n]
        t=clock()
        r=v.execute_program(p,"batch",data)
        elapsed=clock()-t
        observed=profiles[n]
        # This CPU count audit is computed only AFTER each VM call. It does not provide scores.
        expected=2+906*n+sum(1+costs[j] for j in data)
        need(len(data)==8*n and expected==r["steps"] and r["status"]=="returned" and
             r["resources"]["peak_bytes"]==0 and r["word_bits"]==64 and
             r["program_sha256"]==observed["digest"] and r["claims"]["finite_core_execution"],
             "execution")
        observed["calls"]+=1
        observed["ticks"]+=expected
        observed["peak_ticks"]=max(observed["peak_ticks"],expected)
        observed["vm_ns"]+=elapsed
        x=np.asarray(r["values"],dtype="<i8").reshape(n,64)
        root.update(bytes.fromhex(observed["digest"]))
        root.update(np.asarray(data,dtype="<i8").tobytes())
        root.update(x.tobytes())
        values.append(x)
        if i%(ids.LIMIT*24)==0:
            print(i+n,"/",len(stream),file=sys.stderr,flush=True)
    out=np.concatenate(values)
    return out,programs[ids.LIMIT],dict(rows=len(stream),all_outputs=ev.fp(out),
        input_scalars=8*len(stream),real_events=sum(map(len,stream)),
        observations=root.hexdigest(),wall_ns=clock()-start,programs=list(profiles.values()))


def probes(program,table):
    checks=[]
    for i in range(0,1024,256):
        packets=[(k,) if k<982 else () for k in range(i,i+256)]
        r=v.execute_program(program,"batch",ids.arguments(packets))
        need(r["status"]=="returned","coverage")
        checks.append(np.asarray(r["values"],dtype="<i8").reshape(256,64)[:,:60])
    observed=np.vstack(checks)
    need(np.array_equal(observed[:982],table) and not observed[982:].any(),"all weights")
    simple=ids.program(table,1)
    trapped=[]
    for x in (-1,983):
        try:
            v.execute_program(simple,"batch",[x]+[982]*7)
        except Exception as exc:
            need(type(exc).__name__=="HIAProgramTrap" and "bounds" in str(exc).lower(),"trap")
            trapped.append(x)
        else:
            raise ValueError("unexpected address")
    original=v.execute_program(simple,"batch",[982]*8)
    need(original["values"]==[0]*63+[-1],"padding")
    for code in ((982,),(4,4),tuple(range(9))):
        try:
            ids.arguments([code])
        except ValueError:
            pass
        else:
            raise ValueError("unsupported event")
    # A single boot-time edit must change the Core identity and its output at that address.
    changed=table.copy()
    changed[-1,0]=int(changed[-1,0])+1
    p=ids.program(changed,1)
    need(simple.canonical_bytes!=p.canonical_bytes,"Core edit")
    receipt=v.execute_program(p,"batch",ids.arguments([(981,)]))
    need(receipt["values"][:60]==changed[-1].tolist(),"edited row")
    return dict(verified_weights=int(table.size),readback=ev.fp(observed[:982]),empty=42,
                trapped=trapped,host_rejections=3,mutation_changed_program_and_output=True,
                one=sha256(simple.canonical_bytes).hexdigest(),edited=sha256(p.canonical_bytes).hexdigest())


def run(vm,folder,held):
    origin,plan,ref=ev.pins(vm)
    stream,labels,digests,sizes=ev.events(held,ref)
    prior=json.loads((HERE/"hia_readout_results.json").read_bytes())
    alpha=plan["settings"]["main"]["alpha"]
    table=b.b.tensor(b.e.physical(folder),alpha)
    need(ev.fp(table)==plan["writes"]["steps"][-1]["logical"],"table")
    out,p,report=exercise(table,stream)
    need(report["all_outputs"]==prior["main"]["all_outputs"],"full weighted-row parity")
    seal,total=ev.check_outputs(table,stream,out,alpha,ref,"main")
    total["counts"]=b.r.outcome(out[:,63],b.p.gold(labels))
    need(total==prior["summary"]["main"],"readout metrics")
    controls=probes(p,table)
    need(ev.pins(vm)[0]==origin,"inputs changed")
    return dict(schema="hepta.local.hia.addresses.v1",pins=origin,
                code={f:ev.digest(HERE/f) for f in ("hia_readout_ids.py","hia_readout_ids_eval.py",
                                                    "hia_readout_results.json")},
                nonzero=int(np.count_nonzero(table)),unique_rows=len(set(map(tuple,table))),
                negative=int(np.sum(table<0)),table_extent=[982,60],source=digests,groups=sizes,
                main=report,seal=seal,summary=total,checks=controls,production=False,device_actions=0)


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
