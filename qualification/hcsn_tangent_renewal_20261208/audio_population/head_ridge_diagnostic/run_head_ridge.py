"""Posthoc fixed-hidden diagnostic; one supervised head solve per candidate."""
import time
ENTRY_CPU=time.process_time();ENTRY_WALL=time.perf_counter()
import resource
ENTRY_CHILD=resource.getrusage(resource.RUSAGE_CHILDREN)
import argparse
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

import numpy as np
import scipy
from threadpoolctl import threadpool_info,threadpool_limits

HERE=Path(__file__).resolve().parent;AUDIO=HERE.parent;QUALIFICATION=AUDIO.parent
BACKEND=QUALIFICATION/'theory/population_acceleration'
sys.path.insert(0,str(AUDIO));sys.path.insert(0,str(BACKEND))
import run_audio_comparison as reference
import compiled_kernels as helper
from ridge_head import fit_ridge,replace_head,score_logits,validate_theta,REGULARIZATION,STD_FLOOR

CANDIDATES=('initial_hidden','stage2_hidden')
PANELS=('old_cal','new_cal','old_dev','new_dev')
CONTEXT={'phase':'arguments','candidate':None,'panel':None,'output_created':False,
         'development_panels_decoded':[],'clocks':[]}


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def save(path,value):Path(path).write_text(json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n')


def clock():
    usage=resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time(),time.perf_counter(),usage.ru_utime+usage.ru_stime


def elapsed(start):
    end=clock();parent=end[0]-start[0];child=end[2]-start[2]
    return {'parent_cpu':parent,'children_cpu':child,'total_cpu':parent+child,'wall':end[1]-start[1]}


@contextmanager
def phase(name,candidate=None,panel=None):
    CONTEXT.update(phase=name,candidate=candidate,panel=panel);start=clock();complete=False
    try:
        yield
        complete=True
    finally:CONTEXT['clocks'].append({'phase':name,'candidate':candidate,'panel':panel,'complete':complete,**elapsed(start)})


def full_clock(status):
    start=(ENTRY_CPU,ENTRY_WALL,ENTRY_CHILD.ru_utime+ENTRY_CHILD.ru_stime)
    return {'status':status,**elapsed(start),
        'scope':'Imports after initial clocks, all identity checks, fresh compiler and version child CPU, data/model preparation, feature construction, fixed ridge solves, I/O/sealing, cached-cal and fresh-dev scoring, fixed cal mesh and result writes. Excludes interpreter startup before clocks, final clock serialization and preceding research/training, which is reported separately.'}


def verify_roles(data,protocol,manifest):
    original=json.loads((AUDIO/'SOURCE_MANIFEST.json').read_text())
    if sha(AUDIO/'SOURCE_MANIFEST.json')!=protocol['frozen_reference']['stage_one_source_manifest_sha256']:
        raise ValueError('Original twenty-source manifest changed.')
    if manifest['legacy_source_sha256']!=original['source_sha256'] or manifest['protocol_sha256']!=sha(HERE/'PROTOCOL.json'):
        raise ValueError('Diagnostic composite manifest/protocol differs.')
    if manifest['backend_source_sha256']!=protocol['backend']['source_sha256']:
        raise ValueError('Only the frozen three-helper backend is admitted.')
    for roles in (manifest['legacy_source_sha256'],manifest['backend_source_sha256'],manifest['extra_source_sha256']):
        for name,expected in roles.items():
            if sha(QUALIFICATION/name)!=expected:raise ValueError('Source role changed: '+name)
    for name,expected in protocol['frozen_reference']['record_sha256'].items():
        if sha(HERE/name)!=expected:raise ValueError('Prior scientific record changed: '+name)
    for name,expected in protocol['input_sha256'].items():
        if sha(data/name)!=expected:raise ValueError('Input role changed: '+name)


def require_sealed(output):
    seal=json.loads((output/'FIT_SEAL.json').read_text())
    if set(seal['checkpoints'])!=set(CANDIDATES) or seal['development_panels_decoded']:
        raise ValueError('Complete two-candidate pre-development seal required.')
    for name,expected in seal['sealed_file_sha256'].items():
        if sha(output/name)!=expected:raise ValueError('Sealed diagnostic artifact changed: '+name)
    for candidate,expected in seal['checkpoints'].items():
        if sha(output/'checkpoints'/(candidate+'.npz'))!=expected:
            raise ValueError('Sealed candidate changed: '+candidate)
    return seal


def load_panel(name,data,output,expected_sha):
    if name not in PANELS:raise ValueError('Only the original four cal/dev panels are admitted.')
    if name.endswith('_dev'):require_sealed(output)
    path=data/(name+'.npz')
    if sha(path)!=expected_sha:raise ValueError('Actual decoded panel content changed.')
    panel=reference.load_panel(path)
    if panel['x'].shape!=(len(panel['y']),6,16) or panel['y'].dtype.kind not in 'iu':
        raise ValueError('Invalid fixed audio panel shape/labels.')
    if np.any((panel['y']<0)|(panel['y']>=10)) or not np.isfinite(panel['x']).all():
        raise ValueError('Invalid finite audio panel or digit labels.')
    if name.endswith('_dev'):CONTEXT['development_panels_decoded'].append(name)
    return panel


def compile_helpers(build,protocol):
    if build.exists():raise FileExistsError('Fresh native build directory required.')
    if build.resolve().is_relative_to(QUALIFICATION.resolve()):raise ValueError('Native build must be outside source tree.')
    build.mkdir(parents=True);compiler=shutil.which('cc')
    if compiler is None:raise RuntimeError('Existing cc required; no installation/fallback.')
    target=build/'kernels.so';command=[compiler,*protocol['backend']['flags'],str(BACKEND/'kernels.c'),'-lm','-o',str(target)]
    record={'compiler':Path(compiler).name,'flags':protocol['backend']['flags'],'source_sha256':sha(BACKEND/'kernels.c'),
        'success':False,'phase':'compile'};streams={};start=clock();failure=None
    try:
        result=subprocess.run(command,capture_output=True,text=True,check=False,timeout=60)
        streams.update(compiler_stdout=result.stdout,compiler_stderr=result.stderr);record['returncode']=result.returncode
        if result.returncode:raise RuntimeError('Three-helper compiler returned a nonzero status.')
        record['phase']='compiler_version'
        version=subprocess.run([compiler,'--version'],capture_output=True,text=True,check=True,timeout=15)
        streams.update(version_stdout=version.stdout,version_stderr=version.stderr)
        record.update(compiler_version=version.stdout.splitlines()[0],library_sha256=sha(target),
                      library_bytes=target.stat().st_size,success=True,phase='complete')
    except BaseException as exc:
        failure=exc;record.update(exception_type=type(exc).__name__,timeout_seconds=getattr(exc,'timeout',None))
        prefix='version' if record['phase']=='compiler_version' else 'compiler'
        for field in ('stdout','stderr'):
            captured=getattr(exc,field,None)
            if captured is not None:streams[prefix+'_'+field]=captured
        raise
    finally:
        record['clock']=elapsed(start)
        try:
            for name in ('compiler_stdout','compiler_stderr','version_stdout','version_stderr'):
                value=streams.get(name,'');(build/(name+'.txt')).write_bytes(value if isinstance(value,bytes) else value.encode())
            if target.is_file():record['native_output_sha256']=sha(target)
            save(build/'COMPILATION.json',record)
        except BaseException as exc:
            if failure is None:raise
            failure.add_note('Compiler evidence write also failed: '+type(exc).__name__)
    return target,record


def extract_features(model,theta,x,protocol):
    result=[];maximum=0.;minimum=np.inf;batch=protocol['data']['input_batch_size']
    for start in range(0,len(x),batch):
        _,cache,diag=model.forward(theta,x[start:start+batch],retain_tape=False)
        result.append(cache['features'].copy());maximum=max(maximum,diag['maximum_mass_drift'])
        minimum=min(minimum,diag['minimum_active_mass'],diag['minimum_refractory_mass'])
    features=np.concatenate(result)
    if not np.isfinite(features).all() or not np.isfinite([maximum,minimum]).all() or maximum>protocol['numerical_checks']['maximum_mass_drift'] or minimum<0:
        raise ArithmeticError('Feature construction violated finite/mass/positive numerical gate.')
    return features,{'maximum_population_mass_drift':maximum,'minimum_population_mass':minimum}


def main(argv=None):
    parser=argparse.ArgumentParser();parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--build',type=Path,required=True)
    parser.add_argument('--seed',type=int,required=True);a=parser.parse_args(argv)
    if a.output.exists():raise FileExistsError('A new diagnostic output directory is required.')
    a.output.mkdir(parents=True);CONTEXT.update(seed=a.seed,output=a.output,data=a.data,build=a.build,
        output_created=True,phase='seed_admission',candidate=None,panel=None,clocks=[],development_panels_decoded=[])
    if a.seed not in (271,577,911):raise ValueError('Seed outside frozen set.')
    (a.output/'checkpoints').mkdir();(a.output/'predictions').mkdir()
    with phase('role_validation'):
        protocol=json.loads((HERE/'PROTOCOL.json').read_text());manifest=json.loads((HERE/'SOURCE_MANIFEST.json').read_text())
        if protocol['seeds']!=[271,577,911] or protocol['candidate_order']!=list(CANDIDATES):raise ValueError('Fixed design changed.')
        if protocol['ridge']['regularization']!=REGULARIZATION or protocol['ridge']['feature_std_floor']!=STD_FLOOR:
            raise ValueError('Fixed ridge constants differ from protocol.')
        pools=threadpool_info()
        if any(p['num_threads']!=1 for p in pools):raise RuntimeError('Single-thread execution is required.')
        verify_roles(a.data,protocol,manifest)
        prior=HERE/'reference_records'/('seed_'+str(a.seed))
        prior_seal=json.loads((prior/'FIT_SEAL.json').read_text());prior_manifest=json.loads((prior/'RUN_MANIFEST.json').read_text())
        prior_result=json.loads((prior/'RESULTS.json').read_text())
        if any(record['seed']!=a.seed for record in (prior_seal,prior_manifest,prior_result)):raise ValueError('Prior seed mismatch.')
        if sha(prior/'checkpoint.npz')!=prior_seal['checkpoints']['compiled_population'] or sha(prior/'NORMALIZATION.npz')!=prior_seal['normalization_sha256']:
            raise ValueError('Prior checkpoint or normalization seal mismatch.')
        if sha(prior/'RUN_MANIFEST.json')!=prior_seal['run_manifest_sha256'] or sha(prior/'FIT_SEAL.json')!=prior_result['fit_seal_sha256']:
            raise ValueError('Prior manifest/result seal mismatch.')
        if prior_manifest['source_manifest_sha256']!=protocol['frozen_reference']['stage_two_source_manifest_sha256']:
            raise ValueError('Prior training identity mismatch.')
        if prior_manifest['protocol_sha256']!=protocol['frozen_reference']['stage_two_protocol_sha256'] or sha(prior/'FIT.json')!=prior_seal['fit_records']['compiled_population']:
            raise ValueError('Prior protocol or actual fitting-cost record mismatch.')
    with phase('fresh_compilation_and_loading'):
        library,compiled=compile_helpers(a.build,protocol);save(a.output/'COMPILATION.json',compiled)
        kernels=helper.Kernels(library);_,candidate_audio=helper.candidate_modules(kernels)
    with phase('calibration_preparation'):
        panels={name:load_panel(name,a.data,a.output,protocol['input_sha256'][name+'.npz']) for name in ('old_cal','new_cal')}
        for name,panel in panels.items():
            if len(panel['y'])!=protocol['data']['expected_examples'][name]:raise ValueError('Calibration count differs.')
        raw=np.concatenate([panels[name]['x'] for name in ('old_cal','new_cal')]).astype(float)
        mean=raw.mean(axis=(0,1));scale=np.maximum(raw.std(axis=(0,1)),1e-6)
        with np.load(prior/'NORMALIZATION.npz',allow_pickle=False) as norm:
            if not np.array_equal(mean,norm['mean']) or not np.array_equal(scale,norm['scale']):raise ValueError('Original input normalizer changed.')
        shutil.copyfile(prior/'NORMALIZATION.npz',a.output/'NORMALIZATION.npz')
        xs={name:reference.normalized(panel,mean,scale) for name,panel in panels.items()}
        labels=np.concatenate([panels[name]['y'] for name in ('old_cal','new_cal')])
        model=candidate_audio.PopulationAudio(seed=a.seed);initial=model.copy_initial_theta()
        with np.load(prior/'checkpoint.npz',allow_pickle=False) as archived:trained={key:archived[key].copy() for key in archived.files}
        validate_theta(initial);validate_theta(trained);bases={'initial_hidden':initial,'stage2_hidden':trained}
        np.savez_compressed(a.output/'BASE_initial_hidden.npz',**initial)
        shutil.copyfile(prior/'checkpoint.npz',a.output/'BASE_stage2_hidden.npz')
        np.savez_compressed(a.output/'MODEL_STATIC.npz',initial_active=model.initial_state.active,
            initial_refractory=model.initial_state.refractory,initial_coordinate=model.initial_state.coordinate,
            channel_center=model.channel_center,channel_scale=model.channel_scale,baseline_center=model.baseline_center)
        inherited={'stage2_actual_fit_cpu':json.loads((prior/'FIT.json').read_text())['actual_fit_cpu'],
            'stage2_full_workflow':json.loads((prior/'FULL_CLOCK.json').read_text()),
            'earlier_stage1_development_workflow':json.loads((prior/'STAGE_ONE_FULL_CLOCK.json').read_text()),
            'interpretation':protocol['cost_scope']}
        run={'seed':a.seed,'protocol_sha256':sha(HERE/'PROTOCOL.json'),'source_manifest_sha256':sha(HERE/'SOURCE_MANIFEST.json'),
            'input_sha256':protocol['input_sha256'],'source_roles':manifest,'candidate_order':list(CANDIDATES),
            'base_theta_sha256':{name:sha(a.output/('BASE_'+name+'.npz')) for name in CANDIDATES},
            'normalization_sha256':sha(a.output/'NORMALIZATION.npz'),'static_model_sha256':sha(a.output/'MODEL_STATIC.npz'),
            'model_specification':asdict(model.spec),'grid':asdict(model.grid),'compiler':compiled,'prior_costs':inherited,
            'environment':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,
                'platform':platform.system(),'threadpools':[{k:v for k,v in p.items() if k!='filepath'} for p in pools]}}
        save(a.output/'RUN_MANIFEST.json',run)
    candidates={};solutions={};ridge_records={};cal_features={};population_stats={}
    for candidate in CANDIDATES:
        population_stats[candidate]={};cal_features[candidate]={}
        for name in ('old_cal','new_cal'):
            with phase('calibration_feature_construction',candidate,name):
                values,stats=extract_features(model,bases[candidate],xs[name],protocol)
                cal_features[candidate][name]=values;population_stats[candidate][name]=stats
        with phase('ridge_solve_and_fold',candidate):
            features=np.concatenate([cal_features[candidate][name] for name in ('old_cal','new_cal')])
            solution,summary=fit_ridge(features,labels);theta,identity=replace_head(bases[candidate],solution)
            candidates[candidate]=theta;solutions[candidate]=solution
            ridge_records[candidate]={'ridge':summary,'parameter_identity':identity}
        with phase('candidate_serialization',candidate):
            np.savez_compressed(a.output/'checkpoints'/(candidate+'.npz'),**theta)
            np.savez_compressed(a.output/('RIDGE_'+candidate+'.npz'),**solution)
            save(a.output/('RIDGE_'+candidate+'.json'),ridge_records[candidate])
            np.savez_compressed(a.output/('CAL_FEATURES_'+candidate+'.npz'),old_cal=cal_features[candidate]['old_cal'],new_cal=cal_features[candidate]['new_cal'])
        print(json.dumps({'seed':a.seed,'candidate':candidate,'fixed_ridge_solve_complete':True}),flush=True)
    with phase('two_candidate_seal'):
        verify_roles(a.data,protocol,manifest)
        if sha(library)!=compiled['library_sha256']:raise ValueError('Native library changed.')
        sealed_files=['RUN_MANIFEST.json','NORMALIZATION.npz','MODEL_STATIC.npz']
        sealed_files += [prefix+name+suffix for name in CANDIDATES for prefix,suffix in
            [('BASE_','.npz'),('RIDGE_','.npz'),('RIDGE_','.json'),('CAL_FEATURES_','.npz')]]
        save(a.output/'FIT_SEAL.json',{'seed':a.seed,'development_previously_seen':True,
            'development_panels_decoded':list(CONTEXT['development_panels_decoded']),
            'checkpoints':{name:sha(a.output/'checkpoints'/(name+'.npz')) for name in CANDIDATES},
            'sealed_file_sha256':{name:sha(a.output/name) for name in sealed_files}})
        require_sealed(a.output)
    metrics={name:{} for name in CANDIDATES};prediction_sha={}
    for name in PANELS:
        if name.endswith('_dev'):
            with phase('development_decode',panel=name):
                verify_roles(a.data,protocol,manifest)
                panels[name]=load_panel(name,a.data,a.output,protocol['input_sha256'][name+'.npz'])
                if len(panels[name]['y'])!=protocol['data']['expected_examples'][name]:raise ValueError('Development count differs.')
                xs[name]=reference.normalized(panels[name],mean,scale)
        for candidate in CANDIDATES:
            if name.endswith('_dev'):
                with phase('development_feature_construction',candidate,name):
                    features,stats=extract_features(model,candidates[candidate],xs[name],protocol)
                    population_stats[candidate][name]=stats
            else:features=cal_features[candidate][name]
            with phase('head_scoring_and_prediction_serialization',candidate,name):
                theta=candidates[candidate];solution=solutions[candidate]
                logits=features@theta['head_weight']+theta['head_bias']
                standard=(features-solution['feature_mean'])/solution['feature_scale']@solution['standardized_weight']+solution['target_mean']
                fold=float(np.max(np.abs(logits-standard)/(1+np.abs(standard))))
                if fold>protocol['numerical_checks']['fold_max_scaled_error']:raise ArithmeticError('Scoring fold equivalence failed.')
                metrics[candidate][name]={**score_logits(logits,panels[name]['y']),**population_stats[candidate][name],
                    'fold_max_scaled_error':fold,'features_reused_from_calibration':name.endswith('_cal')}
                prediction=a.output/'predictions'/(candidate+'_'+name+'.npz')
                np.savez_compressed(prediction,features=features,logits=logits,**{k:panels[name][k] for k in ('y','speaker','record')})
                prediction_sha[prediction.relative_to(a.output).as_posix()]=sha(prediction)
                save(a.output/'SCORING_PROGRESS.json',{'metrics':metrics,'prediction_sha256':prediction_sha})
    meshes={};mesh_x=np.concatenate([xs['old_cal'][:8],xs['new_cal'][:8]])
    for candidate in CANDIDATES:
        with phase('fixed_calibration_mesh_diagnostic',candidate):
            mesh=reference.mesh_check(model,candidates[candidate],mesh_x,protocol['numerical_checks']['fixed_mesh']['limits'],a.seed)
            mesh['logit_rms_feature_operator_bound']=float(np.sqrt(12/10)*mesh['normalized_channel_feature_rms_difference']*
                np.linalg.norm(candidates[candidate]['head_weight'],ord=2))
            meshes[candidate]=mesh;save(a.output/'MESH_PROGRESS.json',meshes)
    with phase('final_identity_and_result_serialization'):
        require_sealed(a.output);verify_roles(a.data,protocol,manifest)
        if sha(library)!=compiled['library_sha256']:raise ValueError('Native library changed.')
        result={'seed':a.seed,'protocol_sha256':run['protocol_sha256'],'source_manifest_sha256':run['source_manifest_sha256'],
            'fit_seal_sha256':sha(a.output/'FIT_SEAL.json'),'ridge':ridge_records,'metrics':metrics,
            'prediction_sha256':prediction_sha,'meshes':meshes,'phase_clocks':CONTEXT['clocks'],
            'prior_costs':inherited,'development_panels_decoded':CONTEXT['development_panels_decoded'],
            'interpretation':'Both fixed head replacements retained; same already-seen development data, no head/feature/lambda/seed selection or historical test. Stage-two hidden inherits its prior BP training and workflow costs.'}
        save(a.output/'RESULTS.json',result)
    save(a.output/'PHASE_CLOCKS.json',CONTEXT['clocks']);save(a.output/'FULL_CLOCK.json',full_clock('complete'))
    CONTEXT['phase']='complete';print(json.dumps({'seed':a.seed,'diagnostic_complete':True,'full_clock':full_clock('complete')}),flush=True)


