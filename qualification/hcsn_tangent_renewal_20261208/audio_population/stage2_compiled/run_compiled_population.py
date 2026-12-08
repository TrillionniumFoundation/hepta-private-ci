"""Exploratory compiled-only continuation; original twenty sources stay frozen.

POSIX CPU entry point. The only optimization loop is the unchanged stage-one
fit helper; native compilation and all checks are in the separately reported
complete workflow, including compiler subprocess CPU.
"""
import time
ENTRY_WALL=time.perf_counter();ENTRY_CPU=time.process_time()
import resource
ENTRY_CHILD=resource.getrusage(resource.RUSAGE_CHILDREN)
ENTRY_CHILD_CPU=ENTRY_CHILD.ru_utime+ENTRY_CHILD.ru_stime

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

import numpy as np
import scipy
from threadpoolctl import threadpool_info,threadpool_limits

HERE=Path(__file__).resolve().parent
AUDIO=HERE.parent
QUALIFICATION=AUDIO.parent
BACKEND=QUALIFICATION/'theory/population_acceleration'
sys.path.insert(0,str(AUDIO));sys.path.insert(0,str(BACKEND))
import run_audio_comparison as reference_driver
import population_audio as reference_audio
import batched_finite_volume as reference_batch
import finite_volume as reference_core
from compiled_kernels import Kernels,candidate_modules,compile_library,sha
from backend_checks import validate_backend

RUN_CONTEXT={'phase':'arguments','arm':'compiled_population','panel':None,'output_created':False}


def save_json(path,value):
    Path(path).write_text(json.dumps(value,indent=2,sort_keys=True,allow_nan=False)+'\n')


def child_cpu():
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime+usage.ru_stime


def full_clock(status):
    parent=time.process_time()-ENTRY_CPU;children=child_cpu()-ENTRY_CHILD_CPU
    return {'status':status,'full_main_parent_cpu_until_receipt_serialization':parent,
        'full_main_children_cpu_until_receipt_serialization':children,
        'full_main_total_cpu_until_receipt_serialization':parent+children,
        'full_main_wall_until_receipt_serialization':time.perf_counter()-ENTRY_WALL,
        'scope':'Parent CPU plus all reaped child CPU, including fresh cc compilation and compiler-version query; all imports after time import, roles, backend gates, data preparation, original numerical gates, setup, fit including discarded trials, sealing, four-panel scoring, final mesh and result writes. Excludes startup before time import and this tiny receipt serialization; wrapper includes complete interpreter launch. Do not add compiler CPU again to a wrapper child total that already includes descendants.'}


def verify_roles(data,protocol,manifest):
    legacy=protocol['reference_stage_one']
    if sha(AUDIO/'TRAINING_PROTOCOL.json')!=legacy['protocol_sha256']:
        raise ValueError('Frozen stage-one protocol identity changed.')
    if sha(AUDIO/'SOURCE_MANIFEST.json')!=legacy['source_manifest_sha256']:
        raise ValueError('Frozen stage-one source manifest identity changed.')
    original=json.loads((AUDIO/'SOURCE_MANIFEST.json').read_text())
    if manifest['legacy_source_sha256']!=original['source_sha256']:
        raise ValueError('The composite manifest does not contain the unchanged twenty source roles.')
    if manifest['protocol_sha256']!=sha(HERE/'TRAINING_PROTOCOL.json'):
        raise ValueError('Stage-two protocol identity differs from its composite manifest.')
    for roles in (manifest['legacy_source_sha256'],manifest['extra_source_sha256']):
        for name,expected in roles.items():
            if sha(QUALIFICATION/name)!=expected:raise ValueError('Executed source or bound evidence changed: '+name)
    for name,expected in protocol['input_sha256'].items():
        if sha(data/name)!=expected:raise ValueError('Input role changed: '+name)


def phase_start():return time.process_time(),time.perf_counter(),child_cpu()


def phase_elapsed(start):
    parent=time.process_time()-start[0];children=child_cpu()-start[2]
    return {'parent_cpu':parent,'children_cpu':children,'total_cpu':parent+children,
            'wall':time.perf_counter()-start[1]}


def load_reference(seed,protocol):
    directory=HERE/'reference_records'/('seed_'+str(seed))
    result=json.loads((directory/'RESULTS.json').read_text())
    seal=json.loads((directory/'FIT_SEAL.json').read_text())
    manifest=json.loads((directory/'RUN_MANIFEST.json').read_text())
    roles=protocol['reference_stage_one']['scientific_records'][str(seed)]
    for name,expected in roles.items():
        if sha(directory/name)!=expected:raise ValueError('Stage-one reference record identity changed: '+name)
    if manifest['seed']!=seed or seal['seed']!=seed or result['seed']!=seed:
        raise ValueError('Mixed-seed stage-one reference.')
    if sha(directory/'RUN_MANIFEST.json')!=seal['run_manifest_sha256'] or sha(directory/'FIT_SEAL.json')!=result['fit_seal_sha256']:
        raise ValueError('Stage-one reference seal is inconsistent.')
    if sha(directory/'NORMALIZATION.npz')!=seal['normalization_sha256']:
        raise ValueError('Stage-one reference normalization is inconsistent.')
    return directory,result


