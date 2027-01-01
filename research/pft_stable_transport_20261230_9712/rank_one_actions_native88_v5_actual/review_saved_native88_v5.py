#!/usr/bin/env python3
"""Read retained V5 bytes only; never load or invoke the model or its source."""
import ast
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import resource
import struct
import time
import zipfile

ROOT = Path('/tmp/pft971240-native88-v5-actual')
START_WALL = time.monotonic()
START_CPU = time.process_time()
CHECKS = []

def check(label, value):
    CHECKS.append({'label': label, 'passed': bool(value)})
    if not value:
        raise AssertionError(label)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def identity(path):
    data = path.read_bytes()
    return {'bytes': len(data), 'sha256': digest(data)}

def read_json(path):
    return json.loads(path.read_text())

def check_members(root, members, label):
    for i, member in enumerate(members):
        relative = Path(member['path'])
        check(f'{label}.safe_path.{i}', not relative.is_absolute() and '..' not in relative.parts)
        check(f'{label}.identity.{i}', identity(root / relative) == {'bytes': member['bytes'], 'sha256': member['sha256']})

def npy_payload(raw):
    check('npy.magic', raw[:6] == b'\x93NUMPY')
    version = tuple(raw[6:8])
    check('npy.version', version in ((1, 0), (2, 0)))
    offset = 10 if version == (1, 0) else 12
    n = struct.unpack('<H' if version == (1, 0) else '<I', raw[8:offset])[0]
    header = ast.literal_eval(raw[offset:offset + n].decode('latin1'))
    check('npy.c_order', header['fortran_order'] is False)
    return header, raw[offset + n:]

main = ROOT / 'main'
science_root = ROOT / 'science_original'
science_dir = science_root / 'native/science'
receipt = read_json(main / 'RUN_RECEIPT.json')
science = read_json(science_dir / 'GATED_NATIVE_RESULTS.json')
outer = read_json(science_root / 'native/OUTER_RECEIPT.json')
seal = read_json(ROOT / 'delivery/DELIVERY_SEAL.json')
archive_manifest = read_json(science_root / 'ARCHIVE_MANIFEST.json')
check_members(main, seal['members'], 'main_seal')
check_members(science_root, archive_manifest['members'], 'science_manifest')
check('duplicated_receipt_equal', (main / 'RUN_RECEIPT.json').read_bytes() == (ROOT / 'delivery/artifacts/RUN_RECEIPT.json').read_bytes())
for path, expected in [
    (ROOT / 'PFT_Native88_V5_Run_53131664879.zip', '24a06900c414b1f67a6da7049625e9d1e3ca241ab9cee02a5359189ed87e3560'),
    (ROOT / 'PFT_Native88_V5_Delivery_53131664879.zip', 'f7a59c28218ca6a29b7846f3d4807f61357211dad7fd9e1629e5b3cf066010c4'),
    (main / 'NATIVE_RESULTS_ARCHIVE.zip', 'db18ee53cbe7e61753b060b561806f7f845830a0dd34ead2608595402808ab4f')]:
    check('zip_identity.' + path.name, identity(path)['sha256'] == expected)
    with zipfile.ZipFile(path) as z:
        check('zip_crc.' + path.name, z.testzip() is None)
        check('zip_unique.' + path.name, len(z.namelist()) == len(set(z.namelist())))
check('execution_completed_science_failed', receipt['completed'] is True and receipt['scientific_completed'] is True and receipt['scientific_gates_passed'] is False and receipt['status'] == 'completed_with_failed_scientific_gates')
check('known_terminal', receipt['terminal_unknown'] is False and not receipt['errors'] and outer['terminal_unknown'] is False)
check('source24_exact', len(receipt['source_before']) == 24 and receipt['source_before'] == receipt['source_after'])
check('science_source15_exact_plus_separate_freeze', len(science['source_before']) == 15 and science['source_before'] == science['source_after'] and science['source_freeze_sha256'] == '3c4dbda3640d6d5d56f39fd243a32b5793e6fc197f524feda3df8e09d01aec46')
check('input_bytes_unchanged', science['input_before'] == science['input_after'])
check('loaded_modules_unchanged', science['module_before'] == science['module_after'] and science['root_module_before'] == science['root_module_after'])
for phase in receipt['phases']:
    check('phase_terminal.' + phase['name'], phase['completed'] and phase['primary_exit_code'] == 0 and phase['primary_terminal_received'] and phase['owned_tree_empty'] and not phase['terminal_unknown'] and not phase['errors'] and not phase['cleanup_errors'])
    for stream in ('stdout', 'stderr'):
        check('phase_log.' + phase['name'] + '.' + stream, identity(main / 'logs' / (phase['name'] + '.' + stream)) == phase[stream])
