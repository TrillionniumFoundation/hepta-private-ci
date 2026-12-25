"""One matched-161 exposed-design BP run; fixed information and finite budget."""
from pathlib import Path
import os,time
BOOT=time.monotonic()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
import argparse,json,resource,shutil,subprocess,sys,traceback
from fractions import Fraction as F
import numpy as np
from evidence_io import save,save_bytes,save_arrays,sha,read,canonical,load_worlds,LAWS
from original import load_context
from tensor_io import from_safetensors,physical_template
from environment_profile import collect
from reach_constraints import counterexamples,compile_choices,actual_margin
from replay import migration,replay_candidate
from verify_endpoint import head,freeze,compiler_diagnostic
from evaluate_a3_after_bp import finalize_bp,evaluate_fixed_a3

ROOT=Path(__file__).resolve().parents[1]
DM=F(1,2**15)

def check_inputs(p):
    raw=(ROOT/'INPUT_MANIFEST.json').read_bytes()
    if sha(raw)!=p['input_manifest_sha256']:raise ValueError('input manifest identity')
    for row in json.loads(raw)['files']:
        rel=Path(row['path']);path=ROOT/rel
        if rel.is_absolute() or '..' in rel.parts or not path.resolve().is_relative_to(ROOT):raise ValueError('input path escape')
        b=path.read_bytes()
        if (len(b),sha(b))!=(row['bytes'],row['sha256']):raise ValueError('input bytes changed '+str(rel))
    for rel,pin in p['source_pins'].items():
        if sha((ROOT/rel).read_bytes())!=pin:raise ValueError('source changed '+rel)
    for rel,pin in p['declaration_pins'].items():
        if sha((ROOT/rel).read_bytes())!=pin:raise ValueError('declaration changed '+rel)

def prepare_round(d,payload,carrier):
    x=d/'train_inputs';x.mkdir(exist_ok=False)
    save_arrays(x/'R_HEAD.npz',head=head(carrier).reshape(4,49))
    save_arrays(x/'REPRESENTATIONS.npz',hidden49=payload['hidden'],masks=payload['masks'])
    save(x/'GROUPS.json',{'choices':payload['choices'],'comparison_constraints':payload['comparison_constraints']})
    files=[]
    for name in ('R_HEAD.npz','REPRESENTATIONS.npz','GROUPS.json'):
        b=(x/name).read_bytes();files.append({'path':name,'bytes':len(b),'sha256':sha(b)})
    pin=save(d/'TRAIN_INPUT_MANIFEST.json',{'files':files,'semantic_inputs_only':True,
        'old_QP_coefficients_or_multipliers':False,'A3_weights':False,'new_challenge':False})
    return pin['sha256']

def train_once(d,p,cost,budget,manifest,expected):
    if cost['training_process_attempts']>=p['limits']['candidates_per_arm']:raise ValueError('fixed training process cap')
    cost['training_process_attempts']+=1
    start=time.monotonic();timed_out=False
    with (d/'TRAINER.stdout').open('xb') as a,(d/'TRAINER.stderr').open('xb') as b:
        proc=subprocess.Popen([sys.executable,str(ROOT/'source/train_autograd.py'),'--protocol-sha256',expected,
            '--directory',str(d),'--manifest-sha256',manifest],stdout=a,stderr=b)
        try:rc=proc.wait(timeout=p['limits']['trainer_wall_seconds'])
        except subprocess.TimeoutExpired:
            timed_out=True;proc.kill();rc=proc.wait()
    report=None;endpoint=None;unknown=False
    if (d/'train/RESULT.json').exists():
        report=read(d/'train/RESULT.json');observed=report.get('cost',{})
        for key in ('training_backward_calls','completed_optimizer_steps','training_head_forward_calls',
                    'probe_autograd_backward_calls','probe_head_forward_calls','probe_numpy_forward_calls'):
            cost[key]=cost.get(key,0)+int(observed.get(key,0))
        if report['status']=='completed' and rc==0 and not timed_out:
            frozen=read(d/'train/CANDIDATE_HEAD_FREEZE.json');raw=(d/'train/CANDIDATE_HEAD_FROZEN.npz').read_bytes()
            if frozen['endpoint_step']!=2048 or (len(raw),sha(raw))!=(frozen['bytes'],frozen['sha256']):raise ValueError('fixed BP endpoint identity')
            with np.load(d/'train/CANDIDATE_HEAD_FROZEN.npz',allow_pickle=False) as n:
                if set(n.files)!={'theta'}:raise ValueError('fixed endpoint array schema')
                endpoint=n['theta'].copy()
            if endpoint.shape!=(4,49) or endpoint.dtype!=np.float64 or not np.isfinite(endpoint).all():raise ValueError('finite F64 raw endpoint')
    else:
        unknown=True;cost['training_cost_exactly_known']=False
    trace_last=None
    if (d/'train/TRACE.jsonl').exists():
        lines=(d/'train/TRACE.jsonl').read_bytes().splitlines()
        for line in reversed(lines):
            try:trace_last=json.loads(line);break
            except (ValueError,UnicodeDecodeError):pass
    receipt={'returncode':rc,'timeout':timed_out,'wall_seconds':time.monotonic()-start,'trainer_report':report,
        'cost_unknown_without_terminal_trainer_report':unknown,'last_complete_trace_as_lower_bound_only':trace_last,
        'endpoint_available':endpoint is not None,'incomplete_endpoint_quality':'unknown; no raw candidate selected'}
    save(d/'TRAINER_RECEIPT.json',receipt);budget();return endpoint,receipt