def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--seed',type=int,required=True);a=parser.parse_args(argv)
    if a.output.exists():raise FileExistsError('Scientific output must be a new directory.')
    a.output.mkdir(parents=True)
    RUN_CONTEXT.update(seed=a.seed,data=a.data,output=a.output,build=a.build,output_created=True)
    if a.seed not in (271,577,911):raise ValueError('Seed is outside the frozen three-seed set.')
    (a.output/'checkpoints').mkdir();(a.output/'predictions').mkdir()
    RUN_CONTEXT['phase']='role_validation';start=phase_start()
    protocol=json.loads((HERE/'TRAINING_PROTOCOL.json').read_text())
    manifest=json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
    original=json.loads((AUDIO/'TRAINING_PROTOCOL.json').read_text())
    if protocol['seeds']!=[271,577,911] or protocol['fit']!=original['fit']:
        raise ValueError('Seed or original optimizer/budget contract changed.')
    pools=threadpool_info()
    if any(p['num_threads']!=1 for p in pools):raise RuntimeError('Single-thread execution was not established.')
    verify_roles(a.data,protocol,manifest)
    reference_directory,reference_result=load_reference(a.seed,protocol)
    clocks={'role_validation':phase_elapsed(start)}
    RUN_CONTEXT['phase']='compiler_preflight';start=phase_start()
    compiler=shutil.which('cc')
    if compiler is None:raise RuntimeError('Existing cc is required; no installation or fallback is authorized.')
    version=subprocess.run([compiler,'--version'],capture_output=True,text=True,check=True,timeout=15)
    compiler_version=version.stdout.splitlines()[0]
    clocks['compiler_preflight']=phase_elapsed(start)
    save_json(a.output/'COMPILER_PREFLIGHT.json',{'compiler':Path(compiler).name,
        'version':compiler_version,'clock':clocks['compiler_preflight'],
        'installation_attempted':False})
    RUN_CONTEXT['phase']='fresh_compilation';start=phase_start()
    compiled=compile_library(a.build/'kernels.so');compiled['compiler_version']=compiler_version
    compiled['link_libraries']=['m']
    compiled['command_roles']=[Path(compiler).name,*compiled['flags'],'<kernels.c>','-lm','-o','<native>/kernels.so']
    clocks['fresh_compilation']=phase_elapsed(start);save_json(a.output/'COMPILATION.json',compiled)
    RUN_CONTEXT['phase']='native_loading';start=phase_start()
    kernels=Kernels(a.build/'kernels.so');candidate_batch,candidate_audio=candidate_modules(kernels)
    clocks['native_loading']=phase_elapsed(start)
    RUN_CONTEXT['phase']='backend_validation';start=phase_start()
    backend=validate_backend(kernels,candidate_audio,reference_audio,reference_batch,reference_core,protocol)
    save_json(a.output/'BACKEND_GATES.json',backend);clocks['backend_validation']=phase_elapsed(start)
    if not backend['passed']:raise ArithmeticError('Native backend numerical gate failed before calibration fit.')
    run_manifest={'seed':a.seed,'protocol_id':protocol['id'],'protocol_sha256':sha(HERE/'TRAINING_PROTOCOL.json'),
        'source_manifest_sha256':sha(HERE/'SOURCE_MANIFEST.json'),
        'legacy_source_manifest_sha256':sha(AUDIO/'SOURCE_MANIFEST.json'),
        'legacy_source_sha256':manifest['legacy_source_sha256'],'extra_source_sha256':manifest['extra_source_sha256'],
        'input_sha256':protocol['input_sha256'],'arm_order':['compiled_population'],
        'declared_substitutions':protocol['declared_implementation_change']['substitutions'],
        'compiler':compiled,'backend_gate_sha256':sha(a.output/'BACKEND_GATES.json'),
        'reference_results_sha256':sha(reference_directory/'RESULTS.json'),
        'reference_full_artifact_sha256':protocol['reference_stage_one']['artifact_sha256'][str(a.seed)],
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,
            'system':platform.system(),'architecture':platform.machine(),
            'cpu_affinity_count':len(os.sched_getaffinity(0)) if hasattr(os,'sched_getaffinity') else None,
            'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in pools]},
        'scope':'Exploratory same-data compiled follow-up after all stage-one results were seen; fixed waveform frontend plus learned encoder; no historical test access.'}
    save_json(a.output/'RUN_MANIFEST.json',run_manifest)
    RUN_CONTEXT['phase']='calibration_preparation';start=phase_start()
    panels={key:reference_driver.load_panel(a.data/(key+'.npz')) for key in original['data']['fit']}
    raw=np.concatenate([panels[key]['x'] for key in original['data']['fit']]).astype(float)
    y=np.concatenate([panels[key]['y'] for key in original['data']['fit']])
    mean=raw.mean(axis=(0,1));scale=np.maximum(raw.std(axis=(0,1)),1e-6);x=(raw-mean)/scale
    with np.load(reference_directory/'NORMALIZATION.npz',allow_pickle=False) as norm:
        if not np.array_equal(mean,norm['mean']) or not np.array_equal(scale,norm['scale']):
            raise ValueError('Recomputed calibration normalizer differs from the original seed.')
    shutil.copyfile(reference_directory/'NORMALIZATION.npz',a.output/'NORMALIZATION.npz')
    mesh_x=np.concatenate([reference_driver.normalized(panels[key],mean,scale)[:8] for key in original['data']['fit']])
    model=candidate_audio.PopulationAudio(seed=a.seed);initial=model.copy_initial_theta()
    reference_initial=reference_audio.PopulationAudio(seed=a.seed).copy_initial_theta()
    if not all(np.array_equal(v,reference_initial[k]) for k,v in initial.items()):
        raise ValueError('Seed-specific initialization changed.')
    if reference_audio.parameter_count(initial)!=304:raise AssertionError('Population parameter count changed.')
    first_expected=next(reference_driver.batch_stream(len(x),original['fit']['batch_size'],a.seed)).tolist()
    if first_expected!=reference_result['fit']['population']['first_minibatch_indices']:
        raise ValueError('Seed-specific original minibatch prefix differs before fitting.')
    clocks['calibration_preparation']=phase_elapsed(start)
    RUN_CONTEXT['phase']='initial_gradient';start=phase_start()
    gradient=reference_driver.gradient_check(model,initial,x[:2],a.seed,original['gates']['seed_specific_population_gradient'])
    save_json(a.output/'INITIAL_GRADIENT.json',gradient);clocks['initial_gradient']=phase_elapsed(start)
    RUN_CONTEXT['phase']='initial_mesh';start=phase_start()
    mesh=reference_driver.mesh_check(model,initial,mesh_x,original['gates']['initial_and_final_population_mesh'],a.seed)
    gates={'initial_gradient':gradient,'initial_mesh':mesh}
    save_json(a.output/'INITIAL_GATES.json',gates);clocks['initial_mesh']=phase_elapsed(start)
    if not gradient['passed'] or not mesh['passed']:raise ArithmeticError('Pre-fit numerical gate failed.')
    RUN_CONTEXT['phase']='fit'
    theta,summary=reference_driver.fit(model,initial,x,y,a.seed,original['fit'])
    if summary['first_minibatch_indices']!=reference_result['fit']['population']['first_minibatch_indices']:
        raise reference_driver.FitFailure(AssertionError('The original minibatch prefix changed.'),theta,summary)
    summary['parameter_count']=reference_audio.parameter_count(initial)
    start=phase_start();np.savez_compressed(a.output/'checkpoints/compiled_population.npz',**theta)
    summary['checkpoint_array_write_clock']=phase_elapsed(start)
    save_json(a.output/'compiled_population_FIT.json',summary)
    print(json.dumps({'seed':a.seed,'arm':'compiled_population','updates':summary['updates'],
                      'actual_fit_cpu':summary['actual_fit_cpu']}),flush=True)
    RUN_CONTEXT['phase']='seal_and_role_recheck';start=phase_start()
    seal={'seed':a.seed,'development_arrays_decoded':False,'development_data_previously_seen_in_stage_one':True,
        'checkpoints':{'compiled_population':sha(a.output/'checkpoints/compiled_population.npz')},
        'fit_records':{'compiled_population':sha(a.output/'compiled_population_FIT.json')},
        'run_manifest_sha256':sha(a.output/'RUN_MANIFEST.json'),'normalization_sha256':sha(a.output/'NORMALIZATION.npz'),
        'native_library_sha256':compiled['library_sha256']}
    save_json(a.output/'FIT_SEAL.json',seal)
    verify_roles(a.data,protocol,manifest)
    if sha(a.build/'kernels.so')!=compiled['library_sha256']:
        raise ValueError('Loaded native library file changed before scoring.')
    if sha(a.output/'checkpoints/compiled_population.npz')!=seal['checkpoints']['compiled_population']:
        raise ValueError('Sealed candidate changed before scoring.')
    clocks['seal_and_role_recheck']=phase_elapsed(start)
    RUN_CONTEXT['phase']='development_decoding';start=phase_start()
    for key in original['data']['development']:panels[key]=reference_driver.load_panel(a.data/(key+'.npz'))
    clocks['development_decoding']=phase_elapsed(start)
    RUN_CONTEXT['phase']='final_scoring';start=phase_start();metrics={};predictions={};cal_logits=[]
    for key in original['evaluation']['panels']:
        RUN_CONTEXT['panel']=key;panel=panels[key]
        logits,metric=reference_driver.score(model,theta,reference_driver.normalized(panel,mean,scale),
                                             panel['y'],original['evaluation']['batch_size'])
        metrics[key]=metric;target=a.output/'predictions'/('compiled_population_'+key+'.npz')
        np.savez_compressed(target,logits=logits,y=panel['y'],speaker=panel['speaker'],record=panel['record'])
        predictions[target.name]=sha(target)
        save_json(a.output/'SCORING_PROGRESS.json',{'metrics':metrics,'prediction_sha256':predictions})
        if key in original['data']['fit']:cal_logits.append(logits)
    first=np.asarray(summary['first_minibatch_indices'],dtype=int)
    metrics['fixed_first_minibatch_final_loss']=reference_audio.cross_entropy(np.concatenate(cal_logits)[first],y[first])[0]
    clocks['four_panel_scoring']=phase_elapsed(start)
    RUN_CONTEXT.update(phase='final_mesh',panel=None);start=phase_start()
    final_mesh=reference_driver.mesh_check(model,theta,mesh_x,original['gates']['initial_and_final_population_mesh'],a.seed)
    clocks['final_mesh']=phase_elapsed(start)
    RUN_CONTEXT['phase']='result_serialization'
    result={'seed':a.seed,'protocol_sha256':run_manifest['protocol_sha256'],'source_manifest_sha256':run_manifest['source_manifest_sha256'],
        'fit_seal_sha256':sha(a.output/'FIT_SEAL.json'),'backend_gate_sha256':sha(a.output/'BACKEND_GATES.json'),
        'initial_gates':gates,'final_population_mesh':final_mesh,'fit':{'compiled_population':summary},
        'metrics':{'compiled_population':metrics},'phase_clocks':clocks,'prediction_sha256':predictions,
        'reference_results_sha256':run_manifest['reference_results_sha256'],
        'interpretation':'One last-admitted endpoint, retained even when negative or final mesh fails. This is a post-stage-one exploratory same-development-data run; no independent test or historical-baseline rerun.'}
    save_json(a.output/'RESULTS.json',result);clock=full_clock('complete');save_json(a.output/'FULL_CLOCK.json',clock)
    RUN_CONTEXT['phase']='complete'
    print(json.dumps({'seed':a.seed,'complete':True,'final_population_mesh_passed':final_mesh['passed'],**clock}),flush=True)


