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
sys.path.insert(0,str(HERE))
from preflight import descriptors,FEATURES,apply,threshold_rules,absolute_gate,primary_rule
pin(HERE/'preflight.py','d3d0da69803928d96507a1717691ae99187559662c13967d000ba69c321cb95d')
def grouped(gold,forms,k=5):
    """Keep each connected component of the template/entity incidence graph intact."""
    parent=list(range(len(gold)))
    def root(a):
        while parent[a]!=a:
            parent[a]=parent[parent[a]];a=parent[a]
        return a
    for values in (gold,forms):
        first={}
        for i,v in enumerate(values):
            j=first.setdefault(v,i)
            parent[root(i)]=root(j)
    parts={}
    for i in range(len(gold)):parts.setdefault(root(i),[]).append(i)
    load=np.zeros(k,dtype=int);fold=np.full(len(gold),-1,dtype=int)
    for piece in sorted(parts.values(),key=lambda p:(-len(p),p[0])):
        which=int(np.argmin(load))
        load[which]+=len(piece);fold[piece]=which
    for i in range(k):
        assert not set(gold[fold==i])&set(gold[fold!=i])
        assert not set(forms[fold==i])&set(forms[fold!=i])
    return fold,dict(parts=len(parts),largest=max(map(len,parts.values())),fold_sizes=load.tolist())

def masks(train_X,test_X,train_delta,blocks):
    """Supervised controls only receive metrics from train_X."""
    rules=threshold_rules(train_X)
    primary=primary_rule(train_X)
    cost=np.where(train_delta<0,-2,train_delta)
    choices=[]
    for rule in rules:
        selected=apply(train_X,rule)
        utility=cost*selected
        net=int((train_delta*selected).sum())
        robust=all(utility[blocks==b].sum()>=0 for b in np.unique(blocks))
        choices.append([net,int(utility.sum()),int(utility.sum()) if robust else -10**9])
    winners=[rules[int(np.argmax(col))] for col in np.array(choices).T]
    picked=dict(zip(('fit_net','fit_double_loss','fit_all_nonnegative'),winners))
    picked.update(gain_top5=primary)
    out={k:apply(test_X,v) for k,v in picked.items()}
    out['absolute']=absolute_gate(test_X)
    out['positive']=test_X[:,0]>0
    out['always']=np.ones(len(test_X),bool)
    out['never']=np.zeros(len(test_X),bool)
    return out,{k:(v[0],v[3]) for k,v in picked.items()}

def evaluate(X,gold,forms,old,event,lengths,qlen,coarse,fine):
    def hit(a,n):
        return (a[:,:n]==gold[:,None]).any(axis=1)
    checks=[(1,366,339),(10,501,441),(16,519,454)]
    for k,a,b in checks:
        assert hit(old,k).sum()==a and hit(event,k).sum()==b
    fold,meta=grouped(gold,np.asarray(forms))
    first=np.arange(len(gold))<288
    study={}
    d=hit(event,10).astype(int)-hit(old,10).astype(int)
    # Bounds on unavailable old full-resolution comparison costs for a mixed policy.
    # All 16 old IDs are among the 160 refined entries.
    shortest=np.argsort(lengths,kind='stable')[:160]
    longest=np.argsort(-lengths,kind='stable')[:160]
    def bound(pool):
        return np.array([int(lengths[o].sum()+lengths[pool[~np.isin(pool,o)][:144]].sum())
                         for o in old])*qlen
    lower=bound(shortest);upper=bound(longest)
    def summarize(flags,index):
        assert len(index)==len(flags)
        chosen=np.where(flags[:,None],event[index],old[index])
        truth=gold[index]
        result=dict(n=len(index),routed=int(flags.sum()),coarse_cells=int(coarse[index].sum()),
           fine_min=int(np.where(flags,fine[index],lower[index]).sum()),
           fine_max=int(np.where(flags,fine[index],upper[index]).sum()))
        for k,_,_ in checks:
            now=(chosen[:,:k]==truth[:,None]).any(axis=1)
            prior=hit(old,k)[index]
            a,b=int((now&~prior).sum()),int((prior&~now).sum())
            result[str(k)]=[int(prior.sum()),int(now.sum()),a,b,a-2*b]
        return result
    collective={}
    for i in range(6):
        idx=(fold==i) if i<5 else ~first
        fit=np.where(~idx)[0]
        held=np.where(idx)[0]
        flags,choice=masks(X[fit],X[held],d[fit],fold[fit])
        rows={k:summarize(v,held) for k,v in flags.items()}
        if i<5:
            for k,v in flags.items():
                collective.setdefault(k,np.zeros(len(X),bool))[held]=v
        study['split'+str(i) if i<5 else 'first288_to_next310']=dict(picks=choice,metrics=rows)
    for label,idx in [('all',np.arange(len(X))),('old288',np.where(first)[0]),
                      ('later310',np.where(~first)[0]),('short',np.where(lengths[gold]<=24)[0]),
                      ('novel',np.where(~np.isin(gold,gold[first]))[0])]:
        study['oof_'+label]={k:summarize(v[idx],idx) for k,v in collective.items()}
    return dict(groups=meta,study=study,columns=['prior','result','gain','harm','gain_minus_two_harm'],
                score_target='top10',feature_quantiles={k:np.quantile(col,[.05,.5,.95]).tolist()
                 for k,col in zip(FEATURES,X.T)})