def parent_fallback(out):
    raw=(ROOT/'inputs/models/parent.safetensors').read_bytes();pin=save_bytes(out/'PARENT_FALLBACK.safetensors',raw)
    return {**pin,'complete_tensors':4,'words':4324,'byte_exact_parent':True,'preserves_parent_only':True,
        'new_max_parent_robust_root_gate_pass':False,'native_restore_executed':False,
        'operation':'research artifact selection; production never mutated'}

def run_arm(worlds,H,Actor,carrier,p,out,cost,budget,expected):
    selected=set();previous={};attempts=[];accepted=None;stop=None;arm='root_selected'
    current={w['key']:w['actions']['robust_f32'] for w in worlds};ce=counterexamples(worlds,current,arm,cost)
    for k in range(1,p['limits']['candidates_per_arm']+1):
        budget();d=out/('candidate_'+str(k).zfill(2));d.mkdir(exist_ok=False)
        save(d/'PRECEDING_CANDIDATE_REACH.private.json.gz',ce)
        new={r['global_state'] for r in ce['counterexamples']}-selected;selected|=new
        if not new:
            stop={'status':'no_new_counterexample','scope':'no extra training or alternative candidate selection'};save(d/'STOP.json',stop);break
        payload,pre=compile_choices(worlds,H,selected,arm,cost,p['limits'],previous)
        save(d/'CONSTRAINT_COMPILATION.json',pre)
        if payload is None:stop=pre;break
        save(d/'STATE_CONSTRAINTS.private.json.gz',{key:value for key,value in payload.items() if key not in ('hidden','masks')})
        manifest=prepare_round(d,payload,carrier);theta,trainer=train_once(d,p,cost,budget,manifest,expected)
        attempt={'round':k,'source_candidate':'initial robust R' if k==1 else 'preceding raw BP candidate',
            'each_training_initialization':'initial robust R','new_states':len(new),'accumulated_states':len(selected),
            'constraints':pre,'trainer':trainer,'raw_endpoint_retained':(d/'train/CANDIDATE_HEAD_FROZEN.npz').exists(),
            'root_quality_evaluated':False}
        attempts.append(attempt)
        if theta is None:
            stop={'status':'fixed_finite_2048_endpoint_unavailable','quality':'unknown'};save(d/'ATTEMPT.json',attempt);break
        model,frozen,continuous,rounded=freeze(d,carrier,theta,payload,cost)
        attempt.update({'candidate_freeze':frozen,'continuous_region':continuous,'rounded_region':rounded})
        attempt['inner_compiler_diagnostic']=compiler_diagnostic(d,carrier,theta,model,payload,cost)
        budget();r=d/'replay';r.mkdir(exist_ok=False)
        current,world_q,quality=replay_candidate(worlds,Actor,model,r,cost,p['limits'],budget)
        margin=actual_margin(world_q,worlds,payload,DM,cost);save(d/'ACTUAL_MARGIN.json',margin)
        ce=counterexamples(worlds,current,arm,cost);save(d/'CANDIDATE_OWN_REACH.private.json.gz',ce)
        edit=bool(rounded['pass'] and margin['pass']);passed=bool(edit and quality['all_161_by_2_root_floors_pass'])
        attempt.update({'root_quality_evaluated':True,'root_floor_pass':quality['all_161_by_2_root_floors_pass'],
            'strata':quality['strata'],'actual_margin':margin,'actual_nonlinear_edit_gate_pass':edit,'common_gate_pass':passed,
            'own_reach_negative_advantages':ce['negative_on_actual_law_reach'],
            'candidate_original_Actor_calls':71433,'candidate_value_passes':322,'candidate_value_updates':142866,
            'quality_not_replaced_by_geometry_or_compiler_diagnostic':True})
        save(d/'ATTEMPT.json',attempt)
        if not edit:
            stop={'status':'actual_nonlinear_edit_gate_failed','root_quality_reported_independently':True};break
        if passed:
            accepted={'round':k,'candidate_sha256':frozen['sha256'],'path':str((d/frozen['path']).relative_to(out)),
                'scope':'first passing exposed-design fixed BP endpoint; no generalization or deployment admission'}
            stop={'status':'first_common_gate_pass'};break
        if not ce['counterexamples']:raise ValueError('exact root failure contradicts sufficient own-reach theorem')
        previous=payload['witness_map']
    if stop is None:stop={'status':'fixed_candidate_budget_exhausted'}
    fallback=parent_fallback(out) if accepted is None else None
    result={'arm':arm,'attempts':attempts,'stop':stop,'accepted':accepted,'fallback':fallback,'alpha':0}
    save(out/'ARM_RESULT.json',result);return result

