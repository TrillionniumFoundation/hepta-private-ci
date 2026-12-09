"""Rejoin the seven original native Dataset stages and preceding create failure."""

from pathlib import Path
import hashlib
import json
import time


ROOT = Path(__file__).parent / 'dataset'


def load(name):
    return json.loads((ROOT / name).read_bytes())


def check(name, digest, size=None):
    raw = (ROOT / name).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest, name
    assert size is None or len(raw) == size, name
    return raw


started, cpu = time.monotonic_ns(), time.process_time_ns()
inventory = load('derived/INVENTORY.json')
assert len(inventory) == 296
for item in inventory:
    check(item['path'], item['sha256'], item['bytes'])
assert len(load('derived/EXCLUDED-PRIVATE-FILES.json')) == 11
application = load('application/APPLICATION-RESULT.json')
assert application['errors'] == [] and application['qualified'] is False
commands = application['actual_commands']
labels = ['CREATE', 'PROGRAM', 'TRAIN', 'COLD', 'WITHDRAW', 'INSPECT', 'DENIED-LEARNED-PROGRAM']
assert [row['label'] for row in commands] == labels
assert [row['terminal']['returncode'] for row in commands] == [0, 0, 0, 0, 0, 0, 1]
assert len({row['pid'] for row in commands}) == 7
receipts = {}
for command in commands:
    label = command['label']
    assert command['terminal']['waited'] and command['terminal']['signals'] == []
    assert command['archive_errors'] == [] and command['supervision_error'] is None
    for suffix, field in [('REQUEST.json', 'request'), ('RECEIPT.json', 'receipt'),
                          ('STDOUT.bin', 'stdout'), ('STDERR.bin', 'stderr')]:
        check('application/ordinary/' + label + '-' + suffix, command[field + '_sha256'], command[field + '_bytes'])
    receipts[label] = load('application/ordinary/' + label + '-RECEIPT.json')
    assert receipts[label]['request_sha256'] == command['request_sha256']
feature = load('application/ordinary/software-task/feature-attempt/terminal.json')
assert feature['exit_code'] == 0 and feature['process_elapsed_nanos'] < feature['maximum_elapsed_nanos'] == 60_000_000_000
cost = load('application/ordinary/software-task/FEATURE-COST.json')
assert cost['actual_forwards'] == 2 and cost['actual_prompt_tokens'] == 313
training = receipts['TRAIN']['fit']
assert training['error'] is None and training['new_encoder_forwards'] == training['program_reexecutions'] == 0
assert training['completion'] == training['memory_close'] == training['namespace_postcheck'] == {'Ok': None}
numerical_raw = check('application/ordinary/gradient/ORIGINAL-RETURN.json', training['fit']['original_return_sha256'])
numerical = json.loads(numerical_raw)
for name, digest in numerical['original_files'].items():
    check('application/ordinary/gradient/' + name, digest)
metadata = load('application/ordinary/gradient/MEASUREMENTS.json')
measurements = metadata['measurements']
assert measurements['steps'] == 4 and measurements['rows'] == 1
assert measurements['elapsed_nanos'] < 5_000_000_000
assert measurements['initial_bce'] > measurements['final_bce']
assert measurements['maximum_training_probability_change'] > 0
cold = receipts['COLD']['original']
assert cold['exact_metadata'] == metadata
assert cold['original_numerical_progress'] == numerical['numerical_progress']
assert cold['readout_sha256'] == numerical['readout_sha256']
assert cold['training_steps_executed_by_recovery'] == cold['new_forwards'] == cold['program_executions'] == 0
withdrawn = receipts['WITHDRAW']['original']
observed = receipts['INSPECT']['original_operation_observation']
assert withdrawn['floor_commit_attempted'] and withdrawn['floor_commit_returned']
assert withdrawn['floor_before']['withdrawals']['records'] == 0
assert withdrawn['floor_candidate']['withdrawals']['records'] == 1
assert withdrawn['observed_current_floor'] == observed['observed_current_floor'] == withdrawn['floor_candidate']
assert observed['status'] == 'THIS_OPERATION_COMMITTED'
assert observed['original_signed_tombstone_utf8'] == withdrawn['original_signed_tombstone_utf8']
assert hashlib.sha256(observed['original_signed_tombstone_utf8'].encode()).hexdigest() == observed['source_tombstone_sha256']
assert withdrawn['hot_prewithdrawal_manifest_refusal'] == withdrawn['cold_model_refusal'] == 'WithdrawnDataset'
assert withdrawn['dataset_sha256'] == metadata['native_dataset']
denied = receipts['DENIED-LEARNED-PROGRAM']['program']
assert denied['error'] == 'WithdrawnDataset' and denied['actual_stages'] == {}
assert denied['namespace_postcheck'] == denied['memory_close'] == {'Ok': None}
prior = load('prior-create-failure/APPLICATION-RESULT.json')
assert len(prior['actual_commands']) == 1 and prior['actual_commands'][0]['label'] == 'CREATE'
assert prior['actual_commands'][0]['terminal']['returncode'] == 1
old_request = load('prior-create-failure/ordinary/CREATE-REQUEST.json')
new_request = load('application/ordinary/CREATE-REQUEST.json')
old_length, new_length = len(old_request['namespace'].encode()), len(new_request['namespace'].encode())
assert old_length == 85 and new_length == 58
assert old_request['objective_sha256'] == new_request['objective_sha256']
assert old_request['purpose_sha256'] == new_request['purpose_sha256']
review = {'schema': 'hepta.root.dataset-original-rejoin.v1', 'passed': True,
          'archive_sha256': '0e678087ac42a6caa1c4ae1f35be2491fe0885bbcdab99d1fb4156af2ebf1638',
          'verified_members': len(inventory), 'actual_native_stages': labels,
          'source_commit': application['product']['source_commit'],
          'complete_wall_ns': application['complete_wall_ns'],
          'feature_wall_ns': feature['process_elapsed_nanos'], 'actual_forwards': cost['actual_forwards'],
          'training_measurements': measurements, 'cold_readout_sha256': cold['readout_sha256'],
          'withdrawal_frontier_records': [0, 1], 'original_cas_returned': True,
          'denied_before_feature_or_actor': True, 'prior_namespace_bytes': old_length,
          'fixed_namespace_bytes': new_length, 'prior_native_create_wall_ns': prior['actual_commands'][0]['wall_ns'],
          'review_new_model_calls': 0, 'review_new_native_calls': 0, 'scientific_n': 0,
          'adoption': 'NO_ADOPTION', 'system_benefit_established': False,
          'wall_ns': time.monotonic_ns() - started, 'process_cpu_ns': time.process_time_ns() - cpu}
output = ROOT.parent / 'ROOT-DATASET-REVIEW.json'
with output.open('x') as stream:
    json.dump(review, stream, sort_keys=True, indent=2)
    stream.write('\n')
print(json.dumps(review, sort_keys=True))
