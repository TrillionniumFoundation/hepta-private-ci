"""Peer byte/AST/JSON equality checks only; no imported candidate or arithmetic."""
import ast
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

BASE = Path('/workspace/library-files/hepta_private_ci_29c21622_work')
SOURCE = BASE / 'ndu_theory/actual_attribution_method_v1'
DELIVERY = BASE / 'ndu_theory/actual_attribution_method_v1_delivery'
OUT = Path(__file__).resolve().parent
checks, reads = [], {}

def need(ok, label):
    if not ok:
        raise ValueError(label)
    checks.append(label)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def unique(pairs):
    out = {}
    for k, v in pairs:
        if k in out:
            raise ValueError('Duplicate original key ' + k)
        out[k] = v
    return out

def obj(raw):
    return json.loads(raw, object_pairs_hook=unique)

def read(path):
    a = path.lstat()
    need(stat.S_ISREG(a.st_mode), 'Regular original ' + str(path))
    raw = path.read_bytes()
    b = path.lstat()
    need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns,a.st_ctime_ns) ==
         (b.st_dev,b.st_ino,b.st_size,b.st_mtime_ns,b.st_ctime_ns),
         'Stable original ' + str(path))
    reads[str(path)] = pin(raw)
    return raw

def unwrap(raw):
    value = obj(raw)
    if 'content' not in value:
        return value
    need(value.get('isError') is False, 'Original normal transport has no error')
    values = [v['text'] for v in value['content'] if v.get('type') == 'text']
    need(len(values) == 1, 'One complete original normal text')
    return obj(values[0])

def save(name, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    with (OUT / name).open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())

manifest_raw = read(SOURCE / 'SOURCE_MANIFEST.json')
need(pin(manifest_raw) == {'bytes':3911,'sha256':'3fc6fd5a0c32557e39cc2190b1a11f956db283d741c6413e9094281360d06fd6'}, 'Frozen input manifest')
manifest = obj(manifest_raw)
raws = {}
for name, identity in manifest['files'].items():
    need(not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts, 'Relative source member ' + name)
    raw = read(SOURCE / name)
    need(pin(raw) == identity, 'Manifest member exact ' + name)
    raws[name] = raw
    if name.endswith('.py'):
        ast.parse(raw, filename=name)
        need(True, 'AST only; no import or execution ' + name)
need(len(raws) == manifest['payload_count'] == 28, 'All 28 frozen payloads')
handoff = obj(read(DELIVERY / 'HANDOFF.json'))
need(handoff['source_manifest'] == pin(manifest_raw), 'Author handoff source pin')
need(handoff['new_helper_status'] == 'SOURCE_ONLY_NOT_EXECUTED' if 'new_helper_status' in handoff else handoff['new_bound_helper']['status'] == 'AST_ONLY_NOT_RUN_NOT_QUALIFIED', 'Author preserves unexecuted helper status')
whole = read(DELIVERY / 'COMPLETE_REVIEW.original.zip')
need(pin(whole) == {k:handoff['complete_zip'][k] for k in ('bytes','sha256')}, 'Complete package whole pin')
with zipfile.ZipFile(io.BytesIO(whole)) as z:
    names = z.namelist()
    need(len(names) == len(set(names)) == 29, 'Exactly 29 unique original package members')
    expected = dict(raws, **{'SOURCE_MANIFEST.json':manifest_raw})
    need(set(names) == set(expected), 'Package closes manifest and every payload')
    for n in names:
        info = z.getinfo(n)
        need(not info.is_dir() and not info.flag_bits & 1, 'Regular unencrypted member ' + n)
        v = z.read(n)
        need(len(v) == info.file_size and v == expected[n], 'Full CRC/EOF and exact member bytes ' + n)

actual = {n:obj(raws['originals/' + n + '.original.json']) for n in
          ('PROJECT','TRIAL','RESULT','INTERPRETATION','PROCESS','RECEIPT','ACTUAL_NORMAL')}
start, status, logs = [unwrap(raws['originals/ACTUAL_' + n + '.original.json']) for n in ('START','STATUS','LOGS')]
need(start['job']['id'] == status['job_id'] == logs['job_id'] == '1a2bee58d97-49c7-dca8', 'One existing actual attribution job')
for k in ('args','cwd','executable','host','idempotency_key'):
    need(start['job'][k] == actual['ACTUAL_NORMAL'][k], 'Exact request/start field ' + k)
