"""Frozen Flickr8k raw encoder. The fitter accepts only the exact locked 7,000-photo input."""
import base64, hashlib, io, json, lzma, math, struct, time, zipfile
from pathlib import Path
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

SEEDS=(38071,38113,38287)
ARMS=('native','constant','lif','transformer')
PACK={'fit':'ba58e890beb3fe8421c7c9a988447fe4726a9aad0005ee476b0bcff9d8c76081','test':'f7655ed71a457fc3aa440d2a21560edb6159956d48aeb2e50b95803908a68be4'}
TABLE='c83f6d7cfc867ce47c041b2b025fd277f080d4b8db562a9ab655e3a5dbaee431'
def digest(x):return hashlib.sha256(x).hexdigest()
def unpack(body,split):
    assert digest(body)==PACK[split]
    raw=lzma.decompress(body)
    n,k,b,s,t=struct.unpack('>IIBII',raw[:17])
    assert b==8 and s==n*64*3 and n=={'fit':7000,'test':1000}[split]
    pix=np.frombuffer(raw[17:17+s],'u1').copy().reshape(n,64,3)
    lens=np.frombuffer(raw[17+s:17+s+5*n],'u1')
    wb=np.frombuffer(raw[17+s+5*n:],'u1')
    assert len(wb)==t and int(lens.sum())==k
    bits=np.unpackbits(wb,bitorder='little')[:k*10].reshape(-1,10)
    values=bits.astype('u2')@(1<<np.arange(10,dtype='u2'))
    w=np.zeros((5*n,25),dtype='i8');w[:,0]=2
    mask=np.arange(24)[None,:]<lens[:,None];w[:,1:][mask]=values
    assert w.max()<1024 and np.all(w[:,1:][mask]>0)
    return torch.from_numpy(pix).float()/127.5-1,torch.from_numpy(w)

def physics(body):
    from scipy.integrate import cumulative_simpson
    from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
    from scipy.special import ndtr
    assert digest(body)==TABLE
    a=json.loads(body);knots=a['knots'];x=np.linspace(0,1.10,12289)
    e=CubicHermiteSpline(knots,a['equity'],a['equity_slope'])(x)
    l=CubicHermiteSpline(knots,a['credit'],a['credit_slope'])(x)
    transforms={}
    for arm,ke,kl in [('native',.025,.018),('constant',0.,0.)]:
        var=.22**2+4*(ke*e+kl*l)
        transforms[arm]=PchipInterpolator(x,cumulative_simpson(1/np.sqrt(var),x=x,initial=0.))
    center=transforms['native'](.38);grid=np.linspace(0,1.1,4097);res={}
    for arm,fn in transforms.items():
        z=fn(grid)*center/fn(.38)
        y=ndtr(-z+.25)+np.exp(.5*z)*ndtr(-.25-z)
        assert np.all(np.diff(y)<0)
        ps=np.linspace(y[-1],1.,4097);inv=np.interp(ps,y[::-1],grid[::-1])
        res[arm]=(y.astype('f4'),inv.astype('f4'),float(y[-1]),float(a['boundary']))
    return res

def position(n):
    t=torch.arange(n,dtype=torch.float32)[:,None];freq=torch.exp(-math.log(10000)*torch.arange(0,24,2)/24)
    a=torch.zeros(n,24);a[:,::2]=torch.sin(t*freq);a[:,1::2]=torch.cos(t*freq)
    return a
def interp(x,vec,lo,hi):
    u=((len(vec)-1)/(hi-lo)*(x-lo)).clamp(0,len(vec)-1)
    i=u.long().clamp_max(len(vec)-2)
    return torch.lerp(vec[i],vec[i+1],u-i)
class Port(nn.Module):
    def __init__(self,params):
        super().__init__();h,inv,self.lo,wall=params
        self.register_buffer('h',torch.from_numpy(h),persistent=False)
        self.register_buffer('inv',torch.from_numpy(inv),persistent=False)
        self.asset=1.38*wall
    def hit(self,x): return interp(x,self.h,0.,1.1)
    def transmit(self,p): return self.asset/(1+interp(p,self.inv,self.lo,1.))
    def receive(self,w): return self.hit(self.asset/w-1)
