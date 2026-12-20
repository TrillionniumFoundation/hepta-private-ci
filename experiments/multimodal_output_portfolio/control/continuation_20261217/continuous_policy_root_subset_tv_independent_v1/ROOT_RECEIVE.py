import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUT = BASE / 'actual_one'
checks = 0


def check(ok, label):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(label)


def read(path):
    return json.loads(Path(path).read_bytes())


def pin(path):
    p = Path(path)
    b = p.read_bytes()
    return {'name': p.name, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
            'git_blob': hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()}


def f(value):
    return F(int(value[0]), int(value[1]))


obs = read(BASE / 'ROOT_EXECUTION_OBSERVATIONS.json')
terminal = obs['original_terminal']
end = json.loads(terminal['output'])
check(obs['original_launch']['session_id'] == 25036 and obs['original_launch']['chunk_id'] == 'f311c6', 'unique original launch')
check(terminal['exit_code'] == 0 and terminal['chunk_id'] == 'ce84c6', 'normal actual terminal')
check(end['status'] == 'COMPLETE_INDEPENDENT_ROOT_TV_DUAL_AND_ZERO_SUPPORT_RECEPTION' and end['publication_complete'], 'complete work')
names = ['ADMISSION.json', 'MATRIX_CHECK.json', 'DUAL_CHECK.json', 'ZERO_SUPPORT_CHECK.json', 'GAPS_CHECK.json', 'RESULT.json', 'RECEIPT.json', 'MANIFEST.json']
check({p.name for p in OUT.iterdir()} == set(names), 'complete exact namespace')
pins = [pin(OUT / n) for n in names]
check(len(pins) == end['files'] == 8 and sum(p['bytes'] for p in pins) == end['bytes'] == 430577, 'all original bytes')
manifest = read(OUT / 'MANIFEST.json')['files']
check(len(manifest) == 7, 'manifest length')
for row in manifest:
    own = next(p for p in pins if p['name'] == row['name'])
    check(row == {k: own[k] for k in ['name', 'bytes', 'sha256']}, 'manifest exact content')
spec = read(BASE / 'INPUT.json')
for role, row in [('source', spec['source'])] + list(spec['files'].items()):
    own = pin(row['path'])
    check(own['bytes'] == row['bytes'] and own['sha256'] == row['sha256'], role + ' postimage')
receipt = read(OUT / 'RECEIPT.json')
result = read(OUT / 'RESULT.json')
check(receipt['exit_code'] == result['exit_code'] == 0 and result['complete'], 'complete result/receipt')
check(result['all_source_and_input_postimages_equal'] and receipt['all_source_and_input_postimages_equal'], 'source postimages')
for key, value in spec['fixed_menu'].items():
    check(receipt['counts'][key] == result['counts'][key] == end['counts'][key] == value, 'complete fixed work ' + key)
check(receipt['CPU_seconds'] <= 28 and receipt['wall_seconds'] <= 43 and receipt['maxrss_bytes'] <= 536870912, 'actual original budget')
zero = read(OUT / 'ZERO_SUPPORT_CHECK.json')['result']
dual = read(OUT / 'DUAL_CHECK.json')['result']
check(len(zero['all560_actual_rows']) == 560 and len(zero['retained_z3624']) == 3624, 'all multipliers')
for i, row in enumerate(zero['all560_actual_rows'], 3624):
    check(row['F_index'] == i and f(row['repaired_multiplier']) == 0 and f(row['clipped_numeric_multiplier']) == 0, 'exact appended zero')
for value in zero['retained_z3624']:
    check(f(value) >= 0, 'original nonnegative multiplier')
check(zero['retained_y232'] == dual['all232_y_original'] and zero['retained_z3624'] == dual['all4184_z_repaired'][:3624], 'same retained dual')
check(zero['all424_original_LP_columns'] == dual['all424_columns_after'], 'identical columns after drop')
check(zero['same_exact_raw_upper'] == dual['exact_raw_upper'] and zero['valid_dual_for_original_LP_without_TV_rows'], 'same original LP upper')
check(not zero['TV_rows_globally_redundant_proved'] and not zero['old_or_new_LP_optimum_proved'], 'limited zero support conclusion')
gaps = read(OUT / 'GAPS_CHECK.json')['result']
check(gaps['profiles'] == result['profile_gaps'] and len(gaps['profiles']) == 3, 'all profiles')
for row in gaps['profiles']:
    high = f(row['selected_global_upper'])
    low = f(row['accepted_strict_lower_unchanged'])
    check(high >= low and f(row['certified_optimality_gap_interval']['lo']) == 0 and f(row['certified_optimality_gap_interval']['hi']) == high-low, 'rigorous gap')
normal = {
    'schema': 'hepta.root.tv-independent-normal.v1', 'complete': True,
    'original_launch_chunk': 'f311c6', 'original_session': 25036, 'normal_terminal_chunk': 'ce84c6', 'normal_exit_code': 0,
    'source': spec['source'], 'input': pin(BASE / 'INPUT.json'), 'files': pins, 'file_count': 8, 'total_bytes': 430577,
    'ROOT_reception_checks': checks, 'independent_receiver_counts': end['counts'],
    'CPU_seconds': receipt['CPU_seconds'], 'wall_seconds': receipt['wall_seconds'], 'maxrss_bytes': receipt['maxrss_bytes'],
    'all_source_and_input_postimages_equal': True,
    'all560_repaired_multipliers_exactly_zero': True,
    'new_upper_also_valid_for_original_LP_without_TV_rows': True,
    'bound_improvement_attribution': 'stronger exact dual value; a positive contribution of TV constraints is not established',
    'all560_constraints_globally_redundant_proved': False,
    'LP_optimum_or_neural_global_optimum_proved': False,
    'profiles': gaps['profiles'], 'new_model_or_LP_executions': 0,
    'new_endpoint_repair_lower_joined_here': False,
}
(BASE / 'ROOT_NORMAL.json').write_text(json.dumps(normal, ensure_ascii=False, indent=2) + '\n')
print(json.dumps({'normal': pin(BASE / 'ROOT_NORMAL.json'), 'checks': checks, 'CPU': receipt['CPU_seconds'], 'wall': receipt['wall_seconds'], 'upper_approx': float(f(gaps['profiles'][2]['selected_global_upper']))}))
