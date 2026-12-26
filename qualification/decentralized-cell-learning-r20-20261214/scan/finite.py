"""Finite-domain exact one-coordinate certificate for the frozen 80-coordinate input edit."""
from sparse import *

def order32(x):
    a=np.asarray(x,dtype='f4').view('u4')
    return np.where(a&0x80000000,~a,a^0x80000000)

def value32(key):
    k=np.asarray(key,dtype='u4')
    return np.where(k&0x80000000,k^0x80000000,~k).view('f4')

def cutpoints(s,rival,rival_id):
    # For each slot find the first ordered float32 bias for which jump wins, including ties.
    lo=np.full(s.shape,order32(-256),dtype='u4')
    hi=np.full(s.shape,order32(256),dtype='u4')
    def wins(q):
        t=(s+value32(q).astype('f8')).astype('f4')
        return (t>rival)|((t==rival)&(rival_id>3))
    assert not wins(lo).any() and wins(hi).all()
    for _ in range(32):
        mid=lo+((hi-lo)>>1)
        yes=wins(mid)
        hi=np.where(yes,mid,hi)
        lo=np.where(yes,lo,mid)
    assert (hi==lo+1).all() and wins(hi).all() and not wins(lo).any()
    return hi

def intervals(cut,other,target):
    lo=np.where(target==3,cut,0).max(1)
    hi=np.where(target!=3,cut,np.uint32(0xffffffff)).min(1)
    impossible=((target!=3)&(other!=target)).any(1)
    return np.where(impossible,np.uint32(0xffffffff),lo),hi,impossible

def depth(lo,hi):
    good=lo<hi
    a,b=np.sort(lo[good]),np.sort(hi[good])
    if not len(a):return 0
    n=np.searchsorted(a,a,'right')-np.searchsorted(b,a,'right')
    return int(n.max())

def part(x,y,m,tests,old):
    rows={h:[] for h in tests}
    total=0
    for i,H in enumerate(batches(x,m)):
        a=i*SIZE
        b=a+len(H)
        out=x[a:b]==3
        hpos=H[out].reshape(len(H),48,128)
        full=logits(H,m)
        base_pred=full.argmax(2)
        ref=base_pred[out].reshape(len(H),48)
        if old:assert (x[a:b]!=7).all()
        target=y[a:b][out].reshape(len(H),48)
        comp=full.copy()
        comp[:,:,3]=-np.inf
        comp=comp[out].reshape(len(H),48,7)
        other=comp.argmax(2)
        rival=comp.max(2)
        for name,p in tests.items():
            s=(H@p[HEAD].astype('f8').T)[:,:,3][out].reshape(len(H),48)
            cut=cutpoints(s,rival,other)
            actual=logits(H,p).argmax(2)
            pred=actual[out].reshape(len(H),48)
            v=order32(p[BIAS][3])
            assert np.array_equal(np.where(v>=cut,3,other),pred)
            lo,hi,impossible=intervals(cut,other,target)
            assert np.array_equal((v>=lo)&(v<hi),(target==pred).all(1))
            lock_lo,lock_hi,bad=intervals(cut,other,ref)
            assert not bad.any() and (lock_lo<lock_hi).all() if old else True
            changed=(pred!=ref).sum(1)
            record=[lo,hi,impossible,lock_lo,lock_hi,(target!=pred).sum(1),changed,(actual!=base_pred).sum(1)]
            rows[name].append(np.column_stack(record).astype('i8'))
        total+=len(H)
        if total%2048==0:print('old' if old else 'jump',total,flush=True,file=sys.stderr)
    return {k:np.vstack(v) for k,v in rows.items()}

def run(archive,index):
    p,_,_,_,_,_=load(archive,index)
    files=Files(archive,index)
    source=lines(files.get(SCAN+'tasks.txt'))
    index={name:i for i,name in enumerate(sorted(source))}
    old=encode([k for k in index if 'jump' not in k.split()],source,index)
    new=encode([k for k in index if 'jump' in k.split()],source,index)
    assert (len(old['x']),len(new['x']))==(13203,7707)
    grid=json.loads((ROOT/'sparse.json').read_text())['grid']
    tests={str(r['h']):apply(p,r) for r in grid if r['k']==80 and r['h'] in (0,8,16,128)}
    m=edited(p,80,0,p[BIAS][3])
    start=time.process_time()
    summary={}
    for name,dataset,net in (('old',old,p),('new',new,m)):
        summary[name]=part(dataset['x'],dataset['y'],net,tests,name=='old')
    records={}
    for name,model in tests.items():
        before=summary['old'][name]
        after=summary['new'][name]
        joint=np.vstack([before,after])
        current=order32(model[BIAS][3])
        lo=int(before[:,3].max())
        hi=int(before[:,4].min())
        preserved=lo<=current<hi
        assert bool(preserved)==bool((before[:,6]==0).all())
        optimum=depth(joint[:,0],joint[:,1])
        assert optimum>=(joint[:,5]==0).sum()
        stat=dict(model=canonical(model),old_n=len(before),new_n=len(after),
                  n=len(joint),correct=int((joint[:,5]==0).sum()),
                  old_correct=int((before[:,5]==0).sum()),new_correct=int((after[:,5]==0).sum()),
                  old_changed_supervised=int(before[:,6].sum()),old_changed_all=int(before[:,7].sum()),
                  upper_exact_bias=optimum,
                  upper_exact_locked_bias=depth(np.maximum(joint[:,0],lo),np.minimum(joint[:,1],hi)),
                  unavoidable_nonjump=int(joint[:,2].sum()),empty_intervals=int((joint[:,0]>=joint[:,1]).sum()),
                  locked=bool(preserved),old_lock_low_key=lo,old_lock_upper_exclusive_key=hi,
                  bias=float(model[BIAS][3]),max_locked_bias=float(value32(hi-1)))
        records[name]=stat
    return dict(records=records,cpu_seconds=round(time.process_time()-start,6))

if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=options()
    out=run(args.archive,args.index)
    if args.verify:
        assert out['records']==json.loads((ROOT/'finite.json').read_text())['records']
        print('verified finite intervals')
    else:print(json.dumps(out,sort_keys=True,indent=2))
