"""Root review of the complete T recovery; no candidate or scientific imports."""
import ast
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import struct
from fractions import Fraction as F
import zipfile

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
SOURCE = BASE / 'repo_audit_text_block_actual_readonly_v2'
CHECKS = []

def check(ok, label):
    CHECKS.append({'check': label, 'passed': bool(ok)})
    if not ok:
        raise ValueError(label)

def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def jread(p):
    return json.loads(Path(p).read_bytes())

def tool(p):
    x = jread(p)
    check(not x.get('isError'), 'Tool success ' + str(p))
    return x.get('structuredContent') or json.loads(x['content'][0]['text'])

def decode(x):
    if isinstance(x, list):
        return [decode(v) for v in x]
    if not isinstance(x, dict):
        return x
    if 'dict_items' in x:
        rows = [(decode(k), decode(v)) for k, v in x['dict_items']]
        check(len(dict(rows)) == len(rows), 'Typed unique dictionary')
        return dict(rows)
    if 'tuple' in x:
        return tuple(decode(v) for v in x['tuple'])
    if 'f64_hex' in x:
        v = float.fromhex(x['f64_hex'])
        check(struct.pack('<d', v).hex() == x['raw_le_hex'], 'F64 word identity')
        return v
    if set(x) == {'numerator', 'denominator'}:
        return F(int(x['numerator']), int(x['denominator']))
    if 'raw_hex' in x:
        raw = bytes.fromhex(x['raw_hex'])
        check(x['dtype'] == '<f8' and len(raw) == 8 * math.prod(x['shape']), 'F64 array shape')
        return tuple(v for (v,) in struct.iter_unpack('<d', raw))
    return {k: decode(v) for k, v in x.items()}

def ce(logs, values):
    terms = [p - 4*v for p, v in zip(logs, values)]
    a = max(terms)
    return -(a + math.log(math.fsum(math.exp(t-a) for t in terms))) / 4

