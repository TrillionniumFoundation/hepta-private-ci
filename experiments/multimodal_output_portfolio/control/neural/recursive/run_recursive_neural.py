#!/usr/bin/env python3
"""Finite stochastic neural forward with conditional recursive entropic utility."""
import argparse, hashlib, importlib.util, itertools, json, math, os, time, traceback
from pathlib import Path
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
import numpy as np
import torch
BASE_SHA="9ba7ff07db3a3666290b8911b6668cfae8aa93f387ed11ffc2ae860af7ec7804"
RESIDUAL_SHA="ad5069bf236ee16b103a0def0dea2654886e0de7d7d24cfa521fc1cc6d67603e"
HELPER_SHA="fcb32d5022ed967b4ba0933d5d474830957be598bdd2096d7a93cefd934ad526"
MANIFESTS=("520ddcf4982d881eb9daa7b4fe6543830904ceb999d02b050e004acf12536c1d",
           "9dcc3b00f5b2f62b870779073c4a7a389060e6f57ede680d6d4ed795fc8a8b0a")
INITIAL,A,KAPPA=10368,(3504,3504,3600,5328),.01/18336
BUDGETS=(13872,17376,25184)
PROFILES={"neutral":(0.,0.,0.),"constant":(4.,4.,4.),"increasing":(2.,4.,8.)}
PATHS=[()]+[(a,) for a in range(4)]+list(itertools.product(range(4),repeat=2))

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value): Path(path).write_text(json.dumps(value,indent=2,allow_nan=False)+"\n")
def module(path,expected,name):
    if sha(path)!=expected: raise ValueError("source identity mismatch: "+name)
    spec=importlib.util.spec_from_file_location(name,path)
    loaded=importlib.util.module_from_spec(spec); spec.loader.exec_module(loaded)
    return loaded

def ce(values,eta,weights=None):
    values=np.asarray(values,dtype=np.float64)
    if weights is None: weights=np.full(values.shape[-1],1/values.shape[-1],dtype=np.float64)
    if eta==0: return np.sum(weights*values,axis=-1)
    power=np.log(weights)-eta*values
    top=np.max(power,axis=-1,keepdims=True)
    return -(top[...,0]+np.log(np.exp(power-top).sum(axis=-1)))/eta

def graph():
    nodes=[dict(parent=-1,action=-1,sign=0,depth=0,spent=0)]
    children=np.full((73,4,2),-1,dtype=np.int16)
    for depth in range(2):
        for parent in [i for i,n in enumerate(nodes) if n["depth"]==depth]:
            for action in range(4):
                for bit,sign in enumerate((-1,1)):
                    children[parent,action,bit]=len(nodes)
                    nodes.append(dict(parent=parent,action=action,sign=sign,depth=depth+1,
                                      spent=nodes[parent]["spent"]+A[action]))
    assert len(nodes)==73
    return nodes,children

def transition(model,state,action,noise):
    z,s,y,c,anchor=list(state[0]),list(state[1]),list(state[2]),state[3].clone(),state[4]
    others=z if model.arm=="latest" else anchor
    context=torch.cat([z[action],*s[action],*[others[j] for j in range(4) if j!=action]],1)
    proposed,s[action]=model.base.core(model.drive[action](context).tanh(),s[action])
    z[action]=z[action]+model.delta[action](proposed).tanh()+noise
    y[action]=model.base.decode(z[action],action); c[:,action]+=1
    return z,s,y,c,anchor

