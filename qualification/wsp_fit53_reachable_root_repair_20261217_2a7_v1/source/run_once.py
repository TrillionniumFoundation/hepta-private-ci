"""One finite two-arm experiment on exposed data; no draw, BP or live mutation."""
from pathlib import Path
import os,time
BOOT=time.monotonic()
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS','VECLIB_MAXIMUM_THREADS','BLIS_NUM_THREADS'):os.environ[k]='1'
import argparse,copy,json,resource,shutil,subprocess,sys,traceback
from fractions import Fraction as F
import numpy as np
from evidence_io import save,save_bytes,sha,read,canonical,load_worlds,LAWS,exact
from original import load_context
from tensor_io import from_safetensors,physical_template,encode_f32,active_profile
from joint_curvature_compiler import head,compile_problem,save_problem,exact_check,frac
from reach_constraints import counterexamples,compile_choices,actual_margin
from replay import baseline_hidden,replay_candidate

ROOT=Path(__file__).resolve().parents[1]
SM=F(1,2**14);DM=F(1,2**15);EPS=F(1,2**22)

def check_inputs(protocol):
    raw=(ROOT/'INPUT_MANIFEST.json').read_bytes()
    if sha(raw)!=protocol['input_manifest_sha256']:raise ValueError('input manifest pin')
    for row in json.loads(raw)['files']:
        p=Path(row['path'])
        if p.is_absolute() or '..' in p.parts:raise ValueError('relative input required')
        b=(ROOT/p).read_bytes()
        if (len(b),sha(b))!=(row['bytes'],row['sha256']):raise ValueError('input bytes changed: '+str(p))
    for p,s in protocol['source_pins'].items():
        if sha((ROOT/p).read_bytes())!=s:raise ValueError('execution source pin: '+p)
    for name,key in [('WORLD_SCOPE.json','world_scope_sha256'),('CONTROL_QUALIFICATION.json','control_qualification_sha256'),
                     ('ROOT_REPAIR_PROOF_ZH.md','proof_sha256'),('DESIGN_REVIEW_ZH.md','design_sha256'),
                     ('RESOURCE_DECISION.json','resource_decision_sha256')]:
        if sha((ROOT/name).read_bytes())!=protocol[key]:raise ValueError('bound declaration changed: '+name)

def solve_once(out,protocol,cost):
    cost['solver_calls']+=1
    if cost['solver_calls']>protocol['limits']['solver_calls']:raise ValueError('solver cap')
    with (out/'SOLVER.stdout').open('xb') as a,(out/'SOLVER.stderr').open('xb') as b:
        p=subprocess.Popen([sys.executable,str(ROOT/'source/solver_worker.py'),'--directory',str(out),
            '--profile',str(ROOT/'NUMERIC_PROFILE_FROZEN.json')],stdout=a,stderr=b)
        try:rc=p.wait(timeout=protocol['limits']['solver_wall_seconds'])
        except subprocess.TimeoutExpired:
            p.kill();p.wait();return None,{'status':'solver_timeout','quality':'unknown; no candidate Actor evaluation'}
    if rc:return None,{'status':'solver_process_failed','returncode':rc,'quality':'unknown'}
    report=read(out/'SOLVER_RESULT.json')
    with np.load(out/'SOLVER_OUTPUT.npz',allow_pickle=False) as f:n={k:f[k].copy() for k in f.files}
    if n['theta'].shape!=(196,) or not np.isfinite(n['theta']).all():return None,{'status':'solver_nonfinite','solver':report,'quality':'unknown'}
    return n,report