def main(expected):
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('protocol SHA')
    p=json.loads(raw);out=ROOT/'output'
    if str(ROOT)!=p['execution_root'] or str(Path(sys.executable).absolute())!=p['python_executable'] or p['new_alpha']!=0 or p['arms']!=['root_selected']:raise ValueError('immutable execution identity')
    launch=read(ROOT/'LAUNCH_INTENT.json')
    if launch['protocol_sha256']!=expected or launch['supervisor_pid']!=os.getppid():raise ValueError('supervisor identity')
    check_inputs(p);profile=collect(False)
    if profile!=read(ROOT/'NUMERIC_PROFILE_FROZEN.json')['actor']:raise ValueError('frozen Actor numerical profile')
    if shutil.disk_usage(ROOT).free<p['limits']['minimum_free_bytes']:raise ValueError('initial disk reserve')
    save(ROOT/'SCIENTIFIC_CLAIM.json',{'protocol_sha256':expected,'request_id':p['request_id'],
        'one_invocation_per_original_directory':True,'explicit_new_worlds':0,'explicit_entropy':0,
        'cross_host_replay_requires_external_request_owner':True})
    out.mkdir(exist_ok=False);ledger=[]
    cost={'new_worlds':0,'new_entropy':0,'new_alpha':0,'solver_calls':0,'baseline_actor_calls':0,
        'candidate_actor_calls':0,'direct_representation_calls':0,'hidden_extractions':0,'candidate_F32_roundings':0,
        'training_process_attempts':0,'training_backward_calls':0,'completed_optimizer_steps':0,
        'training_head_forward_calls':0,'probe_autograd_backward_calls':0,'probe_head_forward_calls':0,
        'probe_numpy_forward_calls':0,'training_cost_exactly_known':True}
    last_disk=[0.];peak_own_bytes=[0]
    def budget():
        if time.monotonic()-BOOT>p['limits']['wall_seconds']:raise RuntimeError('wall cap')
        if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024>p['limits']['process_group_rss_bytes']:raise RuntimeError('own RSS cap')
        a3=cost.get('directA3_after_BP',{})
        if cost['baseline_actor_calls']+cost['candidate_actor_calls']+a3.get('candidate_actor_calls',0)>p['limits']['total_actor_calls']:raise RuntimeError('total Actor cap')
        if cost['training_backward_calls']>p['limits']['training_backward_calls']:raise RuntimeError('observed backward cap')
        if cost.get('fresh_value_passes',0)+a3.get('fresh_value_passes',0)>p['limits']['total_value_passes']:raise RuntimeError('total value pass cap')
        if cost.get('fresh_value_updates',0)+a3.get('fresh_value_updates',0)>p['limits']['total_value_updates']:raise RuntimeError('total value update cap')
        if time.monotonic()-last_disk[0]>2:
            used=sum(f.stat().st_size for f in ROOT.rglob('*') if f.is_file());peak_own_bytes[0]=max(peak_own_bytes[0],used)
            if used>p['limits']['own_directory_bytes']:raise RuntimeError('own directory byte cap')
            if shutil.disk_usage(ROOT).free<p['limits']['minimum_free_bytes']:raise RuntimeError('live disk reserve')
            last_disk[0]=time.monotonic()
    try:
        save(out/'NUMERIC_PROFILE_ACTUAL.json',profile);worlds=load_worlds(ROOT,cost,ledger);budget()
        scope=read(ROOT/'WORLD_SCOPE.json')['worlds']
        actual=[{'key':w['key'],'stratum':w['stratum'],'states':w['n'],'offset':w['offset'],
            'root':w['root'],'state_mask_law_identity':sha(canonical({key:w[key] for key in ('public','states','masks','root','raw_laws')}))} for w in worlds]
        if actual!=scope:raise ValueError('all 71433 states and full law identities')
        hpath=ROOT/'inputs/FIXED_HIDDEN49.private.npz';hraw=hpath.read_bytes()
        if sha(hraw)!=p['fixed_hidden49_sha256']:raise ValueError('original H49 pin')
        ledger.append({'path':str(hpath.relative_to(ROOT)),'bytes':len(hraw),'sha256':sha(hraw),'role':'driver-original-fixed-H49'})
        with np.load(hpath,allow_pickle=False) as n:
            if set(n.files)!={'hidden49'}:raise ValueError('fixed H49 schema')
            H=n['hidden49'].copy()
        template=read(ROOT/'inputs/parent_template.private.json.gz');models={}
        for name in ('parent','robust_f32'):
            path=ROOT/'inputs/models'/(name+'.safetensors');b=path.read_bytes()
            ledger.append({'path':str(path.relative_to(ROOT)),'bytes':len(b),'sha256':sha(b),'role':'driver-baseline-only'})
            models[name]=from_safetensors(template,path,p['model_sha256'][name])
        if canonical(physical_template(models['parent']))!=canonical(physical_template(models['robust_f32'])):raise ValueError('shared physical template')
        pins0=read(ROOT/'inputs/original_sources/ORIGINAL_SOURCE_PINS.json');pins={key:{q:v[q] for q in ('bytes','sha256')} for key,v in pins0.items()}
        _,Actor,*_=load_context(np,ROOT/'inputs/original_sources',pins,cost)
        migrated=migration(worlds,Actor,models,H,out,cost,p['limits'],budget);budget()
        if migrated['pass']:
            arm=run_arm(worlds,H,Actor,models['robust_f32'],p,out,cost,budget,expected)
        else:
            arm={'arm':'root_selected','attempts':[],'accepted':None,'stop':{'status':'migration_gate_failed'},
                'fallback':parent_fallback(out),'alpha':0}
            save(out/'ARM_RESULT.json',arm)
        finalization=finalize_bp(out,arm,cost)
        # No function capable of training or adding CE is called beyond this line.
        if migrated['pass']:
            comparator=evaluate_fixed_a3(ROOT,out,worlds,Actor,models['robust_f32'],p,cost,budget,ledger)
        else:
            comparator={'status':'skipped_migration_failed','A3_semantic_reads':0,'training_or_selection_effect':False}
            save(out/'DIRECT_A3_SKIPPED.json',comparator)
        if collect(False)!=profile:raise ValueError('Actor numerical profile changed')
        check_inputs(p)
        save(out/'READ_LEDGER.json',{'files':ledger,'transport_checksums_may_read_eval_only_bytes_before_finalization':True,
            'A3_semantic_decode_only_after_BP_finalization':True,'training_role_allowlist_is_not_an_OS_sandbox':True})
        result={'schema':'matched161-real-autograd-BP-v2','status':'completed','arm':arm,'migration_pass':migrated['pass'],
            'BP_finalization':finalization,'same_platform_fixed_directA3':comparator,'cost':cost,
            'protocol_sha256':expected,'wall_seconds':time.monotonic()-BOOT,'process_cpu_seconds':time.process_time(),
            'children_cpu_seconds':resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            'scientific_scope':'161 exposed design worlds; fixed robust F32 body and 196 head; original FP64 Actor; exact known finite laws; alpha0',
            'full_network_gradient_training':False,'same_platform_as_old_direct_source_run':False,
            'statistical_generalization_or_deployment':False,'all_input_and_source_pins_unchanged':True,
            'peak_sampled_own_directory_bytes':peak_own_bytes[0],
            'quality_geometry_and_inner_compiler_results_reported_separately':True,
            'finalized_BP_selection_unchanged_by_direct_A3_tail':True}
        save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'stop':arm['stop'],'accepted':arm['accepted'],
            'directA3_status':comparator['status'],'cost':cost,'wall_seconds':result['wall_seconds']},sort_keys=True),flush=True)
    except BaseException as e:
        if not (out/'READ_LEDGER.json').exists():save(out/'READ_LEDGER.json',{'files':ledger,'partial_after_failure':True})
        save(out/'FAILURE.json',{'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'cost':cost,
            'wall_seconds':time.monotonic()-BOOT,'no_retry_under_this_protocol':True})
        raise

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--protocol-sha256',required=True);x=a.parse_args();main(x.protocol_sha256)
