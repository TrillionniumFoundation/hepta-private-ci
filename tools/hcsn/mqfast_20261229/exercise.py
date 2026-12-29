"""Local post-freeze equivalence and cost audit of physical HCSN multi-hop checkpoints."""
import argparse
import json
from hashlib import sha256
import os
from pathlib import Path
import statistics
import sys
from time import perf_counter as now
import numpy as np

from ..multihop_20261229.facts import PINS,USED,check,decode as original_decode,direct,number,questions,records,tables
from ..mqtext_20261228.frontend import Parser
from .extract import peak,reference,sha,SIZES
from .sparse import get_cache,Kernel,decode
from .sensitivity import sensitivity,envelope


def path_sha(outputs):
    return sha(json.dumps(outputs,separators=(',',':')).encode())


def dictionary_bytes(db):
    # Shallow container plus distinct retained tuples and ints, single CPython build.
    known={}
    for pair,v in db.items():
        for x in (pair,*pair,v):
            known[id(x)]=sys.getsizeof(x)
    return sys.getsizeof(db)+sum(known.values())


def speed(kernel,db,q):
    ref=direct(db,q)
    check(kernel.run(q)==ref,'warmup')
    samples=[[],[]]
    calls=(kernel.run,lambda batch:direct(db,batch))
    for i in range(9):
        for k in ([0,1] if i%2==0 else [1,0]):
            t=now()
            trial=calls[k](q)
            samples[k].append(now()-t)
            check(trial==ref,'timed output')
    def summary(x):
        return dict(min=min(x),median=statistics.median(x),max=max(x))
    return dict(n=len(q),runs=9,indexed=summary(samples[0]),dictionary=summary(samples[1]),
                indexed_over_dictionary=statistics.median(samples[0])/statistics.median(samples[1]))


def english_queries(parser,rows,key,report):
    distinct=set()
    admitted=declined=long=single=0
    heldout=[]
    start=now()
    for i,row in enumerate(rows):
        q=row['questions']
        traces=[parser.parse(s) for s in q]+[parser.consensus(q)]
        for idx,trace in enumerate(traces):
            use=idx<3 and (key=='T' or i>=200)
            single+=int(use)
            if trace is None:
                declined+=int(use)
            elif len(trace[1])>4:
                long+=int(use)
            else:
                program=number(trace[0],'Q'),tuple(number(p,'P') for p in trace[1])
                distinct.add(program)
                if use:
                    heldout.append(program)
                    admitted+=1
    paths=sorted(distinct)
    check(len(paths)==report['distinct_inputs'],'English programs')
    return paths,heldout,dict(parse_seconds=now()-start,unique=len(paths),heldout=single,
                              admitted=admitted,abstained=declined,over_limit=long)


def english_reference(kernel,queries,heads,bias,report):
    # Resident.evaluate hashes h, concatenated heads and terminals in minibatch order.
    h,hits=kernel.run(queries,trace=True)
    bindings=[sha256() for _ in range(3)]
    for begin in range(0,len(h),256):
        end=min(len(h),begin+256)
        hidden=np.pad(h[begin:end],((0,0),(0,kernel.d-USED)))
        bindings[0].update(hidden.data)
        bindings[1].update(np.concatenate([hidden@w.T+b for w,b in zip(heads,bias)],axis=1).data)
        for j,g,n,*_ in kernel.layers:
            lo,hi=kernel.locations[j]
            at,ids=hits[g]
            use=(ids>=lo)&(ids<hi)&(at>=begin)&(at<end)
            state=np.broadcast_to(kernel.state[:,0,None,None],(2,len(hidden),kernel.d)).copy()
            state[:,at[use]-begin,ids[use]-lo]=kernel.state[:,1,None]
            bindings[2].update(state.data)
    actual=[h.hexdigest() for h in bindings]
    return dict(sha256=actual,matches=[a==b for a,b in zip(actual,report['forward'])])


