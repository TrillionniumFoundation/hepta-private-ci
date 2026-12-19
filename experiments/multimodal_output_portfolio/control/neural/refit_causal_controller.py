#!/usr/bin/env python3
"""Predeclared causal correction; frozen generators and matched root critics.
Risk-neutral synthetic utility; not recursive NDU, FBSDE or a foundation model.
"""
import argparse, copy, hashlib, importlib.util, json, os, time, traceback
from pathlib import Path
os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
import torch
from torch import nn
from torch.nn import functional as F
BASE_SHA='9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804'
SEEDS=(11,23,37)

def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def state_digest(model):
    h=hashlib.sha256()
    for name,value in sorted(model.state_dict().items()):
        h.update(name.encode()); h.update(str((value.dtype,tuple(value.shape))).encode()); h.update(value.detach().cpu().contiguous().numpy().tobytes())
    return h.hexdigest()
def write_json(path,obj):
    tmp=path.with_suffix('.tmp'); tmp.write_text(json.dumps(obj,indent=2,allow_nan=False)); tmp.replace(path)
def factory(w,device): return nn.Sequential(nn.Linear(4*w+15,24),nn.Tanh(),nn.Linear(24,5)).to(device)
def freeze(model):
    model.eval()
    for parameter in model.parameters(): parameter.requires_grad_(False)
def import_base(path):
    if digest(path)!=BASE_SHA: raise ValueError('base executable SHA differs from frozen protocol')
    spec=importlib.util.spec_from_file_location('frozen_neural_portfolio',path)
    module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); return module

