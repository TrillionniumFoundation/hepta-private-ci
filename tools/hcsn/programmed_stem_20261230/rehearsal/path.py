"""Post-selection checks. Keep all empirical requirements explicit."""
from pathlib import Path
import json,sys,base64,zlib
import numpy as np
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from rehearsal import subsets as P, evaluate as R
from knowledge_distill.compress import D,MODES,need,sha,quant


def masks_for(x,y,full,ids,extras):
    n=len(extras)
    w,targets=full
    allbits,choose=P.switches(n)
    old=P.E.scores(x,*P.E.table(full,ids,[]))
    extra=x@w[extras].T
    checks=[P.states(s,e,targets[extras],allbits,choose).get(int(d),0)
            for s,e,d in zip(old,extra,y,strict=True)]
    return checks


def path_must_hold(full,ids,extras):
    # Correctness C_i(s) has one bit for every subset s. At step j, only
    # bits below j have already been processed. Compare the two adjacent halves.
    w,y=full
    need(np.array_equal(P.E.leaders(P.E.scores(w,w,y)),y))
    bits=masks_for(w,y,full,ids,extras)
    n=len(extras)
    allbits,_=P.switches(n)
    ok=allbits
    trace=[]
    for j,key in enumerate(extras):
        stride=1<<j
        mask=(1<<stride)-1
        harm=gain=0
        for c in bits:
            old=c&mask
            new=(c>>stride)&mask
            harm|=old&~new
            gain|=new&~old
        allowed=gain&~harm&~bits[key]&mask
        # Unselected edits are identities. Replicate this block over higher bits.
        block=mask|(allowed<<stride)
        ok&=block*(allbits//((1<<(2*stride))-1))
        trace.append(ok.bit_count())
    return ok,trace


def read_probes():
    text=(HERE.parent/'knowledge_distill/TEST.i32.z.base64').read_bytes()
    need(sha(text)=='eb88376a4a3b1d4dc896545c5b80771f172b02bdf439300318c8a789b08de7b8')
    return np.frombuffer(zlib.decompress(base64.b64decode(text.strip(),validate=True)),'<i4').reshape(2,3,10,384)

def run(data,root):
    panels,truth,k,data0=P.build(data,root)
    _,filtered=P.prefilter(panels,truth,k)
    trials=P.compile_cases(panels,truth,k)
    full,ids,_,_=P.compress(root)
    chosen=json.loads((HERE/'CHILDREN.json').read_bytes())['result']['guarded']
    rows={m:chosen[m]['add'] for m in MODES}
    probes=read_probes()
    pathmask={}
    report={}
    keep={}
    for j,m in enumerate(MODES):
        pathmask[m],stats=path_must_hold(full[m],ids[m],rows[m])
        tests=masks_for(probes[:,j].reshape(20,384).astype('i8'),np.tile(np.arange(10),2),
                        full[m],ids[m],rows[m])
        keep[m]=k[m][0]
        for test in tests:
            if test&1:
                keep[m]&=test
        report[m]=dict(history=stats,safe_paths=pathmask[m].bit_count(),probe_nonloss=keep[m].bit_count())
    used={item[2] for meta in panels for item in meta}
    xy,gold=D.pen_cell.read_rows(data,'test')
    extra=sorted(set(range(len(gold)))-used)
    need(len(extra)==1798)
    selfq=quant(D.field(D.pen(xy[extra]),'full'))
    bits=masks_for(selfq,gold[extra],full['pen'],ids['pen'],rows['pen'])
    baseline=sum(z&1 for z in bits)
    need(baseline==1267)
    extra_ok=P.condition(bits,baseline,k['pen'][0],True)
    counts={key:0 for key in ('panel','probe','remainder','path')}
    best={}
    pair_counts={}
    for o in P.extract(filtered['optical']):
        pen=filtered['pen']
        for _,_,good,base,items in trials:
            if not pen:
                break
            pen&=P.condition([a for a,b in items if (b>>o)&1],base+int(good),k['pen'][0],good)
        for name in counts:
            if name=='probe':
                pen=pen&keep['pen'] if (keep['optical']>>o)&1 else 0
            elif name=='remainder':
                pen&=extra_ok
            elif name=='path':
                pen=pen&pathmask['pen'] if (pathmask['optical']>>o)&1 else 0
            counts[name]+=pen.bit_count()
            if pen:
                p=min(P.extract(pen),key=lambda q:(q.bit_count(),q))
                trial=(p.bit_count()+o.bit_count(),p,o)
                for field in ([name,name+'_optical'] if o else [name]):
                    if field not in best or trial<best[field]:
                        best[field]=trial
                if name=='path':
                    pair_counts[str(o)]=pen.bit_count()
    need(counts['panel']==122880)
    old=P.direct(data0,0,0,panels)
    seen={}
    for key,(_,p,o) in best.items():
        version={}
        for m,bit in zip(MODES,(p,o,0),strict=True):
            add=[r for j,r in enumerate(rows[m]) if (bit>>j)&1]
            w,c=full[m]
            a=P.E.leaders(P.E.scores(w,*P.E.table(full[m],ids[m],[])))
            steps=[]
            for j,ix in enumerate(add):
                b=P.E.leaders(P.E.scores(w,*P.E.table(full[m],ids[m],add[:j+1])))
                gain=int(np.sum((b==c)&(a!=c)))
                loss=int(np.sum((b!=c)&(a==c)))
                steps.append([ix,gain,loss,bool(a[ix]!=c[ix])])
                a=b
            ok=all(g>0 and l==0 and error for _,g,l,error in steps)
            need(ok==bool((pathmask[m]>>bit)&1))
            version[m]=dict(add=add,trace=steps,valid=ok)
        score=P.direct(data0,p,o,panels)
        for (a,h,s),(a0,h0,s0) in zip(score,old,strict=True):
            need(a>a0 and np.all(np.array(h)<=h0) and np.all(np.array(s)>=s0))
        seen[key]=dict(models=version,panels=score,remainder=sum((z>>p)&1 for z in bits))
    return dict(source=sha(Path(__file__).read_bytes()),audit=report,count=counts,optical=pair_counts,
                selections=best,detail=seen,parent=old,authority='DENY_ALL',external_actions=0)


if __name__=='__main__':
    print(json.dumps(run(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
