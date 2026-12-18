"""Extract held-out partitions from the same raw archive, with actual phase-level shared forward charges."""
import sys
from pathlib import Path
MATCH=Path(__file__).resolve().parent
FRONTIER=MATCH.parent/'frontier'
if not (FRONTIER/'separate.py').is_file():FRONTIER=MATCH.parent/'cand_frontier20'
sys.path.insert(0,str(FRONTIER.resolve()))
from separate import *
import resource

def clock():return time.process_time(),time.perf_counter()
def elapsed(start):
    return [round(a-b,7) for a,b in zip(clock(),start)]
def rss():return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
def emit(name,obj,verify,volatile=()):
    if verify:
        other=json.loads((MATCH/(name+'.json')).read_text())
        for z in [other,obj]:
            for k in volatile:z.pop(k)
        assert obj==other
        print('verified',name)
    else:print(json.dumps(obj,sort_keys=True,separators=(',',':')))

def split_old(x,split,idx):
    old=np.flatnonzero(split==0)
    rng=np.random.default_rng([100,1301])
    o=rng.permutation(old)
    assert np.array_equal(np.sort(o[2000:3000]),idx[2568:])
    return np.sort(o[:1000]),np.sort(o[1000:2000]),np.sort(o[2000:3000]),np.sort(o[3000:])

def make_groups(d,split,idx):
    train,dev,fixed,unused=split_old(d['x'],split,idx)
    groups=dict(trainold=train,trainnew=np.flatnonzero(np.isin(split,[1,2])),
              devold=dev,devnew=np.flatnonzero(split==3),
              testold=fixed,testnew=np.flatnonzero(split==4),otherold=unused)
    assert np.array_equal(np.sort(np.concatenate(list(groups.values()))),np.arange(20910))
    assert np.array_equal(groups['testnew'],idx[:2568])
    return groups

def modeldict(p,t):
    bridge=dict(p)
    bridge[EMB]=t[EMB]
    assert support(p,bridge)==80
    return dict(raw=p,embed=bridge,edited=t)

def build(args):
    start=clock()
    p,t,d,s,idx=inputs(args.archive,args.index)
    groups=make_groups(d,s,idx)
    x=d['x']
    truth=d['y'][x==3].reshape(-1,48)
    md=modeldict(p,t)
    desc=dict(models={k:canonical(v) for k,v in md.items()},groups={},blocks={})
    root=args.work
    root.mkdir(exist_ok=True)
    assert not any(root.iterdir())
    logs=dict(load=elapsed(start),forward={})
    fixed={k:{} for k in ('raw','edited')}
    for key,ids in groups.items():
        xs=x[ids]
        old=key.endswith('old')
        assert np.all((xs==7).any(1)!=old)
        gs=dict(ids=ids)
        for name in (['raw'] if old else ['raw','edited']):
            b=clock()
            path=root/(key+'_'+name+'.npy')
            H=np.lib.format.open_memmap(path,mode='w+',dtype='<f8',shape=(len(ids),48,128))
            choices=np.zeros((len(ids),59),dtype='u1')
            extra=np.zeros_like(choices)
            for i,z in enumerate(batches(xs,md[name])):
                sel=slice(i*SIZE,i*SIZE+len(z))
                mask=xs[sel]==3
                H[sel]=z[mask].reshape(len(z),48,128)
                choices[sel]=logits(z,md[name]).argmax(2)
                if old:extra[sel]=logits(z,t).argmax(2)
                if (i+1)%256==0:print(key,name,(i+1)*SIZE,file=sys.stderr,flush=True)
            stamp=key+'_'+name
            logs['forward'][stamp]=elapsed(b)
            H.flush()
            desc['blocks'][stamp]=file_sha(path)
            if old:
                gs['oldref']=choices[xs==3].reshape(-1,48)
                assert np.array_equal(gs['oldref'],extra[xs==3].reshape(-1,48))
            if key.startswith('test'):
                fixed[name][key]=choices
                if old:fixed['edited'][key]=extra
            print(stamp,len(ids),logs['forward'][stamp],file=sys.stderr,flush=True)
        # The old targets used for training and selection are original predictions only.
        if not old or key.startswith(('test','other')):gs['target']=truth[ids].astype('u1')
        else:gs['target']=gs['oldref']
        np.savez(root/(key+'.npz'),**gs)
        desc['groups'][key]=dict(count=len(ids),digest=canonical(gs))
    # Store labels of all old rows for end-stage reporting, outside the fitting packages.
    old=np.flatnonzero(s==0)
    np.savez(root/'audit.npz',old=old,truth=truth[old])
    desc['audit_sha']=canonical(dict(old=old,truth=truth[old]))
    published=json.loads((SCAN_PACKAGE/'evaluation.json').read_text())['table']
    for name,g in fixed.items():
        h=canonical(dict(new=g['testnew'].astype('i8'),old=g['testold'].astype('i8')))
        assert h==(PRED_PARENT if name=='raw' else published['picks_257']['sha'])
    logs['total']=elapsed(start)
    logs['peak_rss_kib']=rss()
    desc['timing']=logs
    (root/'ready.json').write_text(json.dumps(desc,sort_keys=True))
    return desc

def CLI():
    p=parser()
    p.set_defaults(work=MATCH/'cache')
    return p
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    args=CLI().parse_args()
    emit('preparation',build(args),args.verify,['timing'])
