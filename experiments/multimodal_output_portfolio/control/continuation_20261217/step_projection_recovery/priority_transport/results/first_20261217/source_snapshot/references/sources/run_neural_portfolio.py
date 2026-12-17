#!/usr/bin/env python3
"""Small synthetic neural experiment, not a foundation model. Python + torch only.
Hepta kernel adapted from d13761500aba28634238ec23fb1d62eae5cf81ec:
experiments/multimodal_output_portfolio/joint_hepta_20261029/hepta_core.py.
Exact frozen-interval Brownian first passage; interval-end reset of the mean
is approximate recurrent dynamics, not continuous renewal or sampled spikes.
"""
import argparse, hashlib, json, math, os, random, time, traceback
from collections import Counter
from pathlib import Path
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
DIMS, NAMES, PRICES, ETA = [32, 32, 36, 108], ['text','audio','image','video'], [0., .01, .03], .01

def passage(d, mu, sig, dt):
    scale = sig * math.sqrt(dt)
    safe = torch.where(d > 0, d, torch.ones_like(d))
    z, rz = (mu*dt-safe)/scale, (-mu*dt-safe)/scale
    mills = -math.log(2.)-.5*z.square()+torch.special.erfcx((-rz/math.sqrt(2.)).clamp_min(0)).log()
    direct = 2*mu*safe/sig.square()+torch.special.log_ndtr(rz)
    image_log = torch.where(rz <= 0, mills, direct)
    logcdf = torch.logaddexp(torch.special.log_ndtr(z), image_log).clamp_max(0)
    hit = torch.where(d > 0, logcdf.exp(), torch.ones_like(d))
    survive = torch.where(d > 0, -torch.expm1(logcdf), torch.zeros_like(d))
    image = torch.where(d > 0, image_log.exp(), torch.zeros_like(d))
    return hit, survive, image

class Core(nn.Module):
    def __init__(self, w, mode):
        super().__init__(); self.mode = mode
        self.drift = nn.Linear(w,w,bias=False); self.gates = nn.Linear(2*w,2*w)
        self.cin = nn.Linear(w,w); self.cs = nn.Linear(w,w,bias=False)
        self.out = nn.Linear(w,w,bias=False); self.norm = nn.LayerNorm(w)
        for name, value in [('diffusion',.7),('recovery',.7),('regeneration',.7),('adaptation',.2),('decay',.3),('rate',.2),('boundary',1.)]:
            setattr(self, name, nn.Parameter(torch.full((w,),math.log(math.expm1(value)))))
        self.bias = nn.Parameter(torch.full((w,),.35))
    def forward(self, x, state):
        c,v,a,e = state; signal = self.norm(x); dt = .5
        recovery, regeneration = self.gates(torch.cat([signal,c],-1)).sigmoid().chunk(2,-1)
        mu = self.bias+self.drift(signal).tanh()-F.softplus(self.recovery)*recovery*v+F.softplus(self.regeneration)*regeneration*e-a
        sig, barrier = F.softplus(self.diffusion)+1e-4, F.softplus(self.boundary)+1e-4
        if self.mode == 'hepta':
            event,survive,image = passage(barrier-v,mu,sig,dt)
            nv = (v+mu*dt)*survive-2*(barrier-v).clamp_min(0)*image
        else:
            event = ((dt*mu-(barrier-v))/(sig*math.sqrt(dt))).sigmoid(); nv=(1-event)*(v+dt*mu)
        na=a*torch.exp(-F.softplus(self.decay)*dt)+F.softplus(self.adaptation)*event
        candidate=(self.cin(signal)+self.cs(c)).tanh()
        write=1-(1-event)*torch.exp(-F.softplus(self.rate)*dt)
        nc=(1-write)*c+write*candidate
        return x+self.out(nc),(nc,nv,na,event)

