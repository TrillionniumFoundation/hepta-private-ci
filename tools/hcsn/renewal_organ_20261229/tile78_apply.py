"""Recompute four generation-specific local patches with HIA and read back in HIA."""
from pathlib import Path
from hashlib import sha256
import sys,json,time
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from tile78_native import Editor,ELF,test
from film_span_guard import load,CACHE,geometry,apply_extra,exact_domain,roles,N,BASE,CUTS
from film_guard598 import Min,weight,assignment,pick
from film_ear import mm,Cinema,read,check,dump,file
def fit(q,op,editor,mode,links,bits):
    seq=assignment()
    E,D=geometry(q,mode,seq,True)
    zero=np.zeros(N,dtype='<i8')
    address=np.arange(N)
    records=[]
    log=[]
    def select(n):
        W=weight(bits,zero,address<n)
        return pick(op,E,D,links,W)
    prior=select(BASE)
    for a,b in zip(CUTS,CUTS[1:]):
        seen=seq[:a]
        new=editor.edit(E,D,q['ids'],links,bits,a,b,prior,seen)
        records.extend(new)
        paid=apply_extra(D,q['ids'],new)
        result=select(b)
        rollback=select(a)
        for key in ('cost','who','role'):
            check(np.array_equal(prior[key][seen],result[key][seen]),'no regression')
        for key in ('cost','who','role','rank'):
            check(np.array_equal(prior[key],rollback[key]),'revert')
        log.append(dict(prior=a,new=b-a,changes=len(new),writes=paid,
             maximum=max((v for _,_,v in new),default=0),
             decisions=sha256(b''.join(result[k].astype('<i8').tobytes()for k in ('cost','who','role','rank'))).hexdigest(),
             rollback=N))
        prior=result
    return dict(bias=zero.tolist(),extra=sorted(records)),log
def run(folder,proj,dictionary,cache,ctx,tile,out):
    tic=time.monotonic()
    ok=test(Editor(tile))
    names,labels,_,_,allowed,tag=roles(folder,proj,dictionary)
    q=load(cache,CACHE)
    graph=Cinema(read(proj,'kb.txt'),mm.CarryNative())
    bits,links=exact_domain(graph,labels,names,q['ids'],allowed)
    check(graph.bank.fingerprint()==graph.start,'unchanged')
    op=Min(ctx)
    editor=Editor(tile)
    bank={}
    report={}
    for mode,key in [('mixed','spanlocal'),('raw','spanraw')]:
        bank[key],report[key]=fit(q,op,editor,mode,links,bits)
    # Compare only after all native writes and replays.
    path=HERE/'weights'/'film_span_local.json'
    check(file(path)=='2d37828193626ebae7174bd6169f76d1aaee7ad1c2f1eea1fe3fb136c8deed36','reference')
    expected=json.loads(path.read_bytes())
    check(expected['graph']==graph.start and expected['table']==tag,'keys')
    for k in bank:check(expected['patches'][k]==bank[k],'patches')
    snap=dict(schema='hepta.subject.adjust.v1',graph=graph.start,train=CACHE,table=tag,patches=bank)
    return dict(source=file(Path(__file__)),reference=file(path),elf=ELF,unit=ok,train=CACHE,
             weights=dump(out,snap),native=dict(calls=editor.calls,rows=editor.rows,updates=editor.rows*78),
             picks=op.rows,compares=op.rows*N,stages=report,elapsed=time.monotonic()-tic)
if __name__=='__main__':print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