def perturb_output(kernel,q):
    # Hold the index and sign keys fixed. Intervene on values actually selected.
    h,hits=kernel.run(q,trace=True)
    initial=decode(h,q)
    ids=np.unique(hits[0][1])
    altered=kernel.rows.copy()
    altered[ids,50:]*=-1
    saved=kernel.rows
    try:
        kernel.rows=altered
        other=kernel.run(q)
    finally:
        kernel.rows=saved
    seen=sum(bool(p) for p in initial)
    affected=sum(a!=b for a,b in zip(initial,other))
    check(affected==seen and kernel.run(q)==initial,'output dependence')
    return dict(columns=len(ids),paths_with_first_step=seen,changed_paths=affected,restored=True)


def world(kitdata,reference_dir,key,size,db,q,eng,heldout,eref):
    legacy=reference(reference_dir,size,key)
    meta,x,heads,bias=get_cache(kitdata/f'{size}_{key}.npz')
    check(meta['world']==key and meta['size']==size and
          legacy['metrics']['edited']==meta['edited'],'source mismatch')
    t=now()
    kernel=Kernel(meta,x)
    index_time=now()-t
    timing=speed(kernel,db,q)
    semantic=kernel.run(q)
    check(path_sha(semantic)==legacy['digest'],'structured path digest')
    comparison=kernel.structured_check(q,heads,bias,legacy['metrics'])
    full_english=kernel.run(eng)
    check(full_english==direct(db,eng),'English distinct programs')
    h,_=kernel.run(eng,trace=True)
    check(original_decode(h[:,None],eng)==full_english,'original decoder')
    admitted=kernel.run(heldout)
    check(admitted==direct(db,heldout),'English questions in order')
    resolved=sum(len(t)==len(p[1]) for t,p in zip(admitted,heldout))
    counts=eref['heldout']['single']
    check(resolved==counts['correct']+counts['wrong'],'English coverage')
    english=dict(distinct_sha256=path_sha(full_english),heldout_resolved=resolved,
                 admitted_sha256=path_sha(admitted),dictionary_disagreements=0)
    if size=='0.1B':
        english['resident']=english_reference(kernel,eng,heads,bias,eref)
        check(english['resident']['matches'][0],'old hidden mismatch')
    else:
        # No full-sized English reference for these widths. Scan all active rows.
        complete,observed=kernel.scan(eng)
        check(complete.tobytes()==h.tobytes(),'large English exhaustive equivalence')
        english['exhaustive_hidden']=sha(complete.data)
        english['exhaustive_seconds']=observed['seconds']
    return dict(physical=meta,timing=timing,index_seconds=index_time,index_bytes=kernel.index_bytes,
                structured=comparison,structured_output_sha=path_sha(semantic),
                dictionary_disagreements=0,english=english,
                intervention=perturb_output(kernel,q),clock=sensitivity(kernel,q),peak_kib=peak())


def run(cache,source,evidence,key,sizes):
    check(os.environ.get('OPENBLAS_NUM_THREADS')=='1','set single-thread BLAS')
    rows=records(source,key)
    keys,b,e=tables(rows)
    db={**b,**e}
    q=questions(rows)
    check(len(keys)==len(db),'world keys')
    report=json.loads((evidence/f'E_{key}.json').read_bytes())
    parser=Parser.from_folder(source)
    eng,heldout,stats=english_queries(parser,rows,key,report)
    del parser,rows
    result={s:world(cache,evidence,key,s,db,q,eng,heldout,report) for s in sizes}
    check(len({r['english']['admitted_sha256'] for r in result.values()})==1,'cross-scale answers')
    return dict(graph=key,keys=len(db),dictionary_bytes=dictionary_bytes(db),sizes=result,
                numpy=np.__version__,python=sys.version.split()[0],threads=1,
                envelope=envelope(),english_queries=stats)


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    for name in ('cache','source','evidence'):
        cli.add_argument(name,type=Path)
    cli.add_argument('key',choices=PINS)
    cli.add_argument('--sizes',nargs='+',choices=SIZES,default=SIZES)
    print(json.dumps(run(**vars(cli.parse_args())),sort_keys=True,indent=2,allow_nan=False))