def main():
    handoff = jread(SOURCE/'FINAL_HANDOFF.json')
    check(identity((SOURCE/'FINAL_HANDOFF.json').read_bytes()) == {
        'bytes': 13316, 'sha256': '19c0e171b5c6c7dbc0e21321e585e97aff2837ab41bf7bca4bf369e55d50e7a3'}, 'Frozen complete handoff')
    index = jread(SOURCE/'PUBLICATION_INDEX.json')
    for row in index['files']:
        check(identity(Path(row['path']).read_bytes()) == {k: row[k] for k in ('bytes','sha256')}, 'Local complete member ' + row['name'])
    packed = (SOURCE/'first_readback_v2.original.zip.gz').read_bytes()
    check(identity(packed) == {k: handoff['complete69_archive']['gzip'][k] for k in ('bytes','sha256')}, 'Complete gzip SHA')
    raw = gzip.decompress(packed)
    check(identity(raw) == {k: handoff['complete69_archive']['original'][k] for k in ('bytes','sha256')}, 'Complete original ZIP SHA')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = z.namelist()
        mf = json.loads(z.read('FILE_MANIFEST.json'))['files']
        check(len(names) == len(set(names)) == 69 and set(names) == set(mf)|{'FILE_MANIFEST.json'}, 'Exact archive member set')
        for name in names:
            check(not Path(name).is_absolute() and '..' not in Path(name).parts, 'Safe archive name ' + name)
            b = z.read(name)  # Complete read checks ZIP CRC and EOF.
            if name in mf:
                check(identity(b) == mf[name], 'Complete archive SHA/CRC ' + name)
            check((SOURCE/'actual_readback'/name).read_bytes() == b, 'Extracted original bytes ' + name)
    status = tool(SOURCE/'ACTUAL_STATUS.tool.json')
    logs = tool(SOURCE/'ACTUAL_LOGS.tool.json')
    check(status['job_id'] == logs['job_id'] == '1a2b6285272-d253-3ac95' and status['state'] == 'succeeded' and status['exit_code'] == 0, 'Readonly normal succeeded')
    check(status['output_complete'] and status['output_durable'] and not status['automatic_retry'], 'Readonly output complete durable no retry')
    for stream, size in [('stdout',262),('stderr',0)]:
        s = logs[stream]
        b = bytes.fromhex(s['bytes_hex'])
        check(s['offset'] == 0 and s['eof'] and s['size'] == s['next_offset'] == len(b) == size and status['log_bytes'][stream] == {'seen':size,'stored':size}, 'Full durable ' + stream)
        check((SOURCE/(stream+'.original.bin')).read_bytes() == b, 'Original ' + stream)
    archived = SOURCE/'actual_readback'
    original_status = tool(archived/'normal_and_authority/NORMAL_STATUS.tool.json')
    original_receipt = jread(archived/'originals/science.RECEIPT.json')
    check(original_status['job_id'] == '1a2b61ca61a-d253-3a9f9' and original_status['state'] == 'failed' and original_status['exit_code'] == 1, 'Original science failure retained')
    check(original_receipt['error']['type'] == 'MemoryError' and original_receipt['archive']['preservation_passed'] is False and original_receipt['archive']['verification'] is None and original_receipt['archive']['errors'][0]['type'] == 'MemoryError', 'Both original MemoryErrors retained')
    result = jread(archived/'READBACK_RESULT.json')
    check(result['passed'] and result['new_scientific_calls'] == result['new_target_source_reads'] == 0 and result['original_failure_relabelled'] is False, 'Readonly scope')
    check((result['captures'],result['events'],result['frames'],result['groups'],result['named_calls_actual_recorded_durable']) == (3063,2,3065,101,1208), 'Complete retained operation totals')
    mf = jread(SOURCE/'source/SOURCE_MANIFEST.json')['files']
    for name, pin in mf.items():
        b = (SOURCE/'source'/name).read_bytes()
        check(identity(b) == pin, 'Readonly source pin ' + name)
        if name.endswith('.py'):
            ast.parse(b)
    objs = decode(jread(archived/'ALL6_MODE_COMPLETE_OBJECTIVE_WORDS.json'))
    summary = jread(archived/'SIX_MODE_OUTCOME.json')
    max_residual = 0.
    for mode, v in objs.items():
        check(v['recursive_ndu'].hex() == summary['fixed_objectives'][mode]['NDU_hex'] and v['external_ce'].hex() == summary['fixed_objectives'][mode]['CE_hex'], 'Outcome exact words ' + mode)
        for row in v['rows']:
            r = abs(ce(row['raw_action_log_policy'], row['action_values']) - row['node_value'])
            max_residual = max(max_residual,r)
            check(r < 2**-45, 'Independent stable action CE ' + str((mode,row['ordinal'])))
            check(row['node_value']-row['root_fixed'] == row['recursive_context'], 'Root fee once ' + str((mode,row['ordinal'])))
        for key, field in [('recursive_context','recursive_ndu'),('external_context','external_ce')]:
            r = abs(ce([-math.log(2)]*2,[s[key] for s in v['rows']]) - v[field])
            max_residual = max(max_residual,r)
            check(r < 2**-45, 'Independent context CE ' + mode+field)
    lp = jread(archived/'EXACT_LP_MARGIN_AND_REALIZATION.json')
    shared = lp['shared_T']; direct = lp['strong_direct_T']
    margins = [F(int(a['numerator']),int(a['denominator'])) for a in shared['exact_margin_values']]
    check(len(margins) == 3720 and min(margins) > 0 and shared['supported'], '3720 saved exact shared margins positive')
    check(direct['solver_status'] == 0 and direct['solver_success'] and not direct['supported'] and direct['fallback_to_zero'] and direct['exact_margin_values'] == [], 'Direct original fallback is not optimized baseline')
    for i in handoff['Direct_exact_rejection']['indices']:
        check(F.from_float(float.fromhex(handoff['Direct_exact_rejection']['float_hex'])) - 4 == F(3135,1125899906842624), 'Exact returned out-of-box word '+str(i))
    report = {'schema':'ndu.T.root-complete-recovery-review.v1','passed':True,
        'source_handoff':identity((SOURCE/'FINAL_HANDOFF.json').read_bytes()),
        'local_publication_files':len(index['files']), 'complete_archive_members':69,
        'original_science_status':'FAILED','independent_readonly_status':'succeeded',
        'checks':len(CHECKS),'new_model_LP_codec_score_native_target_calls':0,
        'stable_CE_recalculation_max_F64_residual':max_residual,
        'stable_CE_recalculation_is_not_IEEE_error_enclosure':True,
        'review_scope':'Complete local archive/normal/word review; original remote all-graph physical audit remains independently authored.',
        'all_original_blockers_closed':False,'whole_project_generalization_proved':False}
    (ROOT/'RESULT.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
    (ROOT/'CHECKS.json').write_text(json.dumps(CHECKS,indent=2,sort_keys=True)+'\n')
    print(json.dumps(report,sort_keys=True))

if __name__ == '__main__':
    main()