def main(args):
    out=Path(args.output); out.mkdir(parents=True,exist_ok=True); start=time.perf_counter()
    result=dict(protocol='causal-continuation-v1',complete=False,runs=[],config=vars(args),base_source_sha256=BASE_SHA,source_sha256=digest(__file__))
    def guard():
        if time.perf_counter()-start>args.max_seconds: raise TimeoutError('work time exceeded; partial results retained')
    try:
        base=import_base(args.base_source)
        if args.device=='cuda' and not torch.cuda.is_available(): raise RuntimeError('CUDA required but unavailable')
        device=torch.device(args.device); torch.set_num_threads(1); torch.use_deterministic_algorithms(True)
        result.update(torch=torch.__version__,cuda_available=torch.cuda.is_available(),device=str(device),device_name=torch.cuda.get_device_name(device) if device.type=='cuda' else 'CPU')
        prior_path=Path(args.base_results)/'result.json'; prior=json.loads(prior_path.read_text())
        if not prior.get('complete') or prior.get('source_sha256')!=BASE_SHA: raise ValueError('requires complete original frozen run')
        manifest_path=Path(args.base_results)/'artifact-manifest.json'
        manifest=json.loads(manifest_path.read_text()); bindings={item['path']:item for item in manifest['files']}
        if bindings['result.json']['sha256']!=digest(prior_path): raise ValueError('base result differs from original artifact manifest')
        result['base_manifest_sha256']=digest(manifest_path)
        old={(r['seed'],r['mode']):r for r in prior['runs']}
        if set(old)!={(s,m) for s in SEEDS for m in ('hepta','ordinary')}: raise ValueError('requires exactly six original checkpoints')
        result['base_result_sha256']=digest(prior_path)
        result['cost_scope']='Dense Linear MACs only; actual forward hooks checked. Special functions, scalar ops and memory excluded; synchronized time separate.'
        result['data_scope']='Train101; independent root-label noise707; validation202; new test505 and OOD606. IID clean support60; OOD clean support4.'
        data={k:base.dataset(n,s,k=='ood',device) for k,n,s in [('terminal',384,101),('root',384,707),('val',48,202),('test',64,505),('ood',64,606)]}
        def phase(fn,meter):
            guard(); before=meter.snap(); base.sync(device); t=time.perf_counter(); value=fn(); base.sync(device)
            return value,dict(seconds=time.perf_counter()-t,**base.difference(before,meter.snap()))
        def batches(n,seed):
            rng=torch.Generator(device=device).manual_seed(seed)
            return [torch.randint(n,(128,),generator=rng,device=device) for _ in range(120)]
        def fit(critic,x,y,batch_ids):
            optimizer=torch.optim.AdamW(critic.parameters(),lr=.003)
            for ids in batch_ids:
                guard(); loss=F.mse_loss(critic(x[ids]),y[ids]); optimizer.zero_grad(); loss.backward(); optimizer.step()
        def utilities(table,targets): return {p:base.utility(b[2],targets) for p,b in table.items()}
        @torch.no_grad()
        def terminal_labels(model,xs,ys,B,initial,A,C):
            table=base.tree(model,xs); values=utilities(table,ys); rows=[]; labels=[]
            for price in base.PRICES:
                for m in range(4):
                    path=(m,); left=B-initial-C-A[m]
                    if left<C: continue
                    scores=[values[path]-price*C/B]
                    scores += [values[path+(j,)]-price*(C+A[j])/B if left>=C+A[j] else scores[0] for j in range(4)]
                    rows.append(base.features(table[path],left,1,price,B)); labels.append(100*(torch.stack(scores,1)-values[path][:,None]))
            return torch.cat(rows),torch.cat(labels)
        @torch.no_grad()
        def terminal_decision(critic,bundle,left,price,B,A,C):
            n=len(bundle[3]); action=torch.full((n,),-1,device=device,dtype=torch.long); costs=torch.zeros(n,device=device)
            if left<C: return action,costs
            scores=critic(base.features(bundle,left,1,price,B))
            for j in range(4):
                if left<C+A[j]: scores[:,j+1]=-float('inf')
            action=scores.argmax(1)-1; costs+=C
            for j in range(4): costs+=(action==j)*A[j]
            return action,costs
        @torch.no_grad()
        def root_labels(table,values,terminal,B,initial,A,C,kind):
            rows=[]; labels=[]; left=B-initial
            for price in base.PRICES:
                q=[values[()]-price*C/B]
                for m in range(4):
                    path=(m,); child_left=left-C-A[m]
                    if child_left<0: q.append(q[0]); continue
                    if kind=='causal':
                        action,future_cost=terminal_decision(terminal,table[path],child_left,price,B,A,C)
                        selected=values[path].clone()
                        for j in range(4): selected=torch.where(action==j,values[path+(j,)],selected)
                        continuation=selected-price*future_cost/B
                    elif child_left>=C:
                        options=[values[path]-price*C/B]
                        options += [values[path+(j,)]-price*(C+A[j])/B for j in range(4) if child_left>=C+A[j]]
                        continuation=torch.stack(options).max(0).values
                    else: continuation=values[path]
                    q.append(continuation-price*(C+A[m])/B)
                rows.append(base.features(table[()],left,2,price,B)); labels.append(100*(torch.stack(q,1)-values[()][:,None]))
            return torch.cat(rows),torch.cat(labels)

        class DepthPolicy(nn.Module):
            def __init__(self,root,terminal):
                super().__init__(); self.root=root; self.terminal=terminal; self.capture=False; self.calls=[]
            def forward(self,features):
                depth=float(features[0,-2]); assert bool((features[:,-2]==depth).all())
                if depth==1.: scores=self.root(features)
                elif depth==.5: scores=self.terminal(features)
                else: raise ValueError('unknown decision depth')
                if self.capture:
                    if not bool(torch.isfinite(scores).all()): raise ValueError('non-finite critic score')
                    self.calls.append(dict(depth=round(2*depth),remaining=[round(v*B) for v in features[:,-3].detach().cpu().tolist()],scores=scores.detach().cpu().tolist(),bits=scores.detach().view(torch.int32).cpu().tolist()))
                return scores
        def decision_log(policy,traces,B,A,C,seed,mode,split):
            traces=traces.cpu().tolist(); rows=[]
            for call in policy.calls:
                depth=call['depth']; ids=list(range(len(traces))) if depth==2 else [i for i,t in enumerate(traces) if t[0]>=0 and B-initial-C-A[t[0]]>=C]
                assert len(ids)==len(call['scores'])
                for j,i in enumerate(ids):
                    before=call['remaining'][j]; action=traces[i][2-depth]; after=before-C
                    rows.append(dict(seed=seed,mode=mode,split=split,example_index=i,depth=depth,scores=call['scores'][j],raw_score_f32_bits=call['bits'][j],remaining_before_critic=before,critic_mac=C,remaining_after_critic=after,reserved_emit=0,action_macs=A,feasible_actions=[after>=a for a in A],selected_action=action,selected_action_mac=0 if action<0 else A[action],remaining_after_action=after-(0 if action<0 else A[action])))
            return rows

        for seed in SEEDS:
            for mode in ('hepta','ordinary'):
                guard(); run_start=time.perf_counter(); previous=old[(seed,mode)]
                checkpoint_path=Path(args.base_results)/f'checkpoint_{seed}_{mode}.pt'
                binding=bindings[checkpoint_path.name]
                if binding['sha256']!=digest(checkpoint_path) or binding['bytes']!=checkpoint_path.stat().st_size: raise ValueError('checkpoint differs from original artifact manifest')
                checkpoint=torch.load(checkpoint_path,map_location=device,weights_only=True)
                if checkpoint.get('mode')!=mode: raise ValueError('checkpoint mode differs from expected identity')
                w=checkpoint['width']; model=base.Generator(w,mode).to(device); model.load_state_dict(checkpoint['generator']); freeze(model)
                generator_hash=state_digest(model); original=factory(w,device); original.load_state_dict(checkpoint['critic']); freeze(original)
                torch.manual_seed(seed+10000); terminal=factory(w,device)
                torch.manual_seed(seed+20000); causal_root=factory(w,device); privileged_root=copy.deepcopy(causal_root)
                initial_hash=state_digest(causal_root); assert initial_hash==state_digest(privileged_root)
                initial,A,C=base.costs(w); B=checkpoint['budget']
                if (initial,A,C,B)!=(10368,[2352,2352,2448,4176],1632,18336): raise ValueError('unexpected base geometry')
                meter=base.Meter(model,original,terminal,causal_root,privileged_root)
                terminal_xy,terminal_label_cost=phase(lambda:terminal_labels(model,*data['terminal'],B,initial,A,C),meter)
                terminal_batches=batches(len(terminal_xy[0]),seed+30000)
                _,terminal_train_cost=phase(lambda:fit(terminal,*terminal_xy,terminal_batches),meter); del terminal_xy,terminal_batches
                freeze(terminal); terminal_hash=state_digest(terminal)
                with torch.no_grad():
                    root_table,root_tree_cost=phase(lambda:base.tree(model,data['root'][0]),meter)
                    root_u,root_score_cost=phase(lambda:utilities(root_table,data['root'][1]),meter)
                    causal_xy,causal_label_cost=phase(lambda:root_labels(root_table,root_u,terminal,B,initial,A,C,'causal'),meter)
                    privileged_xy,privileged_label_cost=phase(lambda:root_labels(root_table,root_u,terminal,B,initial,A,C,'privileged'),meter)
                assert torch.equal(causal_xy[0],privileged_xy[0]); del root_table,root_u
                root_batches=batches(len(causal_xy[0]),seed+40000)
                batch_hash=hashlib.sha256(torch.stack(root_batches).cpu().numpy().tobytes()).hexdigest()
                _,causal_train_cost=phase(lambda:fit(causal_root,*causal_xy,root_batches),meter)
                _,privileged_train_cost=phase(lambda:fit(privileged_root,*privileged_xy,root_batches),meter)
                del causal_xy,privileged_xy,root_batches
                freeze(causal_root); freeze(privileged_root)
                assert state_digest(terminal)==terminal_hash and state_digest(model)==generator_hash
                causal=DepthPolicy(causal_root,terminal); privileged=DepthPolicy(privileged_root,terminal)
                assert sum(p.numel() for p in causal.parameters())==sum(p.numel() for p in privileged.parameters())==3322
                record=dict(seed=seed,mode=mode,generator_parameters=sum(p.numel() for p in model.parameters()),controller_parameters_each=sum(p.numel() for p in causal.parameters()),old_controller_parameters=sum(p.numel() for p in original.parameters()),budget=B,base_mac=initial,action_macs=A,critic_mac=C,original_checkpoint_sha256=digest(checkpoint_path),generator_tensor_sha256=generator_hash,shared_terminal_tensor_sha256=terminal_hash,matched_root_initial_sha256=initial_hash,matched_root_batch_index_sha256=batch_hash,evaluation={})
                phases=dict(terminal_labels=terminal_label_cost,terminal_training=terminal_train_cost,root_tree_forward=root_tree_cost,root_utility_scoring=root_score_cost,causal_root_labels=causal_label_cost,privileged_root_labels=privileged_label_cost,causal_root_training=causal_train_cost,privileged_root_training=privileged_train_cost)
                common=['terminal_labels','terminal_training','root_tree_forward','root_utility_scoring']
                def total(names): return {k:sum(phases[n][k] for n in names) for k in ('seconds','forward_dense_macs','training_dense_macs','linear_calls')}
                record['training']=dict(phases=phases,actual_shared_experiment=total(list(phases)),causal_attributable=total(common+['causal_root_labels','causal_root_training']),privileged_attributable=total(common+['privileged_root_labels','privileged_root_training']),steps_per_policy=240,actual_experimental_steps=360,shared_stage_reuse=True)
                with torch.no_grad():
                    validation_before=meter.snap(); base.sync(device); vt0=time.perf_counter()
                    vt=base.tree(model,data['val'][0]); legal=[p for p in vt if initial+sum(A[m] for m in p)<=B]
                    fixed=max(legal,key=lambda p:float(base.utility(vt[p][2],data['val'][1]).mean())-base.ETA*(initial+sum(A[m] for m in p))/B)
                    prices={}; validation_values={}
                    for name,policy in [('causal_two_stage',causal),('privileged_two_stage',privileged)]:
                        values=[]
                        for price in base.PRICES:
                            b,used,tr=base.run(model,data['val'][0],policy,'feedback',(),price,B,initial,A,C)
                            values.append(float((base.utility(b[2],data['val'][1])-base.ETA*used/B).mean()))
                        prices[name]=base.PRICES[max(range(len(values)),key=values.__getitem__)]; validation_values[name]=values
                    base.sync(device); record['validation']=dict(seconds=time.perf_counter()-vt0,**base.difference(validation_before,meter.snap()),prices=prices,grid_values=validation_values,fixed=list(fixed),fixed_matches_original=list(fixed)==previous['best_fixed']); del vt
                    definitions=[('none','none',(),original,0.),('equal','equal',(),original,0.),('fixed','fixed',fixed,original,0.),('old_feedback','feedback',(),original,checkpoint['price']),('privileged_two_stage','feedback',(),privileged,prices['privileged_two_stage']),('causal_two_stage','feedback',(),causal,prices['causal_two_stage'])]
                    for split in ('test','ood'):
                        xs,ys=data[split]; reports={}
                        for name,kind,path,policy,price in definitions:
                            causal.capture=name=='causal_two_stage' and split=='test'; causal.calls=[]
                            (b,used,tr),timing=phase(lambda:base.run(model,xs,policy,kind,path,price,B,initial,A,C),meter)
                            assert timing['forward_dense_macs']==int(used.sum())
                            entry=base.summarize(b,used,ys,tr,B); entry['per_example_net']=[u-base.ETA*c/B for u,c in zip(entry['per_example_utility'],entry['per_example_macs'])]; entry['execution']=timing
                            if causal.capture:
                                entry['decision_receipts']=decision_log(causal,tr,B,A,C,seed,mode,split)
                                entry['instrumentation_scope']='Batch execution includes raw-score CPU copies; separate serial latency disables capture.'
                                torch.save({'prediction':[v[:8].cpu() for v in b[2]],'input':[v[:8].cpu() for v in xs],'target':[v[:8].cpu() for v in ys]},out/f'causal_samples_{seed}_{mode}.pt')
                                write_json(out/f'preview_{seed}_{mode}.json',dict(seed=seed,mode=mode,split='test505',example_index=0,dimensions=dict(text=[4,8],audio=[32],image=[6,6],video=[3,6,6]),input=[v[0].cpu().tolist() for v in xs],prediction=[v[0].cpu().tolist() for v in b[2]],target=[v[0].cpu().tolist() for v in ys],scope='Predetermined synthetic example; text predictions are logits, not natural language.'))
                            causal.capture=False; causal.calls=[]; reports[name]=entry
                        ot,oracle_forward=phase(lambda:base.tree(model,xs),meter)
                        def oracle_score():
                            us=torch.stack([base.utility(ot[p][2],ys) for p in legal]); cs=torch.tensor([initial+sum(A[m] for m in p) for p in legal],device=device)
                            net=us-base.ETA*cs[:,None]/B; ids=net.argmax(0)
                            return dict(utility=float(us.gather(0,ids[None]).mean()),net=float(net.max(0).values.mean()),selected_path_macs=float(cs[ids].float().mean()))
                        oracle,oracle_scoring=phase(oracle_score,meter); del ot
                        reports['offline_oracle']=dict(**oracle,tree_forward=oracle_forward,utility_scoring_and_selection=oracle_scoring,scope='Label-informed exhaustive enlarged-class oracle; decision information is free; full enumeration is not an online budget-feasible policy.')
                        record['evaluation'][split]=reports
                    record['serial_latency_ms']={}
                    for name,kind,path,policy,price in definitions:
                        times=[]
                        for _ in range(3):
                            base.sync(device); tick=time.perf_counter(); base.run(model,[v[:1] for v in data['test'][0]],policy,kind,path,price,B,initial,A,C); base.sync(device); times.append(1000*(time.perf_counter()-tick))
                        record['serial_latency_ms'][name]=times
                    record['latency_scope']='Three serial repeats of the first new test request; no score capture, not p95 or a hardware benchmark.'
                    activities=[torch.profiler.ProfilerActivity.CPU]+([torch.profiler.ProfilerActivity.CUDA] if device.type=='cuda' else [])
                    with torch.profiler.profile(activities=activities,with_flops=True) as profile:
                        base.run(model,[v[:1] for v in data['test'][0]],causal,'feedback',(),prices['causal_two_stage'],B,initial,A,C); base.sync(device)
                    record['profile']=[dict(op=e.key,count=e.count,cpu_us=e.cpu_time_total,device_us=getattr(e,'device_time_total',0),flops=e.flops) for e in profile.key_averages()]
                    assert state_digest(model)==generator_hash and state_digest(terminal)==terminal_hash
                    torch.save({'terminal':terminal.state_dict(),'causal_root':causal_root.state_dict(),'privileged_root':privileged_root.state_dict(),'seed':seed,'mode':mode,'width':w,'prices':prices,'budget':B,'generator_sha256':generator_hash},out/f'causal_controllers_{seed}_{mode}.pt')
                record['run_wall_seconds']=time.perf_counter()-run_start; result['runs'].append(record); write_json(out/'result.json',result)
                del model,original,terminal,causal_root,privileged_root,causal,privileged; guard()
        result['complete']=True
    except Exception as error:
        result['failure']=type(error).__name__+': '+str(error); result['traceback']=traceback.format_exc()
    result['elapsed_seconds']=time.perf_counter()-start; write_json(out/'result.json',result)
    files=[dict(path=p.name,bytes=p.stat().st_size,sha256=digest(p)) for p in sorted(out.iterdir()) if p.is_file() and p.name!='artifact-manifest.json']
    write_json(out/'artifact-manifest.json',dict(schema='hepta-artifact-manifest-v1',request_id=args.request_id,files=files))
    print(json.dumps(dict(complete=result['complete'],runs=len(result['runs']),elapsed_seconds=result['elapsed_seconds'],failure=result.get('failure'))))
    return 0 if result['complete'] else 4

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--base-source',default=str(Path(__file__).with_name('run_neural_portfolio.py')))
    parser.add_argument('--base-results',required=True); parser.add_argument('--output',default='causal-results')
    parser.add_argument('--request-id',default='neural-causal-v1'); parser.add_argument('--device',default='cuda'); parser.add_argument('--max-seconds',type=float,default=540)
    raise SystemExit(main(parser.parse_args()))
