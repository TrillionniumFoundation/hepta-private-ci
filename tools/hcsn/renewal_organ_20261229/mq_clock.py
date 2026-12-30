"""Causal integer-address relay via the frozen dual-clock HCSN slice."""
import sys,time,os,json
from pathlib import Path
os.environ['OPENBLAS_NUM_THREADS']='1'
sys.path.insert(0,str(Path(__file__).resolve().parent))
import core_small as core
from core_small import np
import mq_runner as r
from mq_runner import check,file,mem,hia,facts
ORIGINAL='6772a26da57ed22b75acdf1f8d58bee5cf8b4ce32913609958cf7c74d4323e9a'
def encoded(keys):
    nums=[]
    for x,p in keys:
        i=mem.qid(x);j=int(p[1:])
        check(p=='P'+str(j) and 0<j<65536,'property')
        nums.append(i|(j<<48))
    return np.asarray(nums,dtype='<u8').view('u1').reshape(-1,8)
def frame(b):
    raw=np.unpackbits(b,axis=1,bitorder='little').astype('i4')
    # Seven parity bits per byte. Their role is detection, not authorization.
    a=raw.reshape(-1,8,8)
    parity=((a[:,:,1:]+a[:,:,:1])&1).reshape(-1,56)
    return np.column_stack((raw,1-raw,parity)).astype(float)*.5-.25
def recover(h):
    x=h[:,:184]
    a=(x>0).astype('u1')
    b=np.packbits(a[:,:64],axis=1,bitorder='little')
    ref=frame(b)
    delta=abs(x-ref).max(1)
    ok=np.isfinite(delta)&(delta<.125)
    raw=b.copy().view('<u8').ravel()
    return [('Q'+str(int(k)&((1<<48)-1)),'P'+str(int(k)>>48)) if valid else None
            for k,valid in zip(raw,ok,strict=True)],delta
def faults(m):
    samples=[('Q'+str(10+j),'P'+str(1000+j)) for j in range(184)]
    z=frame(encoded(samples))
    h=m.forward(z)
    good,err=recover(h)
    check(good==samples,'clean')
    attacks={}
    for k in ('one_bit','zero_first','zero_last','wrong_last','intact_replay'):
        v=z.copy()
        if k=='one_bit':v[np.arange(len(z)),np.arange(184)]*=-1
        if k=='zero_first':v[:,:64]=0
        if k=='zero_last':v[:,64:]=0
        if k=='wrong_last':v[:,64:]=np.roll(z[:,64:],1,axis=0)
        if k=='intact_replay':v=np.roll(v,1,axis=0)
        observed,_=recover(m.forward(v))
        attacks[k]=sum(o is not None for o in observed)
        if k!='intact_replay':check(not attacks[k],'fault detection')
        else:check(observed==samples[-1:]+samples[:-1],'replay exposure')
    return dict(trials_each=184,accepted=attacks,clean_error=float(err.max()))
def chain(jobs,stem):
    steps=0
    addresses=[]
    states=[None if task is None else task[0] for _,task,_ in jobs]
    err=0.
    margins=1.
    transfer=0.
    for depth in range(4):
        active=[i for i,(_,task,_) in enumerate(jobs) if states[i] is not None and depth<len(task[1])]
        for j in range(0,len(active),96):
            ids=active[j:j+96]
            keys=[(states[i],jobs[i][1][1][depth]) for i in ids]
            if stem is not None:
                t=time.monotonic()
                z=frame(encoded(keys))
                h=stem.forward(z)
                parsed,delta=recover(h)
                err=max(err,float(delta.max()))
                margins=min(margins,float(abs(h[:,:184]).min()))
                transfer+=time.monotonic()-t
                check(all(k is not None for k in parsed),'reject')
            else:parsed=keys
            # Only the decoded identifiers are used as inputs to HIA.
            answers=[jobs[i][0].get(k) for i,k in zip(ids,parsed,strict=True)]
            check(parsed==keys,'relay')
            for i,u in zip(ids,answers,strict=True):states[i]=u
            steps+=len(ids)
    check(states==[s for _,_,s in jobs],'recorded answers')
    return dict(steps=steps,transmitted_bits=184*steps if stem else 0,
        maximum_field_error=err,minimum_abs_field=margins if stem else None,relay_seconds=transfer)
def experiment(src,prior,patch):
    check(file(prior/'seal.json')==ORIGINAL,'seal')
    m=json.loads((prior/'seal.json').read_bytes())
    check(m['scripts']==r.sources() and file(prior/'predictions.jsonl')==m['predictions'] and m['source']==file(src),'same experiment')
    cases=facts.load(src)
    engine=hia.CarryNative()
    parent=mem.Parent(facts.graph(cases)[0],engine)
    check(parent.start==m['parent'],'body')
    jobs=[]
    children=[]
    with (prior/'predictions.jsonl').open() as f:
        for c,row in zip(cases[600:],map(json.loads,f),strict=True):
            cell=mem.Cell(parent)
            for k,v in r.requests(c)[0].items():cell.assign(k,v)
            check(row['child']==cell.fingerprint(),'rows')
            children.append(cell)
            jobs.append((cell,r.baseline(c),row['structured'][-1][0]))
            jobs.extend((cell,p['parse'],p['votes'][-1][0]) for p in row['english'])
    check(len(jobs)==9600,'coverage')
    stem=core.Slice(patch,'0.1B')
    fault=faults(stem)
    rows=[]
    for body in (None,stem,stem,None):
        calls=engine.calls
        cpu=time.process_time()
        start=time.monotonic()
        d=chain(jobs,body)
        d.update(wall=time.monotonic()-start,cpu=time.process_time()-cpu,native_calls=engine.calls-calls,dual=body is not None)
        check(d['native_calls']==d['steps'],'native')
        rows.append(d)
    for cell in children:cell.close()
    check(parent.start==parent.fingerprint(),'parent')
    return dict(cases=len(children),rows=len(jobs),fault=fault,abba=rows,
        stem=stem.parent,prior=ORIGINAL,patch=file(patch),runner=file(Path(__file__)),core=file(core.__file__),
        source=file(src),native=hia.ELF,identical=True,authenticated=False,production=False,gpu=False)
if __name__=='__main__':print(json.dumps(experiment(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