def freeze_f32(out,problem,numeric,carrier,cost):
    continuous=copy.deepcopy(carrier);matrix=numeric['theta'].reshape(4,49)
    continuous['network']['w2']=matrix[:,:48].tolist();continuous['network']['b2']=matrix[:,48].tolist()
    raw,mapping=encode_f32(continuous);cost['candidate_F32_roundings']+=1
    pin=save_bytes(out/'CANDIDATE_FROZEN.safetensors',raw)
    model=from_safetensors(carrier,out/'CANDIDATE_FROZEN.safetensors',pin['sha256'])
    theta=head(model);errors=[abs(frac(a)-frac(b)) for a,b in zip(theta,numeric['theta'])]
    bounds={'maximum_actual_word_error':str(max(errors)),'maximum_allowed_word_error':str(EPS),
        'pair_score_error_bound':str(98*EPS),'ideal_margin_after_bound':str(SM-98*EPS),
        'required_actual_margin':str(DM),'storage_F32_arithmetic_original_F64':True,
        'pass':max(errors)<=EPS and np.max(np.abs(numeric['theta']))<8 and SM-98*EPS>=DM}
    rounded=dict(problem);rounded['rows']=[{**r,'margin':str(DM),'k_exact':str(F(r['k_exact'])+SM-DM)} for r in problem['rows']]
    rounded['k']=problem['k']+float(SM-DM)
    certificate=exact_check(rounded,theta)
    save(out/'ROUNDING_BOUND.json',bounds);save(out/'ROUNDED_PRIMAL_EXACT.json',certificate)
    for key in ('w1','b1'):
        if np.asarray(model['network'][key],np.float64).tobytes()!=np.asarray(carrier['network'][key],np.float64).tobytes():raise ValueError('fixed robust body changed')
    if canonical(physical_template(model))!=canonical(physical_template(carrier)):raise ValueError('nonnetwork template changed')
    frozen={**pin,'path':'CANDIDATE_FROZEN.safetensors','tensors':4,'words':4324,'mapping':mapping,
        'physical_template_sha256':sha(canonical(physical_template(model))),
        'head_update_squared_norm_from_initial_robust':str(sum(((frac(a)-frac(b))**2 for a,b in zip(theta,head(carrier))),F(0))),
        'candidate_Actor_calls_before_this_freeze':0,'total_previous_candidate_Actor_calls':cost['candidate_actor_calls']}
    save(out/'CANDIDATE_FREEZE.json',frozen)
    return model,frozen,bounds,certificate

