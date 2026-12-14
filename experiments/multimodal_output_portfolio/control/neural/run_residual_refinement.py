#!/usr/bin/env python3
"""Predeclared bounded residual-capability experiment; original sources stay frozen."""
import argparse, copy, hashlib, importlib.util, itertools, json, os, random, time, traceback
from pathlib import Path
os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

BASE_SHA = '9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804'
RESULT_SHA = '4b2f011a81c2ce97ea4d1166ef5abd73a5bca0abe3f6ecde8d2358051c5f2138'
MANIFEST_SHA = '520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d'
KAPPA = .01 / 18336
B, INITIAL, A, C = 25184, 10368, [3504,3504,3600,5328], 2080
SEEDS, ARMS, PATHS = (11,23,37), ('latest','initial_only'), list(itertools.product(range(4),repeat=2))

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value): Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+'\n')
def freeze(model):
    model.eval()
    for p in model.parameters(): p.requires_grad_(False)
def state_hash(model):
    h=hashlib.sha256()
    for k,v in sorted(model.state_dict().items()): h.update(k.encode()); h.update(v.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()

class ResidualGenerator(nn.Module):
    def __init__(self,base,arm):
        super().__init__(); self.base=base; self.arm=arm; self.w=base.w; freeze(base)
        self.drive=nn.ModuleList([nn.Linear(8*self.w,self.w) for _ in range(4)])
        self.delta=nn.ModuleList([nn.Linear(self.w,self.w) for _ in range(4)])
        for layer in self.delta: nn.init.zeros_(layer.weight); nn.init.zeros_(layer.bias)
    def initial(self,xs):
        with torch.no_grad(): z,s,y,c=self.base.initial(xs)
        return [v.clone() for v in z],[tuple(v.clone() for v in t) for t in s],y,c,[v.clone() for v in z]
    def advance(self,b,m):
        z,s,y,c,anchor=list(b[0]),list(b[1]),list(b[2]),b[3].clone(),b[4]
        others=z if self.arm=='latest' else anchor
        context=torch.cat([z[m],*s[m],*[others[j] for j in range(4) if j!=m]],1)
        proposed,s[m]=self.base.core(self.drive[m](context).tanh(),s[m])
        delta=self.delta[m](proposed).tanh(); z[m]=z[m]+delta
        y[m]=self.base.decode(z[m],m); c[:,m]+=1
        return (z,s,y,c,anchor),delta

def take(b,idx):
    return [v[idx] for v in b[0]],[tuple(v[idx] for v in s) for s in b[1]],[v[idx] for v in b[2]],b[3][idx],[v[idx] for v in b[4]]
def scatter(b,small,idx):
    for m in range(4):
        b[0][m][idx]=small[0][m]; b[2][m][idx]=small[2][m]
        for k in range(4): b[1][m][k][idx]=small[1][m][k]
    b[3][idx]=small[3]
def features(b,left,depth):
    n=len(b[3]); summaries=torch.stack([v for y in b[2] for v in (y.mean(1),y.std(1))],1)
    if not torch.is_tensor(left): left=torch.full((n,),float(left),device=b[3].device)
    extra=torch.stack([left/B,torch.full_like(left,depth/2),torch.full_like(left,.01)],1)
    return torch.cat([*b[0],*[v for s in b[1] for v in s],summaries,b[3]/2,extra],1)
def critic(device): return nn.Sequential(nn.Linear(255,8),nn.Tanh(),nn.Linear(8,5)).to(device)
def choose(policy,b,left,depth):
    scores=policy(features(b,left,depth)).clone()
    for j in range(4): scores[:,j+1].masked_fill_(left-C<A[j],-float('inf'))
    return scores.argmax(1)-1
def tree(model,xs):
    states={():model.initial(xs)}
    for depth in range(2):
        for path in [p for p in states if len(p)==depth]:
            for m in range(4): states[path+(m,)]=model.advance(states[path],m)[0]
    return states
def run(model,xs,kind,root=None,terminal=None,path=()):
    b=model.initial(xs); n=len(xs[0]); used=torch.full((n,),float(INITIAL),device=xs[0].device)
    active=torch.ones(n,dtype=torch.bool,device=used.device); tr=torch.full((n,2),-1,device=used.device,dtype=torch.long)
    for t in range(2):
        action=torch.full((n,),-1,device=used.device,dtype=torch.long)
        if kind=='causal':
            idx=torch.where(active & (used+C<=B))[0]; active &= used+C<=B
            if len(idx): action[idx]=choose(root if t==0 else terminal,take(b,idx),B-used[idx],2-t); used[idx]+=C
        else:
            vals=[(i+t)%4 for i in range(n)] if kind=='equal' else [path[t] if t<len(path) else -1]*n
            action=torch.tensor(vals,device=used.device); action[~active]=-1
        active &= action>=0
        for m in range(4):
            idx=torch.where(active & (action==m) & (used+A[m]<=B))[0]
            active[active & (action==m) & (used+A[m]>B)]=False
            if len(idx): scatter(b,model.advance(take(b,idx),m)[0],idx); used[idx]+=A[m]; tr[idx,t]=m
    assert bool((used<=B).all())
    return b,used,tr

def terminal_labels(states,u):
    xx,yy=[],[]
    for m in range(4):
        p=(m,); left=B-INITIAL-C-A[m]
        values=[u[p]-KAPPA*C]+[u[p+(j,)]-KAPPA*(C+A[j]) for j in range(4)]
        xx.append(features(states[p],left,1)); yy.append(100*(torch.stack(values,1)-u[p][:,None]))
    return torch.cat(xx),torch.cat(yy)
def root_labels(states,u,terminal):
    values=[u[()]-KAPPA*C]
    for m in range(4):
        p=(m,); left=torch.full_like(u[p],float(B-INITIAL-C-A[m]))
        selected=choose(terminal,states[p],left,1)+1
        candidates=[u[p]-KAPPA*(2*C+A[m])]
        candidates += [u[p+(j,)]-KAPPA*(2*C+A[m]+A[j]) for j in range(4)]
        values.append(torch.stack(candidates,1).gather(1,selected[:,None]).squeeze(1))
    return features(states[()],B-INITIAL,2),100*(torch.stack(values,1)-u[()][:,None])
def metrics(base,b,used,target,tr):
    u=base.utility(b[2],target); loss=base.losses(b[2],target); net=u-KAPPA*used
    return dict(utility=float(u.mean()),net=float(net.mean()),dense_macs=float(used.mean()),
        max_dense_macs=int(used.max()),losses={name:float(loss[:,m].mean()) for m,name in enumerate(base.NAMES)},
        per_example_utility=u.cpu().tolist(),per_example_net=net.cpu().tolist(),
        per_example_macs=used.cpu().tolist(),trace=tr.cpu().tolist())

def main(args):
    output=Path(args.output).resolve(); input_root=Path(args.base_results).resolve()
    if output==input_root or output.is_relative_to(input_root) or input_root.is_relative_to(output): raise ValueError('output and frozen inputs must not overlap')
    if output.exists() and (not output.is_dir() or any(output.iterdir())): raise ValueError('output must be absent or empty')
    output.mkdir(parents=True,exist_ok=True); started=time.perf_counter()
    result=dict(protocol='anchored-residual-v1',complete=False,runs=[],config=vars(args),source_sha256=sha(__file__),base_source_sha256=BASE_SHA,base_result_sha256=RESULT_SHA,kappa=KAPPA,budget=B,base_mac=INITIAL,action_macs=A,critic_mac=C,test_evaluated=False)
    try:
        if sha(args.base_source)!=BASE_SHA: raise ValueError('base source mismatch')
        spec=importlib.util.spec_from_file_location('frozen_base',args.base_source); base=importlib.util.module_from_spec(spec); spec.loader.exec_module(base)
        class AccountingMeter(base.Meter):
            def __init__(self,*models): self.grad_forward=0; super().__init__(*models)
            def hook(self,layer,inputs,out):
                if torch.is_grad_enabled(): self.grad_forward+=out.numel()//layer.out_features*layer.in_features*layer.out_features
                super().hook(layer,inputs,out)
            def snap(self):
                return dict(**super().snap(),grad_enabled_forward_dense_macs=self.grad_forward,
                    combined_dense_contractions=self.forward+self.training_dense-self.grad_forward)
        if not torch.cuda.is_available(): raise RuntimeError('CUDA required but unavailable')
        device=torch.device('cuda'); torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
        result.update(torch=torch.__version__,device='cuda',cuda_available=True,device_name=torch.cuda.get_device_name(device))
        prior=Path(args.base_results); original=json.loads((prior/'result.json').read_text())
        if sha(prior/'result.json')!=RESULT_SHA or not original['complete']: raise ValueError('original result mismatch')
        if sha(prior/'artifact-manifest.json')!=MANIFEST_SHA: raise ValueError('original manifest hash mismatch')
        manifest=json.loads((prior/'artifact-manifest.json').read_text()); bindings={f['path']:f for f in manifest['files']}
        if bindings['result.json']['sha256']!=RESULT_SHA: raise ValueError('original manifest mismatch')
        result['base_manifest_sha256']=sha(prior/'artifact-manifest.json')
        sets={key:base.dataset(n,seed,False,device) for key,n,seed in [('train',1024,810101),('select',256,810202),('gate',256,810303),('terminal',1024,810606),('root',1024,810707)]}
        result['data_scope']='Fresh noise, same60 IID clean factors and4 OOD factors. Test810404/OOD810505 created only after the global development gate.'
        result['cost_scope']='Executed dense Linear MACs; scalar/special functions and memory excluded. Fixed absolute kappa; synchronized phases and overall elapsed time separate.'
        def guard():
            if time.perf_counter()-started>args.max_seconds: raise TimeoutError('bounded work limit reached')
        def phase(fn,meter):
            guard(); before=meter.snap(); base.sync(device); tick=time.perf_counter(); value=fn(); base.sync(device)
            return value,dict(seconds=time.perf_counter()-tick,**base.difference(before,meter.snap()))
        def fit_critic(net,xy,seed,record):
            generator=torch.Generator(device=device).manual_seed(seed); opt=torch.optim.AdamW(net.parameters(),lr=.003)
            for _ in range(120):
                guard(); idx=torch.randint(len(xy[0]),(128,),generator=generator,device=device)
                opt.zero_grad(); F.mse_loss(net(xy[0][idx]),xy[1][idx]).backward(); nn.utils.clip_grad_norm_(net.parameters(),1.); opt.step()
                record['controller_steps_executed']+=1
        def assess(model,root,terminal,fixed,data,meter,preview_path=None,identity=None):
            xs,ys=data; reports={}
            preview=None if preview_path is None else dict(**identity,split='validation_gate810303',example_index=0,
                input=[v[0].cpu().tolist() for v in xs],target=[v[0].cpu().tolist() for v in ys],
                scope='Predetermined synthetic validation example. Text predictions are logits. Copies reuse assessed outputs, without another forward.')
            for name,path in [('none',()),('equal',()),('fixed',fixed),('causal',())]:
                (b,used,tr),timing=phase(lambda:run(model,xs,name,root,terminal,path),meter)
                assert timing['forward_dense_macs']==int(used.sum())
                reports[name]=dict(**metrics(base,b,used,ys,tr),execution=timing)
                if preview is not None and name in ('none','causal'):
                    preview[name+'_prediction']=[v[0].cpu().tolist() for v in b[2]]
                    preview[name+'_trace']=tr[0].cpu().tolist(); preview[name+'_dense_macs']=int(used[0])
            if preview is not None: save(preview_path,preview)
            return reports
        fitted=[]
        for seed in SEEDS:
            for mode in ('hepta','ordinary'):
                checkpoint_path=prior/f'checkpoint_{seed}_{mode}.pt'; binding=bindings[checkpoint_path.name]
                if sha(checkpoint_path)!=binding['sha256'] or checkpoint_path.stat().st_size!=binding['bytes']: raise ValueError('checkpoint binding mismatch')
                checkpoint=torch.load(checkpoint_path,map_location=device,weights_only=True)
                if checkpoint['width']!=12 or checkpoint['mode']!=mode: raise ValueError('base geometry mismatch')
                original_model=base.Generator(12,mode).to(device); original_model.load_state_dict(checkpoint['generator']); freeze(original_model)
                original_hash=state_hash(original_model); rng=torch.Generator(device=device).manual_seed(seed+60000)
                batches=[torch.randint(1024,(64,),generator=rng,device=device) for _ in range(256)]
                order=random.Random(seed+70000); schedule=[]
                for _ in range(16): block=list(PATHS); order.shuffle(block); schedule.extend(block)
                batch_hash=hashlib.sha256(torch.stack(batches).cpu().numpy().tobytes()).hexdigest()
                for arm in ARMS:
                    guard(); torch.manual_seed(seed+50000); model=ResidualGenerator(copy.deepcopy(original_model),arm).to(device)
                    initial_hash=state_hash(model)
                    torch.manual_seed(seed+80000); terminal=critic(device)
                    torch.manual_seed(seed+90000); root=critic(device)
                    assert sum(p.numel() for p in model.parameters() if p.requires_grad)==5280
                    assert sum(p.numel() for p in terminal.parameters())==2093
                    meter=AccountingMeter(model,terminal,root); selection=[]; best=None
                    record=dict(seed=seed,mode=mode,arm=arm,initial_model_sha256=initial_hash,base_tensor_sha256=original_hash,
                        batch_index_sha256=batch_hash,path_schedule=schedule,frozen_registered_parameters=11512,
                        residual_parameters=5280,controller_parameters=4186,controller_steps_executed=0,
                        residual_steps_executed=0,selection=selection,phases={},evaluation={})
                    result['runs'].append(record)
                    def check_anchor():
                        with torch.no_grad():
                            b=model.initial([v[:8] for v in sets['train'][0]])
                            for m in range(4):
                                after,_=model.advance(b,m)
                                assert all(torch.equal(x,y) for x,y in zip(b[2],after[2]))
                    _,record['phases']['zero_residual_output_identity']=phase(check_anchor,meter)
                    assert record['phases']['zero_residual_output_identity']['forward_dense_macs']==8*(INITIAL+sum(A))
                    trainx,trainy=sets['train']; opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=.001,weight_decay=.0001)
                    train_log=[]
                    def train_to(first,last):
                        for step in range(first,last):
                            guard(); idx=batches[step]; target=[v[idx] for v in trainy]
                            b0=model.initial([v[idx] for v in trainx]); u0=base.utility(b0[2],target).detach()
                            b1,d1=model.advance(b0,schedule[step][0]); b2,d2=model.advance(b1,schedule[step][1])
                            u1=base.utility(b1[2],target); u2=base.utility(b2[2],target)
                            loss=-(u1.mean()+u2.mean())/2+.5*((u0-u1).relu().mean()+(u0-u2).relu().mean())+.0001*(d1.square().mean()+d2.square().mean())/2
                            opt.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad],1.); opt.step()
                            record['residual_steps_executed']+=1
                            if (step+1)%16==0: train_log.append(dict(step=step+1,loss=float(loss),u0=float(u0.mean()),u1=float(u1.mean()),u2=float(u2.mean())))
                    last=0
                    for stop in (64,128,256):
                        _,record['phases'][f'residual_training_{last}_{stop}']=phase(lambda:train_to(last,stop),meter); last=stop
                        with torch.no_grad():
                            def select_fixed():
                                states=tree(model,sets['select'][0])
                                return [dict(path=list(p),net=float(base.utility(b[2],sets['select'][1]).mean())-KAPPA*(INITIAL+sum(A[m] for m in p))) for p,b in states.items()]
                            candidates,timing=phase(select_fixed,meter)
                            winner=max(candidates,key=lambda item:item['net']); selection.append(dict(step=stop,candidates=candidates,execution=timing))
                            if best is None or winner['net']>best['net']:
                                best=dict(step=stop,net=winner['net'],stop_net=candidates[0]['net'],fixed=winner['path'],drive=copy.deepcopy(model.drive.state_dict()),delta=copy.deepcopy(model.delta.state_dict()))
                    model.drive.load_state_dict(best['drive']); model.delta.load_state_dict(best['delta']); freeze(model)
                    record.update(selected_step=best['step'],fixed_path=best['fixed'],select_net=best['net'],select_stop_net=best['stop_net'],select_gain=best['net']-best['stop_net'],training_log=train_log)
                    assert state_hash(model.base)==original_hash
                    record['frozen_generator_sha256']=state_hash(model)
                    fitted.append((model,root,terminal,meter,record))
                    torch.save(dict(drive=model.drive.state_dict(),delta=model.delta.state_dict(),arm=arm,mode=mode,seed=seed,selected_step=best['step']),output/f'residual_{seed}_{mode}_{arm}.pt')
                    save(output/'result.json',result)
        result['refiner_gate']=dict(passed=any(r['fixed_path'] and r['select_gain']>0 for r in result['runs']),
            interpretation='A sufficient development screen on validation selection; failure does not prove no conditional policy could help.')
        if result['refiner_gate']['passed']:
            for model,root,terminal,meter,record in fitted:
                seed=record['seed']; record.update(terminal_initial_sha256=state_hash(terminal),root_initial_sha256=state_hash(root))
                for stage,crit,source,offset in [('terminal',terminal,'terminal',100000),('root',root,'root',110000)]:
                    with torch.no_grad():
                        states,timing=phase(lambda:tree(model,sets[source][0]),meter); record['phases'][stage+'_tree']=timing
                        def make_labels():
                            u={p:base.utility(b[2],sets[source][1]) for p,b in states.items()}
                            return terminal_labels(states,u) if stage=='terminal' else root_labels(states,u,terminal)
                        xy,timing=phase(make_labels,meter); record['phases'][stage+'_labels']=timing; del states
                    _,record['phases'][stage+'_training']=phase(lambda:fit_critic(crit,xy,seed+offset,record),meter); freeze(crit); del xy
                record['frozen_terminal_sha256']=state_hash(terminal)
                preview_file=f"preview_gate_{seed}_{record['mode']}_{record['arm']}.json"; record['preview_gate_file']=preview_file
                with torch.no_grad(): record['evaluation']['gate']=assess(model,root,terminal,tuple(record['fixed_path']),sets['gate'],meter,
                    output/preview_file,{k:record[k] for k in ('seed','mode','arm')})
                assert state_hash(model)==record['frozen_generator_sha256']
                torch.save(dict(root=root.state_dict(),terminal=terminal.state_dict()),output/f"controllers_{seed}_{record['mode']}_{record['arm']}.pt")
                save(output/'result.json',result)
            groups=[]
            for mode in ('hepta','ordinary'):
                for arm in ARMS:
                    rows=[r for r in result['runs'] if r['mode']==mode and r['arm']==arm]
                    gaps={name:[r['evaluation']['gate']['causal']['net']-r['evaluation']['gate'][name]['net'] for r in rows] for name in ('none','fixed')}
                    passing=all(sum(vals)/3>0 and sum(v>0 for v in vals)>=2 for vals in gaps.values())
                    groups.append(dict(mode=mode,arm=arm,seeds=[r['seed'] for r in rows],net_differences=gaps,passed=passing))
            result['controller_gate']=dict(groups=groups,passed=any(g['passed'] for g in groups),interpretation='Engineering development decision, not a significance test; all groups retained.')
            if result['controller_gate']['passed']:
                tests={k:base.dataset(256,s,ood,device) for k,s,ood in [('test',810404,False),('ood',810505,True)]}
                for model,root,terminal,meter,record in fitted:
                    with torch.no_grad():
                        for split,data in tests.items(): record['evaluation'][split]=assess(model,root,terminal,tuple(record['fixed_path']),data,meter)
                    assert state_hash(model)==record['frozen_generator_sha256'] and state_hash(terminal)==record['frozen_terminal_sha256']
                    save(output/'result.json',result)
                result['test_evaluated']=True; result['outcome']='completed_full_test_package'
            else: result['outcome']='controller_gate_failed_test_not_opened'
            for model,root,terminal,meter,record in fitted:
                times={}
                with torch.no_grad():
                    for kind,path in [('none',()),('fixed',tuple(record['fixed_path'])),('causal',())]:
                        ms=[]
                        for _ in range(3):
                            guard(); base.sync(device); tick=time.perf_counter(); run(model,[v[:1] for v in sets['gate'][0]],kind,root,terminal,path); base.sync(device); ms.append(1000*(time.perf_counter()-tick))
                        times[kind]=ms
                record['serial_latency_ms']=times
                record['latency_scope']='Three repeats of first validation-gate request; not p95. Dense MAC hooks and batched phase timing retained.'
        else: result['outcome']='refiner_gate_failed_no_controller_or_test'
        for model,root,terminal,meter,record in fitted:
            assert state_hash(model.base)==record['base_tensor_sha256']
            record['meter_final']=meter.snap()
        result['complete']=True
    except Exception as exc:
        result['failure']=type(exc).__name__+': '+str(exc); result['failure_traceback']=traceback.format_exc()
    result['elapsed_seconds']=time.perf_counter()-started; save(output/'result.json',result)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(output.iterdir()) if p.is_file() and p.name!='artifact-manifest.json']
    save(output/'artifact-manifest.json',dict(schema='hepta-artifact-manifest-v1',request_id=args.request_id,files=files))
    print(json.dumps({k:result.get(k) for k in ('complete','outcome','test_evaluated','elapsed_seconds','failure')}))
    return 0 if result['complete'] else 4

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--base-source',required=True)
    parser.add_argument('--base-results',required=True); parser.add_argument('--output',required=True)
    parser.add_argument('--request-id',required=True); parser.add_argument('--max-seconds',type=float,default=540)
    raise SystemExit(main(parser.parse_args()))
