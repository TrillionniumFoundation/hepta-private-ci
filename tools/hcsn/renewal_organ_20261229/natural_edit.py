"""CPU readout and pointwise convex-domain checks on frozen real image and speech stems."""
from pathlib import Path
from hashlib import sha256
import io,json,os,sys,math
os.environ['CUDA_VISIBLE_DEVICES']=''
import torch
import numpy as np

PINS={"image.config.json":[1267,"15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"],"image.pt":[282357,"d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185"],"speech.config.json":[1388,"d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"],"speech.pt":[1148085,"3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018"]}
SOURCE="5e3b16f4a00ec6388a3a84c07317d7b7dfaecfb438fa7d27c85faa979bdb1bf9"
CONFIG='82686f883b18754989cf09ed63f972168576a2bf2967073e4793eeb0f4da909e'
MODEL='3e9df1af745713b8f974836a91a2ef3c7a95ead66229235cc796e9143de1b8e3'
def need(ok,msg):
    if not ok:
        raise ValueError(msg)

def read(p,expected):
    need(not p.is_symlink() and p.is_file() and p.stat().st_size==expected[0],p.name)
    blob=p.read_bytes()
    need(sha256(blob).hexdigest()==expected[1],p.name+' identity')
    return blob

def consume(src,weights,kind):
    # Use the exact two source files from the pinned repository.
    base=src/'tools/hcsn/direct_stem_20261227/upstream'
    for name,d in (('config.py',CONFIG),('model.py',MODEL)):
        need(sha256((base/name).read_bytes()).hexdigest()==d,'model source')
    sys.path.insert(0,str(base))
    import config,model
    need(Path(model.__file__).resolve()==(base/'model.py').resolve(),'model origin')
    need(Path(config.__file__).resolve()==(base/'config.py').resolve(),'config origin')
    name=kind+'.config.json'
    c=json.loads(read(weights/name,PINS[name]))
    need(c['model']['upstream_sha256']=={'config.py':CONFIG,'model.py':MODEL},'configuration')
    layout=config.HCSNConfig(**c['model']['hcsn_config'])
    sound=kind=='speech'
    need(layout.width==32 and layout.layers==2 and not layout.heads and
         layout.input_dim==(64 if sound else 28),'layout')
    name=kind+'.pt'
    buf=read(weights/name,PINS[name])
    state=torch.load(io.BytesIO(buf),weights_only=True,map_location='cpu')
    need(len(state)==22 and all(type(v) is torch.Tensor and v.dtype==torch.float32 and
        torch.isfinite(v).all() for v in state.values()),'state format')
    stem=model.HCSNStem(layout,device='meta',dtype=torch.float32)
    stem.load_state_dict({k[5:]:v for k,v in state.items() if k.startswith('stem.')},strict=True,assign=True)
    stem.eval().requires_grad_(False)
    spec=[state['decoder.'+n+'.'+k] for n in ('0','2') for k in ('weight','bias')]
    dim=4096 if sound else 784
    need([tuple(w.shape) for w in spec]==[(64,128),(64,),(dim,64),(dim,)],'decoder')
    return stem,spec,c

def dataset(folder,kind,config):
    import zipfile
    audio=kind=='speech'
    name='fsdd_subset.zip' if audio else 'fashion_subset.zip'
    n=1944999 if audio else 1148663
    blob=read(folder/name,[n,config['subset_sha256']])
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        need(z.testzip() is None,'CRC')
        for key,count in zip(('train','validation','test'),(256,64,64) if audio else (2048,256,256)):
            def field(n,typ,shape):
                b=z.read(key+'.'+n)
                return torch.from_numpy(np.frombuffer(b,typ).copy().reshape(shape))
            if audio:
                data=field('pcm.s16le','<i2',(count,4096)).float()/32768.
                length=field('valid.u32le','<u4',(count,)).long()
                need(bool(((length>0)&(length<=4096)).all()),'duration')
                mask=torch.arange(4096)[None,:]<length[:,None]
                need(not data[~mask].count_nonzero(),'padding')
            else:
                data=field('images.u8','u1',(count,784)).float()/255.
                mask=torch.ones_like(data,dtype=torch.bool)
            yield key,data,mask

def features(stem,spec,x,valid,kind):
    lat=[]
    for i in range(0,len(x),32):
        q=x[i:i+32]
        if kind=='speech':
            mask=valid[i:i+32]
            run=stem((q*mask).reshape(-1,64,64),return_edit_cache=True)
            blocks=run['cache']['blocks']
            last=(mask.sum(1)-1)//64
            series=[blocks[j][k][torch.arange(len(q)),last] for j in range(2) for k in ('b','ready')]
        else:
            run=stem(q.reshape(-1,28,28))
            series=[u for pair in run['state'] for u in pair]
        lat.append(torch.cat(series,1))
    latent=torch.cat(lat)
    need(bool(((latent>=0)&(latent<=1)).all()),'states')
    hidden=torch.tanh(torch.nn.functional.linear(latent*2-1,spec[0],spec[1]))
    need(hidden.shape==(len(x),64) and bool(hidden.isfinite().all()),'features')
    return hidden

