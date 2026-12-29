"""Compare four fixed checkpoints with two evaluation widths and scopes. CPU only, isolated offline input."""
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
def whole(external,entry,models,corpus,tt,np,torch,data):
    import re
    n,size,digest,lo,hi=entry
    need(n==12,'edition number')
    raw=pin(external/'pg12.txt',digest)
    h=list(re.finditer(rb'(?m)^CHAPTER ([IVXLCDM]+)\.[ \t]*\r?$',raw))
    need(len(h)==12 and [m.group(1).decode()for m in h]=='I II III IV V VI VII VIII IX X XI XII'.split(),'twelve chapters')
    offsets=[m.start() for m in h]+[hi]
    need(offsets==sorted(set(offsets)) and offsets[0]>lo,'boundaries')
    chapters={i+1:np.frombuffer(raw[l:r],dtype=np.uint8).copy()for i,(l,r) in enumerate(zip(offsets,offsets[1:]))}
    target=sum(len(x)-1 for x in chapters.values())
    need(target==173278,'full denominator')
    p=corpus.fit_bigram(data)
    def counts(x):return float((-np.log(p[x[:-1],x[1:]])).sum())
    costs=[counts(v)for v in chapters.values()]
    need(abs(sum(costs)/target-2.337201612329482)<1e-10,'prior count baseline')
    mid=(lo+hi-32769)//2
    x=np.frombuffer(raw[mid:mid+32769],dtype=np.uint8).copy()
    slices={0:x}
    detail=[]
    for scope,case in [('center',slices),('whole',chapters)]:
        for width in [64,256]:
            sums=[]
            for model in models:
                model.eval()
                rows=[]
                with torch.no_grad():
                    for k,v in case.items():
                        tot=0.
                        count=0
                        for a,b in corpus.evaluation_batches(case,[k],8,width):
                            tx,ty=tt.tensor_batch(a,b)
                            loss=tt.token_losses(model,tx,ty)
                            need(torch.isfinite(loss).all(),'finite')
                            tot+=float(loss.sum())
                            count+=loss.numel()
                        need(count==len(v)-1,'coverage')
                        rows.append(tot)
                sums.append(rows)
            detail.append(dict(scope=scope,width=width,targets=[len(v)-1 for v in case.values()],
                       chunks=sum((len(v)-2)//width+1 for v in case.values()),sums=sums,
                       after=[identity(m)for m in models]))
    return dict(chapter_bounds=offsets,center_sha=sha(x.tobytes()),center_bigram=counts(x),
         bigram_sums=costs,detail=detail)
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
        state['stage']='aligned'
        state['whole']=whole(external,cases[0],models,corpus,tt,np,torch,data)
        for w in state['whole']['detail']:
            need(w['after']==[a['final']for a in state['runs']],'frozen weights')
    state['removed']=not Path(tmp).exists()
    state['stage']='complete'
def main():
    driver=P.with_name('run442.py')
    pin(driver,DRIVER)
    base=runpy.run_path(str(driver))
    state=dict(schema='P466-v1',stage='preflight',script=sha(P.read_bytes()),driver=DRIVER,plan=PLAN,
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
