"""After-only original-byte binding. No F64/Fraction arithmetic or solver/model import."""
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time
import zipfile

ROOT = Path('/workspace/scratch/601614ff46a5')
HERE = ROOT / 'neuron_fkeep_v85_recovery_v89/two_row_analytic_v93'
OUT = HERE / 'old99_byte_binding_revision02_actual'
FILES = {
    'preparation': ('neuron_semantic_main_delta_v73/full18545_input_slot_mapping_v80/recovered_preparation/Hepta_Q147_Exact_Opposed_Diagnostic_Frozen_Preparation_20261221.private.zip', 7448981, '6244df490305fd8d4dfa388a32414fcf933e9daf807191217d1f1a683b1fee54'),
    'dual': ('neuron_semantic_workspace_closeout_v78/Q147_V78_V79_Closed_Inputs_Receipts_Results_Private.zip', 4330821, 'c2a6a627a7bda7fcc3a5d826f9226528ae9d1978bad9e2030dea11e02b7ce391'),
    'precheck': ('neuron_fkeep_v85_recovery_v89/local_carrier_v89/actual_execution/collection/DUAL_PRECHECK.json', None, None),
    'v84': ('neuron_fkeep_v85_recovery_v89/two_row_analytic_v93/V84_RESULT.original.json', 2646, '625153554161156e85ae780ffd4888426ee55ef7c474e9dd5fd091aa48adc0de'),
    'q147': ('neuron_fkeep_v85_recovery_v89/two_row_source_v92/actual/ORIGINAL_R3_Q147.f64le', 1176, None),
}
COUNTS = {'F64_decodes': 0, 'Fraction_decodes': 0, 'weighted_products': 0,
          'adjoint_or_rank_recomputations': 0, 'feature_or_model_calls': 0,
          'solver_or_candidate_calls': 0, 'reconstructed_original_records': 0,
          'original_rational_length_headers': 0, 'all_preparation_input_hashes': 0,
          'weight_byte_bindings': 0}

def need(ok, why):
    if not ok:
        raise ValueError(why)

def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def same(raw, expected):
    return pin(raw) == {k: expected[k] for k in ('bytes', 'sha256')}

def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def primitive(x):
    if type(x) is bytes:
        return dict(pin(x), hex=x.hex())
    if type(x) is dict:
        return {k: primitive(v) for k, v in x.items()}
    if type(x) in (tuple, list):
        return [primitive(v) for v in x]
    return x