def run_arm(arm,worlds,H,Actor,carrier,protocol,out,cost,budget):
    directory=out/arm;directory.mkdir();selected=set();previous={};attempts=[]
    current={w['key']:w['actions']['robust_f32'] for w in worlds}
    ce=counterexamples(worlds,current,arm,cost);accepted=None;stop=None
    for k in range(1,protocol['limits']['candidates_per_arm']+1):
        budget();d=directory/('candidate_'+str(k).zfill(2));d.mkdir()
        save(d/'PRECEDING_CANDIDATE_REACH.private.json.gz',ce)
        new={r['global_state'] for r in ce['counterexamples']}-selected;selected|=new
        if not new:
            stop={'status':'no_new_counterexample_invariant','quality':'previous root floor failed; no solver invoked'};save(d/'STOP.json',stop);break
        payload,pre=compile_choices(worlds,H,selected,arm,cost,protocol['limits'],previous)
        save(d/'CONSTRAINT_COMPILATION.json',pre)
        if payload is None:stop=pre;break
        save(d/'STATE_CONSTRAINTS.private.json.gz',{k:v for k,v in payload.items() if k not in ('hidden','masks')})
        center=head(carrier);problem=compile_problem(payload['hidden'],payload['masks'],payload['choices'],center,center,
            expected_states=len(payload['ids']),expected_groups=len(payload['choices']))
        save_problem(d,problem)
        if len(problem['rows'])!=payload['comparison_constraints']:raise ValueError('compiler constraint identity')
        numeric,solver=solve_once(d,protocol,cost);budget()
        attempt={'round':k,'source_candidate':'initial robust' if k==1 else 'preceding raw candidate',
            'new_states':len(new),'accumulated_states':len(selected),'constraints':pre,'solver':solver,
            'raw_endpoint_retained':(d/'SOLVER_OUTPUT.npz').exists(),'root_quality_evaluated':False}
        attempts.append(attempt)
        if numeric is None:stop={'status':'solver_endpoint_unavailable'};save(d/'ATTEMPT.json',attempt);break
        check=exact_check(problem,numeric['theta'],numeric['multipliers'],512);save(d/'CONTINUOUS_PRIMAL_DUAL_EXACT.json',check)
        attempt['continuous_primal_pass']=check['primal_pass'];attempt['dual_gap_is_diagnostic_not_quality_gate']=True
        if not solver['success'] or not check['primal_pass']:
            stop={'status':'continuous_certificate_or_solver_failed','root_quality':'unknown'};save(d/'ATTEMPT.json',attempt);break
        model,frozen,bounds,rounded=freeze_f32(d,problem,numeric,carrier,cost);attempt['candidate_freeze']=frozen
        attempt['rounded_edit_certificate_pass']=bool(bounds['pass'] and rounded['primal_pass'])
        if not attempt['rounded_edit_certificate_pass']:
            stop={'status':'rounded_edit_certificate_failed','root_quality':'unknown'};save(d/'ATTEMPT.json',attempt);break
        replay=d/'replay';replay.mkdir()
        current,world_q,quality=replay_candidate(worlds,Actor,model,replay,cost,protocol['limits'],budget)
        margin=actual_margin(world_q,worlds,payload,DM,cost);save(d/'ACTUAL_MARGIN.json',margin)
        ce=counterexamples(worlds,current,arm,cost);save(d/'CANDIDATE_OWN_REACH.private.json.gz',ce)
        attempt.update({'root_quality_evaluated':True,'root_floor_pass':quality['all_161_by_2_root_floors_pass'],
            'strata':quality['strata'],'actual_margin':margin,'own_reach_negative_advantages':ce['negative_on_actual_law_reach'],
            'candidate_original_Actor_calls':71433,'candidate_value_passes':322,'candidate_value_updates':142866})
        save(d/'ATTEMPT.json',attempt)
        if not margin['pass']:stop={'status':'actual_F32_Actor_margin_failed','root_gate_independently_reported':True};break
        if attempt['root_floor_pass']:
            accepted={'round':k,'candidate_sha256':frozen['sha256'],'path':str((d/frozen['path']).relative_to(out)),
                'scope':'first passing exposed-design root candidate; no generalization or deployment admission'}
            stop={'status':'first_root_floor_pass'};break
        if not ce['counterexamples']:raise ValueError('exact root failure contradicts sufficient own-reach theorem')
        previous=payload['witness_map']
    if stop is None:stop={'status':'fixed_candidate_budget_exhausted'}
    fallback=None
    if accepted is None:
        raw=(ROOT/'inputs/models/parent.safetensors').read_bytes();pin=save_bytes(directory/'PARENT_FALLBACK.safetensors',raw)
        fallback={**pin,'complete_tensors':4,'words':4324,'byte_exact_parent':True,'preserves_parent_only':True,
            'new_root_floor_pass':False,'native_restore_executed':False,'operation':'research artifact selection; production never mutated'}
    result={'arm':arm,'attempts':attempts,'stop':stop,'accepted':accepted,'fallback':fallback,'alpha':0}
    save(directory/'ARM_RESULT.json',result);return result

