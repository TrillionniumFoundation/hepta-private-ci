"""One physical checkpoint per profile, no per-query paging or lookup by subject."""
import json,os,sys,resource,tempfile
from pathlib import Path
from time import perf_counter as now
from .panel import panel,describe,coverage,direct,bind,check,SIZES
from ..multihop_20261229.native import Writer
from ..multihop_20261229.scale import infer


def run(kit,mq,pq,size,target):
    db,keys,q,order=panel(mq,pq)
    d,l=SIZES[size]
    slots=(l//4)*d
    assigned=keys[:slots]
    start=now()
    with tempfile.TemporaryDirectory() as temp:
        writer=Writer(temp)
        y,physical=infer(kit,size,assigned,[db[k] for k in assigned],writer,q)
    forward=now()-start
    # Only now do the direct evaluator and the all-facts comparator see the query programs.
    store={k:db[k] for k in assigned}
    t=now()
    table=direct(store,q)
    mid=now()
    ref=direct(db,q)
    end=now()
    check(y==table,'same-fact path disagreement')
    result=dict(size=size,slots=slots,panel=describe(db,assigned,q,order),physical=physical,
              hia=writer.report,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
              threads=os.environ['OPENBLAS_NUM_THREADS'],seconds=forward,table_seconds=mid-t,
              all_table_seconds=end-mid,coverage=coverage(q,y,ref,order),
              paths=bind(y),table=bind(table),reference=bind(ref))
    (target/(size+'.paths')).write_text(json.dumps(y,separators=(',',':')))
    (target/(size+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    print(size,forward,result['paths'],flush=True)


if __name__=='__main__':
    root,mq,pq,out=map(Path,sys.argv[1:5])
    out.mkdir(exist_ok=True,parents=True)
    for size in sys.argv[5:] or SIZES:
        run(root,mq,pq,size,out)
