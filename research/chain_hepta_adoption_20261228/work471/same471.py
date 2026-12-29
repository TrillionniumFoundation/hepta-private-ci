"""Offline trial comparing fixed-byte training schedules using an approved pinned checkout."""
from pathlib import Path
import contextlib,hashlib,io,json,math,platform,runpy,sys,tempfile,time
import struct,re

P=Path(__file__).resolve()
DRIVER='21c89d712a46888510835e7d942b32e43438efe80852c9e5c2b2d6abe001a69b'
PLAN='e3ce718d2e9538346142971f0b3a210b0bc43cfdeb52f2e4f9175d7742476fda'
EDITIONS='7139fa32ba8c8f29a433a2c18d3d71dd2a8cf5800ad5b8de5c436c7310ef559a'
ORDERS={2963:'ABC',2965:'BCA',2967:'CAB'}
def need(ok,name):
    if not ok:raise ValueError(name)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def pin(path,digest):
    v=path.read_bytes()
    need(sha(v)==digest,'identity')
    return v
def identity(model):
    return sha(b''.join(x.detach().cpu().numpy().astype('<f4').tobytes() for x in model.parameters()))
def measure(tt,model,data,ids,n):
    m=tt.evaluate(model,data,ids,8,256,2.)
    need(m['target_bytes']==n and math.isfinite(m['nll_nats_per_byte']),'count')
    return m
def fit(base,tt,tm,profiles,classes,corpus,data,torch,np,name,seed,mode):
    torch.manual_seed(seed)
    if name in ('gru29','gru32'):
        model=tm.GRULanguageModel(int(name[-2:]),2)
    else:
        profile='default' if name=='default' else 'range_only'
        model,cfg=profiles.create_profile(classes,profile,seed,32,2)
    need(all(p.device.type=='cpu' and p.requires_grad for p in model.parameters()),'trainable')
    opt=torch.optim.AdamW(model.parameters(),lr=.003,weight_decay=.001)
    rng=np.random.default_rng(seed+100000)
    end=np.cumsum([len(c)-256 for c in [data[i] for i in range(1,9)]])
    need(int(end[-1])==102021,'positions')
    starts=hashlib.sha256()
    locations=hashlib.sha256(b'PG11-position-v1\0'+bytes.fromhex(base['BOOK']))
    canonical=hashlib.sha256()
    raw=hashlib.sha256()
    row=dict(seed=seed,mode=mode,name=name,parameters=sum(p.numel() for p in model.parameters()),
        initial=identity(model),starts_prefixes=[],validation=[],train_log=[])
    calls=0
    class Tap:
        def integers(self,n,*,size):
            need(n==102021 and size==8,'sampler')
            self.batch=rng.integers(n,size=size)
            return self.batch
    tap=Tap()
    count=0
    best=None
    wall=time.perf_counter_ns()
    cpu=time.process_time_ns()
    for step in range(101):
        if step:
            model.train()
            batch=[]
            u,v=corpus.sample_batch(data,corpus.SPLITS['train'],tap,8,256)
            for lane,p in enumerate(tap.batch.tolist()):
                starts.update(struct.pack('>I',p))
                j=int(np.searchsorted(end,p,side='right'))
                off=p-(int(end[j-1]) if j else 0)
                locations.update(struct.pack('>IBBII',step,lane,j+1,off,256))
                batch.append(data[j+1][off:off+257])
            a=np.stack(batch).astype(np.int64)
            need(np.array_equal(u,a[:,:-1]) and np.array_equal(v,a[:,1:]),'addresses')
            length=256 if mode=='A' else 64
            group=8 if mode!='B' else 32
            xx=u.reshape(-1,length)
            yy=v.reshape(-1,length)
            xs,ys=[],[]
            for j in range(0,len(xx),group):
                x,y=tt.tensor_batch(xx[j:j+group].copy(),yy[j:j+group].copy())
                for col,b in ((xs,x),(ys,y)):
                    v=b.numpy().astype('<i8').tobytes()
                    raw.update(v)
                    col.append(v)
                z=tt.token_losses(model,x,y).mean()
                need(bool(torch.isfinite(z)),'loss')
                opt.zero_grad(set_to_none=True)
                z.backward()
                norm=torch.nn.utils.clip_grad_norm_(model.parameters(),5.,error_if_nonfinite=True)
                opt.step()
                calls+=1
                count+=y.numel()
            for col,ref in ((xs,a[:,:-1]),(ys,a[:,1:])):
                buf=b''.join(col)
                need(buf==ref.astype('<i8').tobytes(),'reassemble')
                canonical.update(buf)
        if step%25==0:
            validation=measure(tt,model,data,[9,10],26149)['nll_nats_per_byte']
            row['validation'].append([step,validation])
            if step:
                row['starts_prefixes'].append(starts.hexdigest())
                row['train_log'].append([step,float(z.detach()),float(norm)])
            if best is None or validation<best[0]:
                best=(validation,step,identity(model),{k:v.detach().clone()for k,v in model.state_dict().items()})
    model.load_state_dict(best[3])
    need(identity(model)==best[2] and count==204800,'reload')
    row.update(wall_ns=time.perf_counter_ns()-wall,cpu_ns=time.process_time_ns()-cpu,selected=best[1],
        final=best[2],calls=calls,updates=calls,targets=count,canonical_xy=canonical.hexdigest(),
        raw_xy=raw.hexdigest(),starts=starts.hexdigest(),locations=locations.hexdigest())
    row['test']=measure(tt,model,data,[11,12],23638)['nll_nats_per_byte']
    need(identity(model)==row['final'],'same after same-book test')
    return model,row

