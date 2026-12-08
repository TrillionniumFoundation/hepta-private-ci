"""Unlabelled real-calibration input checks specified by the adjacent protocol."""
import argparse
from dataclasses import fields,is_dataclass
import hashlib
import json
from pathlib import Path
import time

import numpy as np
from threadpoolctl import threadpool_limits,threadpool_info

from population_audio import PopulationAudio,Specification,parameter_count


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_bytes(value):
    seen=set()
    def visit(item):
        if isinstance(item,np.ndarray):
            root=item
            while isinstance(root.base,np.ndarray):root=root.base
            identity=id(root)
            if identity in seen:return 0
            seen.add(identity);return root.nbytes
        if isinstance(item,dict):return sum(visit(v) for v in item.values())
        if isinstance(item,(tuple,list)):return sum(visit(v) for v in item)
        if is_dataclass(item):return sum(visit(getattr(item,f.name)) for f in fields(item))
        return 0
    return visit(value)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);a=parser.parse_args()
    if a.output.exists():raise FileExistsError('Validation output is immutable; choose a fresh path.')
    here=Path(__file__).resolve().parent;protocol=json.loads((here/'INTERFACE_VALIDATION_PROTOCOL.json').read_text())
    if digest(a.data)!=protocol['input_sha256']:raise ValueError('The calibration content differs from the frozen role.')
    with np.load(a.data,allow_pickle=False) as data:x=data['x'].astype(float)
    mean=x.mean(axis=(0,1));scale=np.maximum(x.std(axis=(0,1)),1e-6);x=(x-mean)/scale
    model=PopulationAudio();theta=model.copy_initial_theta();rng=np.random.default_rng(918441)
    logits,cache,diag=model.forward(theta,x[:3],True);readout=rng.normal(size=logits.shape)
    grad,xbar,_=model.backward(theta,cache,readout)
    directions={key:rng.normal(size=value.shape)*.1 for key,value in theta.items()}
    input_direction=rng.normal(size=x[:3].shape)*.1;checks=[]
    for group in protocol['full_gradient']['directions']:
        chosen={key:value.copy() if group=='all_parameters_and_input' or
                (group=='encoder_only' and key.startswith('encoder_')) or
                (group=='boundary_coupling_only' and key=='boundary_raw') or
                (group=='head_only' and key.startswith('head_')) else np.zeros_like(value)
                for key,value in directions.items()}
        dx=input_direction if group=='all_parameters_and_input' else np.zeros_like(input_direction)
        analytic=sum(float(np.sum(grad[key]*value)) for key,value in chosen.items())+float(np.sum(xbar*dx))
        fds=[]
        for h in protocol['full_gradient']['steps']:
            plus={key:value+h*chosen[key] for key,value in theta.items()}
            minus={key:value-h*chosen[key] for key,value in theta.items()}
            lp=model.forward(plus,x[:3]+h*dx)[0];lm=model.forward(minus,x[:3]-h*dx)[0]
            fd=float(np.sum((lp-lm)*readout)/(2*h))
            fds.append({'step':h,'finite_difference':fd,'absolute_error':abs(fd-analytic)})
        checks.append({'direction':group,'analytic':analytic,'finite_differences':fds})
    fine=PopulationAudio(Specification(cells=64,delay_steps=120));fine_theta=fine.copy_initial_theta()
    if any(not np.array_equal(theta[key],fine_theta[key]) for key in theta):
        raise AssertionError('Grid refinement altered trainable physical parameters.')
    _,_,coarse_diag=model.forward(theta,x[:8]);_,_,fine_diag=fine.forward(theta,x[:8])
    refinement={'relative_total_emission_l2':float(np.linalg.norm(coarse_diag['emitted_total']-fine_diag['emitted_total'])/
                                                    np.linalg.norm(fine_diag['emitted_total'])),
                'max_boundary_absolute_difference':float(np.max(np.abs(coarse_diag['boundaries']-fine_diag['boundaries']))),
                'normalized_channel_feature_rms_difference':float(np.sqrt(np.mean((coarse_diag['features']-fine_diag['features'])**2))),
                'pooled_channel_absolute_difference':float(np.max(np.abs(coarse_diag['pooled_channels']-fine_diag['pooled_channels']))),
                'coarse_maximum_mass_drift':coarse_diag['maximum_mass_drift'],
                'fine_maximum_mass_drift':fine_diag['maximum_mass_drift'],
                'minimum_active_mass':min(coarse_diag['minimum_active_mass'],fine_diag['minimum_active_mass']),
                'minimum_refractory_mass':min(coarse_diag['minimum_refractory_mass'],fine_diag['minimum_refractory_mass'])}
    nr=protocol['numerical_resolution']
    refinement['admitted']=(refinement['relative_total_emission_l2']<=nr['relative_total_emission_l2_max'] and
        refinement['max_boundary_absolute_difference']<=nr['max_boundary_absolute_difference'] and
        refinement['normalized_channel_feature_rms_difference']<=nr['normalized_channel_feature_rms_difference_max'] and
        max(refinement['coarse_maximum_mass_drift'],refinement['fine_maximum_mass_drift'])<=nr['maximum_mass_drift'] and
        min(refinement['minimum_active_mass'],refinement['minimum_refractory_mass'])>=0)
    timings=[]
    for size in [16,32]:
        samples=[]
        for _ in range(protocol['cost_measurement']['repetitions']):
            cpu=time.process_time();wall=time.perf_counter()
            lo,ca,_=model.forward(theta,x[:size],True)
            mid_cpu=time.process_time();mid_wall=time.perf_counter()
            model.backward(theta,ca,np.ones_like(lo)/lo.size)
            samples.append({'forward_cpu':mid_cpu-cpu,'reverse_cpu':time.process_time()-mid_cpu,
                            'full_wall':time.perf_counter()-wall,'forward_wall':mid_wall-wall})
        timings.append({'batch':size,'samples':samples,'retained_array_bytes':array_bytes(ca)})
    paths=[here/'population_audio.py',here/'verify_audio_interface.py',here/'INTERFACE_VALIDATION_PROTOCOL.json',
           here.parent/'theory/population_operator/finite_volume.py',
           here.parent/'theory/population_operator/batched_finite_volume.py',
           here.parent/'theory/dual_channel_closed_form/analytic_channels.py']
    result={'scope':protocol['scope'],'protocol_sha256':digest(here/'INTERFACE_VALIDATION_PROTOCOL.json'),
            'source_sha256':{str(path.relative_to(here.parent)):digest(path) for path in paths},
            'input_sha256':digest(a.data),'parameter_count':parameter_count(theta),
            'state_scalars_per_example':model.spec.units*(model.spec.cells+model.spec.delay_steps+1),
            'gradient_checks':checks,'refinement':refinement,'timings':timings,
            'gradient_gate_passed':all(min(v['absolute_error'] for v in c['finite_differences'])<=
                protocol['full_gradient']['maximum_best_absolute_error'] for c in checks),
            'threadpools':[{k:v for k,v in pool.items() if k!='filepath'} for pool in threadpool_info()]}
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps({'gradient_gate_passed':result['gradient_gate_passed'],'refinement':refinement,
                      'timings':timings},indent=2))
    if not result['gradient_gate_passed'] or not refinement['admitted']:raise AssertionError('Interface gate did not pass.')


if __name__=='__main__':
    with threadpool_limits(limits=1):main()
