"""Training-only replay, no data exports. Python 3 + NumPy + gcc/OpenMP."""
from pathlib import Path
import sys,time,json,hashlib,ast,tempfile,os
HERE=Path(__file__).resolve().parent
if len(sys.argv)!=7:raise ValueError('OLD_SOURCE EVENT_SOURCE TRAIN_DIR GALLERY_NPZ GALLERY_DICT SPAN_598_NPZ')
old,event,train,clips_path,dictionary,cache=map(lambda s:Path(s).resolve(),sys.argv[1:])
sys.path.insert(0,str(event))
from run_event_checks import reference, np, FIELDS, REFERENCE
from event_gate import GuardedBank
# Keep even the original dynlib compiler's scratch files inside the independent run directory.
os.environ['TMPDIR']=str(HERE)
tempfile.tempdir=str(HERE)
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()
def pin(p,expected):
    if sha(p)!=expected:raise ValueError('source identity: '+p.name)
def read_selected(lib,path,names):
    text=path.read_text()
    tree=ast.parse(text)
    tree.body=[n for n in tree.body if (isinstance(n,ast.FunctionDef) and n.name in names)
      or (isinstance(n,ast.Assign) and ast.unparse(n.targets[0]) in names)]
    assert len(tree.body)==len(names)
    exec(compile(tree,path.name,'exec'),lib)
