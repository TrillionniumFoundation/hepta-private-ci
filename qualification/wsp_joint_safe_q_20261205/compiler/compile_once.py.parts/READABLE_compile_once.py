# Reading copy only; never executed. Reconstruct the frozen original using PACKAGING.json.
"""Prospective single TRAIN64 safe-action LP; requires an explicit final PLAN.

This file is prepared but not executed on retained data until the input/source
seal and predecessor charge audit are complete. Native evaluation is separate.
"""
from array import array
from collections import Counter
from datetime import datetime, timezone
from fractions import Fraction as Q
import copy
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import shutil
import io
import struct
import sys
import time
import traceback

import independent_graph as graph
import safe_algebra as safe
import joint_ndu as joint

HERE = Path(__file__).resolve().parent
FEATURE = Path('/home/qian-qi/.local/state/wsp-train64-features-20261204-v3')
MODEL_SHA = '608e4f54ebf89d85f9778a26034144c6c7cc3f5f8e0b988cbcd9a5ac57dcb937'
REFERENCE_SHA = '776d8403bf00e8ed36c9b9d64a4826818e8f37c455b6f364b40ecdc87edcb6b7'
FEATURE_IMPLEMENTATION = '052673d78d67935a838974e5716b99763188de4f244746ad9a9d17fa4d2ebeb1'
EXTRACTION_SHA = '0cd5ee7a7988fd7426732e3ef8a939ef8f9495b3921d14198a7386776a10bbb5'
NDU_ROOT = Path('/home/qian-qi/work/wsp-safe79-train64-ndu-20261205-v1')
NDU_RESULT_SHA = 'a08557127b4fac0558bf01df70d2c4232f2c848cbe2bc0a22be98ee4b5ebd935'
NDU_PLAN_SHA = '87f6cbcd548195c86bcd6c8ab62ee7736ee9e3ae57b83aefdc96c54110e3a7a0'
NDU_IMPLEMENTATION = '6fcf62b29e6d1e45a95af1aa83b261af86c12f76e78d83b472de6e06e14d6a6d'
PRIOR_CANDIDATE_SHA = '325a1392ac45edc45319a6640c38d3257ecba695388550850fb529d6a618d747'
OUTPUT_CAP = 128*1024**2
FINAL_RESERVE = 16*1024**2
PINS = {}
COUNTS = Counter()


def check(condition, name):
    if not condition:
        raise AssertionError(name)
    COUNTS[name] += 1


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path):
    key = str(path)
    check(key in PINS, 'declared_input')
    raw = Path(key).read_bytes()
    pin = PINS[key]
    check(len(raw) == pin['bytes'] and sha(raw) == pin['sha256'], 'input_identity')
    return raw


def pin(path):
    raw = path.read_bytes()
    return {'path':str(path),'bytes':len(raw),'sha256':sha(raw)}


def output_bytes():
    return sum(p.stat().st_size for p in (HERE/'output').iterdir() if p.is_file())


def save_bytes(path, raw, final=False):
    maximum = OUTPUT_CAP if final else OUTPUT_CAP-FINAL_RESERVE
    check(output_bytes()+len(raw) <= maximum,'reserved_evidence_cap')
    check(shutil.disk_usage(HERE).free >= len(raw)+64*1024**2,'filesystem_final_headroom')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path)


