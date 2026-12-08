"""Export the actually learned models, their midstream states and live reference."""
import argparse
from datetime import datetime,timezone
import json
from pathlib import Path
import sys
import time
import numpy as np

from codec import HERE,ROOT,sha,write,environment,save,array_record
sys.path.insert(0,str(HERE/'feedback_learning'))
from learner_context import ARMS,SEEDS,assets,linear_setup,promoted_model,MemoryGuard,verified,response
from engine import Engine,tanh_coefficients,reference

HEAD_SEAL='f6c88fb8132b335ee6ddf451ebf330c703e3a07a30fe689fc5f2dc1f854741e8'
CHECKPOINTS=(1.4,2.)


def new_context(seed,arm,dt,params,tables,table_manifest,heads,memory):
    key=f'{seed}__{arm}';model=promoted_model('tanh' if arm=='ordinary_linear' else arm,dt,tables,table_manifest)
    setup=linear_setup(model,params) if arm=='ordinary_linear' else None
    base=setup['recurrent'] if setup else params['recurrent'];basis=heads[key+'__basis'];eta=heads[key+'__eta']
    values={'params.input':params['input'].copy(),'params.bias':params['bias'].copy(),
        'params.base_recurrent':base.copy(),'params.basis':basis.copy(),'params.eta':eta.copy(),
        'params.recurrent':base+np.tensordot(eta,basis,axes=1),
        'physics.constants':np.asarray((reference.TOP,reference.DIFFUSION,reference.REFERENCE,reference.REFRACTORY))}
    values.update({'geo.'+n:np.asarray(v).copy() for n,v in model.geo.items()})
    for name in ('features','gain','threshold'):
        if hasattr(model,name):values['model.'+name]=getattr(model,name).copy()
    if arm in ('tanh','ordinary_linear'):
        half,full=tanh_coefficients(dt);values.update({'clock.half_alpha':half.copy(),'clock.alpha':full.copy()})
    if setup:
        values['params.bias']=np.zeros_like(params['bias']);values['model.threshold']=np.zeros_like(model.threshold)
    for name in ('scale','output_scale','metric'):values['head.'+name]=heads[key+'__'+name].copy()
    values['head.weights']=heads[key+'__learned_weights'].copy()
    for name in ('weights','center','scale'):values['memory.'+name]=getattr(memory,name).copy()
    for name in ('value','total','duration','age'):values['slow.'+name]=np.zeros((4,2))
    values['slow.previous']=np.zeros((4,2),dtype=bool)
    tracks=['single'] if setup else ['real','matched']
    for track in tracks:
        state=model.initial(4)
        if setup:state=np.zeros_like(state)
        values['fast.'+track]=state;values['eligibility.'+track]=np.zeros((2,*state.shape))
    meta={'id':key+'__'+str(dt),'seed':seed,'backend':arm,'dt':dt,'tick':0,'input_factor':round(.025/dt),
        'phase':'after_full_step','state_size':model.state_size,'tracks':tracks,'dtype':'float64',
        'integrator':'half_euler_cubic_paired' if arm=='hcsn' else 'exponential_midpoint',
        'ordinary_base_normalization':None if setup is None else setup['scale'],
        'current_utility_status':'research/HOLD','learning_resume_scope':'eligibility only; no optimizer moments'}
    return Engine(meta,values)


def source_pins(trained):
    original=json.loads((HERE/'fresh_v2/PROTOCOL.json').read_text())['source_sha256']
    pins={n:s for n,s in original.items() if Path(n).suffix in ('.py','.md','.c')}
    for n,s in json.loads((trained/'START.json').read_text())['source_sha256'].items():
        path=(HERE/n).resolve()
        if path.suffix in ('.py','.md','.c'):pins[str(path.relative_to(ROOT))]=s
    for p in [*sorted(Path(__file__).parent.glob('*.py')),*sorted(Path(__file__).parent.glob('*.md'))]:
        pins[str(p.relative_to(ROOT))]=sha(p)
    pins[str((HERE/'dynamic_development/task_family.py').relative_to(ROOT))]=sha(HERE/'dynamic_development/task_family.py')
    if any(sha(ROOT/n)!=s for n,s in pins.items()):raise ValueError('changed pinned project source')
    return pins