def run():
    started=time.monotonic()
    source=reference(old)
    source.update(file=sha,N=598)
    extra={'film_enroll.py':'e0571ba0cdf2931935b578453a1230c50d688a5fa917b2931907f0dfa95549eb',
           'film_predict.py':'5b12f4693b6879a608c2e9ad56eb7e92cdfe6aad47b7ef8f58d9f398bb41c8c3'}
    for name,value in extra.items():pin(old/name,value)
    read_selected(source,old/'film_enroll.py',{'PINS','raw'})
    read_selected(source,old/'film_predict.py',{'project'})
    read_selected(source,old/'film_seek.py',{'SCALE','CENTER','prepare'})
    # Keep Q24 SCALE for choose() separate from film_seek.prepare's 20-frame SCALE.
    prep=source['prepare']
    import types
    prep=types.FunctionType(prep.__code__,dict(source))
    source['SCALE']=1<<24
    read_selected(source,old/'film_gallery.py',{'gallery'})
    for name,value in source['PINS'].items():pin(train/name,value)
    cache_pin='35df097cba92b86a7d041f16364602c917e5949be78ed8497c8dc0b4ae1d5747'
    pin(cache,cache_pin)
    event_pins={'event_seek.c':'5f07870394c97a059fa81b36190ac38da0f8f5d6c561b58a0bbc23b7ffe444c5',
                'event_retrieve.py':'781d7bbf3158f8cc25aa687d70cb182884fe80b8afea57fe997e588669ef20e8',
                'event_gate.py':'86b73ac10eb737f7217f84bdccd90bb5fba8981e948fb908260725f80df02be7',
                'run_event_checks.py':'ff6a5ca8d20f9e6deebb22af72200913ec533ce7b9b4ba6e8f4e7fbe876c8ac3'}
    for name,value in event_pins.items():pin(event/name,value)
    # gallery() verifies both frozen file digests and numeric shape before use.
    names,raw=source['gallery']((clips_path,dictionary))
    bank=[prep(x) for x in raw]
    del raw
    q=[prep(x) for x in source['raw'](train)]
    with np.load(cache,allow_pickle=False) as z:
        O={k:z[k] for k in FIELDS}
    assert all(x.shape==(598,16) for x in O.values())
    assert all(len(set(x))==16 for x in O['ids']) and 0<=O['ids'].min()<=O['ids'].max()<len(bank)
    engine=source['Search'](4)
    index=GuardedBank(engine,bank,source['frames'],source['choose'],source['forward'],4)
    route=index.route(q)
    packet=index.event.ev.events(source['frames'](q,1))
    lengths=np.asarray(list(map(len,bank)),dtype='i8')
    qlen=np.asarray(list(map(len,q)),dtype='i8')
    assert np.array_equal(O['lengths'],lengths[O['ids']])
    cells=int(((qlen+3)//4).sum()*((lengths+3)//4).sum())
    event_cells=int(len(packet.start))*len(index.event.Y.start)
    assert event_cells<=cells
    stats=dict(rows=len(q),entities=len(bank),gate_event=int(route.sum()),
          query_clipped=int(packet.clipped.sum()),gallery_clipped=int(index.event.Y.clipped.sum()),
          span_coarse_cells=cells,event_coarse_cells=event_cells,workers=4)
    print(json.dumps(stats),flush=True)
    (HERE/'preflight.json').write_text(json.dumps(stats,indent=2)+'\n')
    setup=time.monotonic()-started
    rows=[];masks=[];heads=[];fine=0;coarse=0
    tic=time.monotonic()
    for i in range(0,len(q),32):
        # The dual high-margin path is disabled by design if every query
        # in a batch (or every gallery row) is clipped. Use just its exact
        # additive recurrence in that case. Recheck the first batch directly.
        use_sum=packet.clipped[i:i+32].all() or index.event.Y.clipped.all()
        block,aux=index.event.propose(q[i:i+32],True,event_bounds=True,
              metric='sum' if use_sum else 'dual',promote=not use_sum)
        if use_sum and i==0:
            ref,ref_aux=index.event.propose(q[:32],True,event_bounds=True)
            assert all(np.array_equal(ref[k],block[k]) for k in FIELDS)
            assert all(np.array_equal(ref_aux[k],aux[k]) for k in
                 ['candidate','event_cost','event_start','event_end','strong'])
        assert all(len(set(x))==16 for x in block['ids'])
        rows.append(block)
        masks.append(aux['strong'])
        heads.append(aux['candidate'])
        fine+=aux['fine_cells']
        coarse+=aux['coarse_cells']
        print('batch',min(i+32,len(q)),round(time.monotonic()-tic,2),flush=True)
    assert coarse==event_cells
    stats['event_fine_cells']=fine
    V={k:np.concatenate([r[k] for r in rows]) for k in FIELDS}
    strong=np.concatenate(masks)
    stats['strong_event']=int(strong.sum())
    C=np.concatenate(heads)
    stats['event_starved_rows']=int(np.sum(~np.any(V['ids'][:,:,None]==O['ids'][:,None,:],axis=(1,2))))
    stats['overlap16']=int(np.sum(np.any(V['ids'][:,:,None]==O['ids'][:,None,:],axis=2)))
    # No new retrieval on rejected rows: recover exactly the prior stored answer there.
    G={k:np.where(route[:,None],V[k],O[k]) for k in FIELDS}
    assert all(np.array_equal(G[k][~route],O[k][~route]) for k in FIELDS)
    # Explicit two-pass ablations. Their cost includes both front ends.
    def blend(slots):
        out=[]
        for a,b in zip(O['ids'],V['ids']):
            novel=[x for x in b if x not in a[:10]]
            x=list(a[:10-slots])+novel[:slots]+list(a[10-slots:])+novel[slots:]
            x=list(dict.fromkeys(x))
            assert len(set(x[:16]))==16
            out.append(x[:16])
        return np.array(out)
    primary={'old':O['ids'],'gate':G['ids'],'event':V['ids'],
             'dual_extra1':blend(1),'dual_extra2':blend(2)}
    # Equal entity score rule on both views using only observed lengths and endpoints.
    def cost(r):
        t=r['lengths'].astype('f8')
        rho=np.minimum(1.,np.abs(np.log((r['end']-r['start']+1.)/(t+1.))))
        return r['score'].astype('f8')+1/np.sqrt(t)+.20*rho
    def ranks(a,b):
        return np.take_along_axis(a,np.argsort(np.rint((1<<24)*b),axis=1,kind='stable'),axis=1)
    primary['old_geometry']=ranks(O['ids'],cost(O))
    primary['event_geometry']=ranks(V['ids'],cost(V))
    pooled=ranks(np.hstack((O['ids'],V['ids'])),np.hstack((cost(O),cost(V))))
    primary['union_geometry']=np.stack([list(dict.fromkeys(row))[:16]for row in pooled])
    assert all(v.shape==(598,16) for v in primary.values())
    ready=time.monotonic()
    # Only now decode ground-truth entities. No question text is given to the candidate generator.
    table={name:i for i,name in enumerate(names)}
    subjects,forms=zip(*(source['project'](json.loads(line)) for line in
                         (train/'train_questions.jsonl').read_text().splitlines()))
    gold=np.array([table[k] for k in subjects])
    assert len(gold)==598 and len(set(forms))==521
    def hit(v,k):return np.any(v[:,:k]==gold[:,None],axis=1)
    assert hit(O['ids'],1).sum()==366 and hit(O['ids'],16).sum()==519
    init=np.arange(len(gold))<288
    masks={'all':np.ones(598,bool),'prior':init,'new':~init,
           'novel':~np.isin(gold,gold[init]),'short':lengths[gold]<=24,
           'long':lengths[gold]>24}
    masks['novel_short']=masks['short']&masks['novel']
    report={}
    for label,m in masks.items():
        row=dict(n=int(m.sum()),subjects=len(set(gold[m])),gate_count=int(route[m].sum()),
                 event160=int((m&hit(C,160)).sum()))
        row['arms']={}
        for tag,a in primary.items():
            metrics={}
            for k in (1,10,16):
                ok=hit(a,k);prior=hit(O['ids'],k)
                first=np.bincount(gold[m])
                average=np.bincount(gold[m],weights=ok[m].astype(float))
                metrics[str(k)]={'hits':int((ok&m).sum()),'gains':int((ok&~prior&m).sum()),
                  'losses':int((prior&~ok&m).sum()),'macro_ppm':round(1e6*np.mean(average[first>0]/first[first>0])) if m.any() else None}
            row['arms'][tag]=metrics
        row['both_union_unsorted']={str(k):int(((hit(O['ids'],k)|hit(V['ids'],k))&m).sum()) for k in (1,10,16)}
        report[label]=row
    obj=dict(scope='598 published training clips only. Point estimates, no independent test.',
        stats=stats,results=report,sources={**REFERENCE,**extra,**event_pins,Path(__file__).name:sha(Path(__file__))},
        inputs={**source['PINS'],'span598.npz':cache_pin,
           'kb_entity.npz':'c8d5cd7924ed80208be621d8b27f8c1c90d01ec43525c2a5dea3d22f3a16f0fc',
           'kb_entity_dict.txt':'9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'})
    (HERE/'train_metrics.json').write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
    (HERE/'train_timing.json').write_text(json.dumps(dict(setup_seconds=setup,retrieval_and_fusion_seconds=ready-tic,
                  seconds=time.monotonic()-started),indent=2)+'\n')
    print(json.dumps(report['all']),flush=True)
if __name__=='__main__':run()