parent = science['parent_parameter_state']
check('restore_all76', len(parent) == 76 and parent == science['restored_parent_state'] and science['parent_restored_bitwise'])
check('six_state_observations', len(science['parameter_state_observations']) == 6 and all(x['fields'] == 76 and x['completed'] == 1 for x in science['parameter_state_observations']))
for stage in science['stage_parameter_states']:
    check('stage_other_parameters.' + stage['label'], {k:v for k,v in stage['state'].items() if k != 'lm_head.weight'} == {k:v for k,v in parent.items() if k != 'lm_head.weight'})
    check('stage_expected_head.' + stage['label'], stage['state']['lm_head.weight'] == stage['expected_head_identity'] and stage['matches_bound_selected_state'])
records = {r['call_id']:r for r in science['forward_records']}
check('88_unique_records', len(records) == 88 and set(records) == set(range(1, 89)))
check('1136_positions', sum(r['input_length'] for r in records.values()) == 1136)
check('88_returned', all(r['returned'] and r['validated'] and r['input_length'] == len(r['input_ids']) for r in records.values()))
protections = {p['call_id']:p for p in science['exposed64_protection']}
check('64_unmeasured_difference', len(protections) == 64 and all(p['max_abs_difference_exact'] is None and p['reason'] == 'full_unedited_coordinate_identity_failed' and not p['three_coordinate_bound_applied'] for p in protections.values()))
actual_rows = []
payloads = {}
for stage, meta in science['stage_artifacts'].items():
    path = science_dir / meta['path']
    check('npz_file.' + stage, identity(path) == {'bytes':meta['bytes'], 'sha256':meta['sha256']})
    with zipfile.ZipFile(path) as z:
        check('npz_members.' + stage, sorted(z.namelist()) == ['call_ids.npy', 'hidden.npy', 'logits.npy'] and z.testzip() is None)
        arrays = {}
        for name in ('call_ids', 'hidden', 'logits'):
            header, payload = npy_payload(z.read(name + '.npy'))
            bound = meta['arrays'][name]
            check('npy_identity.' + stage + '.' + name, len(payload) == bound['bytes'] and digest(payload) == bound['sha256'] and list(header['shape']) == bound['shape'])
            check('npy_dtype.' + stage + '.' + name, header['descr'] == ('<i8' if name == 'call_ids' else '<f4'))
            arrays[name] = payload
    payloads[stage] = arrays
    ids = [v[0] for v in struct.iter_unpack('<q', arrays['call_ids'])]
    for i, call_id in enumerate(ids):
        row = records[call_id]
        hidden = arrays['hidden'][i*512:(i+1)*512]
        logits = arrays['logits'][i*201216:(i+1)*201216]
        check('row_hash.' + str(call_id), digest(hidden) == row['hidden_sha256'] and digest(logits) == row['logits_sha256'] and row['stage'] == stage)
        values = struct.unpack('<50304f', logits)
        check('row_finite.' + str(call_id), all(math.isfinite(v) for v in values))
        winner = max(range(50304), key=values.__getitem__)
        result = {'call_id':call_id, 'label':row['label'], 'argmax':winner}
        if 'metrics' in row:
            metric = row['metrics']
            target = metric['target']
            competitor = max((j for j in range(50304) if j != target), key=values.__getitem__)
            margin = Fraction(values[target]) - Fraction(values[competitor])
            check('row_margin.' + str(call_id), winner == metric['argmax'] and competitor == metric['competitor'] and margin == Fraction(int(metric['margin_exact']['numerator']), int(metric['margin_exact']['denominator'])) and (margin >= 1) == metric['margin_at_least_one'])
            result.update(target=target, competitor=competitor, margin={'numerator':str(margin.numerator), 'denominator':str(margin.denominator)}, margin_at_least_one=margin >= 1)
        else:
            check('row_protection_argmax.' + str(call_id), winner == protections[call_id]['after_argmax'])
        actual_rows.append(result)