def run(output,trained,diagnostic,memory_source):
    output.mkdir(parents=True,exist_ok=False);began=time.perf_counter()
    if sha(trained/'HEAD_SEAL.json')!=HEAD_SEAL:raise ValueError('unexpected learned state seal')
    seal=json.loads((trained/'HEAD_SEAL.json').read_text())
    if any(sha(trained/n)!=s for n,s in seal['sha256'].items()):raise ValueError('changed learned state input')
    heads=verified(trained,'heads.npz');initial=verified(diagnostic,'initial_arrays.npz');raw=initial['raw'][:4].copy()
    memory=MemoryGuard(memory_source);qualification=json.loads((HERE/'feedback_confirmation/QUALIFICATION.json').read_text())
    if qualification['hcsn_profile']!='research/HOLD' or qualification['deploy_adoption']:raise ValueError('qualification was promoted')
    pins=source_pins(trained);np.savez_compressed(output/'EVENTS.npz',raw=raw)
    write(output/'START.json',{'created_at_utc':datetime.now(timezone.utc).isoformat(),'source_sha256':pins,
        'parent_head_seal_sha256':HEAD_SEAL,'dev_population':900101,'indices':[0,1,2,3],
        'checkpoint_seconds':1.,'resume_checkpoints':CHECKPOINTS,'new_fits':0,'new_populations':0})
    arrays,references,models,checks={}, {}, [], [];step_calls=0;kernel_calls=0
    for seed in SEEDS:
        params,tables,manifest=assets(seed)
        for arm in ARMS:
            outputs={}
            for dt in (.025,.0125):
                engine=new_context(seed,arm,dt,params,tables,manifest,heads,memory)
                engine.advance(raw,round(1./dt));meta,values=engine.export();models.append(meta)
                arrays.update({meta['id']+'__'+n:v for n,v in values.items()})
                for at in CHECKPOINTS:
                    read=engine.advance(raw,round(at/dt));outputs[(dt,at)]=read
                    for n,v in read.items():references[meta['id']+'__'+str(at)+'__read.'+n]=v
                    _,state=engine.export()
                    for n,v in state.items():
                        if n.startswith(('fast.','eligibility.','slow.')):references[meta['id']+'__'+str(at)+'__'+n]=v
                    expected_memory=np.column_stack([memory.memory_read(engine.a['slow.value'],np.full(4,q)) for q in (-1.,1.)])
                    if not np.array_equal(read['memory'],expected_memory):raise ArithmeticError('streamed protected readout drift')
                step_calls+=engine.steps;kernel_calls+=engine.kernel_calls
            shared=initial['shared'][[1,2,4,5],:4]
            key=f'{seed}__{arm}'
            original=response(arm,params,raw,shared,CHECKPOINTS,tables,manifest,heads[key+'__basis'],heads[key+'__eta'],axis=0)
            streamed=np.asarray([outputs[(dt,at)]['feature'] for dt in (.025,.0125) for at in CHECKPOINTS])
            error=float(abs(streamed-original['features']).max())
            if error>2e-14:raise ArithmeticError('stream adapter changed existing learned feature map')
            checks.append({'seed':seed,'arm':arm,'existing_forward_feature_error':error,
                'feature_bitwise_equal':np.array_equal(streamed,original['features']),
                'reference_encoder_calls':len(original['calls']),
                'reference_encoder_seconds':sum(c['seconds'] for c in original['calls'])})
    contract={'models':models,'source_sha256':pins,'environment':environment(),
        'target_identity':{'families':['linear_filter','nonlinear_coupled_flow'],
            'source_sha256':sha(HERE/'dynamic_development/task_family.py'),'zero_input_zero_target':True,
            'readout_coordinate_contract':'26-component matched response plus ordinary protected payload, zero intercept'},
        'prior':{'ridge':1e-4,'mesh':10.,'metric':'original TRAIN covariance principal-26 block',
            'head_seal_sha256':HEAD_SEAL,'head_coefficients':104,'free_recurrent_coordinates':2},
        'qualification':qualification,'memory_source':memory.receipt(),'input_dt_seconds':.025,
        'checkpoint_kind':'full numerical state after an input-aligned full step','checkpoint_seconds':1.,
        'events_test_fixture_sha256':sha(output/'EVENTS.npz'),'resume_checkpoints':CHECKPOINTS}
    packing=time.perf_counter();anchor=save(output/'capsule',contract,arrays);write(output/'ANCHOR.json',anchor)
    np.savez_compressed(output/'REFERENCE.npz',**references)
    write(output/'PREPARED.json',{'models':len(models),'parent_pid':__import__('os').getpid(),'checks':checks,
        'reference_state_steps':step_calls,'reference_kernel_calls':kernel_calls,'packing_seconds':time.perf_counter()-packing,
        'anchor_sha256':sha(output/'ANCHOR.json'),'events_sha256':sha(output/'EVENTS.npz'),'reference_sha256':sha(output/'REFERENCE.npz'),
        'source_pins':len(pins),'capsule_compressed_bytes':(output/'capsule/arrays.npz').stat().st_size,
        'capsule_uncompressed_bytes':sum(a.nbytes for a in arrays.values()),'seconds':time.perf_counter()-began,
        'new_fits':0,'new_populations':0,'adoption_status':'HOLD','old_unknown_recomputed':False})


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for n in ('output','trained','diagnostic','memory-source'):parser.add_argument('--'+n,required=True,type=Path)
    a=parser.parse_args();run(a.output,a.trained,a.diagnostic,a.memory_source)