need(status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete'] is True and status['output_durable'] is True and status['timed_out'] is False and status['cancelled'] is False, 'Existing normal terminal success, not new execution')
for name in ('stdout','stderr'):
    row = logs[name]; v = bytes.fromhex(row['bytes_hex'])
    need(row['offset'] == 0 and row['eof'] is True and row['size'] == row['next_offset'] == len(v), 'Complete saved ' + name)
    need(status['log_bytes'][name]['seen'] == status['log_bytes'][name]['stored'] == len(v) and status['log_truncated'][name] is False and status['log_errors'][name] is None, 'Saved status/log closure ' + name)
need(bytes.fromhex(logs['stdout']['bytes_hex']) == raws['originals/RECEIPT.original.json'] and logs['stderr']['size'] == 0, 'Actual stdout is exact receipt original; empty stderr')
need(actual['RECEIPT']['passed'] is True and actual['RECEIPT']['error'] is None and actual['RECEIPT']['preservation_errors'] == [] and actual['RECEIPT']['analysis_calls'] == 1 and actual['RECEIPT']['result'] == pin(raws['originals/RESULT.original.json']), 'Existing receipt/result exact identity')
need(actual['PROCESS']['analysis_returned'] is True and actual['PROCESS']['analysis_calls'] == 1 and actual['PROCESS']['error'] is None and actual['PROCESS']['new_model_native_codec_target_calls'] == 0, 'Saved one-analysis scope')
for i, name in enumerate(('J_raw','H_T','H_I','H_A','H_V')):
    result = actual['RESULT']['columns'][name]
    interp = actual['INTERPRETATION']['rows'][name]
    need(result['saved_conditional_word_dot'] == interp['dot'] == actual['PROJECT']['proposal']['conditional_actual_delta_slopes']['exact_original_word_slopes'][i]['exact_fraction'], 'Saved exact dot words ' + name)
    need(result['actual_word_delta'] == interp['actual_word_delta'] == actual['TRIAL']['decision']['exact_word_differences'][i], 'Saved endpoint difference words ' + name)
    for field, letter in (('hard_atom_change_at_trial_controls','A'),('fixed_hard_control_step_minus_saved_dot','B'),('difference_of_F64_to_word_real_definition_gaps','C')):
        need(result[field] == {k:interp[letter][k] for k in ('lo','hi')}, 'Same saved interval endpoints ' + name + '.' + letter)
need(actual['TRIAL']['decision']['decision'] == 'HOLD_ENDPOINT_COMPARISON' and actual['TRIAL']['decision']['four_H_floors'] == [True,False,True,True], 'Original decision remains HOLD')
need(actual['INTERPRETATION']['input'] == pin(raws['originals/RESULT.original.json']) and actual['INTERPRETATION']['new_corner_or_interval_kernel_calls'] == 0 and actual['INTERPRETATION']['old_decisions_changed'] is False, 'Existing interpretation scope unchanged')

plan = obj(raws['NEXT_SOURCE_PLAN.json'])
need(plan['status'] == 'SOURCE_ONLY_RESEARCH_DESIGN_NOT_AN_EXECUTABLE_NORMAL' and plan['new_source']['executed'] is False and plan['optional_four_quality_chord_research']['not_started'] is True and plan['optional_four_quality_chord_research']['maximum_new_candidates'] == 2 and plan['optional_four_quality_chord_research']['resource_normal'] is None, 'Future two-candidate design is not an executed or admitted normal')
report = {'schema':'ndu.actual-attribution-method-peer-metadata.v1','passed':True,
          'checks':checks,'check_count':len(checks),'readset':reads,
          'source_payloads':28,'complete_delivery_members':29,'AST_only_files':8,
          'existing_saved_normal_chains_checked':1,
          'new_scientific_or_bound_or_reader_or_interpreter_calls':0,
          'new_H_calls':0,'Git_ref_commit_tree_writes':0,
          'interval_arithmetic_or_saved_rational_arithmetic_recomputed':False,
          'large_corner_archives_reopened':False}
save('METADATA_CHECKS.json',report)
print(json.dumps({'checks':len(checks),'files':len(reads),'source_payloads':28,'package_members':29,'AST':8,'new_math_or_candidate_calls':0}))