check('teacher_free_payload_equal', all(payloads['kl_teacher'][name] == payloads['kl_free'][name] for name in ('hidden','logits')))
check('route_counts', science['gate_work']['parent_routes'] == 64 and science['gate_work']['candidate_routes'] == 24 and science['gate_work']['cell_routes'] == [2]*12)
check('route_correct_all88', len(science['golden_comparisons']) == 88 and all(r['selected_cell_matches_reference'] for r in science['golden_comparisons']))
check('historical_hidden_and_outside_all_unequal', all(r['hidden_bitwise_equal'] is False and r['outside_bitwise_equal'] is False for r in science['golden_comparisons']))
check('four_complete_sequences', len(science['free']) == 4 and all(r['generated_ids'] == r['target_ids'] and r['exact_sequence_including_eos'] and r['stopped_on_eos'] for r in science['free']))
check('two_of_seven_science_gates', len(science['scientific_gates']) == 7 and sum(science['scientific_gates'].values()) == 2)
failed_teacher = [r for r in actual_rows if r['call_id'] <= 12 and not r['margin_at_least_one']]
check('three_failed_teacher_margins', [r['call_id'] for r in sorted(failed_teacher,key=lambda x:x['call_id'])] == [1,8,10])
phase_cost = sum((Decimal(str(x['whole_owned_cpu_seconds'])) for x in receipt['phases']), Decimal(0))
report = {'schema':'pft.native88.v5.saved-record-root-review.v1', 'status':'PASSED_RECORD_INTEGRITY_SCIENTIFIC_GATES_FAILED', 'run_id':53131664879, 'commit':'679bf66f98afc4201b6b7090b564e41a021923b9', 'checks':CHECKS, 'check_count':len(CHECKS), 'science_forward_calls':88, 'science_input_positions':1136, 'review_model_calls':0, 'review_product_imports':0, 'review_new_candidates':0, 'source_files_unchanged':{'supply_bound_files':24,'science_bound_files':15,'science_freeze_files':1}, 'raw_npz_rows_checked':88, 'raw_npz_margin_rows_checked':24, 'raw_teacher_failed_margins':sorted(failed_teacher,key=lambda x:x['call_id']), 'scientific_gates':science['scientific_gates'], 'history_comparison_scope':'The previous environment gold failed; no causal attribution to edited weights or hardware follows without a matched parent.', 'protection_scope':'All 64 exact maximum differences are null after the outside-coordinate identity gate failed. This does not measure 64 numerical threshold violations.', 'actual_rows':sorted(actual_rows,key=lambda x:x['call_id']), 'science_inner_wait4':{'cpu_seconds':outer['whole_child_tree_cpu_seconds'],'wall_seconds':outer['whole_child_tree_wall_seconds'],'peak_rss_kib':outer['waited_process_peak_rss_kib']}, 'actions_seven_phase_cpu_seconds':str(phase_cost), 'actions_phase_costs':[{k:v for k,v in p.items() if k in ('name','whole_owned_cpu_seconds','wall_seconds_through_cleanup','raw_wait4_peak_rss_max_kib')} for p in receipt['phases']], 'actions_owner_prefix_cost':receipt['owner_cost_before_final_receipt'], 'review_cost_before_receipt':{'self_cpu_seconds':time.process_time()-START_CPU,'wall_seconds':time.monotonic()-START_WALL,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}, 'cost_scope':'Actions science wait4 includes the inner science child; never add inner CPU again. Setup, checkout, upload, and overall network/provider monetary cost remain outside these counters.'}
(ROOT / 'ROOT_SAVED_RECORD_REVIEW_V5.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({k:report[k] for k in ('status','check_count','raw_npz_rows_checked','raw_npz_margin_rows_checked','raw_teacher_failed_margins','actions_seven_phase_cpu_seconds','review_cost_before_receipt')},ensure_ascii=False))