def check_synthetic():
    rng=np.random.default_rng(2026122933)
    gold=np.arange(598)%476
    forms=np.arange(598)%521
    def ranking(h1,h10,h16):
        v=600+np.tile(np.arange(16),(598,1))
        v[:h1,0]=gold[:h1];v[h1:h10,9]=gold[h1:h10];v[h10:h16,15]=gold[h10:h16]
        return v
    report=evaluate(rng.standard_normal((598,len(FEATURES))),gold,forms,ranking(366,501,519),
                     ranking(339,441,454),np.arange(1000)+1,np.ones(598,int),
                     np.ones(598,int),np.ones(598,int))
    assert report['study']['oof_all']['always']['10'][1]==441
    print('synthetic checked',flush=True)

def run():
    check_synthetic()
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
    X=descriptors(q,source['frames'],index.event.ev)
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
    # Both outcomes retained only in RAM to evaluate multiple mutually exclusive routes.
    ready=time.monotonic()
    # Only now decode ground-truth entities. No question text is given to the candidate generator.
    table={name:i for i,name in enumerate(names)}
    subjects,forms=zip(*(source['project'](json.loads(line)) for line in
                         (train/'train_questions.jsonl').read_text().splitlines()))
    gold=np.array([table[k] for k in subjects])
    assert len(gold)==598 and len(set(forms))==521
    finer=qlen*lengths[C].sum(axis=1)
    coarse_each=((qlen+3)//4)*((lengths+3)//4).sum()
    assert finer.sum()==fine and coarse_each.sum()==event_cells==cells and packet.clipped.all()
    report=evaluate(X,gold,forms,O['ids'],V['ids'],lengths,qlen,coarse_each,finer)
    obj=dict(scope='598 published training clips only. Point estimates, no independent test.',
        stats=stats,results=report,sources={**REFERENCE,**extra,**event_pins,'preflight.py':sha(HERE/'preflight.py'),Path(__file__).name:sha(Path(__file__))},
        inputs={**source['PINS'],'span598.npz':cache_pin,
           'kb_entity.npz':'c8d5cd7924ed80208be621d8b27f8c1c90d01ec43525c2a5dea3d22f3a16f0fc',
           'kb_entity_dict.txt':'9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'})
    (HERE/'prescreen_metrics.json').write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
    (HERE/'prescreen_timing.json').write_text(json.dumps(dict(setup_seconds=setup,retrieval_and_fusion_seconds=ready-tic,
                  seconds=time.monotonic()-started),indent=2)+'\n')
    print(json.dumps(report['groups']))
    for k in ['oof_all','first288_to_next310']:
        rows=report['study'][k]
        if 'metrics' in rows:rows=rows['metrics']
        print(k,{t:(v['routed'],v['1'],v['10'],v['16']) for t,v in rows.items()})
if __name__=='__main__':run()