class Block(nn.Module):
    def __init__(self):
        super().__init__();self.n1=nn.LayerNorm(24);self.n2=nn.LayerNorm(24)
        self.ops=nn.ModuleList([nn.Linear(24,24) for _ in range(4)])
        self.ff=nn.Sequential(nn.Linear(24,48),nn.GELU(),nn.Linear(48,24))
    def att(self,h,pad=None):
        x=self.n1(h);b,n,_=x.shape
        q,k,v=[op(x).reshape(b,n,4,6).transpose(1,2) for op in self.ops[:3]]
        mask=None if pad is None else (~pad)[:,None,None,:]
        y=F.scaled_dot_product_attention(q,k,v,attn_mask=mask).transpose(1,2).reshape(b,n,24)
        y=h+self.ops[3](y)
        return y+self.ff(self.n2(y))
    def drives(self,h):
        x=self.n1(h);xm=.5*(x[:,::2]+x[:,1::2]);hm=.5*(h[:,::2]+h[:,1::2])
        shared=self.ops[3](self.ops[2](xm))+hm
        e=self.ops[0](x[:,::2])+shared;l=self.ops[1](x[:,1::2])+shared
        return e+self.ff(self.n2(e)),l+self.ff(self.n2(l))

def spike(x):
    smooth=x/(1+x.abs())
    return (x>=0).to(x.dtype)+(smooth-smooth.detach())
class Image(nn.Module):
    def __init__(self,arm,ph):
        super().__init__();self.arm=arm;self.input=nn.Linear(3,24)
        self.layers=nn.ModuleList([Block() for _ in range(3)])
        self.head=nn.Linear(24,32);self.register_buffer('pos',position(64),persistent=False)
        if arm in ('native','constant'):self.port=nn.ModuleList([Port(ph[arm]) for _ in range(4)])
    def forward(self,imgs,diagnose=False):
        h=self.input(imgs)+self.pos;w=None;records=[]
        for i,l in enumerate(self.layers):
            if self.arm=='transformer':
                h=l.att(h);h=.5*(h[:,::2]+h[:,1::2]);continue
            if w is not None:h=4*(self.port[i].receive(w)-.5)
            early,late=l.drives(h)
            if self.arm=='lif':
                u=2*torch.sigmoid(early);s=spike(u-1)
                u2=.5*u*(1-s)+2*torch.sigmoid(late);h=s+spike(u2-1)-1;continue
            port=self.port[i]
            m1=.38+.22*torch.tanh(early);m2=.38+.22*torch.tanh(late)
            prior=port.hit(m1)
            yes=port.hit((1+m2)*math.exp(-.06)-1)
            no=port.hit((1+m2)*math.exp(.06)-1)
            rate=torch.lerp(no,yes,prior);w=port.transmit(rate)
            if diagnose:
                reread=self.port[i+1].receive(w)
                records.append([w.min().item(),w.max().item(),(reread-rate).abs().max().item()])
        if w is not None:h=4*(self.port[-1].receive(w)-.5)
        out=F.normalize(self.head(h.mean(1)),dim=1)
        return (out,records) if diagnose else out
class Dual(nn.Module):
    def __init__(self,arm,ph):
        super().__init__();self.image=Image(arm,ph)
        self.embed=nn.Embedding(1024,24,padding_idx=0);self.block=Block();self.head=nn.Linear(24,32)
        self.register_buffer('pos',position(25),persistent=False)
    def language(self,w):
        h=self.block.att(self.embed(w)+self.pos,w==0)
        return F.normalize(self.head(h[:,0]),dim=1)
