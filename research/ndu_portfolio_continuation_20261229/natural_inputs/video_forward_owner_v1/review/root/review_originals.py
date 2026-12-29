"""Read original frozen video reports; no model or native imports."""
import hashlib
import json
from pathlib import Path

ROOT = Path('/tmp/ca8ebade3ce1-natural-new-source/video_forward_actual_review_v1')

def identity(path):
    raw = path.read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())

assert identity(ROOT/'QUALIFICATION.json') == dict(bytes=450494,
    sha256='566c444d5a5f94f01d0a57ec977835fad5480ffd88e76452dfd8b564d433f5c5')
q = json.loads((ROOT/'QUALIFICATION.json').read_text())
run = json.loads((ROOT/'RUN_RECEIPT.json').read_text())
ind = json.loads((ROOT/'INDEPENDENT_REVIEW_V1.json').read_text())
assert q['passed'] and len(q['checks']) == 31 and all(q['checks'].values())
rows = q['uninterrupted_records']
assert len(rows) == 44
axes = ('dense_macs', 'neural_calls', 'events', 'output_bytes')

def sumcost(records):
    return {key:sum(row['observed_cost'][key] for row in records) for key in axes}

assert sumcost(rows) == q['fixed_successful_run_cost'] == dict(zip(axes,(4726272,28,619,68688)))
assert all(row['observed_cost'] == row['quoted_cost'] for row in rows)
last = {'text':'text:031','image':'image:001','speech':'speech:001','video':'video:007'}
for row in rows:
    expected = 'stopped' if row['operation_id'] == last[row['process_id']] else 'succeeded'
    assert row['outcome'] == expected
video = [row for row in rows if row['process_id'] == 'video']
assert [row['action'] for row in video] == ['initialize','readout','advance','readout',
    'advance','readout','advance','readout']
assert sumcost(video) == q['video_process_cost'] == dict(zip(axes,(2193408,8,448,49152)))
assert sumcost(rows[:16]) == dict(zip(axes,(3394048,11,480,24581)))
assert sumcost(rows[16:]) == dict(zip(axes,(1332224,17,139,44107)))
for key in axes[:3]:
    assert q['measured_full_experiment_forwards'][key] == 3*sumcost(rows)[key]
cr, re = q['crash_exit'], q['resume']
assert cr['exit_code'] == 62 and cr['operation_id'] == 'video:003'
assert not cr['bridge_returned_to_caller'] and cr['complete_transaction_returned']
assert len({cr['pid'], re['pid'], run['supervision']['scientific_leader_pid']}) == 3
assert re['raw_input_loader_invocations'] == 0 and len(re['raw_inputs_absent']) == 5
assert all(re['raw_inputs_absent'].values()) and re['manual_snapshot_files_read'] == 0
assert re['repeated_outbox_read_equal'] and re['local_acknowledgement']
assert re['recovered_logical_bytes'] == 12288 and re['passed'] and all(re['checks'].values())
assert all(q['final_state_equal'].values()) and len(re['physical_records']) == 28
for full, resumed in zip(rows[16:], re['physical_records']):
    for key in ('action','operation_id','process_id','observed_cost','quoted_cost',
                'emission_digest','state_digest','stored_emission_bytes','stored_state_bytes','outcome'):
        assert full[key] == resumed[key], (full['operation_id'],key)
assert len(q['parent_negative_cases']) == 15
assert all(row['rejected'] and row['owner_unchanged'] and row['actual_model_meter_unchanged']
    for row in q['parent_negative_cases'])
assert len(re['negative_cases']) == 2 and all(re['negative_cases'].values())
assert all(v == 0 for v in q['original_three_reference']['max_abs_errors'].values())
assert all(q['original_three_reference']['exact_equalities'].values())
assert all(q['original_video_reference'][key] == 0
    for key in ('frames_max_abs','last_max_abs','neural_max_abs'))
assert run['sources_unchanged'] and run['inputs_unchanged']
assert run['scientific_launch_count'] == 1 and run['scientific_exit_code'] == 0
assert run['whole_tree_memory_enforcement']['memory_max_bytes'] == 2147483648
assert run['whole_tree_memory_enforcement']['cpu_max'] == '200000 100000'
assert run['supervision']['complete_tree_quiescent']
assert not q['four_modal_ndu_scheduler_claim'] and not q['joint_controller_atomic_state_claim']
assert q['training_updates'] == 0 and ind['passed'] and ind['total_checks'] == 428
assert ind['scientific_check_count'] == 328 and ind['transport_check_count'] == 100
assert all(row['passed'] for row in ind['checks'])
report = dict(schema='hepta.root-video-actual-review.v2', passed=True,
    qualification=identity(ROOT/'QUALIFICATION.json'), run_receipt=identity(ROOT/'RUN_RECEIPT.json'),
    independent_review=identity(ROOT/'INDEPENDENT_REVIEW_V1.json'),
    authoritative_actual_job='1a2c2aad2e0-49c7-1810f', authoritative_status_read='succeeded/exit0',
    original_selected_fields_and_independent_review_read=True,
    root_recomputed_44_cost_rows_and_28_resumed_rows=True, all_31_report_checks=True,
    three_complete_forward_cost=q['measured_full_experiment_forwards'],
    root_recomputed_prefix_and_suffix=True, raw_inputs_absent=5, negative_cases=17,
    terminal_outcomes='four final readouts correctly stopped; forty earlier actions succeeded',
    earlier_readonly_checker_correction='An initial root assertion incorrectly required all outcomes to say succeeded. The unchanged originals use stopped for the four legitimate final readouts; this script checks their exact operation IDs.',
    source_and_input_hashes_verified_by_independent_review=True, private_bytes_exported=False,
    same_context_or_NDU_scheduler_claim=False, new_model_native_training=False)
path = Path(__file__).with_name('REVIEW.json')
with path.open('x') as stream:
    json.dump(report, stream, indent=2, sort_keys=True)
    stream.write('\n')
print(json.dumps(dict(review=identity(path), body=report)))