def candidates(kind,w,b):
    # Decisions depend only on shape and the parent parameters.
    image=kind=='image'
    yield 'parent',w,b
    if image:
        q=torch.arange(784).view(28,28)
        i,j=q//28,q%28
        ring=torch.stack([i,j,27-i,27-j]).amin(0).flatten()
        yield 'border',w,b-2.*(ring==0)-.5*(ring==1)
        p=q.flip(1).flatten()
        yield 'mirror',.75*w+.25*w[p],.75*b+.25*b[p]
    else:
        def average(t):
            left=torch.cat([t[:1],t[:-1]])
            right=torch.cat([t[1:],t[-1:]])
            return (left+2*t+right)/4
        yield 'smooth',average(w),average(b)
        yield 'shrink',w/2,b/2
    cap=.99*math.log(2.)*(1 if image else .5)
    radius=w.double().abs().sum(1)+b.double().abs()
    c=(cap/radius.clamp_min(1.e-12)).clamp_max(1.).float()
    yield 'slab',w*c[:,None],b*c

def score(kind,target,mask,pred,reference=None,logit=None):
    t=target.double()
    y=pred.double()
    err=((t-y).square()*mask).sum(1)
    per_item=err/mask.sum(1)
    utility=-.25-(1. if kind=='image' else .5)*per_item
    var=utility.var(unbiased=False)
    f=utility.mean()-.1*var/(torch.sqrt(1.+var)+1.)
    ans=dict(global_mse=float(err.sum()/mask.sum()),mean_mse=float(per_item.mean()),
             F=float(f),items=len(y),valid=int(mask.sum()))
    if reference is not None:
        ans.update(wins=int((per_item<reference).sum()),losses=int((per_item>reference).sum()),
                   ties=int((per_item==reference).sum()),worst_increase=float((per_item-reference).max()))
    if logit is not None:
        z=logit.double()
        v=z.sigmoid() if kind=='image' else z.tanh()
        c=(-3*v.square()+2*(1+t)*v-t) if kind=='image' else (1-3*v.square()+2*t*v)
        limit=math.log(2.)*(1. if kind=='image' else .5)
        ans.update(outside_uniform=int(((z.abs()>limit)&mask).sum()),
                   outside_label=int(((c<0)&mask).sum()),
                   near_zero_curvature_factor=int(((c.abs()<=1e-12)&mask).sum()),
                   min_curvature_factor=float(c[mask].min()))
    return ans,per_item

def edited_hash(w,b):
    return sha256(b''.join(np.ascontiguousarray(t.numpy(),dtype='<f4').tobytes() for t in (w,b))).hexdigest()

@torch.inference_mode()
def exercise(source,weights,inputs,target,kind):
    stem,spec,config=consume(source,weights,kind)
    nonlin=torch.sigmoid if kind=='image' else torch.tanh
    candidates_fixed=list(candidates(kind,spec[2],spec[3]))
    main='border' if kind=='image' else 'smooth'
    pins={}
    rowmax={}
    for key,w,b in candidates_fixed:
        pins[key]=edited_hash(w,b)
        rowmax[key]=float((w.double().abs().sum(1)+b.double().abs()).max())
        if key!='parent':
            # Keep the numerical artifact private. Only aggregate scores leave this process.
            dest=target/(kind+'_'+key+'.npz')
            np.savez(dest,weight=w.numpy(),bias=b.numpy())
            with np.load(dest,allow_pickle=False) as data:
                need(edited_hash(torch.from_numpy(data['weight']),torch.from_numpy(data['bias']))==pins[key],
                     'reload')
    result={}
    accept=True
    for split,x,mask in dataset(inputs,kind,config):
        h=features(stem,spec,x,mask,kind)
        stats={}
        ref=None
        for key,w,b in candidates_fixed:
            z=torch.nn.functional.linear(h,w,b)
            y=nonlin(z)
            ans,errors=score(kind,x,mask,y,ref,z)
            if key=='parent':
                ref=errors
                original=y.clone()
            stats[key]=ans
        stats['zero'],_=score(kind,x,mask,torch.zeros_like(x),ref)
        w0,b0=(v.clone() for v in spec[2:])
        live=torch.nn.Linear(64,len(b0),device='meta')
        live.to_empty(device='cpu')
        for key,w,b in candidates_fixed[1:]:
            # Set every value before making any call. Restore after each candidate.
            live.weight.copy_(w)
            live.bias.copy_(b)
            need(torch.equal(nonlin(live(h)),nonlin(torch.nn.functional.linear(h,w,b))),'written values')
            live.weight.copy_(w0)
            live.bias.copy_(b0)
            need(torch.equal(nonlin(live(h)),original) and edited_hash(live.weight,live.bias)==pins['parent'],
                 'rollback')
        need(stats['slab']['outside_uniform']==stats['slab']['outside_label']==0,'slab')
        q=stats[main]
        p=stats['parent']
        if split!='train':
            accept=accept and q['global_mse']<min(p['global_mse'],stats['zero']['global_mse']) and (
                q['F']>p['F'] and q['wins']>q['losses'])
        result[split]=stats
    return dict(kind=kind,main=main,results=result,max_abs_row_bound=rowmax,parents_step=config['selected_step'],
                accepted=accept,independent_sets=False,edits_verified=3,rollback_checks=9,adopted=False)

if __name__=='__main__':
    src,weights,data,save=(Path(k).resolve() for k in sys.argv[1:])
    torch.set_num_threads(3)
    need(torch.version.cuda is None and not torch.cuda.is_available(),'CPU only')
    save.mkdir(mode=0o700)
    result=[exercise(src,weights,data,save,n) for n in ('image','speech')]
    print(json.dumps(dict(results=result,numpy=np.__version__,torch=torch.__version__,
            gradients=0,training=0,prior_pretrained=True),indent=2,sort_keys=True,allow_nan=False))