def dataset(n, seed, ood, device):
    g=np.random.default_rng(seed); factors=[]
    while len(factors)<n:
        a,b,c=g.integers(0,4,size=3)
        if bool(a==3 and b==3)==ood: factors.append((a,b,c))
    f=np.array(factors); a,b,c=f.T; amp=.4+.15*c; phase=b/4
    tokens=np.stack([a,b,c,(a+b+c)%8],1)
    text=np.eye(8,dtype='float32')[tokens].reshape(n,32)
    t=np.arange(32)/32; audio=amp[:,None]*np.sin(2*np.pi*((a[:,None]+1)*t+phase[:,None]))
    y,x=np.mgrid[-1:1:6j,-1:1:6j]; cx=(a-1.5)/2; cy=(b-1.5)/2
    image=amp[:,None,None]*np.exp(-((x-cx[:,None,None])**2+(y-cy[:,None,None])**2)/.25)
    video=np.stack([amp[:,None,None]*np.exp(-((x-cx[:,None,None]-.15*k*(c[:,None,None]-1.5))**2+(y-cy[:,None,None])**2)/.25) for k in range(3)],1)
    ys=[text,audio,image.reshape(n,-1),video.reshape(n,-1)]
    xs=[q+g.normal(size=q.shape)*g.uniform(.03,.45,size=(n,1)) for q in ys]
    for q in xs: q *= (g.uniform(size=(n,1))>.15)
    return [torch.tensor(q,dtype=torch.float32,device=device) for q in xs], [torch.tensor(q,dtype=torch.float32,device=device) for q in ys]

class Generator(nn.Module):
    def __init__(self,w,mode):
        super().__init__(); self.w=w
        self.enc=nn.ModuleList([nn.Linear(d,w) for d in DIMS]); self.fuse=nn.Linear(4*w,w)
        self.core=Core(w,mode); self.refine=nn.ModuleList([nn.Linear(w,w) for _ in DIMS])
        self.heads=nn.ModuleList([nn.Sequential(nn.Linear(w,24),nn.Tanh(),nn.Linear(24,d)) for d in DIMS])
    def decode(self,z,m):
        y=self.heads[m](z)
        return y if m==0 else (y.tanh() if m==1 else y.sigmoid())
    def initial(self,xs):
        h=self.fuse(torch.cat([e(x).tanh() for e,x in zip(self.enc,xs)],-1)).tanh()
        zero=torch.zeros_like(h); z,s=self.core(h,(h,zero,zero,zero))
        return [z]*4,[s]*4,[self.decode(z,m) for m in range(4)],torch.zeros(len(h),4,device=h.device)
    def advance(self,b,m):
        z,s,y,c=[list(v) if isinstance(v,list) else v.clone() for v in b]
        z[m],s[m]=self.core(self.refine[m](z[m]).tanh(),s[m]); y[m]=self.decode(z[m],m); c[:,m]+=1
        return z,s,y,c

def losses(pred,target):
    ce=F.cross_entropy(pred[0].reshape(-1,8),target[0].reshape(-1,8).argmax(-1),reduction='none').reshape(-1,4).mean(1)/math.log(8)
    return torch.stack([ce]+[(pred[m]-target[m]).square().mean(1)/(1. if m==1 else .25) for m in range(1,4)],1)
def utility(pred,target):
    q=torch.exp(-losses(pred,target)); return .55*q.mean(1)+.45*q.prod(1)
def take(b,idx): return [v[idx] for v in b[0]],[tuple(v[idx] for v in s) for s in b[1]],[v[idx] for v in b[2]],b[3][idx]
def scatter(b,small,idx):
    for m in range(4):
        b[0][m][idx]=small[0][m]; b[2][m][idx]=small[2][m]
        for k in range(4): b[1][m][k][idx]=small[1][m][k]
    b[3][idx]=small[3]
def independent(b): return [v.clone() for v in b[0]],[tuple(v.clone() for v in s) for s in b[1]],[v.clone() for v in b[2]],b[3].clone()
def features(b,left,depth,price,budget):
    n=len(b[3]); summaries=torch.stack([v for y in b[2] for v in (y.mean(1),y.std(1))],1)
    extra=torch.tensor([left/budget,depth/2,price],device=b[3].device).expand(n,3) if not torch.is_tensor(left) else torch.stack([left/budget,torch.full_like(left,depth/2),torch.full_like(left,price)],1)
    return torch.cat([*b[0],summaries,b[3]/2,extra],1)

class Meter:
    def __init__(self,*models):
        self.forward=0; self.training_dense=0; self.calls=0
        for model in models:
            for layer in model.modules():
                if isinstance(layer,nn.Linear): layer.register_forward_hook(self.hook)
    def hook(self,m,inputs,out):
        k=out.numel()//m.out_features*m.in_features*m.out_features
        self.forward+=k; self.calls+=1
        if torch.is_grad_enabled(): self.training_dense+=k*(1+int(inputs[0].requires_grad)+int(m.weight.requires_grad))
    def snap(self): return dict(forward_dense_macs=self.forward,training_dense_macs=self.training_dense,linear_calls=self.calls)
