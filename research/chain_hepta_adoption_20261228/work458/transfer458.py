"""Run the four fixed arms before opening any transfer book. CPU only, isolated offline input."""
from pathlib import Path
import contextlib,hashlib,io,json,math,platform,runpy,sys,tempfile,time
from types import SimpleNamespace

P=Path(__file__).resolve()
DRIVER='21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b'
PLAN='8178e0c6834c73ad803551280c2ca7a141a753eefb3d3d78f12aebb9702a3253'
EDITIONS='7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a'
ARMS=[('hcsn',3),('gru',3),('hcsn',10),('gru',10)]
def need(ok,name):
    if not ok:raise ValueError(name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(path,digest):
    v=path.read_bytes()
    need(sha(v)==digest,'identity')
    return v
def identity(model):
    return sha(b''.join(x.detach().cpu().numpy().astype('<f4').tobytes() for x in model.parameters()))
def fit(base,tt,tm,profiles,classes,data,name,milli,target):
    cache={}
    def factory():
        if name=='hcsn':
            model,cfg=profiles.create_profile(classes,'default',2931,32,2)
            need(cfg['configuration_sha256']==base['DEFAULT'],'configuration')
        else:model=tm.GRULanguageModel(32,2)
        need(not cache and all(t.device.type=='cpu' for t in model.parameters()),'fresh CPU')
        cache.update(model=model,initial=identity(model),snapshots=[])
        return model
    class Tap(base['Tap']):
        def scoring(self,model,*args):
            cache['snapshots'].append(identity(model))
            return super().scoring(model,*args)
    target.mkdir()
    opts=SimpleNamespace(**dict(base['OPTIONS'],lr=milli/1000))
    with Tap(tt,data) as tap:
        q=tt.train_arm(factory,'default_mean' if name=='hcsn' else 'gru_mean',2931,data,opts,target)
    result=tap.result()
    windows=result['windows']
    need(windows['same_stream'] and windows['n']==3200,'window stream')
    val=[[s,y]for s,_,_,y in result['validation']]
    best=min(val,key=lambda z:(z[1],z[0]))[0]
    model=cache['model']
    final=identity(model)
    need(q['selected_step']==best and len(cache['snapshots'])==6,'choice')
    need(cache['snapshots'][best//100]==cache['snapshots'][-1]==final,'reload')
    need(q['first_update_gradient']['all_three_groups_receive_gradient'] and
         q['selected_checkpoint_has_trained_all_three_groups'] and q['train_token_updates']==204800,'updates')
    need(q['test']['nll_nats_per_byte']==result['test'][-1],'reference')
    return model,dict(name=name,milli=milli,seed=2931,parameters=q['parameters'],starts=windows['starts'],
        initial=cache['initial'],final=final,selected=best,validation=val,test=result['test'][-1])
def segment(data,entry,external):
    n,size,digest,lo,hi=entry
    raw=pin(external/('pg%d.txt'%n),digest)
    need(len(raw)==size and 0<=lo<hi<=size and hi-lo>=32769,'length')
    left=(lo+hi-32769)//2
    part=raw[left:left+32769]
    ref={part[j:j+65] for j in range(0,32768,64)}
    matches=set()
    for ch in range(1,9):
        a=data[ch].tobytes()
        for j in range(len(a)-64):
            v=a[j:j+65]
            if v in ref:matches.add(v)
    hits=sum(part[j:j+65] in matches for j in range(0,32768,64))
    return part,dict(id=n,left=left,right=left+32769,segment=sha(part),overlap=hits)
def score(part,models,bigram,tt,np,torch):
    groups=[[] for _ in range(5)]
    for model in models:model.eval()
    with torch.no_grad():
        for t in range(0,32768,512):
            rows=np.stack([np.frombuffer(part[j:j+65],dtype=np.uint8)for j in range(t,t+512,64)]).astype(np.int64)
            x,y=rows[:,:-1].copy(),rows[:,1:].copy()
            tx,ty=tt.tensor_batch(x,y)
            for g,m in zip(groups,models):
                losses=tt.token_losses(m,tx,ty)
                need(losses.shape==(8,64) and torch.isfinite(losses).all(),'loss')
                g.append(float(losses.sum()))
            groups[-1].append(float(bigram[x,y].sum()))
    need(all(len(x)==64 and all(math.isfinite(z) and z>=0 for z in x) for x in groups),'groups')
    return groups
def go(state,base,root,book,external):
    pin(P.with_name('PROTOCOL458.md'),PLAN)
    cases=json.loads(pin(P.with_name('editions458.json'),EDITIONS))
    need([x[0] for x in cases]==[12,1342,84],'book order')
    pre={}
    base['main'](pre,[str(root),str(book)],True)
    for k in ('cpu','python','numpy','torch','threads','book','pins'):
        if k in pre:state[k]=pre[k]
    import numpy as np,torch
    with tempfile.TemporaryDirectory(prefix='transfer458-') as tmp:
        repo=Path(tmp)/'src'
        for name,b in base['sources'](root).items():
            f=repo/name
            f.parent.mkdir(parents=True,exist_ok=True)
            with f.open('xb') as out:out.write(b)
        src=repo/base['NATURAL']
        sys.path.insert(0,str(src))
        import train_text as tt, text_models as tm, corpus, memory_profiles as profiles
        sys.path.pop(0)
        for k in ('corpus','decode','memory_profiles','train_text','text_models'):
            f=Path(sys.modules[k].__file__)
            need(f==src/(k+'.py') and sha(f.read_bytes())==base['PINS'][f.name][1],'imports')
        data,_=corpus.load_book(book,base['BOOK'])
        for a in data.values():a.setflags(write=False)
        classes=tm.hcsn_types(repo)
        bigram=-np.log(corpus.fit_bigram(data))
        models=[]
        for i,(name,milli) in enumerate(ARMS):
            state['stage']='fit-'+str(i)
            m,r=fit(base,tt,tm,profiles,classes,data,name,milli,Path(tmp)/str(i))
            models.append(m)
            state['runs'].append(r)
        need(len(state['runs'])==len(models)==4,'frozen')
        for i,entry in enumerate(cases):
            state['stage']='external-'+str(i)
            part,row=segment(data,entry,external)
            row['groups']=score(part,models,bigram,tt,np,torch)
            row['parameters_after']=[identity(m)for m in models]
            need(row['parameters_after']==[a['final']for a in state['runs']],'immutable')
            state['books'].append(row)
    state['removed']=not Path(tmp).exists()
    state['stage']='complete'
def main():
    driver=P.with_name('run442.py')
    pin(driver,DRIVER)
    base=runpy.run_path(str(driver))
    state=dict(schema='P458-v1',stage='preflight',script=sha(P.read_bytes()),driver=DRIVER,plan=PLAN,
        editions=EDITIONS,python=platform.python_version(),runs=[],books=[])
    start=time.perf_counter_ns()
    rc=0
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            go(state,base,*(Path(n).resolve()for n in sys.argv[1:]))
    except Exception as exc:
        t=exc.__traceback__
        sites=[]
        while t is not None:
            n=Path(t.tb_frame.f_code.co_filename).name
            if n in set(base['PINS'])|{P.name,'run442.py'}:sites.append([n,t.tb_lineno])
            t=t.tb_next
        state.update(error=type(exc).__name__,sites=sites)
        rc=1
    state['wall_ns']=time.perf_counter_ns()-start
    print(base['packed'](state))
    return rc
if __name__=='__main__':raise SystemExit(main())