def persist_failure(exc):
    message=str(exc)
    for prefix,label in ((QUALIFICATION,'<package>'),(RUN_CONTEXT.get('data'),'<inputs>'),
                         (RUN_CONTEXT.get('output'),'<output>'),(RUN_CONTEXT.get('build'),'<native>')):
        if prefix is not None:message=message.replace(str(prefix),label)
    failure={key:RUN_CONTEXT.get(key) for key in ('seed','phase','arm','panel')}
    failure.update(exception_type=exc.cause_type if isinstance(exc,reference_driver.FitFailure) else type(exc).__name__,
                   message=message,scientific_complete=False,clock=full_clock('failed'))
    if RUN_CONTEXT['output_created']:
        output=RUN_CONTEXT['output']
        try:
            if isinstance(exc,reference_driver.FitFailure):
                partial=output/'PARTIAL_compiled_population_last_admitted.npz'
                np.savez_compressed(partial,**exc.theta)
                save_json(output/'PARTIAL_compiled_population_FIT.json',exc.summary)
                failure['last_admitted_checkpoint_sha256']=sha(partial)
                failure['last_admitted_updates']=exc.summary['updates']
            save_json(output/'FAILURE.json',failure);save_json(output/'FULL_CLOCK.json',full_clock('failed'))
        except Exception as error:failure['failure_receipt_write_error_type']=type(error).__name__
    print(json.dumps(failure,allow_nan=False),file=sys.stderr,flush=True)


def entrypoint(argv=None):
    try:
        with threadpool_limits(limits=1):main(argv)
    except (Exception,KeyboardInterrupt) as exc:
        persist_failure(exc)
        return 1
    return 0


if __name__=='__main__':raise SystemExit(entrypoint())