def difference(a,b): return {k:b[k]-a[k] for k in a}
def sync(device):
    if device.type=='cuda': torch.cuda.synchronize()
def costs(w):
    h=[w*24+24*d for d in DIMS]; core=8*w*w
    return sum(DIMS)*w+4*w*w+core+sum(h),[w*w+core+v for v in h],(4*w+15)*24+24*5

def run(model,xs,critic,kind,path,price,B,base,A,C):
    b=independent(model.initial(xs)); n=len(xs[0]); used=torch.full((n,),float(base),device=xs[0].device)
    active=torch.ones(n,dtype=torch.bool,device=used.device); traces=torch.full((n,2),-1,device=used.device,dtype=torch.long)
    for t in range(2):
        choice=torch.full((n,),-1,device=used.device,dtype=torch.long)
        if kind=='feedback':
            ids=torch.where(active & (used+C<=B))[0]; active &= used+C<=B
            if len(ids):
                logits=critic(features(take(b,ids),B-used[ids],2-t,price,B)); used[ids]+=C
                for m in range(4): logits[:,m+1].masked_fill_(used[ids]+A[m]>B,-float('inf'))
                choice[ids]=logits.argmax(1)-1
        else:
            vals=[(i+t)%4 for i in range(n)] if kind=='equal' else [path[t] if t<len(path) else -1]*n
            choice=torch.tensor(vals,device=used.device); choice[~active]=-1
        active &= choice>=0
        for m in range(4):
            ids=torch.where(active & (choice==m) & (used+A[m]<=B))[0]
            denied=active & (choice==m) & (used+A[m]>B); active[denied]=False
            if len(ids): scatter(b,model.advance(take(b,ids),m),ids); used[ids]+=A[m]; traces[ids,t]=m
    assert bool((used<=B).all())
    return b,used,traces

def tree(model,xs):
    result={():independent(model.initial(xs))}
    for depth in range(2):
        for path in [p for p in result if len(p)==depth]:
            for m in range(4): result[path+(m,)]=model.advance(result[path],m)
    return result

def teacher(table,target,B,base,A,C):
    u={p:utility(b[2],target) for p,b in table.items()}; rows=[]; labels=[]
    for price in PRICES:
        for p in [(),(0,),(1,),(2,),(3,)]:
            left=B-base-len(p)*C-sum(A[m] for m in p)
            if left<C: continue
            values=[u[p]-price*C/B]
            for m in range(4):
                if left<C+A[m]: values.append(values[0]); continue
                child=p+(m,); value=u[child]
                if not p and left-C-A[m]>=C:
                    candidates=[value-price*C/B]
                    candidates += [u[child+(j,)]-price*(C+A[j])/B for j in range(4) if left-C-A[m]>=C+A[j]]
                    value=torch.stack(candidates).max(0).values
                values.append(value-price*(C+A[m])/B)
            rows.append(features(table[p],left,2-len(p),price,B)); labels.append(100*(torch.stack(values,1)-u[p][:,None]))
    return torch.cat(rows),torch.cat(labels)

def summarize(b,used,target,traces,B):
    ll=losses(b[2],target); u=utility(b[2],target)
    return dict(losses={n:float(ll[:,i].mean()) for i,n in enumerate(NAMES)},utility=float(u.mean()),net=float((u-ETA*used/B).mean()),dense_macs=float(used.mean()),max_dense_macs=float(used.max()),per_example_utility=u.cpu().tolist(),per_example_macs=used.cpu().tolist(),trace=traces.cpu().tolist())
def save_json(path,data):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2,allow_nan=False)); tmp.replace(path)