def main(expected):
    raw=(ROOT/'PROTOCOL_FROZEN.json').read_bytes()
    if sha(raw)!=expected:raise ValueError('protocol SHA')
    p=json.loads(raw);out=ROOT/'output'
    if str(ROOT)!=p['fixed_root'] or p['new_alpha']!=0 or p['arms']!=['root_selected','saved_gate']:raise ValueError('immutable protocol')
    launch=read(ROOT/'LAUNCH_INTENT.json')
    if launch['protocol_sha256']!=expected or launch['supervisor_pid']!=os.getppid():raise ValueError('original supervisor identity')
    check_inputs(p)
    profile=active_profile()
    if sha((ROOT/'NUMERIC_PROFILE_FROZEN.json').read_bytes())!=p['numeric_profile_sha256'] or profile!=read(ROOT/'NUMERIC_PROFILE_FROZEN.json'):raise ValueError('numerical profile')
    if shutil.disk_usage(ROOT).free<p['limits']['minimum_free_bytes']:raise ValueError('initial disk reserve')
    save(ROOT/'SCIENTIFIC_CLAIM.json',{'protocol_sha256':expected,'request_id':p['request_id'],
        'one_invocation_per_original_directory':True,'cross_host_replay_requires_external_request_owner':True})
    out.mkdir(exist_ok=False)
    cost={'new_worlds':0,'new_entropy':0,'new_alpha':0,'neural_backprop_calls':0,'solver_calls':0,
        'baseline_actor_calls':0,'candidate_actor_calls':0,'direct_representation_calls':0,
        'hidden_extractions':0,'candidate_F32_roundings':0}
    last_disk=[0.];peak_own_bytes=[0]
    def budget():
        if time.monotonic()-BOOT>p['limits']['wall_seconds']:raise RuntimeError('wall cap')
        if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024>p['limits']['process_group_rss_bytes']:raise RuntimeError('RSS cap')
        if cost['baseline_actor_calls']+cost['candidate_actor_calls']>p['limits']['total_actor_calls']:raise RuntimeError('total Actor cap')
        if time.monotonic()-last_disk[0]>2:
            used=sum(f.stat().st_size for f in ROOT.rglob('*') if f.is_file());peak_own_bytes[0]=max(peak_own_bytes[0],used)
            if used>p['limits']['own_directory_bytes']:raise RuntimeError('own directory byte cap')
            if shutil.disk_usage(ROOT).free<p['limits']['minimum_free_bytes']:raise RuntimeError('live disk reserve')
            last_disk[0]=time.monotonic()
    try:
        save(out/'NUMERIC_PROFILE_ACTUAL.json',profile)
        worlds=load_worlds(ROOT,cost);budget()
        scope=read(ROOT/'WORLD_SCOPE.json')['worlds']
        actual=[{'key':w['key'],'stratum':w['stratum'],'states':w['n'],'offset':w['offset'],
            'root':w['root'],'state_mask_law_identity':sha(canonical({k:w[k] for k in ('public','states','masks','root','raw_laws')}))} for w in worlds]
        if actual!=scope:raise ValueError('all71433 frozen states or law identities changed')
        template=read(ROOT/'inputs/parent_template.private.json.gz');models={}
        for name in ('parent','robust_f32'):
            pin=p['model_sha256'][name];models[name]=from_safetensors(template,ROOT/'inputs/models'/(name+'.safetensors'),pin)
        if canonical(physical_template(models['parent']))!=canonical(physical_template(models['robust_f32'])):raise ValueError('shared physical template')
        pins0=read(ROOT/'inputs/original_sources/ORIGINAL_SOURCE_PINS.json');pins={k:{q:v[q] for q in ('bytes','sha256')} for k,v in pins0.items()}
        _,Actor,*_=load_context(np,ROOT/'inputs/original_sources',pins,cost)
        H=baseline_hidden(worlds,Actor,models['robust_f32'],out,cost,budget)
        arms=[]
        for arm in p['arms']:
            arms.append(run_arm(arm,worlds,H,Actor,models['robust_f32'],p,out,cost,budget));budget()
        if active_profile()!=profile:raise ValueError('numeric profile changed during execution')
        check_inputs(p)
        result={'schema':'candidate-owned-reachability-root-repair-v1','status':'completed','arms':arms,'cost':cost,
            'protocol_sha256':expected,'wall_seconds':time.monotonic()-BOOT,'process_cpu_seconds':time.process_time(),
            'children_cpu_seconds':resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime+resource.getrusage(resource.RUSAGE_CHILDREN).ru_stime,
            'scientific_scope':'161 exposed design worlds; stored F32 complete tensors; original FP64 Actor; exact finite-model known laws; alpha0',
            'all_input_and_source_pins_unchanged':True,'statistical_generalization_or_deployment':False,
            'peak_sampled_own_directory_bytes':peak_own_bytes[0],
            'quality_unknown_for_unreplayed_certificate_failures':True,'full_state_changes_reported_separately_from_root_gate':True}
        save(out/'RESULT.json',result)
        print(json.dumps({'status':result['status'],'arms':[{'arm':a['arm'],'stop':a['stop'],'accepted':a['accepted']} for a in arms],
            'cost':cost,'wall_seconds':result['wall_seconds']},sort_keys=True),flush=True)
    except BaseException as e:
        save(out/'FAILURE.json',{'type':type(e).__name__,'message':str(e),'traceback':traceback.format_exc(),'cost':cost,
            'wall_seconds':time.monotonic()-BOOT,'no_retry_under_this_protocol':True})
        raise

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--protocol-sha256',required=True);args=a.parse_args();main(args.protocol_sha256)
