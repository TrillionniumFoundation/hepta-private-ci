"""Read-only audit of public video forward qualification metadata.

This module never imports a model, opens private tensors, or re-executes science.
Transport/resource and public-archive checks are a separate audit layer.
"""
import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import traceback

AXES = ('dense_macs','neural_calls','events','output_bytes')
KINDS = ('text','image','speech','video')
FREEZE = 'a350cb90ae60ff574308afdbf71cbf7139684b43f7e9b5b93ffe6c5dea1191d5'
INPUTS = '510324c70b515d4d4929872e7123c5b71d645077d0a00f325305482cbeb2abb5'
COSTS = {
    ('text','initialize'):(1048576,1,64,0), ('text','advance'):(16384,1,1,0),
    ('text','readout'):(0,0,0,1), ('image','initialize'):(254464,1,28,0),
    ('image','readout'):(58368,1,0,3136), ('speech','initialize'):(655360,1,64,0),
    ('speech','readout'):(270336,1,0,16384), ('video','initialize'):(729088,1,256,0),
    ('video','readout'):(229376,1,0,12288), ('video','advance'):(182272,1,64,0)}
RETAINED = [28672,53248,40960,65536,53248,77824,65536,77824]
PARENT_NEGATIVES = ['advance_before_initialize','readout_before_initialize',
    'changed_raw_context_digest','context_wrong_dtype','context_future_length_rejected',
    'wrong_binding_before_registration','readout_without_own_feedback_advance',
    'external_feedback_argument_rejected','raw_context_reencode_on_advance_rejected',
    'pending_is_not_own_emitted_frame','last_frame_is_not_last_actual_feedback',
    'phase_action_count_disagreement','patch_bank_shape_disagreement',
    'advance_after_fourth_output','fifth_output_rejected']

def identity(path):
    b = Path(path).read_bytes()
    return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())

def sum_cost(schedule):
    return {a:sum(COSTS[pair][i] for pair in schedule) for i,a in enumerate(AXES)}

def schedule():
    first = [(k,'initialize') for k in ('image','speech','text','video')]
    for index in range(5):
        first.append(('text','readout'))
        if index < 4:
            first.append(('text','advance'))
    first += [('video',a) for a in ('readout','advance','readout')]
    last = [('image','readout'),('speech','readout')]
    last += [('text',a) for _ in range(11) for a in ('advance','readout')]
    last += [('video',a) for _ in range(2) for a in ('advance','readout')]
    return first,last

def projection(owner):
    rows = []
    for event in owner['events']:
        kind,p = event['kind'],event['payload']
        if kind not in ('admit','complete_state'):
            continue
        r = dict(kind=kind,process_id=event['process_id'],operation_id=p['operation_id'],
                 revision=p['frontier']['revision'],state_digest=p['frontier']['state_digest'])
        if kind == 'admit':
            r.update(action=p['action'],cost=p['cost'])
        else:
            r['outcome'] = p['outcome']
        rows.append(r)
    return rows

