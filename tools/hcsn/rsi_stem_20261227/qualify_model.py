"""Small-scale numerical qualification, not a foundation-model training claim."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import time
import numpy as np
from scipy.linalg import expm
import torch
from model import HCSNConfig,HCSNBlock,HCSNStem,HCSNLanguageModel,channels,affine_coefficients,renewal_scan
from model import SOURCE,audit_module_parameters
from config import CORE_PRESETS,LANGUAGE_PRESETS,resource_estimate

ROOT=Path(__file__).resolve().parent

def load_reference():
    path=ROOT/'reference_source'
    expected={'cell.py':SOURCE['channels_git_blob'],'continuous.py':SOURCE['flow_git_blob']}
    for name,sha in expected.items():
        raw=(path/name).read_bytes()
        actual=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        assert actual==sha,(name,actual,sha)
    sys.path.insert(0,str(path))
    spec=importlib.util.spec_from_file_location('pinned_hcsn_continuous',path/'continuous.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def diff(a,b): return float(torch.max(torch.abs(a-b)))

def test_frozen_reference(reference):
    generator=torch.Generator().manual_seed(918)
    cfg=HCSNConfig(width=3,layers=1,dt_min=.0001,dt_max=2.)
    block=HCSNBlock(cfg).double()
    drives=torch.randn((4,17,3),generator=generator,dtype=torch.float64)*2
    times=torch.randn((4,17,3),generator=generator,dtype=torch.float64)*3
    pre_b=torch.rand((4,17,3),generator=generator,dtype=torch.float64)
    pre_a=torch.rand((4,17,3),generator=generator,dtype=torch.float64)
    q=block.one_step_from_preact(drives,times,pre_b,pre_a)
    rates=reference.channels(.825-drives)
    (b,a),events=reference.frozen((pre_b,pre_a),rates,q['dt'])
    error=max(diff(q['b'],b),diff(q['ready'],a))
    channel_error=max(diff(g,h) for g,h in zip(channels(.825-drives),rates))
    assert error<5e-15 and channel_error<5e-15
    matrix_error=0.
    for i in range(4):
        for j in (0,4,8,16):
            c,p,f=[float(x[i,j,0]) for x in rates]
            dt=float(q['dt'][i,j,0])
            matrix=np.array([[-.75,.75*.25*f,.75*(3*c+9*p)/16],
                             [0,-(.5+f),.5],[0,0,0.]])
            exact=expm(matrix*dt)@np.array([pre_b[i,j,0],pre_a[i,j,0],1.])
            matrix_error=max(matrix_error,abs(exact[0]-q['b'][i,j,0].item()),
                             abs(exact[1]-q['ready'][i,j,0].item()))
    assert matrix_error<5e-15
    return dict(pinned_frozen_max_abs_error=error,channels_max_abs_error=channel_error,
                independent_matrix_exponential_max_abs_error=matrix_error)

def test_scan_and_invariants():
    torch.manual_seed(714)
    block=HCSNBlock(HCSNConfig(width=7,layers=1,dt_min=.00001,dt_max=4.)).double()
    drive=torch.randn(3,513,7,dtype=torch.float64)*5
    time_pre=torch.randn_like(drive)*7
    initial=(torch.rand(3,7,dtype=torch.float64),torch.rand(3,7,dtype=torch.float64))
    seq=block.flow_from_preact(drive,time_pre,initial,'sequential')
    par=block.flow_from_preact(drive,time_pre,initial,'parallel')
    error=max(diff(seq[k],par[k]) for k in ('b','ready','events'))
    assert error<2e-14
    for output in (seq,par):
        for key in ('b','ready'):
            assert output[key].min()>=-2e-14 and output[key].max()<=1+2e-14
        assert output['events'].min()>=-2e-14
        assert (output['events']-output['dt']).max()<=2e-14
    # A closed source-rate resonance f=.25 (lambda=.75) is exercised with the
    # original pinned frozen formula in test_resonance below.
    return dict(length=513,width=7,batch=3,parallel_vs_sequential_max_abs_error=error,
        boundary_range=[float(seq['b'].min()),float(seq['b'].max())],
        ready_range=[float(seq['ready'].min()),float(seq['ready'].max())],
        min_event_mass=float(seq['events'].min()))

def test_resonance(reference):
    from scipy.optimize import brentq
    target=brentq(lambda x:(.625+.5*x)*np.exp(-2*x)-.25,0.,3.,xtol=1e-15)
    block=HCSNBlock(HCSNConfig(width=1,layers=1,dt_min=.05,dt_max=1.)).double()
    drive=torch.tensor([.825-target+x for x in (0.,1e-12,-1e-12,1e-7,-1e-7)],dtype=torch.float64)
    time_pre=torch.zeros_like(drive); pre_b=torch.full_like(drive,.3);pre_a=torch.full_like(drive,.9)
    q=block.one_step_from_preact(drive,time_pre,pre_b,pre_a)
    (b,a),_=reference.frozen((pre_b,pre_a),reference.channels(.825-drive),q['dt'])
    error=max(diff(q['b'],b),diff(q['ready'],a))
    assert torch.isfinite(q['b']).all() and error<5e-15
    return dict(exact_resonance_hit=float(q['hit'][0]),max_abs_error=error)

def test_streaming_and_causality():
    torch.manual_seed(19)
    cfg=HCSNConfig(width=11,layers=3,input_dim=5,
        heads={'diagnostic_mse':dict(dim=4,kind='mse'),'diagnostic_ce':dict(dim=3,kind='ce')})
    model=HCSNStem(cfg).double()
    x=torch.randn(2,19,5,dtype=torch.float64)
    full=model(x,return_edit_cache=True,cache_blocks=[1])
    first=model(x[:,:7]); second=model(x[:,7:],state=first['state'])
    streaming=diff(full['hidden'],torch.cat((first['hidden'],second['hidden']),dim=1))
    altered=x.clone();altered[:,8:]=torch.randn_like(altered[:,8:])*10
    future=model(altered)
    causal=diff(full['hidden'][:,:8],future['hidden'][:,:8])
    par=model(x,scan_mode='parallel')
    parallel=diff(full['hidden'],par['hidden'])
    assert streaming<5e-14 and causal==0 and parallel<5e-14
    assert set(full['cache']['blocks'])=={1}
    for pair in full['state']:
        assert pair[0].shape==(2,11) and pair[1].shape==(2,11)
    return dict(streaming_vs_whole_max_abs_error=streaming,future_to_past_max_abs_error=causal,
                full_model_parallel_error=parallel,selective_cache_pass=True)

def test_every_tensor_and_dtype():
    torch.manual_seed(93)
    cfg=HCSNConfig(width=6,layers=2,input_dim=5,heads={'diagnostic':dict(dim=4,kind='mse')})
    model=HCSNStem(cfg).double();x=torch.randn(2,7,5,dtype=torch.float64)
    original=model(x)['heads']['diagnostic']
    responses={}
    for name,p in model.named_parameters():
        saved=p.clone();p.add_(torch.randn_like(p)*.001)
        response=diff(original,model(x)['heads']['diagnostic'])
        p.copy_(saved)
        assert response>1e-10,(name,response)
        responses[name]=response
    for name,module in model.editable_sites().items():
        assert isinstance(module,torch.nn.Linear),name
    fp32=HCSNStem(cfg).float();fp32.load_state_dict(model.state_dict())
    f32=fp32(x.float(),scan_mode='parallel')
    bfloat=HCSNStem(cfg).bfloat16();bfloat.load_state_dict(model.state_dict())
    bf=bfloat(x.bfloat16(),scan_mode='parallel')
    assert torch.isfinite(bf['hidden']).all() and torch.isfinite(f32['hidden']).all()
    assert all(a.dtype==torch.float32 and b.dtype==torch.float32 for a,b in bf['state'])
    lang=HCSNLanguageModel(HCSNConfig(width=6,layers=2,vocab_size=13)).double()
    token=torch.randint(0,13,(2,5));lr=lang(token)
    assert lr['logits'].shape==(2,5,13) and lang.embedding.weight is not lang.lm_head.weight
    return dict(all_trainable_tensors_have_observed_output_effect=len(responses),
                minimum_observed_tensor_perturbation_effect=min(responses.values()),
                perturbation_scale=.001,bfloat16_forward_finite=True,bfloat16_state_dtype='float32',
                float32_hidden_max_abs_error=diff(f32['hidden'].double(),model(x)['hidden']),
                bfloat16_hidden_max_abs_error=diff(bf['hidden'].double(),model(x)['hidden']),
                optional_language_wrapper_pass=True)

def scale_plans():
    # Explicit adapter sizing example. The generic 256-wide bridge is a runtime
    # interface, NOT a claim that its targets already exist or have been learned.
    out={}
    for name,(layers,width) in CORE_PRESETS.items():
        cfg=HCSNConfig(width=width,layers=layers,input_dim=256,
            heads={'runtime_bridge':dict(dim=256,kind='mse')})
        count=audit_module_parameters(cfg)
        estimate=resource_estimate(cfg)
        assert count['active_trainable_parameters']==estimate['active_trainable_parameters']
        out[name]=dict(estimate,module_audit=count)
    return out

def main():
    torch.set_num_threads(1)
    started=time.perf_counter()
    with torch.no_grad():
        reference=load_reference()
        report=dict(source=SOURCE,torch_version=torch.__version__,device='cpu',
            frozen_reference=test_frozen_reference(reference),scan=test_scan_and_invariants(),
            resonance=test_resonance(reference),sequence=test_streaming_and_causality(),
            parameter_and_dtype=test_every_tensor_and_dtype(),scale_plans=scale_plans())
    report['qualification_seconds']=time.perf_counter()-started
    report['limits']=['This validates a new input-only-rate profile, not the source live-feedback dynamics.',
        'No performance or generalization advantage follows from these correctness tests.',
        'The 256-dimensional bridge sizing is an interface example; true task target availability is separate.',
        'Parameter counts do not imply trained weights, corpus coverage or validated RSI behavior.',
        'No CUDA kernel or device throughput was measured by this CPU qualification.']
    destination=ROOT/'model_qualification.json'
    destination.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    concise={k:v for k,v in report.items() if k!='scale_plans'}
    concise['counts']={k:v['active_trainable_parameters'] for k,v in report['scale_plans'].items()}
    print(json.dumps(concise,ensure_ascii=False,indent=2,allow_nan=False))

if __name__=='__main__':main()