def metric(m,pix,w):
    m.eval()
    with torch.inference_mode():
        i=torch.cat([m.image(x) for x in pix.split(128)])
        t=torch.cat([m.language(x) for x in w.split(256)])
        sim=i@t.T;n=len(i);assert sim.shape==(n,n*5)
        idx=torch.arange(n,device=sim.device)
        i2t=torch.argsort(sim,dim=1,descending=True,stable=True)[:,:5]//5
        t2i=torch.argsort(sim.T,dim=1,descending=True,stable=True)[:,:5]
        a=(i2t==idx[:,None]).any(1).float()
        b=(t2i==idx.repeat_interleave(5)[:,None]).any(1).reshape(n,5).float().mean(1)
    return torch.stack((a,b)).cpu().numpy()
def exact_mean(scores):
    return (5*int(np.rint(scores[0]).sum())+int(np.rint(5*scores[1]).sum()))/(10*len(scores[0]))
def weights(m):
    f=io.BytesIO();np.savez_compressed(f,**{k:v.detach().cpu().numpy() for k,v in m.state_dict().items()});return f.getvalue()
def batches(seed):
    g=np.random.default_rng(seed);bs=[]
    for _ in range(240):
        ids=g.choice(6000,48,replace=False).astype('<i8')
        bs.append((ids,ids*5+g.integers(5,size=48,dtype='<i8')))
    return bs
def deviceinfo():
    return dict(torch=torch.__version__,cuda=torch.version.cuda,hip=torch.version.hip,device=torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'cpu',energy_joules=None)
def grnorm(params):
    return sum(p.grad.detach().square().sum().item() for p in params if p.grad is not None)**.5
def fit(fitpack,table,out,seeds=SEEDS):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    assert torch.cuda.is_available()
    pix,word=unpack(fitpack,'fit');pix=pix.cuda();word=word.cuda();ph=physics(table)
    rows=[];npars=set();states={}
    for seed in seeds:
        idx=SEEDS.index(seed);bs=batches(seed)
        bh=digest(b''.join(a.tobytes()+b.tobytes() for a,b in bs))
        initsha=None
        for arm in ARMS[idx:]+ARMS[:idx]:
            torch.manual_seed(seed);m=Dual(arm,ph).cuda();n=sum(x.numel() for x in m.parameters());npars.add(n)
            ini=digest(b''.join(x.detach().cpu().numpy().tobytes() for x in m.parameters()))
            if initsha is None:initsha=ini
            assert initsha==ini and len(npars)==1
            opt=torch.optim.AdamW(m.parameters(),lr=.001,weight_decay=.001)
            best=-1;hist=[];gr={};walls=[];total=0.
            torch.cuda.synchronize();start=time.perf_counter()
            for j,(a,b) in enumerate(bs,1):
                m.train();torch.cuda.synchronize();tick=time.perf_counter();opt.zero_grad(set_to_none=True)
                a=torch.from_numpy(a).cuda();b=torch.from_numpy(b).cuda()
                logit=m.image(pix[a])@m.language(word[b]).T/.07;labels=torch.arange(len(a),device='cuda')
                loss=.5*(F.cross_entropy(logit,labels)+F.cross_entropy(logit.T,labels));loss.backward()
                if j in (1,240):
                    gr[str(j)]=[grnorm(m.image.parameters()),grnorm([*m.embed.parameters(),*m.block.parameters(),*m.head.parameters()])]
                    assert min(gr[str(j)])>0 and np.all(np.isfinite(gr[str(j)]))
                torch.nn.utils.clip_grad_norm_(m.parameters(),1.)
                opt.step();torch.cuda.synchronize();total+=time.perf_counter()-tick
                if j in (60,120,240):
                    s=metric(m,pix[6000:],word[30000:]);r=exact_mean(s)
                    with torch.no_grad():_,d=m.image(pix[6000:6016],True)
                    walls.extend(d);torch.cuda.synchronize()
                    h=dict(step=j,average_r5=r,i2t_r5=float(s[0].mean()),t2i_r5=float(s[1].mean()),train_seconds=total,elapsed_seconds=time.perf_counter()-start)
                    hist.append(h)
                    if r>best:best=r;step=j;state=weights(m)
                    print(json.dumps(dict(seed=seed,arm=arm,checkpoint=h)),flush=True)
            assert np.isfinite(best)
            if walls:assert min(w[0] for w in walls)>0 and max(w[2] for w in walls)<2e-5
            key=f'{seed}-{arm}.npz';states[key]=state
            record=dict(seed=seed,arm=arm,parameters=n,init_sha=ini,batches_sha=bh,selected_update=step,selected_sha=digest(state),history=hist,gradient_l2=gr,wall_stats=walls,thresholds={str(q):next((h['elapsed_seconds'] for h in hist if h['average_r5']>=q),None) for q in (.02,.04,.06)})
            rows.append(record);(out/key).write_bytes(state)
            (out/'fit-progress.json').write_text(json.dumps(rows,indent=2))
    assert len(states)==4*len(seeds)
    book=dict(conditions=deviceinfo(),fit_sha=digest(fitpack),table_sha=digest(table),rows=rows,seeds=list(seeds))
    with zipfile.ZipFile(out/'fit.zip','w',compression=zipfile.ZIP_STORED) as z:
        z.writestr('training.json',json.dumps(book,indent=2))
        for k,v in states.items():z.writestr(k,v)
    return book