def audit(args, checks):
    def check(name, condition):
        checks.append(dict(check=name,passed=bool(condition)))
    paths = dict(qualification=args.qualification,source_freeze=args.source_freeze,run_inputs=args.run_inputs)
    ids = {k:identity(v) for k,v in paths.items()}
    if ids['source_freeze']['sha256'] != FREEZE or ids['run_inputs']['sha256'] != INPUTS:
        raise ValueError('auditor requires the exact reviewed V2 declaration')
    q = json.loads(Path(args.qualification).read_bytes())
    f = json.loads(Path(args.source_freeze).read_bytes())
    inputs = json.loads(Path(args.run_inputs).read_bytes())
    check('32_declared_sources', len(f['files']) == 32 and sum(x['bytes'] for x in f['files'].values()) == 231316)
    check('15_frozen_private_inputs', len(inputs['files']) == 15 and inputs['total_bytes'] == 1605515
          and sum(x['bytes'] for x in inputs['files']) == 1605515)
    check('actual_inputs_match_frozen_declaration', all(q['input_identities'][r['input_group']][r['basename']]
          == {k:r[k] for k in ('bytes','sha256')} for r in inputs['files']))
    check('source_freeze_binding', q['source_freeze_sha256'] == FREEZE)
    check('reported_main_success', q['passed'] and all(q['checks'].values()))
    check('four_independent_request_scope', q['objective']['required_modalities'] == list(KINDS)
          and not q['objective']['same_context_multimodal_claim']
          and not q['objective']['semantic_quality_or_ndu_optimality_claim'])
    check('no_training_or_quality_retest', q['training_updates'] == 0 and not q['semantic_quality_metrics_recomputed'])
    check('same_validation_selected_video', q['selected_video'] ==
          dict(seed=2993,step=400,previous_validation_selection_unchanged=True))
    before,after = schedule(); full = before+after
    full_cost,prefix_cost,suffix_cost = map(sum_cost,(full,before,after))
    check('independent_schedule_counts', (len(before),len(after),len(full)) == (16,28,44))
    check('independent_full_cost', full_cost == dict(dense_macs=4726272,neural_calls=28,events=619,output_bytes=68688)
          and q['fixed_successful_run_cost'] == full_cost)
    def records(name, rows, expected, starts=None):
        counts = Counter(starts or {})
        check(name+':ordered_schedule', [(r['process_id'],r['action']) for r in rows] == expected)
        for index,(row,pair) in enumerate(zip(rows,expected)):
            quoted = dict(zip(AXES,COSTS[pair])); k,a = pair
            check(name+':cost:'+str(index), row['quoted_cost'] == row['observed_cost'] == quoted)
            check(name+':operation:'+str(index), row['operation_id'] == f'{k}:{counts[k]:03d}')
            counts[k] += 1
            check(name+':finite_timings:'+str(index), all(isinstance(row[v],(int,float)) and
                  math.isfinite(row[v]) and row[v] >= 0 for v in
                  ('numerical_kernel_seconds','serialization_seconds','commit_seconds')))
            check(name+':no_external_delivery:'+str(index), row['external_delivery_acknowledged'] is False)
        check(name+':aggregate_cost', {a:sum(r['observed_cost'][a] for r in rows) for a in AXES} == sum_cost(expected))
    records('uninterrupted',q['uninterrupted_records'],full)
    video = [r for r in q['uninterrupted_records'] if r['process_id']=='video']
    check('video_logical_retained_tensor_bytes', [r['retained_logical_tensor_bytes'] for r in video] == RETAINED)
    video_cost = sum_cost([p for p in full if p[0]=='video'])
    check('video_exact_eight_action_cost', q['video_process_cost'] == video_cost ==
          dict(dense_macs=2193408,neural_calls=8,events=448,output_bytes=49152))
    old = q['original_three_reference']; new = q['original_video_reference']
    check('all_eight_old_tensor_error_records', len(old['max_abs_errors']) == 8 and
          all(math.isfinite(v) and 0 <= v <= old['tolerance'] for v in old['max_abs_errors'].values())
          and old['tolerance'] == 1e-6 and all(old['exact_equalities'].values()) and old['passed'])
    check('all_three_video_tensor_errors_and_digests', all(math.isfinite(new[k]) and 0 <= new[k] <= 1e-6
          for k in ('frames_max_abs','neural_max_abs','last_max_abs')) and new['exact_output_digest']
          and new['exact_final_state_digest'] and new['passed'])
    check('all_four_final_states_equal', set(q['final_state_equal']) == set(KINDS) and all(q['final_state_equal'].values()))
    crash, resume = q['crash_exit'], q['resume']
    check('post_commit_actual_exit62', q['crash_process']['exit_code'] == crash['exit_code'] == 62
          and crash['complete_transaction_returned'] and crash['bridge_returned_to_caller'] is False
          and crash['no_manual_tensor_snapshot_written'] and crash['operation_id'] == 'video:003')
    check('distinct_crash_resume_processes', q['crash_process']['pid'] == crash['pid']
          and q['resume_process']['pid'] == resume['pid'] and crash['pid'] != resume['pid']
          and q['resume_process']['exit_code'] == 0)
    check('fresh_resume_success', resume['passed'] and all(resume['checks'].values()) and resume['source_freeze_sha256'] == FREEZE)
    absent = {'text.tokens.u8','image.pixels.u8','speech.pcm.s16le','speech.valid.u32le','video.context.u8'}
    check('five_raw_files_absent_and_unused', set(resume['raw_inputs_absent']) == absent
          and all(resume['raw_inputs_absent'].values()) and resume['raw_input_loader_invocations'] == 0
          and resume['manual_snapshot_files_read'] == 0)
    check('committed_frame_outbox_recovery', resume['recovered_operation'] == 'video:003'
          and resume['recovered_logical_bytes'] == 12288 and resume['repeated_outbox_read_equal']
          and resume['local_acknowledgement'] and not resume['external_delivery_acknowledged']
          and resume['checks']['recovery_and_outbox_reads_did_not_call_model'])
    check('separate_member_restore_scope', resume['independent_member_epoch_restores']
          and not resume['all_member_atomic_restore_claim'] and not q['joint_controller_atomic_state_claim'])
    records('resumed_suffix',resume['physical_records'],after,Counter(k for k,a in before))
    neural_axes = AXES[:3]
    check('actual_crash_cost', crash['measured_totals'] == {a:prefix_cost[a] for a in neural_axes})
    check('actual_resume_cost', resume['measured_totals'] == {a:suffix_cost[a] for a in neural_axes})
    def measured(rows):
        return {a:sum(r[a] for r in rows.values()) for a in neural_axes}
    check('parent_reference_plus_uninterrupted_cost', measured(q['measured_parent_model_forwards']) == {a:2*full_cost[a] for a in neural_axes})
    check('three_complete_forward_copies', q['measured_full_experiment_forwards'] == {a:3*full_cost[a] for a in neural_axes}
          and {a:measured(q['measured_parent_model_forwards'])[a]+crash['measured_totals'][a]+resume['measured_totals'][a]
               for a in neural_axes} == q['measured_full_experiment_forwards'])
    for label,owner,epoch in [('uninterrupted',q['uninterrupted_owner'],0),('resumed',q['resumed_owner'],1)]:
        check(label+':44_operations_zero_balance', owner['run']['used_operations'] == len(owner['operations']) == 44
              and not any(owner['run']['remaining'].values()))
        check(label+':four_stopped_processes', len(owner['processes']) == 4 and
              {r['process_id'] for r in owner['processes']} == set(KINDS) and
              all(r['epoch']==epoch and r['status']=='stopped' and r['pending_operation'] is None for r in owner['processes']))
    p0,p1 = map(projection,(q['uninterrupted_owner'],q['resumed_owner']))
    check('88_causal_events_equal', len(p0)==len(p1)==88 and p0==p1)
    negatives = q['parent_negative_cases']
    check('15_exact_parent_rejections', [r['name'] for r in negatives] == PARENT_NEGATIVES and
          all(r['rejected'] and r['owner_unchanged'] and r['actual_model_meter_unchanged'] for r in negatives))
    check('two_fresh_rejections', resume['negative_cases'] == dict(stale_video_epoch=True,duplicate_video_output=True))
    stop = q['actual_new_stop']
    check('stop_is_zero_work_without_completion', stop['passed'] and stop['generated_frames']==0
          and not stop['complete_video_service'] and stop['actual_model_meter_unchanged']
          and stop['record']['observed_cost']==dict.fromkeys(AXES,0))
    for mode,env in [('main',q['environment']),('resume',resume['environment'])]:
        check(mode+':actual_cpu_and_as', 1 <= len(env['affinity']) <= 2 and env['torch_threads']==2
              and env['interop_threads']==1 and env['per_process_rlimit_as']==[2147483648,2147483648]
              and 0 < env['elapsed_seconds'] < 180)
    check('no_full_ndu_or_delivery_claim', not q['four_modal_ndu_scheduler_claim'] and not q['external_delivery_acknowledged'])
    return dict(schema='hepta.video-forward-independent-science-review.v1',passed=all(r['passed'] for r in checks),
        evidence=ids,checks=checks,check_count=len(checks),original_three_reference=old,original_video_reference=new,
        independent_costs=dict(full=full_cost,prefix=prefix_cost,suffix=suffix_cost,video=video_cost),
        parent_model_forwards=q['measured_parent_model_forwards'],all_model_forwards=q['measured_full_experiment_forwards'],
        new_model_execution=False,new_native_execution=False,new_training=False,
        transport_and_cgroup_review_required_separately=True,
        scope='Four independent real requests; public metadata review of existing actual tensors, not a new model run or quality evaluation.')

def main():
    parser=argparse.ArgumentParser()
    for name in ('qualification','source-freeze','run-inputs','output'):
        parser.add_argument('--'+name,required=True)
    args=parser.parse_args();checks=[]
    try:
        report=audit(args,checks)
    except BaseException as error:
        report=dict(schema='hepta.video-forward-independent-science-review.v1',passed=False,
            checks=checks,error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc(),
            new_model_execution=False,new_native_execution=False)
    raw=(json.dumps(report,indent=2,sort_keys=True,allow_nan=False)+'\n').encode()
    with Path(args.output).open('xb') as stream:
        stream.write(raw)
    print(json.dumps(dict(passed=report['passed'],checks=len(checks),bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())))
    return 0 if report['passed'] else 1

if __name__=='__main__':
    raise SystemExit(main())