def solve(utility,posterior,nodes,children,etas,budget):
    count,n,_=utility.shape
    stop=np.stack([ce(utility[i],etas[row["depth"]],posterior) for i,row in enumerate(nodes)])
    value=stop.copy(); action=np.full((count,n),-1,dtype=np.int8)
    feasible=np.asarray([INITIAL+row["spent"]<=budget for row in nodes])
    for i in reversed(range(count)):
        row=nodes[i]
        if not feasible[i]:
            value[i]=0.; action[i]=-2
            continue
        if row["depth"]==2: continue
        for a in range(4):
            if INITIAL+row["spent"]+A[a]>budget: continue
            child=children[i,a]
            candidate=ce(value[child].T,etas[row["depth"]])-KAPPA*A[a]
            improve=candidate>value[i]
            value[i,improve]=candidate[improve]; action[i,improve]=a
    open_values=np.zeros((n,len(PATHS)),dtype=np.float64)
    legal=np.asarray([INITIAL+sum(A[a] for a in path)<=budget for path in PATHS])
    def fixed(node,path,j):
        if j==len(path): return stop[node]
        pair=children[node,path[j]]
        return ce(np.stack([fixed(int(c),path,j+1) for c in pair],axis=1),etas[j])-KAPPA*A[path[j]]
    for k,path in enumerate(PATHS):
        if legal[k]: open_values[:,k]=fixed(0,path,0)-KAPPA*INITIAL
    total=value[0]-KAPPA*INITIAL
    assert np.max(open_values[:,legal]-total[:,None])<=2e-12
    terminals=np.zeros((n,4),dtype=np.int16)
    for k,bits in enumerate(itertools.product(range(2),repeat=2)):
        for request in range(n):
            node=0
            for bit in bits:
                choice=int(action[node,request])
                assert choice>=-1
                if choice==-1: break
                node=int(children[node,choice,bit])
            terminals[request,k]=node
    terminal_u=utility[terminals,np.arange(n)[:,None],:]
    used=np.asarray([INITIAL+nodes[int(node)]["spent"] for node in terminals.ravel()]).reshape(n,4)
    assert np.max(used)<=budget
    outcomes=terminal_u-KAPPA*used[:,:,None]
    weights=np.broadcast_to(posterior[:,None,:]/4,outcomes.shape)
    flat=ce(outcomes.reshape(n,-1),etas[0],weights.reshape(n,-1))
    flatten_error=float(np.abs(total-flat).max())
    if etas[0]==etas[1]==etas[2]: assert flatten_error<=2e-12
    expected_u=(terminal_u*weights).sum((1,2))
    expected_net=(outcomes*weights).sum((1,2))
    return dict(stop=stop,value=value,action=action,feasible=feasible,open_values=open_values,
                open_legal=legal,terminals=terminals,flat_value=flat,expected_utility=expected_u,
                expected_net=expected_net,expected_generation_mac=used.mean(1),
                maximum_generation_mac=used.max(1)),dict(mean_value=float(total.mean()),
                feedback_minus_conditional_openloop=float((total-open_values[:,legal].max(1)).mean()),
                flatten_difference_max=flatten_error,mean_terminal_utility=float(expected_u.mean()),
                mean_terminal_net=float(expected_net.mean()),mean_generation_mac=float(used.mean()),
                maximum_generation_mac=int(used.max()),
                root_action_counts=np.bincount(action[0]+1,minlength=5).tolist())

