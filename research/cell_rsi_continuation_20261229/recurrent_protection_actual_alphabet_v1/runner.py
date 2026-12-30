"""One fixed CPU experiment; actual source coefficients, no expm or search."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import sys
import time
import traceback

ROOT = Path(__file__).resolve().parent

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def json_safe(value):
    if isinstance(value,float) and not math.isfinite(value): return repr(value)
    if isinstance(value,dict): return {k:json_safe(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)): return [json_safe(v) for v in value]
    return value

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    protocol = json.loads((ROOT/'PROTOCOL.json').read_text())
    manifest_path = ROOT/'SOURCE_FREEZE_V1.json'
    manifest = json.loads(manifest_path.read_text())
    manifest_before = sha(manifest_path)
    before = {x['path']:sha(ROOT/x['path']) for x in manifest['files']}
    started = time.perf_counter()
    counts = dict(actual_stem_forwards=0, actual_stem_token_steps=0,
                  actual_stem_forward_attempts=0,actual_stem_requested_token_steps=0,
                  direct_affine_coefficients_calls=0, closure_transition_images=0)
    record = dict(schema='hepta.actual-alphabet.result.v1', success=False,
                  source_manifest_sha256=manifest_before, source_before=before,
                  counted_work=counts, checks={}, errors=[], training_updates=0,
                  optimizer_steps=0, native_hia_calls=0,
                  production_adoption_established=False,
                  unbounded_float_protection_established=False,
                  quality_improvement_claimed=False)
    arrays = {}
    try:
        if before != {x['path']:x['sha256'] for x in manifest['files']}:
            raise RuntimeError('frozen source mismatch')
        if any(os.environ.get(k)!='1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS')):
            raise RuntimeError('single-thread environment required before import')
        import numpy as np
        import scipy
        from scipy.linalg import svd
        import torch
        from pinned_upstream.model import HCSNStem, affine_coefficients
        from pinned_upstream.config import HCSNConfig
        torch.set_num_threads(1)
        torch.set_num_interop_threads(1)
        torch.manual_seed(620291)
        config = HCSNConfig(width=2,layers=1,input_dim=2,
            heads={'probe':{'kind':'mse','dim':1}},dt_min=.25,dt_max=1.,
            rms_eps=7/16,residual_scale=1.,bias=True,scan_mode='sequential')
        model = HCSNStem(config,device='cpu',dtype=torch.float64).eval()
        with torch.no_grad():
            for p in model.parameters(): p.zero_()
            model.input_projection.weight.copy_(torch.eye(2,dtype=torch.float64))
            block = model.blocks[0]
            block.drive.weight.fill_(.5)
            block.time.weight.copy_(torch.tensor([[-.5,-.5],[.5,.5]],dtype=torch.float64))
            block.time.bias.copy_(torch.tensor([.75,-.75],dtype=torch.float64))
            block.out.weight.copy_(torch.eye(2,dtype=torch.float64))
        if any(p.dtype!=torch.float64 or p.device.type!='cpu' for p in model.parameters()):
            raise RuntimeError('CPU binary64 model required')
        raw = {'a':np.array([0.,0.]),'b':np.array([.75,.75])}
        old_w = np.array([[.125,-.25]],dtype=np.float32)
        old_bias = np.array([.0625],dtype=np.float32)
        new_w = (old_w.astype(np.float64)+np.array([[1/32,-1/32]])).astype(np.float32)
        new_bias = old_bias.copy()
        delta = np.r_[(new_w.astype(np.float64)-old_w.astype(np.float64))[0],
                      new_bias.astype(np.float64)-old_bias.astype(np.float64)]
        def bytes_record(value):
            value=np.ascontiguousarray(value)
            return dict(dtype=str(value.dtype),shape=list(value.shape),
                        bytes_hex=value.tobytes().hex(),sha256=hashlib.sha256(value.tobytes()).hexdigest())
        record['head_storage'] = dict(old_weight=bytes_record(old_w),old_bias=bytes_record(old_bias),
            candidate_weight=bytes_record(new_w),candidate_bias=bytes_record(new_bias),
            actual_stored_delta=delta.tolist(),execution_dtype='float64 after lossless promotion')
        record['body_parameters']={name:bytes_record(p.detach().numpy())
            for name,p in model.named_parameters() if not name.startswith('heads.')}
        operators,coefficients={},{}
        with torch.no_grad():
            for name,vector in raw.items():
                embedded=model.input_projection(torch.from_numpy(vector[None,None]))
                normalized=block.normalize(embedded)
                drive,timing=block.drive(normalized),block.time(normalized)
                counts['direct_affine_coefficients_calls']+=1
                q=affine_coefficients(drive,timing,config.dt_min,config.dt_max)
                gate=torch.sigmoid(block.gate(normalized))
                values={k:v[0,0].numpy().copy() for k,v in q.items()}
                a=np.eye(5,dtype=np.float64)
                for j in range(2):
                    a[j,j]=values['db'][j];a[j,2+j]=values['g'][j];a[j,4]=values['rb'][j]
                    a[2+j,2+j]=values['da'][j];a[2+j,4]=values['ra'][j]
                body=(6*block.residual_scale*block.out.weight*gate[0,0][None]).numpy()
                c=np.zeros((3,5));c[:2,:2]=body;c[2,4]=1.
                c[:2,4]=(embedded[0,0]+block.residual_scale*block.out.bias).numpy()-.375*body.sum(axis=1)
                operators[name]=(a,c);arrays['A_'+name]=a;arrays['C_'+name]=c
                values.update(drive_pre=drive[0,0].numpy().copy(),time_pre=timing[0,0].numpy().copy())
                values['gap']=(.5+values['hit']-.75)*values['dt']
                coefficients[name]={k:v.tolist() for k,v in values.items()}
                coefficients[name]['near_branch']=(np.abs(values['gap'])<1e-4).tolist()
                if name=='a':
                    ready=q['equilibrium'][0,0].clone()
                    boundary=((3*q['call']+9*q['put']+4*q['equilibrium']*q['hit'])/16)[0,0].clone()
        s0=np.r_[boundary.numpy(),ready.numpy(),1.]
        record['initial_state']=bytes_record(s0)
        record['coefficients_from_actual_source']=coefficients
        words={x['name']:tuple(x['word']) for x in protocol['scenarios']}
        traces,references={},{}
        for name,word in words.items():
            state=s0.copy();states=[];features=[]
            for symbol in word:
                a,c=operators[symbol];state=a@state
                states.append(state.copy());features.append(c@state)
            references[name]=(np.array(states),np.array(features))
            arrays[name+'_reference_state']=references[name][0]
            arrays[name+'_reference_feature']=references[name][1]
        with torch.no_grad():
            for label,weight,bias in (('old',old_w,old_bias),('candidate',new_w,new_bias)):
                model.heads['probe'].weight.copy_(torch.from_numpy(weight.astype(np.float64)))
                model.heads['probe'].bias.copy_(torch.from_numpy(bias.astype(np.float64)))
                for name,word in words.items():
                    if counts['actual_stem_forward_attempts']>=8: raise RuntimeError('forward budget exceeded')
                    inputs=torch.from_numpy(np.array([raw[s] for s in word])[None])
                    counts['actual_stem_forward_attempts']+=1
                    counts['actual_stem_requested_token_steps']+=len(word)
                    output=model(inputs,state=[(boundary[None].clone(),ready[None].clone())],
                        return_edit_cache=True,cache_blocks=[0],scan_mode='sequential')
                    counts['actual_stem_forwards']+=1
                    counts['actual_stem_token_steps']+=len(word)
                    cache=output['cache']['blocks'][0]
                    trace=dict(boundary=cache['b'][0].numpy().copy(),ready=cache['ready'][0].numpy().copy(),
                        hidden=output['hidden'][0].numpy().copy(),head=output['heads']['probe'][0].numpy().copy())
                    traces[(name,label)]=trace
                    for key,value in trace.items(): arrays[name+'_'+label+'_'+key]=value
        metrics=dict(state_max_abs=0.,hidden_max_abs=0.,head_max_abs=0.,body_change_max_abs=0.)
        shifts={}
        for name in words:
            states,features=references[name]
            for label,weight,bias in (('old',old_w,old_bias),('candidate',new_w,new_bias)):
                trace=traces[(name,label)]
                actual_state=np.column_stack((trace['boundary'],trace['ready']))
                expected_head=features[:,:2]@weight.astype(np.float64).T+bias.astype(np.float64)
                metrics['state_max_abs']=max(metrics['state_max_abs'],float(np.max(np.abs(actual_state-states[:,:4]))))
                metrics['hidden_max_abs']=max(metrics['hidden_max_abs'],float(np.max(np.abs(trace['hidden']-features[:,:2]))))
                metrics['head_max_abs']=max(metrics['head_max_abs'],float(np.max(np.abs(trace['head']-expected_head))))
            for key in ('boundary','ready','hidden'):
                metrics['body_change_max_abs']=max(metrics['body_change_max_abs'],float(np.max(np.abs(traces[(name,'old')][key]-traces[(name,'candidate')][key]))))
            shifts[name]=(traces[(name,'candidate')]['head']-traces[(name,'old')]['head'])[:,0]
        record['comparison_metrics']=metrics
        record['actual_head_shifts']={k:v.tolist() for k,v in shifts.items()}
        basis=[s0/np.linalg.norm(s0)];cursor=0
        while cursor<len(basis):
            for a,_ in operators.values():
                image=a@basis[cursor];counts['closure_transition_images']+=1
                residual=image.copy()
                for _ in range(2):
                    q=np.column_stack(basis);residual-=q@(q.T@residual)
                if np.linalg.norm(residual)>1e-12*max(1.,np.linalg.norm(image)):
                    if len(basis)>=5: raise RuntimeError('numeric basis exceeded state dimension')
                    basis.append(residual/np.linalg.norm(residual))
            cursor+=1
        q=np.column_stack(basis)
        feature_matrix=np.column_stack([c@a@q for a,c in operators.values()])
        singular=svd(feature_matrix,compute_uv=False)
        rank=int(np.count_nonzero(singular>1e-12*max(1.,float(singular[0]))))
        closure_residual=max(float(np.max(np.abs(a@q-q@(q.T@a@q)))) for a,_ in operators.values())
        edit_residual=float(np.max(np.abs(delta@feature_matrix)))
        short=np.column_stack([np.r_[traces[(name,'old')]['hidden'][index],1.]
            for name,index in (('a64',0),('b64',0),('ba',-1))])
        short_singular=svd(short,compute_uv=False)
        short_rank=int(np.count_nonzero(short_singular>1e-12*max(1.,float(short_singular[0]))))
        record['numeric_common_space']=dict(state_dimension=len(basis),feature_rank=rank,
            feature_singular_values=singular.tolist(),feature_rank_threshold=1e-12*max(1.,float(singular[0])),
            state_invariance_residual=closure_residual,stored_edit_feature_residual=edit_residual,
            short_actual_feature_rank=short_rank,short_actual_singular_values=short_singular.tolist(),
            exact_rank_proof_claimed_by_numeric_code=False)
        arrays.update(common_basis=q,common_features=feature_matrix,short_actual_features=short)
        record['environment']=dict(python=sys.version,numpy=np.__version__,scipy=scipy.__version__,torch=torch.__version__,
            torch_threads=torch.get_num_threads(),torch_interop_threads=torch.get_num_interop_threads())
        atol=protocol['parity_absolute_tolerance']
        record['checks']={
            'actual_call_budget':counts['actual_stem_forwards']==8 and counts['actual_stem_forward_attempts']==8 and counts['actual_stem_token_steps']==264 and counts['actual_stem_requested_token_steps']==264 and counts['direct_affine_coefficients_calls']==2 and counts['closure_transition_images']<=10,
            'all_recorded_arrays_finite':all(bool(np.isfinite(v).all()) for v in arrays.values()),
            'full_state_parity':metrics['state_max_abs']<=atol,
            'hidden_parity':metrics['hidden_max_abs']<=atol,
            'stored_head_output_parity':metrics['head_max_abs']<=atol,
            'body_unchanged_by_head_edit':metrics['body_change_max_abs']==0.,
            'constant_a_protected':float(np.max(np.abs(shifts['a64'])))<=atol,
            'constant_b_protected':float(np.max(np.abs(shifts['b64'])))<=atol,
            'ab_negative_control':float(np.max(np.abs(shifts['ab'])))<=atol,
            'ba_exposes_mixed_failure':float(shifts['ba'][-1]) < -protocol['mixed_signed_minimum'],
            'short_actual_feature_full_rank':short_rank==3,
            'common_feature_full_rank':rank==3,
            'common_closure_rejects_stored_edit':edit_residual>protocol['mixed_signed_minimum'],
            'common_state_space_residual':closure_residual<=atol}
    except Exception:
        error=traceback.format_exc();record['errors'].append(error)
        (args.output/'exception.txt').write_text(error)
    if arrays:
        try:
            np.savez_compressed(args.output/'traces.npz',**arrays)
            record['trace_artifact']=dict(file='traces.npz',sha256=sha(args.output/'traces.npz'),
                arrays={k:list(v.shape) for k,v in arrays.items()})
        except Exception:
            record['errors'].append(traceback.format_exc())
    after={x['path']:sha(ROOT/x['path']) for x in manifest['files']}
    record['source_after']=after;record['source_manifest_sha256_after']=sha(manifest_path)
    record['checks']['source_unchanged']=before==after and manifest_before==sha(manifest_path)
    record['elapsed_seconds']=time.perf_counter()-started
    record['max_rss_kib_linux']=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    record['timing_excludes']='interpreter startup, final report write, transfer and publication'
    record['success']=not record['errors'] and len(record['checks'])==protocol['expected_checks'] and all(record['checks'].values())
    (args.output/'result.json').write_text(json.dumps(json_safe(record),indent=2,allow_nan=False)+'\n')
    print(json.dumps(dict(success=record['success'],checks=record['checks'],counted_work=counts,
        errors=len(record['errors']),result_sha256=sha(args.output/'result.json')),indent=2))
    return 0 if record['success'] else 1

if __name__=='__main__':
    raise SystemExit(main())
