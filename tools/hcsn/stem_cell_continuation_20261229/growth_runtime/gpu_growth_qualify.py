"""Full original and expanded HCSN forward inference on an explicitly selected GPU."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys
import time

import frozen_gpu
from provider import FRESHNESS, TIMING, parse_envelope


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def forward(torch, events, weights, contexts, stage):
    output, guard=frozen_gpu.gpu_forward(torch,events,weights[:,:,:26])
    # Metadata retains the declared binary64 seconds semantics even in an F32 dynamics run.
    numeric=torch.tensor([[[c['metadata']['observation_age_seconds'] or 0.,
                           c['metadata']['remaining_seconds'] or 0.,
                           c['metadata']['action_worst_case_seconds'] or 0.] for c in case] for case in contexts],
                         device=events.device,dtype=torch.float64)
    profile=torch.tensor([[0 if c['metadata']['profile']=='legacy-v3' else
                          1 if c['metadata']['profile']==FRESHNESS else 2 for c in case] for case in contexts],
                         device=events.device,dtype=torch.int64)
    stale=(profile>=1)&(numeric[:,:,0]>2.)
    insufficient=(profile==2)&(numeric[:,:,2]>numeric[:,:,1])
    extension=torch.stack((stale,insufficient),dim=-1)[:,:,:stage].to(events.dtype)
    output['features']=torch.cat((output['features'],extension),dim=-1)
    base_heads=output['heads']
    base_action=output['action']
    heads=base_heads
    # Same old reduction, then masked explicit columns: all z=0 rows remain bitwise unchanged.
    for index in range(stage):
        column=weights[:,:,26+index]
        values=extension[:,:,index]
        active=(values!=0)[:,:,None]&torch.any(column!=0,dim=-1)[None,None,:]
        candidate=heads+column[None,None,:,:]*values[:,:,None,None]
        heads=torch.where(active[:,:,:,None],candidate,heads)
    decision=torch.argmax(heads[:,:,4,:],dim=-1)
    output['heads']=heads
    output['action']=torch.where(events[:,:,4]>0,decision,torch.ones_like(decision))
    direct=torch.where(insufficient,torch.ones_like(base_action),
           torch.where(stale,torch.full_like(base_action,2),base_action))
    direct=torch.where(events[:,:,4]>0,direct,torch.ones_like(direct))
    zero=torch.all(extension==0,dim=-1)
    zero_support=bool(torch.equal(heads[zero],base_heads[zero]))
    same_info=bool(torch.equal(direct,output['action']))
    tensors=(numeric,profile,stale,insufficient,extension,heads,direct,output['features'],output['action'])
    for value in tensors:
        guard['requires_grad_any']|=value.requires_grad
        guard['grad_fn_any']|=value.grad_fn is not None
        guard['all_cuda']&=value.device.type=='cuda'
        guard['inspected_tensor_count']+=1
    return output,guard,zero_support,same_info


def run(root):
    manifest=json.loads((root/'GPU_MANIFEST.json').read_text())
    for name,expected in manifest['inputs'].items():
        if sha(root/name)!=expected:raise ValueError('GPU artifact binding mismatch: '+name)
    payload=json.loads((root/'GPU_INPUT.json').read_text())
    originals=frozen_gpu.validate_payload(payload['original_input'])
    for model in payload['growth_models']:
        if len(model['weights'])!=11 or any(len(role)!=4 for role in model['weights']):
            raise ValueError('growth weight shape')
        if any(len(row)!=26+model['stage'] for role in model['weights'] for row in role):
            raise ValueError('growth width')
        for case in model['cases']:
            for frame in case['frames']:parse_envelope(frame['metadata'],model['stage'])
    import torch
    if not torch.cuda.is_available():raise RuntimeError('GPU is unavailable')
    device,original_results=frozen_gpu.qualify(torch,originals,0)
    results=[]
    with torch.cuda.device(0),torch.inference_mode():
        for dtype_name,budget in frozen_gpu.BUDGETS.items():
            dtype=getattr(torch,dtype_name)
            for model in payload['growth_models']:
                cases=model['cases']
                events=torch.tensor([[[f['event'][key] for key in frozen_gpu.EVENT_FIELDS]
                                      for f in case['frames']] for case in cases],device='cuda:0',dtype=dtype)
                weights=torch.tensor(model['weights'],device='cuda:0',dtype=dtype)
                retained=weights.clone()
                torch.cuda.synchronize()
                started=time.perf_counter()
                output,guard,zero,same=forward(torch,events,weights,
                    [[f['metadata'] for f in case['frames']] for case in cases],model['stage'])
                torch.cuda.synchronize()
                elapsed=time.perf_counter()-started
                actual={key:value.cpu().tolist() for key,value in output.items()}
                error={key:frozen_gpu._max_error(actual[key],[[r[key] for r in c['reference']] for c in cases])
                       for key in ('state','features','heads','clock')}
                matches=sum(frozen_gpu.ACTIONS[action]==r['action'] for row,c in zip(actual['action'],cases,strict=True)
                            for action,r in zip(row,c['reference'],strict=True))
                targets=sum(frozen_gpu.ACTIONS[row[-1]]==c['expected'] for row,c in zip(actual['action'],cases,strict=True))
                guard_pass=(not guard['grad_enabled'] and guard['inference_mode_enabled'] and
                    not guard['requires_grad_any'] and not guard['grad_fn_any'] and guard['all_cuda'])
                unchanged=bool(torch.equal(weights,retained))
                passed=all(v<=budget for v in error.values()) and matches==2*len(cases) and guard_pass and unchanged and zero and same
                results.append(dict(stage=model['stage'],source_model_id=model['source_model_id'],
                    runtime_cpu_model_id=model['runtime_cpu_model_id'],runtime_hia_model_id=model['runtime_hia_model_id'],
                    dtype=dtype_name,metadata_dtype='float64',cases=len(cases),raw_events=2*len(cases),
                    grids=dict(Counter(c['group'] for c in cases)),maximum_absolute_error=error,
                    absolute_error_budget=budget,cpu_actions=dict(matches=matches,total=2*len(cases)),
                    target_actions=dict(matches=targets,total=len(cases)),gradient_guard=guard,
                    weights_unchanged=unchanged,old_zero_support_exact=zero,same_information_rule_equal=same,
                    synchronized_forward_seconds=elapsed,passed=passed,
                    actual_outputs_sha256=hashlib.sha256(json.dumps(actual,sort_keys=True,separators=(',',':')).encode()).hexdigest()))
        boundary=payload['metadata_boundaries']
        values=torch.tensor([[b['age'],b['remaining'],b['cost']] for b in boundary],device='cuda:0',dtype=torch.float64)
        bits=torch.stack((values[:,0]>2.,values[:,2]>values[:,1]),dim=1).cpu().tolist()
        assert bits==[b['expected'] for b in boundary]
    report=dict(schema='hepta.hcsn.growth-runtime.gpu-qualification.v1',passed=all(r['passed'] for r in original_results+results),
        gpu_executed=True,device=device,original_results=original_results,growth_results=results,
        boundary_predicates=dict(cases=len(boundary),all_equal=True,metadata_dtype='float64'),
        source_manifest_sha256=sha(root/'GPU_MANIFEST.json'),input_sha256=sha(root/'GPU_INPUT.json'),
        optimizer_steps=0,backward_calls=0,training=False,
        scope='GPU analytic channels, dynamics, memory, feature growth predicates, all eleven readouts and actions',
        rule_scope='two declared numerical rules; same-information direct rule agrees; no superiority claim')
    (root/'GPU_RESULT.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    try:raise SystemExit(run(Path(sys.argv[1]).resolve()))
    except Exception as error:
        print(json.dumps(dict(passed=False,error_type=type(error).__name__,error=str(error),optimizer_steps=0,backward_calls=0)))
        raise