def main(args):
    out=Path(args.output).resolve()
    roots=[Path(args.base_results).resolve(),Path(args.residual_results).resolve()]
    if any(out==r or out.is_relative_to(r) or r.is_relative_to(out) for r in roots):
        raise ValueError("output overlaps frozen inputs")
    if out.exists() and any(out.iterdir()): raise ValueError("output must be absent or empty")
    if not 0<args.max_seconds<=480: raise ValueError("invalid source time bound")
    out.mkdir(parents=True,exist_ok=True); started=time.perf_counter()
    result=dict(protocol="neural-conditional-recursive-v1",complete=False,runs=[],
                source_sha256=sha(__file__),protocol_sha256=sha(args.protocol),
                profiles=PROFILES,budgets=BUDGETS,noise_norms=[0.,.05,.20],paths=PATHS,
                kappa=KAPPA,initial_mac=INITIAL,action_macs=A,training_steps=0,
                planning_scope="Exact finite model reference; planning cost is not free request computation.")
    try:
        base=module(args.base_source,BASE_SHA,"recursive_frozen_base")
        residual=module(args.residual_source,RESIDUAL_SHA,"recursive_frozen_residual")
        helper=module(args.helper_source,HELPER_SHA,"recursive_frozen_dictionary")
        bindings=[helper.bindings(root,h) for root,h in zip(roots,MANIFESTS)]
        if not torch.cuda.is_available(): raise RuntimeError("CUDA required")
        device=torch.device("cuda"); torch.set_num_threads(1)
        torch.set_grad_enabled(False); torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32=False
        result.update(torch=torch.__version__,device="cuda",device_name=torch.cuda.get_device_name(device))
        _,all_templates=helper.dictionary(device)
        templates=[v[:60] for v in all_templates]
        clean=[v.cpu().numpy().astype(np.float64) for v in templates]
        rng=np.random.default_rng(930101); n=32
        true_ids=rng.integers(0,60,size=n); mask=np.arange(n)//8
        observations=[]
        log_likelihood=np.zeros((n,60),dtype=np.float64)
        for m,template in enumerate(clean):
            noisy=template[true_ids]+.30*rng.normal(size=(n,template.shape[1]))
            observed=np.where((mask==m)[:,None],noisy,0.)
            observations.append(observed)
            likelihood=-np.square(observed[:,None,:]-template[None,:,:]).sum(2)/(2*.30**2)
            log_likelihood+=np.where((mask==m)[:,None],likelihood,0.)
        shifted=log_likelihood-log_likelihood.max(1,keepdims=True)
        posterior=np.exp(shifted); posterior/=posterior.sum(1,keepdims=True)
        assert np.allclose(posterior.sum(1),1,rtol=0,atol=2e-15)
        xs=[torch.tensor(v,dtype=torch.float32,device=device) for v in observations]
        directions=np.stack([np.cos((m+1)*(np.arange(12)+.5)*np.pi/12)*math.sqrt(2/12) for m in range(4)])
        assert np.allclose(directions@directions.T,np.eye(4),rtol=0,atol=2e-15)
        vectors=torch.tensor(directions,dtype=torch.float32,device=device)
        nodes,children=graph()
        data=dict(true_factor_id=true_ids,visible_modality=mask,posterior=posterior,
                  log_likelihood=log_likelihood,directions=directions,children=children,
                  node_depth=np.array([r["depth"] for r in nodes]),
                  node_spent=np.array([r["spent"] for r in nodes]))
        for m in range(4):
            data[f"observation_{m}"]=observations[m]; data[f"templates_{m}"]=clean[m]
        np.savez_compressed(out/"conditional_data.npz",**data)
        result.update(data_sha256=sha(out/"conditional_data.npz"),nodes=nodes,requests=n,
                      data_scope="Known 60-factor prior, one visible modality, fixed Gaussian sigma0.30; actual target never controls actions.")
        def guard():
            if time.perf_counter()-started>args.max_seconds: raise TimeoutError("source time bound exceeded")
        class ScopedMeter(base.Meter):
            def __init__(self,subject):
                self.forward=self.training_dense=self.calls=0
                self.handles=[layer.register_forward_hook(self.hook) for layer in subject.modules() if isinstance(layer,torch.nn.Linear)]
        target_repeated=[v.repeat(n,1) for v in templates]
        for seed in (11,23,37):
            for mode in ("hepta","ordinary"):
                cp=helper.checkpoint(roots[0],f"checkpoint_{seed}_{mode}.pt",bindings[0],device)
                assert cp["width"]==12 and cp["mode"]==mode
                original=base.Generator(12,mode).to(device); original.load_state_dict(cp["generator"])
                for arm in ("latest","initial_only"):
                    guard()
                    adapter=helper.checkpoint(roots[1],f"residual_{seed}_{mode}_{arm}.pt",bindings[1],device)
                    assert (adapter["seed"],adapter["mode"],adapter["arm"])==(seed,mode,arm)
                    model=residual.ResidualGenerator(original,arm).to(device)
                    model.drive.load_state_dict(adapter["drive"]); model.delta.load_state_dict(adapter["delta"])
                    residual.freeze(model); tensor_hash=residual.state_hash(model); meter=ScopedMeter(model)
                    record=dict(seed=seed,mode=mode,arm=arm,tensor_sha256=tensor_hash,noise_runs=[])
                    result["runs"].append(record)
                    for sigma in result["noise_norms"]:
                        guard(); before=meter.snap(); base.sync(device); tick=time.perf_counter()
                        states=[model.initial(xs)]
                        for row in nodes[1:]:
                            states.append(transition(model,states[row["parent"]],row["action"],
                                                     row["sign"]*sigma*vectors[row["action"]]))
                        base.sync(device)
                        measured=dict(seconds=time.perf_counter()-tick,**base.difference(before,meter.snap()))
                        assert measured["forward_dense_macs"]==n*(INITIAL+18*sum(A))
                        assert measured["training_dense_macs"]==0
                        identity_macs=0
                        if sigma==0:
                            start_check=meter.snap()
                            for a in range(4):
                                expected=model.advance(states[0],a)[0]
                                for bit in range(2):
                                    actual=states[int(children[0,a,bit])]
                                    assert all(torch.equal(x,y) for x,y in zip(expected[2],actual[2]))
                                    assert all(torch.equal(x,y) for x,y in zip(expected[0],actual[0]))
                                    assert all(torch.equal(x,y) for s,t in zip(expected[1],actual[1]) for x,y in zip(s,t))
                            identity_macs=meter.snap()["forward_dense_macs"]-start_check["forward_dense_macs"]
                            assert identity_macs==n*sum(A)
                        utility=torch.stack([base.utility([y.repeat_interleave(60,dim=0) for y in state[2]],
                                                         target_repeated).reshape(n,60) for state in states]).cpu().numpy()
                        assert np.isfinite(utility).all() and np.all((utility>=0)&(utility<=1))
                        arrays=dict(utility=utility)
                        summaries=[]
                        for profile,etas in PROFILES.items():
                            for budget in BUDGETS:
                                guard()
                                solved,summary=solve(utility,posterior,nodes,children,etas,budget)
                                prefix=f"{profile}_{budget}"
                                arrays.update({prefix+"__"+key:value for key,value in solved.items()})
                                summaries.append(dict(profile=profile,budget=budget,**summary))
                        filename=f"tree_{seed}_{mode}_{arm}_{str(sigma).replace('.','p')}.npz"
                        np.savez_compressed(out/filename,**arrays)
                        record["noise_runs"].append(dict(noise_norm=sigma,tree_file=filename,
                            tree_sha256=sha(out/filename),tree_bytes=(out/filename).stat().st_size,
                            enumeration=measured,zero_noise_identity_mac=identity_macs,summaries=summaries,
                            enumerated_forward_mac_per_input=measured["forward_dense_macs"]/n,
                            planning_forward_alone_exceeds_all_generation_budgets=measured["forward_dense_macs"]/n>max(BUDGETS)))
                        del states,utility,arrays
                        save(out/"result.json",result)
                    assert residual.state_hash(model)==tensor_hash
                    record["meter_final"]=meter.snap()
                    for handle in meter.handles: handle.remove()
        result["complete"]=True
    except Exception as error:
        result["failure"]=type(error).__name__+": "+str(error); result["traceback"]=traceback.format_exc()
    result["elapsed_seconds"]=time.perf_counter()-started
    save(out/"result.json",result)
    save(out/"artifact-manifest.json",dict(schema="hepta-artifact-manifest-v1",request_id=args.request_id,
        files=[dict(path=p.name,bytes=p.stat().st_size,sha256=sha(p)) for p in sorted(out.iterdir()) if p.is_file() and p.name!="artifact-manifest.json"]))
    print(json.dumps({k:result.get(k) for k in ("complete","elapsed_seconds","failure")}))
    return 0 if result["complete"] else 4

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base-source","residual-source","helper-source","base-results","residual-results","protocol","output","request-id"):
        parser.add_argument("--"+name,required=True)
    parser.add_argument("--max-seconds",type=float,default=480)
    raise SystemExit(main(parser.parse_args()))
