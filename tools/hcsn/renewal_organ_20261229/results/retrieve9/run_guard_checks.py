"""Independent synthetic deployment probe and worst-case ceiling witness."""
from pathlib import Path
import sys,time,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from run_event_checks import np, itertools, reference, digest, FIELDS, challenge, prior, scrambled
from event_gate import GuardedBank

def weak():
    raw=np.eye(20,dtype='f4')
    def form(w):
        return np.repeat(raw[0]+np.float32(.16)*raw[list(w)],4,axis=0)
    bank=[form(w)for w in itertools.permutations(range(1,7))]
    clips=[np.vstack((np.repeat(raw[10:11],8,axis=0),x,np.repeat(raw[11:12],8,axis=0)))for x in bank]
    return bank,clips,np.arange(len(bank)),np.tile([8,32],(len(bank),1))

def mixed():
    bank,clips,ids,limits=challenge('warp',2026122918,128)
    raw,queries,y,spans=scrambled(seed=2026122919,n=128)
    x=np.random.default_rng(2026122920).permutation(len(clips)+len(y))
    rows=clips+queries
    return bank+raw,[rows[k] for k in x],np.r_[ids,y+len(bank)][x],np.vstack((limits,spans))[x]

def run(lib,engine,case,marked=False):
    bank,clips,ids,span=case
    b=GuardedBank(engine,bank,lib['frames'],lib['choose'],lib['forward'])
    if marked:
        y,p=b.event.Y.data
        assert np.all(np.diff(p)==1) and np.all(y==y[0])
    results={};timing={}
    specs=['span','dual','gate']
    for key in specs:
        tic=time.monotonic()
        if key=='span':
            chunks=[prior(lib,engine,bank,clips[i:i+128],True)[0] for i in range(0,len(ids),128)]
            results[key]={k:np.concatenate([r[k] for r in chunks]) for k in FIELDS}
        if key=='dual': results[key]=b.event.batches(clips,event_bounds=True)
        if key=='gate': results[key]=b.batches(clips)
        timing[key]=round(time.monotonic()-tic,6)
    routes=b.route(clips)
    for name,flag in [('span',False),('dual',True)]:
        for k in FIELDS:
            assert np.array_equal(results['gate'][k][routes==flag],results[name][k][routes==flag])
    data={}
    for key,r in results.items():
        out={}
        for m in (1,10,16):
            now=np.any(r['ids'][:,:m]==ids[:,None],axis=1)
            old=np.any(results['span']['ids'][:,:m]==ids[:,None],axis=1)
            out['top'+str(m)]={'hits':int(now.sum()),'gain':int((now&~old).sum()),'harm':int((old&~now).sum())}
        out['exact_first']=int(np.sum((r['ids'][:,0]==ids)&(r['start'][:,0]==span[:,0])&
                                              (r['end'][:,0]==span[:,1])))
        data[key]=out
    return dict(n=len(ids),w=len(bank),gate_event=int(routes.sum()),all_outputs_match=True,arms=data),timing

def fullsize(lib,engine):
    rng=np.random.default_rng(2026122921)
    a=rng.normal(size=(43234,6,20)).astype('f4')
    bank=list(np.repeat(a,4,axis=1))
    ids=[123,4000,31013,43232]
    clips=[np.vstack((bank[7][:8],bank[k],bank[15][-8:]))for k in ids]
    tic=time.monotonic()
    g=GuardedBank(engine,bank,lib['frames'],lib['choose'],lib['forward'])
    setup=time.monotonic()-tic
    tic=time.monotonic()
    old,_,coarse,fine=prior(lib,engine,bank,clips,True)
    oldwall=time.monotonic()-tic
    tic=time.monotonic()
    new,info=g.event.propose(clips,details=True,event_bounds=True)
    elapsed=time.monotonic()-tic
    assert info['coarse_cells']<=coarse and info['fine_cells']==fine
    return dict(rows=len(ids),size=len(bank),event_cells=[info['coarse_cells'],info['fine_cells']],
                old_cells=[coarse,fine],old_first=int(np.sum(old['ids'][:,0]==ids)),
                new_first=int(np.sum(new['ids'][:,0]==ids))),dict(event_setup=round(setup,6),
                    event_cached=round(elapsed,6),span_uncached=round(oldwall,6))
def main():
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else HERE.parent/'seek9'
    lib=reference(root);engine=lib['Search'](1)
    obj={};times={}
    for name,case in [('mixed',mixed),('weak',weak)]:
        row,elapsed=run(lib,engine,case(),name=='weak')
        obj[name]=row;times[name]=elapsed
        print(name,json.dumps(row),flush=True)
    row=obj['weak']
    assert row['arms']['dual']['top16']['hits']==160
    assert row['arms']['gate']['top16']['hits']==720
    assert 0<obj['mixed']['gate_event']<obj['mixed']['n']
    obj['fullsize'],times['fullsize']=fullsize(lib,engine)
    obj['source']={k:digest(HERE/k) for k in ('event_gate.py','run_guard_checks.py',
                       'event_retrieve.py','event_seek.c','run_event_checks.py')}
    for name,data in [('gate_checks.json',obj),('gate_seconds.json',times)]:
        (HERE/name).write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