def external_score(state,external,edition,models,corpus,tt,np,data):
    n,size,digest,lo,hi=edition
    raw=pin(external/'pg12.txt',digest)
    starts=[m.start()for m in re.finditer(rb'(?m)^CHAPTER [IVXLCDM]+\.[ \t]*\r?$',raw)]+[hi]
    need(n==12 and size==len(raw) and len(starts)==13 and starts[0]>lo,'test chapters')
    other={j+1:np.frombuffer(raw[a:b],dtype=np.uint8).copy()for j,(a,b) in enumerate(zip(starts,starts[1:]))}
    costs=-np.log(corpus.fit_bigram(data))
    bg=sum(float(costs[a[:-1],a[1:]].sum())for a in other.values())/173278
    need(abs(bg-2.337201612329482)<1e-10,'count model')
    state.update(chapter_bounds=starts,bigram=bg)
    for model,row in zip(models,state['runs']):
        q=measure(tt,model,other,tuple(other),173278)
        need(q['chunks']==682,'scope')
        row['whole']={k:q[k]for k in ('nll_nats_per_byte','target_bytes','chunks','chunk_entropic_risk_nats')}
        row['after']=identity(model)
        need(row['after']==row['final'],'weights')

def go(state,base,root,book,external,seed):
    pin(P.with_name('PLAN467.md'),PLAN)
    cases=json.loads(pin(P.with_name('editions458.json'),EDITIONS))
    need([x[0] for x in cases]==[12,1342,84],'book order')
    pre={}
    base['main'](pre,[str(root),str(book)],True)
    for k in ('cpu','python','numpy','torch','threads','book','pins'):
        if k in pre:state[k]=pre[k]
    import numpy as np,torch
    with tempfile.TemporaryDirectory(prefix='same471-') as tmp:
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
        order=ORDERS[seed]
        tasks=[('fast','A'),('gru29','A')]
        for index,mode in enumerate(order):
            pair=['default','gru32']
            if (index+list(ORDERS).index(seed))%2:pair.reverse()
            tasks.extend((arm,mode)for arm in pair)
        models=[]
        for name,mode in tasks:
            state['stage']=name+'-'+mode
            m,row=fit(base,tt,tm,profiles,classes,corpus,data,torch,np,name,seed,mode)
            models.append(m)
            state['runs'].append(row)
        need(len({q['canonical_xy']for q in state['runs']})==1,'common actual input')
        state['stage']='whole'
        external_score(state,external,cases[0],models,corpus,tt,np,data)
    state['removed']=not Path(tmp).exists()
    state['stage']='complete'
def main():
    driver=P.with_name('run442.py')
    pin(driver,DRIVER)
    base=runpy.run_path(str(driver))
    state=dict(schema='P471-v1',stage='preflight',script=sha(P.read_bytes()),driver=DRIVER,plan=PLAN,
        editions=EDITIONS,python=platform.python_version(),runs=[],seed=int(sys.argv[4]))
    start=time.perf_counter_ns()
    rc=0
    try:
        with contextlib.redirect_stdout(io.StringIO()),contextlib.redirect_stderr(io.StringIO()):
            go(state,base,*(Path(n).resolve()for n in sys.argv[1:4]),state['seed'])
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