def save(path, value, compressed=False, final=False):
    raw = (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
    if compressed:
        raw = gzip.compress(raw,compresslevel=4,mtime=0)
    return save_bytes(path,raw,final)


def network_words(model):
    n = model['network']
    check(len(n['w1']) == 48 and all(len(r) == 85 for r in n['w1']) and len(n['b1']) == 48,'encoder_shapes')
    check(len(n['w2']) == 4 and all(len(r) == 48 for r in n['w2']) and len(n['b2']) == 4,'head_shapes')
    values = [x for row in n['w1'] for x in row]+n['b1']+[x for row in n['w2'] for x in row]+n['b2']
    check(len(values) == 4324 and all(math.isfinite(x) and abs(x) <= 1e6 for x in values),'admitted_words')
    return [struct.pack('<d',x) for x in values]


def exact_head(model):
    return tuple(tuple(Q.from_float(x) for x in model['network']['w2'][a]+[model['network']['b2'][a]]) for a in range(3))


def baseline_values(nodes):
    values = [None]*len(nodes)
    for i in sorted(range(len(nodes)),key=lambda j:(nodes[j]['state']['tick'],j),reverse=True):
        node = nodes[i]
        check(node['legal'][node['baseline']],'legal_baseline')
        values[i] = graph.action_values(node,values)[node['baseline']]
    return values


def main():
    started = time.perf_counter()
    os.umask(0o077)
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
    resource.setrlimit(resource.RLIMIT_AS,(2*1024**3,)*2)
    resource.setrlimit(resource.RLIMIT_CPU,(360,380))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
        os.environ[key] = '1'
    def expired(signum, frame):
        raise TimeoutError('fixed joint-safe compiler budget')
    signal.signal(signal.SIGALRM,expired)
    signal.signal(signal.SIGXCPU,expired)
    signal.setitimer(signal.ITIMER_REAL,420)
    plan_raw = (HERE/'PLAN.json').read_bytes()
    check(len(sys.argv)==2 and sha(plan_raw)==sys.argv[1],'explicit_execution_plan_pin')
    plan = json.loads(plan_raw)
    deadline = time.monotonic()+400
    check(plan['status'] == 'SEALED_BEFORE_SAFE_ENUMERATION','prospective_plan')
    check(plan['prerequisite_ndu_readback_status'] == 'PASS','prior_ndu_readback_complete')
    check(shutil.disk_usage(HERE).free>=256*1024**2,'initial_disk_headroom')
    PINS.update({p['path']:p for p in plan['inputs']+plan['sources']})
    check(len(PINS) == len(plan['inputs'])+len(plan['sources']),'unique_pins')
    out = HERE/'output'
    out.mkdir(mode=0o700,exist_ok=False)
    save(out/'COMPILE_STARTED.json',{'plan_sha256':sha(plan_raw),'utc':datetime.now(timezone.utc).isoformat()})
    report = {'schema':'hepta.train64.joint-linear-ndu-safe-action-q-compiler.v1','status':'RUNNING',
              'plan_sha256':sha(plan_raw),'started_utc':datetime.now(timezone.utc).isoformat(),
              'new_model_calls':0,'new_draws':0,'optimizer_calls':0,'fresh64_accessed':False,'blind256_accessed':False,
              'finite_training_reference_only':True,'eligible_for_native':False,'native_qualified':False,'worlds':[]}
    try:
        for path in PINS:
            read(path)
        ndu_result_raw = read(NDU_ROOT/'output/RESULT.json')
        ndu_plan_raw = read(NDU_ROOT/'PLAN.json')
        check(sha(ndu_result_raw)==NDU_RESULT_SHA and sha(ndu_plan_raw)==NDU_PLAN_SHA,'prior_ndu_pinned_evidence')
        ndu_result = json.loads(ndu_result_raw)
        ndu_plan = json.loads(ndu_plan_raw)
        check(ndu_result['status']=='PASS' and ndu_result['inputs_and_compiled_sources_unchanged'] and
              ndu_result['native_invocations']==32 and ndu_result['aggregate']['augmented_states']==199931,
              'complete_prior_ndu_qualification_not_candidate_acceptance')
        check(ndu_plan['candidate_sha256']==PRIOR_CANDIDATE_SHA and
              ndu_plan['implementation_sha256']==ndu_result['implementation_sha256']==NDU_IMPLEMENTATION,
              'prior_ndu_source_and_candidate_identity')
        check(len(ndu_plan['cases'])==32,'complete_prior_ndu_cases')
        model_raw = read(FEATURE/'artifacts/TRAINED_MODEL.json')
        check(sha(model_raw) == MODEL_SHA,'true_trained_model')
        check(sha(read(FEATURE/'artifacts/ENVIRONMENT_REFERENCE.json')) == REFERENCE_SHA,'fixed_environment')
        extraction_raw = read(FEATURE/'extraction/RESULT.json')
        check(sha(extraction_raw) == EXTRACTION_SHA,'feature_result_identity')
        extraction = json.loads(extraction_raw)
        check(extraction['status']=='PASS' and extraction['worlds']==64 and extraction['rows']==29215 and len(extraction['calls'])==32,'complete_features')
        feature_freeze_raw = read(FEATURE/'extraction/EXECUTION_FREEZE.json')
        feature_freeze = json.loads(feature_freeze_raw)
        check(extraction['freeze']['sha256'] == sha(feature_freeze_raw) and
              feature_freeze['source_identity']['implementation_sha256'] == FEATURE_IMPLEMENTATION,
              'actual_postformat_feature_source_freeze')
        model = json.loads(model_raw)
        original_words = network_words(model)
        theta = exact_head(model)
        check(max(abs(x) for row in theta for x in row) < 1,'actual_Q_parameter_bound')
        check(safe.DELTA == Q(1,2**20) and safe.EPSILON == Q(1,2**35),'fixed_margins')

        hidden_words = array('d')
        observed_scores = []
        affine_old = []
        state_locations = []
        descriptions = []
        constant_comparisons = []
        matrix_row = array('i')
        matrix_col = array('i')
        matrix_value = array('d')
        rhs_values = array('d')
        root_targets = []
        root_menus = []
        augmented_total = 0
        ndu_action_contexts = 0
        safe_world_files = []
        safe_count = 0
        unsafe_count = 0

        def hidden_at(sid):
            return tuple(Q.from_float(x) for x in hidden_words[48*sid:48*(sid+1)])

        def add_comparison(sid, winner, opponent, kind):
            value = safe.comparison(hidden_at(sid),affine_old[sid],observed_scores[sid],winner,opponent,2*safe.DELTA)
            description = {'state':sid,'winner':winner,'opponent':opponent,'kind':kind}
            if value is None:
                constant_comparisons.append(description)
                return
            coefficients, rhs = value
            row = len(descriptions)
            descriptions.append(description)
            for column, coefficient in sorted(coefficients.items()):
                word = float(coefficient)
                check(Q.from_float(word) == coefficient,'exact_matrix_F64_coefficient')
                matrix_row.append(row)
                matrix_col.append(column)
                matrix_value.append(word)
            rhs_values.append(safe.float_down(rhs))

        for call_index, call in enumerate(extraction['calls']):
            check(call['ordinals'] == [2*call_index,2*call_index+1],'TRAIN_order')
            request_raw = gzip.decompress(read(call['request']['path']))
            response_raw = gzip.decompress(read(call['response']['path']))
            check(sha(request_raw)==call['request_sha256'] and sha(response_raw)==call['response_sha256'],'actual_feature_messages')
            request = json.loads(request_raw)
            response = json.loads(response_raw)
            check(response['request_sha256'] == sha(request_raw),'feature_request_response')
            check(request['original_json'].encode() == model_raw and request['candidate_json'].encode() == model_raw,'actual_noop_feature_model')
            check(request['expected_implementation_sha256']==FEATURE_IMPLEMENTATION and response['source_identity']['implementation_sha256']==FEATURE_IMPLEMENTATION,'actual_feature_implementation')
            check(sha(request['environment_reference_json'].encode())==REFERENCE_SHA and response['environment_reference_sha256']==REFERENCE_SHA,'actual_feature_environment')
            check(len(request['worlds'])==len(response['worlds'])==2 and response['quality']['complete_requested_cohort_evaluated'],'complete_feature_pair')
            case = ndu_plan['cases'][call_index]
            prior = ndu_result['cases'][case['label']]
            check(case['ordinals']==prior['ordinals']==call['ordinals'],'prior_ndu_pair_ordinals')
            audit_raw = read(case['prior_response_path'])
            old_request_raw = read(case['prior_request_path'])
            check(sha(audit_raw)==prior['prior_response_sha256'] and
                  sha(old_request_raw)==prior['prior_request_sha256'],'prior_linear_messages')
            audit = json.loads(audit_raw)
            old_request = json.loads(old_request_raw)
            check(old_request['original_json'].encode()==model_raw and
                  sha(old_request['candidate_json'].encode())==PRIOR_CANDIDATE_SHA and
                  sha(old_request['environment_reference_json'].encode())==REFERENCE_SHA,
                  'prior_candidate_only_used_for_evidence_binding')
            check(audit['request_sha256']==sha(old_request_raw) and audit['original_sha256']==MODEL_SHA and
                  audit['candidate_sha256']==PRIOR_CANDIDATE_SHA and
                  audit['environment_reference_sha256']==REFERENCE_SHA,'prior_linear_audit_binding')
            ndu_response_raw = read(NDU_ROOT/'output'/f"{case['label']}.response.json")
            check(sha(ndu_response_raw)==prior['response_sha256'] and len(ndu_response_raw)==prior['response_bytes'],
                  'actual_prior_ndu_response_bytes')
            ndu_response = json.loads(ndu_response_raw)
            check(ndu_response['quality']==prior['quality'] and ndu_response['request_sha256']==prior['request_sha256'] and
                  ndu_response['original_sha256']==MODEL_SHA and ndu_response['candidate_sha256']==PRIOR_CANDIDATE_SHA and
                  ndu_response['environment_reference_sha256']==REFERENCE_SHA and
                  ndu_response['source_identity']['implementation_sha256']==NDU_IMPLEMENTATION,
                  'actual_prior_ndu_response_binding')
            check(len(audit['worlds'])==len(ndu_response['quality']['worlds'])==2 and
                  ndu_response['quality']['complete_requested_cohort_evaluated'],'complete_prior_ndu_pair')
            for position, world in enumerate(response['worlds']):
                ordinal = 2*call_index+position
                public_path = FEATURE/f'artifacts/TRAIN64_PUBLIC/train_fit53_{ordinal:04d}_PUBLIC.json'
                public_raw = read(public_path)
                check(request['worlds'][position]['public_json'].encode()==public_raw and sha(public_raw)==world['public_sha256'],'original_TRAIN_public_bytes')
                nodes = graph.graph(world['rows'])
                values = baseline_values(nodes)
                ndu_mask = joint.extract(audit['worlds'][position],ndu_response['quality']['worlds'][position],world,deadline)
                check(ndu_mask['native_states']==len(nodes),'joint_original_state_count')
                augmented_total += ndu_mask['augmented_states']
                ndu_action_contexts += ndu_mask['counts']['action_contexts']
                world_records = []
                start_sid = len(state_locations)
                for local_index, node in enumerate(nodes):
                    sid = len(state_locations)
                    state_locations.append([ordinal,local_index])
                    hidden_words.extend(float(x) for x in node['hidden'])
                    observed_scores.append(node['scores'])
                    affine_old.append(safe.exact_affine(node['hidden'],theta))
                    q_values = graph.action_values(node,values)
                    advantages = safe.advantage_bounds(node,q_values,values[local_index])
                    linear_choices = safe.safe_actions(node,advantages)
                    ndu_actions = ndu_mask['records'][local_index]['actions']
                    check(set(ndu_actions)=={str(a) for a in q_values},'complete_ndu_action_menu')
                    choices = tuple(a for a in linear_choices if ndu_actions[str(a)]['all_closed_costs_safe'])
                    check(node['baseline'] in choices,'original_action_joint_safe_identity')
                    unsafe = [a for a in q_values if a not in choices]
                    safe_count += len(choices)
                    unsafe_count += len(unsafe)
                    for action in unsafe:
                        add_comparison(sid,node['baseline'],action,'preservation')
                    world_records.append({'native_state_index':local_index,'global_state_index':sid,
                        'canonical_state_json_sha256':sha(json.dumps(node['state'],sort_keys=True,separators=(',',':')).encode()),
                        'baseline':node['baseline'],'legal':node['legal'],'safe_actions':list(choices),
                        'advantages':{str(a):list(map(str,band)) for a,band in advantages.items()},
                        'baseline_value':list(map(str,values[local_index])),
                        'linear_safe_actions':list(linear_choices),
                        'ndu_costs':ndu_mask['records'][local_index]['costs'],
                        'ndu_actions':ndu_actions})
                    if local_index == 0:
                        menu = []
                        for action in sorted(q_values):
                            lin = advantages[action]
                            ndu_values = tuple(Q(v) for v in ndu_actions[str(action)]['at_zero'])
                            reasons = []
                            if action==node['baseline']:reasons.append('OLD_ACTION_NO_STRICT_PROGRESS')
                            if action not in linear_choices:reasons.append('LINEAR_NOT_CERTIFIED_NONNEGATIVE')
                            if not ndu_actions[str(action)]['all_closed_costs_safe']:reasons.append('NDU_NOT_CERTIFIED_AT_ALL_CLOSED_COSTS')
                            if action not in safe.Q_ACTIONS and action!=node['terminal']:reasons.append('IMMUTABLE_TERMINAL_NOT_NATIVE_WINNER')
                            if lin[0]<=0:reasons.append('LINEAR_ROOT_NOT_STRICT_POSITIVE')
                            if ndu_values[0]<=0:reasons.append('NDU_C0_ROOT_NOT_STRICT_POSITIVE')
                            menu.append({'action':action,'linear_advantage':list(map(str,lin)),
                                         'ndu_advantage_at_c0':list(map(str,ndu_values)),
                                         'ndu_all_costs':ndu_actions[str(action)],
                                         'joint_score':str(min(lin[0],ndu_values[0])),
                                         'eligible':not reasons,'exclusion_reasons':reasons})
                            if not reasons:
                                root_targets.append({'ordinal':ordinal,'state':sid,'action':action,
                                    'advantage_lower':str(min(lin[0],ndu_values[0])),
                                    'linear_advantage_lower':str(lin[0]),'ndu_c0_advantage_lower':str(ndu_values[0]),
                                    'legal':node['legal']})
                        root_menus.append({'ordinal':ordinal,'state':sid,'baseline':node['baseline'],'actions':menu})
                safe_world_files.append(save(out/f'{ordinal:02d}.safe-actions.json.gz',
                    {'ordinal':ordinal,'public_sha256':world['public_sha256'],'environment_graph_sha256':world['environment_graph_sha256'],'states':world_records,'ndu_coverage':{k:v for k,v in ndu_mask.items() if k!='records'}},True))
                report['worlds'].append({'ordinal':ordinal,'states':len(nodes),'state_offset':start_sid,
                                         'baseline_root_value':list(map(str,values[0])),
                                         'ndu_original_root_value':ndu_mask['original_ndu_root_value'],
                                         'augmented_states':ndu_mask['augmented_states'],
                                         'ndu_action_advantage_table_sha256':ndu_mask['advantage_table_sha256']})
                print(json.dumps({'phase':'safe_enumeration','worlds':ordinal+1,'states':len(state_locations)}),flush=True)

        check(len(state_locations)==29215 and len(report['worlds'])==64 and augmented_total==199931,'full_joint_safe_enumeration')
        menus_pin = save(out/'ALL_ROOT_ACTION_MENUS.json',{'roots':root_menus,'target_selection':plan['target_selection'],'optimizer_calls_before':0})
        report.update(root_menus=menus_pin,augmented_states=augmented_total,ndu_action_contexts=ndu_action_contexts,
                      states=len(state_locations),safe_action_count=safe_count,uncertified_action_count=unsafe_count,
                      positive_root_targets=len(root_targets),construction_seconds=time.perf_counter()-started)
        if not root_targets:
            report['status'] = 'NO_CERTIFIED_STRICT_JOINT_ROOT_TARGET'
            report['safe_actions'] = safe_world_files
            return
        target = min(root_targets,key=lambda t:(-Q(t['advantage_lower']),t['ordinal'],t['action']))
        for opponent in range(6):
            if target['legal'][opponent] and opponent != target['action']:
                add_comparison(target['state'],target['action'],opponent,'improvement')
        report['selected_root_target'] = target
        report['guaranteed_joint_minimum_mean_gain_if_qualified'] = str(Q(target['advantage_lower'])/64)
        report['guaranteed_linear_mean_gain_if_qualified'] = str(Q(target['linear_advantage_lower'])/64)
        report['guaranteed_ndu_c0_mean_gain_if_qualified'] = str(Q(target['ndu_c0_advantage_lower'])/64)
        action_rows = len(descriptions)
        for index in range(147):
            for sign in (1.,-1.):
                row = len(rhs_values)
                matrix_row.extend((row,row))
                matrix_col.extend((index,147+index))
                matrix_value.extend((sign,-1.))
                rhs_values.append(0.)
        row = len(rhs_values)
        for index in range(147):
            matrix_row.append(row)
            matrix_col.append(147+index)
            matrix_value.append(1.)
        rhs_values.append(128.)

        payload = array('d',hidden_words)
        if sys.byteorder != 'little':
            payload.byteswap()
        save_bytes(out/'HIDDEN.f64le',payload.tobytes())
        description_pin = save(out/'CONSTRAINT_DESCRIPTIONS.json.gz',
            {'state_locations':state_locations,'rows':descriptions,'fixed_comparisons':constant_comparisons,
             'target':target,'final_delta':str(safe.DELTA),'internal_delta':str(2*safe.DELTA),'score_roundoff':str(safe.EPSILON)},True)
        freeze = save(out/'SAFE_SET_AND_TARGET_SEAL.json',
            {'execution_plan_sha256':sha(plan_raw),'utc':datetime.now(timezone.utc).isoformat(),
             'safe_actions':safe_world_files,'all_root_menus':menus_pin,'descriptions':description_pin,'hidden':pin(out/'HIDDEN.f64le'),
             'target':target,'optimizer_calls_before_seal':0,'new_model_calls':0,'new_draws':0})
        report['target_seal'] = freeze
        report.update(action_rows=action_rows,auxiliary_rows=len(rhs_values)-action_rows,
                      fixed_comparison_count=len(constant_comparisons),sparse_nonzeros=len(matrix_value))

        import numpy as np
        import scipy
        from scipy.optimize import linprog
        from scipy.sparse import coo_matrix
        matrix = coo_matrix((np.asarray(matrix_value),(np.asarray(matrix_row),np.asarray(matrix_col))),shape=(len(rhs_values),294)).tocsr()
        rhs = np.asarray(rhs_values)
        objective = np.r_[np.zeros(147),np.ones(147)]
        lower = np.r_[np.full(147,-16.),np.zeros(147)]
        upper = np.full(294,16.)
        buffer = io.BytesIO()
        np.savez_compressed(buffer,data=matrix.data,indices=matrix.indices,indptr=matrix.indptr,
                            shape=np.asarray(matrix.shape),b=rhs,c=objective,lower=lower,upper=upper)
        save_bytes(out/'NUMERICAL_LP.npz',buffer.getvalue())
        options = {'presolve':True,'time_limit':60.,'dual_feasibility_tolerance':1e-9,
                   'primal_feasibility_tolerance':1e-9,'threads':1,'parallel':False}
        report.update(numpy_version=np.__version__,scipy_version=scipy.__version__,
                      method='highs-ds',solver_options=options,numerical_lp=pin(out/'NUMERICAL_LP.npz'))
        save(out/'SOLVE_STARTED.json',{'target_seal_sha256':freeze['sha256'],'numerical_lp':report['numerical_lp'],
                                      'method':'highs-ds','options':options,'utc':datetime.now(timezone.utc).isoformat()})
        report['optimizer_calls'] = 1
        solve_started = time.perf_counter()
        proposal = linprog(objective,A_ub=matrix,b_ub=rhs,bounds=list(zip(lower,upper)),method='highs-ds',options=options)
        report['solve_seconds'] = time.perf_counter()-solve_started
        def plain(value):
            if isinstance(value,dict): return {str(k):plain(v) for k,v in value.items()}
            if isinstance(value,np.ndarray): return plain(value.tolist())
            if isinstance(value,np.generic): return plain(value.item())
            if isinstance(value,(list,tuple)): return [plain(v) for v in value]
            if isinstance(value,float) and not math.isfinite(value): return {'nonfinite':repr(value)}
            return value
        report['full_solver_output'] = save(out/'SOLVER_OUTPUT.json',plain(dict(proposal)))
        report.update(solver_status=int(proposal.status),solver_message=str(proposal.message),solver_success=bool(proposal.success))
        if not proposal.success:
            report['status'] = 'NO_ACCEPTED_NUMERICAL_PROPOSAL'
            report['infeasibility_is_not_a_proof'] = True
            return
        check(proposal.x is not None and len(proposal.x)==294 and np.isfinite(proposal.x).all(),'finite_numerical_proposal')

        candidate = copy.deepcopy(model)
        for action in range(3):
            for j in range(48):
                candidate['network']['w2'][action][j] = float(model['network']['w2'][action][j]+float(proposal.x[49*action+j]))
            candidate['network']['b2'][action] = float(model['network']['b2'][action]+float(proposal.x[49*action+48]))
        candidate_pin = save(out/'PROPOSAL_MODEL.json',candidate)
        candidate = json.loads((out/'PROPOSAL_MODEL.json').read_bytes())
        updated_words = network_words(candidate)
        new_theta = exact_head(candidate)
        displacement = tuple(new_theta[a][j]-theta[a][j] for a in range(3) for j in range(49))
        allowed = set(range(4128,4272))|{4320,4321,4322}
        changed = [i for i,(old,new) in enumerate(zip(original_words,updated_words)) if old!=new]
        protected = all(old==new for i,(old,new) in enumerate(zip(original_words,updated_words)) if i not in allowed)
        fields = copy.deepcopy(candidate)
        fields['network']['w2'][:3] = model['network']['w2'][:3]
        fields['network']['b2'][:3] = model['network']['b2'][:3]
        check(fields == model and protected and len(allowed)==147,'protected_full_model')
        norm1 = sum(abs(x) for x in displacement)
        norminf = max(abs(x) for x in displacement)
        budget_ok = norm1 <= 128 and norminf <= 16 and max(abs(x) for r in new_theta for x in r) < 17
        report['proposal'] = {'model':candidate_pin,'changed_indices':changed,'changed_words':len(changed),
                              'protected_words':4177,'l1_exact':str(norm1),'linf_exact':str(norminf),
                              'l1_display':float(norm1),'linf_display':float(norminf),'budget_exact':budget_ok}
        new_affine = [safe.exact_affine(hidden_at(i),new_theta) for i in range(len(state_locations))]
        violations = []
        slacks = []
        for row, description in enumerate(descriptions):
            sid = description['state']
            winner,opponent = description['winner'],description['opponent']
            count = int(winner in safe.Q_ACTIONS)+int(opponent in safe.Q_ACTIONS)
            slack = safe.score(winner,new_affine[sid],observed_scores[sid])-safe.score(opponent,new_affine[sid],observed_scores[sid])-safe.DELTA-count*safe.EPSILON
            slacks.append(str(slack))
            if slack < 0:
                violations.append({'row':row,'description':description,'slack':str(slack)})
        report['exact_slacks'] = save(out/'FINAL_EXACT_SLACKS.json.gz',{'slacks':slacks},True)
        report['final_exact_gate'] = {'margin':str(safe.DELTA),'score_roundoff':str(safe.EPSILON),
                                    'constraints':len(descriptions),'violations':violations,'pass':budget_ok and not violations}
        report['status'] = 'EXACT_PROPOSAL_REQUIRES_NATIVE' if report['final_exact_gate']['pass'] else 'SERIALIZED_EXACT_GATE_FAILED'
        report['native_qualified'] = False
    except BaseException as error:
        report.update(status='FAILED',error=repr(error),traceback=traceback.format_exc())
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        try:
            for path in PINS:
                read(path)
            check((HERE/'PLAN.json').read_bytes()==plan_raw,'execution_plan_unchanged')
            report['inputs_unchanged'] = True
        except BaseException as error:
            report['inputs_unchanged'] = False
            report['input_recheck_error'] = repr(error)
            report['status'] = 'FAILED_INPUT_RECHECK'
        report.update(finished_utc=datetime.now(timezone.utc).isoformat(),wall_seconds=time.perf_counter()-started,
                      cpu_seconds=time.process_time(),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      checks=dict(COUNTS),check_count=sum(COUNTS.values()))
        report['eligible_for_native'] = report['status'] == 'EXACT_PROPOSAL_REQUIRES_NATIVE' and report['inputs_unchanged']
        report['retained_evidence_bytes_before_result'] = output_bytes()
        report['evidence_cap_bytes'] = OUTPUT_CAP
        receipt = save(out/'RESULT.json',report,final=True)
        print(json.dumps({'status':report['status'],'result':receipt,'optimizer_calls':report['optimizer_calls'],
                          'wall_seconds':report['wall_seconds'],'error':report.get('error')}),flush=True)
        if report['status'] in ('FAILED','FAILED_INPUT_RECHECK'):
            raise SystemExit(1)


if __name__ == '__main__':
    main()