def experiment(args):
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    if args.device=='cuda' and not torch.cuda.is_available():
        save_json(out/'result.json',dict(complete=False,cuda_available=False,reason='CUDA was required but is unavailable',torch=torch.__version__))
        print('CUDA was required but is unavailable'); return 4
    device=torch.device('cuda' if args.device=='auto' and torch.cuda.is_available() else ('cpu' if args.device=='auto' else args.device))
    torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
    sets={k:dataset(n,s,k=='ood',device) for k,n,s in [('train',args.train,101),('val',args.val,202),('test',args.test,303),('ood',args.test,404)]}
    start=time.perf_counter(); out=Path(args.output); out.mkdir(parents=True,exist_ok=True)
    result=dict(protocol='four-output-neural-v1',source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),torch=torch.__version__,device=str(device),config=vars(args),runs=[],complete=False)
    result.update(cuda_available=torch.cuda.is_available(),device_name=torch.cuda.get_device_name(device) if device.type=='cuda' else 'CPU')
    result['cost_scope']='Executed dense Linear MACs; training contractions analytic from autograd requirements. Bias, activations, norms, special functions and memory excluded; time/profiler separate.'
    def guard():
        if time.perf_counter()-start>args.max_seconds: raise TimeoutError('wall-time work limit; partial results retained')
    def phase(fn,meter):
        guard(); before=meter.snap(); sync(device); t=time.perf_counter(); value=fn(); sync(device)
        return value,dict(seconds=time.perf_counter()-t,**difference(before,meter.snap()))
    try:
        for seed in [int(v) for v in args.seeds.split(',')]:
            counts=[]
            for mode in ['hepta','ordinary']:
                guard(); random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
                model=Generator(args.width,mode).to(device); critic=nn.Sequential(nn.Linear(4*args.width+15,24),nn.Tanh(),nn.Linear(24,5)).to(device)
                meter=Meter(model,critic); base,A,C=costs(args.width); B=base+2*sorted(A)[1]+2*C
                counts.append(sum(p.numel() for p in model.parameters())); trainx,trainy=sets['train']
                def fit_generator():
                    opt=torch.optim.AdamW(model.parameters(),lr=.003)
                    for step in range(args.steps):
                        guard(); idx=torch.randint(len(trainx[0]),(48,),device=device); y=[v[idx] for v in trainy]
                        b=model.initial([v[idx] for v in trainx]); loss=losses(b[2],y).mean()
                        for _ in range(2): b=model.advance(b,random.randrange(4)); loss=loss+losses(b[2],y).mean()
                        opt.zero_grad(); (loss/3).backward(); nn.utils.clip_grad_norm_(model.parameters(),1.); opt.step()
                _,genlog=phase(fit_generator,meter)
                with torch.no_grad():
                    xy,tablelog=phase(lambda:teacher(tree(model,trainx),trainy,B,base,A,C),meter)
                def fit_critic():
                    opt=torch.optim.AdamW(critic.parameters(),lr=.003)
                    for _ in range(args.critic_steps):
                        guard(); idx=torch.randint(len(xy[0]),(128,),device=device); loss=F.mse_loss(critic(xy[0][idx]),xy[1][idx])
                        opt.zero_grad(); loss.backward(); opt.step()
                _,criticlog=phase(fit_critic,meter); del xy
                with torch.no_grad():
                    sync(device); valstart=time.perf_counter(); valbefore=meter.snap()
                    vt=tree(model,sets['val'][0]); legal=[p for p in vt if base+sum(A[m] for m in p)<=B]
                    best=max(legal,key=lambda p:float(utility(vt[p][2],sets['val'][1]).mean())-ETA*(base+sum(A[m] for m in p))/B)
                    candidate=[]
                    for price in PRICES:
                        b,used,tr=run(model,sets['val'][0],critic,'feedback',(),price,B,base,A,C)
                        candidate.append(float((utility(b[2],sets['val'][1])-ETA*used/B).mean()))
                    chosen=PRICES[int(np.argmax(candidate))]; del vt
                    sync(device); vallog=dict(seconds=time.perf_counter()-valstart,**difference(valbefore,meter.snap()))
                    record=dict(seed=seed,mode=mode,parameters=counts[-1],critic_parameters=sum(p.numel() for p in critic.parameters()),base_mac=base,action_macs=A,critic_mac=C,budget=B,best_fixed=list(best),feedback_price=chosen,training={'generator':genlog,'counterfactual_label_build':tablelog,'critic':criticlog},evaluation={})
                    record['validation_selection']=vallog
                    for split in ['test','ood']:
                        xs,ys=sets[split]; report={}
                        for kind,path in [('none',()),('equal',()),('fixed',best),('feedback',())]:
                            (b,used,tr),timing=phase(lambda:run(model,xs,critic,kind,path,chosen,B,base,A,C),meter)
                            assert timing['forward_dense_macs']==int(used.sum())
                            report[kind]=dict(**summarize(b,used,ys,tr,B),execution=timing)
                            if kind=='feedback' and split=='test':
                                torch.save({'prediction':[v[:8].cpu() for v in b[2]],'input':[v[:8].cpu() for v in xs],'target':[v[:8].cpu() for v in ys]},out/f'samples_{seed}_{mode}.pt')
                        tt,tlog=phase(lambda:tree(model,xs),meter); us=torch.stack([utility(tt[p][2],ys) for p in legal]); cs=torch.tensor([base+sum(A[m] for m in p) for p in legal],device=device)
                        scores=us-ETA*cs[:,None]/B; bestids=scores.argmax(0)
                        report['offline_oracle']=dict(utility=float(us.gather(0,bestids[None]).mean()),net=float(scores.max(0).values.mean()),selected_path_macs=float(cs[bestids].float().mean()),actual_enumeration=tlog,scope='Label-using exhaustive terminal-path oracle; enlarged class with free decisions, offline enumeration not a budget-feasible deployment.')
                        record['evaluation'][split]=report; del tt
                    record['single_request_latency_ms']={}
                    for kind,path in [('none',()),('equal',()),('fixed',best),('feedback',())]:
                        times=[]
                        for _ in range(3):
                            sync(device); tick=time.perf_counter()
                            run(model,[v[:1] for v in sets['test'][0]],critic,kind,path,chosen,B,base,A,C)
                            sync(device); times.append(1000*(time.perf_counter()-tick))
                        record['single_request_latency_ms'][kind]=times
                    record['latency_scope']='Three serial repeats of the first test input; full-batch execution time also retained. Small mechanism timing, not a hardware performance benchmark.'
                    activities=[torch.profiler.ProfilerActivity.CPU]
                    if device.type=='cuda': activities.append(torch.profiler.ProfilerActivity.CUDA)
                    with torch.profiler.profile(activities=activities,with_flops=True) as prof:
                        run(model,[v[:1] for v in sets['test'][0]],critic,'feedback',(),chosen,B,base,A,C); sync(device)
                    record['profile']=[dict(op=e.key,count=e.count,cpu_us=e.cpu_time_total,device_us=getattr(e,'device_time_total',0),flops=e.flops) for e in prof.key_averages()]
                    record['cuda_device_event_names']=dict(Counter(e.name for e in prof.events() if 'CUDA' in str(e.device_type)))
                    record['profile_scope']='One feedback request; CPU operator events and CUDA device events (including copies where present). Not a total-FLOP or latency-bound proof.'
                    torch.save({'generator':model.state_dict(),'critic':critic.state_dict(),'mode':mode,'width':args.width,'price':chosen,'budget':B},out/f'checkpoint_{seed}_{mode}.pt')
                    result['runs'].append(record); save_json(out/'result.json',result)
                del model,critic; guard()
            assert counts[0]==counts[1], 'ablation parameter mismatch'
        result['complete']=True
    except TimeoutError as err: result['incomplete_reason']=str(err)
    except Exception as err:
        result['incomplete_reason']=type(err).__name__+': '+str(err)
        result['failure_traceback']=traceback.format_exc()
    result['elapsed_seconds']=time.perf_counter()-start; save_json(out/'result.json',result)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-manifest.json']
    save_json(out/'artifact-manifest.json',dict(schema='hepta-artifact-manifest-v1',request_id=args.request_id,files=files))
    print(json.dumps(dict(complete=result['complete'],runs=len(result['runs']),elapsed_seconds=result['elapsed_seconds'],output=str(out))))
    return 0 if result['complete'] else 4

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--output',default='outputs'); p.add_argument('--request-id',default='neural-portfolio-v1')
    p.add_argument('--device',default='auto'); p.add_argument('--seeds',default='11,23,37'); p.add_argument('--width',type=int,default=12)
    p.add_argument('--steps',type=int,default=80); p.add_argument('--critic-steps',type=int,default=120)
    p.add_argument('--train',type=int,default=384); p.add_argument('--val',type=int,default=48); p.add_argument('--test',type=int,default=64)
    p.add_argument('--max-seconds',type=float,default=540)
    raise SystemExit(experiment(p.parse_args()))