def held(testpack,table,bundles,expects,out):
    assert len(bundles)==len(expects) and [digest(b) for b in bundles]==expects
    out=Path(out);out.mkdir(exist_ok=True,parents=True);de='cuda' if torch.cuda.is_available() else 'cpu'
    ph=physics(table);regs=[];states={}
    for raw in bundles:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            book=json.loads(z.read('training.json'));assert book['fit_sha']==PACK['fit'] and book['table_sha']==TABLE
            for row in book['rows']:
                key=f"{row['seed']}-{row['arm']}"
                assert key not in states
                state=z.read(key+'.npz');assert digest(state)==row['selected_sha']
                assert row['selected_update']==max(row['history'],key=lambda h:h['average_r5'])['step']
                states[key]=state;regs.append(row)
    assert set(states)=={f'{s}-{a}' for s in SEEDS for a in ARMS}
    # The holdout opens only after complete external provenance and twelve independently selected weights verify.
    pix,word=unpack(testpack,'test');pix=pix.to(de);word=word.to(de);rows=[];scores={}
    for row in regs:
        key=f"{row['seed']}-{row['arm']}";m=Dual(row['arm'],ph).to(de)
        with np.load(io.BytesIO(states[key])) as w:m.load_state_dict({k:torch.from_numpy(w[k]) for k in w.files},strict=True)
        a=metric(m,pix,word);scores[key]=a
        rows.append(dict(seed=row['seed'],arm=row['arm'],mean=exact_mean(a),i2t=float(a[0].mean()),t2i=float(a[1].mean())))
    p=out/'held-photo-scores.npz';np.savez_compressed(p,**scores)
    inds=np.random.default_rng(77507660).integers(1000,size=(5000,1000),dtype=np.int32)
    contrasts={}
    for alt in ARMS[1:]:
        delta=np.mean([scores[f'{s}-native'].astype('f8')-scores[f'{s}-{alt}'].astype('f8') for s in SEEDS],axis=(0,1))
        ci=np.quantile(delta[inds].mean(1),[.025,.975]).tolist()
        contrasts[alt]=dict(mean=float(delta.mean()),percentile95=ci,passes=bool(ci[0]>0 and delta.mean()>=.0025))
    report=dict(hardware=deviceinfo(),fit_sha256s=expects,test_sha=digest(testpack),photos_sha256=digest(p.read_bytes()),bootstrap_sha256=digest(inds.astype('<i4').tobytes()),rows=rows,contrasts=contrasts,joint=all(x['passes'] for x in contrasts.values()))
    (out/'held.json').write_text(json.dumps(report,indent=2)+'\n')
    return report