def bound_local(role, spec):
    relative, size, sha = FILES[role]
    item = spec['inputs'][role]
    need(item['path'] == str(ROOT / relative), 'fixed input path ' + role)
    fd = os.open(item['path'], os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(st.st_size == item['bytes'] and st.st_size <= 8 * 1048576, 'bounded input ' + role)
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(st.st_size + 1)
    finally:
        os.close(fd)
    need(same(raw, item), 'whole input bytes ' + role)
    if size is not None:
        need(len(raw) == size, 'fixed input size ' + role)
    if sha is not None:
        need(pin(raw)['sha256'] == sha, 'fixed input digest ' + role)
    return raw

def write(name, raw):
    need('/' not in name and len(raw) <= 256 * 1024, 'bounded output')
    fd = os.open(OUT / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    try:
        at = 0
        while at < len(raw):
            n = os.write(fd, raw[at:])
            need(n > 0, 'positive output progress')
            at += n
        os.fsync(fd)
    finally:
        os.close(fd)
    need((OUT / name).read_bytes() == raw, 'output whole readback')
    return dict(name=name, **pin(raw))

def budget():
    need(time.process_time() <= 3.75 and time.monotonic() - START < 12,
         'after-only byte-binding cooperative boundary')

def member(z, name, expected=None):
    info = z.getinfo(name)
    need(not info.is_dir() and info.file_size <= 4 * 1048576, 'bounded zip member')
    raw = z.read(info)
    if expected is not None:
        need(same(raw, expected), 'same retained member ' + name)
    return raw

def run(spec):
    raw_files = {role: bound_local(role, spec) for role in FILES}
    manifest = {'input_files': {k: pin(v) for k, v in raw_files.items()}}
    prep = zipfile.ZipFile(io.BytesIO(raw_files['preparation']))
    dual = zipfile.ZipFile(io.BytesIO(raw_files['dual']))
    need(len(prep.infolist()) == 373 and len(prep.namelist()) == len(set(prep.namelist())), 'fixed preparation entries')
    prefix = 'V78_COMPLETE_TREE/science/actual/wsp601614-q147-semantic-support-taps-workspace-20261220-v78/execution_inputs/inputs/'
    expected = json.loads(member(prep, 'preparation/INPUTS_FROZEN.json'))
    need(len(expected['inputs']) == 335, 'fixed original input count')
    # Hash all original input bytes, one member at a time. Do not parse matrix words.
    for name, item in expected['inputs'].items():
        member(prep, 'original/input/' + name, item)
        COUNTS['all_preparation_input_hashes'] += 1
        budget()
    def prep_raw(name):
        return member(prep, 'original/input/' + name, expected['inputs'][name])
    def prep_obj(name):
        return json.loads(prep_raw(name))
    def dual_raw(name):
        return member(dual, prefix + name)

    index_raw = dual_raw('proof/OUTPUT_INDEX.json')
    index = json.loads(index_raw)
    indexed = {r['name']: r for r in index['files']}
    result_raw = dual_raw('proof/RESULT.json')
    result = json.loads(result_raw)
    receipt = json.loads(dual_raw('proof/PROCESS_RECEIPT.json'))
    retained = {r['relative_path']: r for r in receipt['retained_outputs']}
    need(result['scientific_completed'] and not result['errors'] and not result['denied_events'], 'completed inherited result')
    need(result['key'] == receipt['scientific_key'] == 'wsp601614-q147-multirow-ipm-farkas-20261221-v1', 'original proof key')
    need(all(receipt[k] for k in ('overall_passed', 'scientific_completed', 'collection_complete', 'full_scientific_manifest_verified', 'ending_source_readback_passed')), 'original proof receipt')
    need(same(index_raw, result['output_index']), 'original index bound by original result')
    need(same(index_raw, retained['scientific/OUTPUT_INDEX.json']) and same(result_raw, retained['scientific/RESULT.json']), 'same original retained outputs')
    def proof(name):
        raw = dual_raw('proof/' + name)
        need(same(raw, indexed[name]) and same(raw, retained['scientific/' + name]), 'proof original byte pins ' + name)
        return raw, json.loads(raw)
    proof_raw, inherited = proof('INDEPENDENT_FARKAS_RESULT.json')
    primary_raw, primary = proof('PRIMARY_EXACT_REFINEMENT_RESULT.json')
    support = inherited['positive_support']
    identities = inherited['support_identity_references']
    need(len(support) == len(identities) == 99 and support == primary['exact_positive_support'] == primary['original_selected_support'], 'same exact support order')
    need(inherited['independent_all147_adjoints_zero'] and inherited['normalization_exact'] == '1'
         and inherited['layers']['O']['g_sign'] == 1, 'inherited exact facts, not recomputed')

    common_raw = prep_raw('common/COMMON_REST.zip')
    common = zipfile.ZipFile(io.BytesIO(common_raw))
    contract_raw = member(common, 'original/SHARED_EXACT_CONTRACT.zip', expected['original_contract'])
    ids = member(common, 'original/SHARED_ROW_IDENTITIES.i32le', expected['original_identities'])
    contract_zip = zipfile.ZipFile(io.BytesIO(contract_raw))
    scalar = member(contract_zip, 'EXACT_VALUES.rationals', expected['original_scalar_member'])
    meta_raw = member(contract_zip, 'CONTRACT.json', expected['contract_metadata'])
    meta = json.loads(meta_raw)
    need(meta['rational_ranges']['active_original_rhs'] == [0, 13165], 'same original exact RHS prefix')
    need(meta['parameter_layout_f64_words'] == {'q0':[0,147], 'lower':[147,294], 'upper':[294,441], 'B49':[441,490], 'parent196':[490,686]}, 'same 686 parameter word roles')
    need(scalar[:8] == b'HQ147FR1' and struct.unpack_from('<I', scalar, 8)[0] == 38483, 'same rational byte codec')
    offsets, at = [], 12
    for i in range(38483):
        need(at + 9 <= len(scalar), 'complete length header')
        sign, ns, ds = struct.unpack_from('<BII', scalar, at)
        end = at + 9 + ns + ds
        need(sign in (0,1) and ds > 0 and end <= len(scalar), 'complete scalar extent')
        if i < 13165:
            offsets.append((at,end))
        at = end
        COUNTS['original_rational_length_headers'] += 1
    need(at == len(scalar), 'whole rational byte EOF')

    problem = prep_obj('scientific/JOINT_LP_ACTUAL_PROBLEM.json')
    need(problem['rows'] == 18251 and problem['columns'] == 148 and len(problem['matrix_pages']) == 72, 'same saved problem')
    joint_index = prep_obj('scientific/JOINT_ROBUST_ROWS_INDEX.json')
    new_index = prep_obj('scientific/NEW_COMPARISON_ROWS_INDEX.json')
    joint_parts = {r['first_row']//256: r for r in joint_index['parts']}
    new_parts = {r['first_row']//256: r for r in new_index['parts']}
    def jsonl_row(index, ordinal):
        item = index[ordinal//256]
        raw = prep_raw('scientific/' + item['name'])
        need(same(raw,item), 'same saved identity page')
        lines = raw.splitlines(keepends=True)
        need(len(lines) == item['completed_row_writes'] and all(x.endswith(b'\n') for x in lines), 'whole identity page')
        return json.loads(lines[ordinal%256])
    def array(item):
        raw = b''.join(prep_raw('scientific/' + p['name']) for p in item['parts'])
        need(len(raw) == item['bytes'], 'whole original numerical bytes')
        return raw

    rows = []
    page_id, cached_A, cached_b = None, None, None
    for k, ordinal in enumerate(support):
        budget()
        need(type(ordinal) is int and 0 <= ordinal < 18251 and identities[k]['original_row'] == ordinal, 'original comparison ordinal')
        page = ordinal // 256
        if page_id != page:
            p = problem['matrix_pages'][page]
            need(p['first'] == page*256 and p['last'] == min((page+1)*256,18251), 'original page axis')
            cached_A, cached_b = array(p['A']), array(p['b'])
            page_id = page
        offset = ordinal % 256
        A, b = cached_A[offset*1184:(offset+1)*1184], cached_b[offset*8:(offset+1)*8]
        need(len(A) == 1184 and len(b) == 8, 'complete original row words')
        m = jsonl_row(joint_parts, ordinal)
        if ordinal < 13165:
            identity = struct.unpack_from('<5i', ids, 20*ordinal)
            need(m['family'] == 'old_original' and m['source_identity'] == [ordinal]+list(identity) and not m['tau_on_new_strict'], 'old row exact identity')
            lo, hi = offsets[ordinal]
            original, strict = {'kind':'binary_original','record':scalar[lo:hi]}, False
        else:
            j = ordinal - 13165
            n = jsonl_row(new_parts, j)
            need(m['family'] == 'new_root' and m['source_identity'] == [j]+n['state']+[n['target'],n['opponent']] and m['tau_on_new_strict'] == n['strict'], 'new row exact identity')
            original, strict = {'kind':'new_dyadic','record':n['rhs_dyadic']}, n['strict']
        need(m['original_rhs_unchanged'] and m['upper_RHS_is_conservative'], 'original raw RHS and guard roles')
        raw_row = {'ordinal':ordinal,'kind':'saved','matrix_148_F64_LE':A,'negative_numeric_RHS_F64_LE':b,
                   'original':original,'reserve_record':m,'original_strict':strict,
                   'identity':(m['family'],)+tuple(m['source_identity'])}
        recreated = encoded({'positive_support_position':k,'source_row':primitive(raw_row),
                             'original_identity_reference':identities[k]['identity_reference']})
        target = indexed['INDEPENDENT_ORIGINAL_%03d.json' % k]
        match = same(recreated, target)
        rows.append({'support_position':k,'original_row':ordinal,'reconstructed':pin(recreated),
                     'inherited_original':{x:target[x] for x in ('name','bytes','sha256')},
                     'same_original_bytes':match,'strict':strict})
        COUNTS['reconstructed_original_records'] += 1
        need(match, 'reconstructed original proof row byte mismatch at ' + str(k))
        wname = 'PRIMARY_WEIGHT_%03d.json' % k
        weight_raw = dual_raw('weights/' + wname)
        need(same(weight_raw,indexed[wname]) and same(weight_raw,retained['scientific/'+wname]), 'same serialized original lambda')
        w = json.loads(weight_raw)
        need(w['support_position'] == k and w['original_row'] == ordinal, 'same lambda row')
        COUNTS['weight_byte_bindings'] += 1

    encoded_parameters = member(common,'encoded/SHARED_PARAMETERS.f64le.byteplanes8')
    need(len(encoded_parameters) == 5488, 'all 686 original parameter words')
    params = bytes(encoded_parameters[b*686+i] for i in range(686) for b in range(8))
    need(pin(params)['sha256'] == '03df48130e871f380525541268c41399b3fb9f3b1df64916063902b40e3dbe4a'
         and params[:1176] == raw_files['q147'], 'same R3 Q and parameter bytes')
    nonq = prep_obj('scientific/PRE_SOLVER_NON_Q_IDENTITY.json')
    constants = prep_obj('scientific/ORIGINAL_FIXED_SCALAR_PREDICATES.json')
    need(nonq['all_non_Q_fields_equal'] and nonq['B49_F32_rounding_calls'] == 0
         and same(params[3528:3920],nonq['fixed_B49_original_F64'])
         and constants['all_saved_scalar_predicates_passed'], 'same B49 and inherited non-Q/constant checks')
    precheck = json.loads(raw_files['precheck'])
    need(precheck['lambda_A_zero_inherited'] and precheck['support_rows'] == 99
         and not precheck['new_adjoint_or_rank_computation'] and len(precheck['g_exact']) == 8,
         'same actual A dual precheck role')
    def saved_pair(text):
        a = text.split('/')
        need(len(a) in (1,2), 'canonical saved rational text')
        return int(a[0]), (1 if len(a)==1 else int(a[1]))
    def hex_pair(obj):
        return int(obj['numerator_hex'],16),int(obj['denominator_hex'],16)
    need(saved_pair(precheck['fixed_Q_residual_exact']) == hex_pair(inherited['layers']['O']['g'])
         and saved_pair(precheck['strict_mass_exact']) == hex_pair(inherited['strict_mass']),
         'same saved original gap and strict mass, representation comparison only')
    v84 = json.loads(raw_files['v84'])
    manifest.update({'whole_preparation_input_count':335,
        'original_proof':pin(proof_raw),'original_primary':pin(primary_raw),
        'original_proof_output_index':pin(index_raw),
        'original_contract':pin(contract_raw),'original_contract_metadata':pin(meta_raw),
        'same_99_original_records':rows,'all_99_original_records_byte_identical':True,
        'all_99_lambda_original_bytes_bound':True,
        'inherited_A_transpose_lambda_exact_zero':True,
        'inherited_normalization_exact':'1','original_rank_recomputed':False,
        'original_complete_execution_protocol_recovered_here':False,
        'same_fixed_B49':nonq['fixed_B49_original_F64'],
        'inherited_non_Q_identity_result':nonq,
        'inherited_fixed_scalar_predicates':constants,
        'same_parameter_layout':meta['parameter_layout_f64_words'],
        'original_head_radius_squared_exact':meta['head_radius_squared_exact'],
        'parameters':pin(params),'actual_saved_g8_source':pin(raw_files['precheck']),
        'fixed_R3_distance_original_v84':v84,
        'boundary':'Exact original input identity and retained results only. No new mathematical proof recomputation or Actor evaluation.'})
    outputs = [write('ORIGINAL_PARAMETERS_686.f64le',params),
               write('SAVED_G8_EXACT.original.json',raw_files['precheck']),
               write('ORIGINAL_INPUT_BINDING.private.json',encoded(manifest))]
    budget()
    return outputs

START = time.monotonic()
resource.setrlimit(resource.RLIMIT_CPU,(4,5))
resource.setrlimit(resource.RLIMIT_AS,(256*1048576,256*1048576))
resource.setrlimit(resource.RLIMIT_FSIZE,(1048576,1048576))
signal.alarm(15)
spec_raw = Path(sys.argv[1]).read_bytes()
spec = json.loads(spec_raw)
need(spec['schema'] == 'hepta.old99-original-byte-binding.v93', 'fixed request schema')
need(same(Path(__file__).read_bytes(),spec['source']), 'self source pin')
OUT.mkdir(mode=0o700)
write('INTENT.json',encoded({'spec':pin(spec_raw),'source':spec['source'],'scope':'after-only byte and serialization identity'}))
success, outputs, error = False, [], None
try:
    outputs = run(spec)
    success = True
except BaseException as exc:
    error = {'type':type(exc).__name__,'message':str(exc)}
report = {'schema':'hepta.old99-original-byte-binding-result.v93','completed':success,
          'source':spec['source'],'spec':pin(spec_raw),'counts':COUNTS,'outputs':outputs,
          'cpu_seconds_before_result':time.process_time(),'wall_seconds_before_result':time.monotonic()-START,
          'hard_limits_cover_final_result':True,'cooperative_check_precedes_final_small_result':True,'error':error}
result_pin = write('RESULT.json',encoded(report))
print(json.dumps({'completed':success,'result':result_pin,'error':error},sort_keys=True),flush=True)
sys.exit(0 if success else 2)