def persist_failure(exc):
    message=str(exc)
    for path,label in ((QUALIFICATION,'<package>'),(CONTEXT.get('output'),'<output>'),
                       (CONTEXT.get('data'),'<inputs>'),(CONTEXT.get('build'),'<native>')):
        if path is not None:message=message.replace(str(path),label)
    record={key:CONTEXT.get(key) for key in ('seed','phase','candidate','panel','development_panels_decoded')}
    record.update(exception_type=type(exc).__name__,message=message,diagnostic_complete=False,full_clock=full_clock('failed'))
    if CONTEXT['output_created']:
        try:
            output=CONTEXT['output'];record['retained_checkpoints']={f.name:sha(f) for f in (output/'checkpoints').glob('*.npz')}
            record['complete_seal_present']=(output/'FIT_SEAL.json').is_file()
            save(output/'FAILURE.json',record);save(output/'PHASE_CLOCKS.json',CONTEXT['clocks']);save(output/'FULL_CLOCK.json',full_clock('failed'))
        except Exception as storage:record['failure_receipt_write_error_type']=type(storage).__name__
    print(json.dumps(record,allow_nan=False),file=sys.stderr,flush=True)


def entrypoint(argv=None):
    for key in ('seed','output','data','build'):CONTEXT.pop(key,None)
    CONTEXT.update(phase='arguments',candidate=None,panel=None,output_created=False,clocks=[],development_panels_decoded=[])
    try:
        with threadpool_limits(limits=1):main(argv)
    except (Exception,KeyboardInterrupt) as exc:
        persist_failure(exc);return 1
    return 0


if __name__=='__main__':raise SystemExit(entrypoint())
