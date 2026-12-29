"""Audit-only six-graph comparison. Never bundled with the personal CLI."""
import argparse
from pathlib import Path
import json
import resource
import statistics
import tempfile
from time import perf_counter as now
import numpy as np

from ..sixgraphs_20261229.panel import panel,describe,coverage,bind,direct
from ..sixgraphs_20261229.recurrent import rollout
from ..multihop_20261229.native import Writer
from .bank import Bank,rows_from,check,sha,CLOCK,AMP,L,D,WIDTH,CAP

SEED=290732


def measure(kit,mq,pq):
    t=now()
    table,keys,queries,order=panel(mq,pq)
    ingest=now()-t
    with tempfile.TemporaryDirectory() as tmp:
        t=now()
        writer=Writer(tmp)
        bank=Bank(rows_from(keys,[table[k] for k in keys]),writer)
        compile_seconds=now()-t
        source=writer.report['source_sha256']
    frame=bank.frame()
    checkpoint=bank.digest
    t=now()
    bank=Bank.restore(frame,checkpoint)
    restore=now()-t
    paths,stats=bank.rollout(queries,seed=SEED)
    for offset in (0,-4,4):
        check(bank.rollout(queries,offset=offset)[0]==paths,'uniform drift')
    t=now()
    model=bank.physical(kit,seed=SEED)
    parent=model.parent
    edited=model.digest()
    load=now()-t
    # Carry the preceding float vector. The independent direct evaluator below
    # first runs after both predictions are complete.
    physical,report=rollout(model,queries,reencode=False,batch=512)
    check(model.digest()==edited and len(model.used)==208,'physical checkpoint')
    ref=direct(table,queries)
    timings=[[],[]]
    for i in range(7):
        for j in ((0,1) if i%2==0 else (1,0)):
            t=now()
            out=(bank.rollout(queries,seed=SEED)[0] if not j else direct(table,queries))
            timings[j].append(now()-t)
            check(out==(paths if not j else ref),'unstable execution')
    return dict(panel=describe(table,keys,queries,order),clock=float(CLOCK),gain=float(AMP),
                native_source=source,capacity=CAP,pages=L,keys_per_page=WIDTH,seed=SEED,
                raw_bytes=bank.x.nbytes,index_bytes=bank.sig.nbytes+bank.loc.nbytes,
                residual_bytes=bank.base.nbytes+bank.prefix.nbytes,
                frame_bytes=len(frame),frame_sha256=sha(frame),active_sha256=checkpoint,
                dense_sha256=edited,parent=parent,parameters=sum(x.size for x in model.tensors.values()),
                tensors=len(model.used),compact_steps=stats,dense=report,
                indexed=bind(paths),physical=bind(physical),dictionary=bind(ref),
                compact_mismatch=sum(a!=b for a,b in zip(paths,ref,strict=True)),
                dense_mismatch=sum(a!=b for a,b in zip(physical,ref,strict=True)),
                coverage=coverage(queries,paths,ref,order),dense_coverage=coverage(queries,physical,ref,order),
                seconds=dict(panel=ingest,compile=compile_seconds,restore=restore,dense_load=load,
                             indexed_median=statistics.median(timings[0]),
                             dictionary_median=statistics.median(timings[1])),
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                numpy=np.__version__,threads=1)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('kit','mq','pq'):
        p.add_argument(name,type=Path)
    print(json.dumps(measure(**vars(p.parse_args())),sort_keys=True,indent=2))
