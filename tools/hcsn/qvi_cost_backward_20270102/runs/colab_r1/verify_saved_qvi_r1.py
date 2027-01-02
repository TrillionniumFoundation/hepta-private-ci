"""Audit saved QVI records; never compile, import, or execute scientific sources."""
import argparse
import ast
import base64
import csv
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import platform
import re
import time
import zipfile


ARTIFACT_SHA = '11ce8ce1b29f9d1c0693a9e813220bb5b807fc9f6b542f3f06014bd24e4f381d'
WRAPPER_SHA = '499e4275bf6cd4e7ede652eb24f27ee755509d66d1ff9fb7c37f857434d5f107'
SOURCE_SHA = 'bc7f9f08ba70d2ca4992a5e49e2fbdee620b54b189cdd6f278e16c75c2b3495e'
FREEZE_SHA = '5e883807c810e63993e3cde32a0632ee722c8498cf8c9938765f0c94b1232875'
PRIMAL_BLOB = '2494aed61430e9b3b712dd669d8b1e8de253cc67'
BASE = 'tools/hcsn/qvi_cost_backward_20270102/'
MATRIX_CASES = ('center', 'speed_plus', 'speed_minus', 'lower', 'upper', 'b3_knot', 'new_frame')
COST_STEPS = {'a0_short': 4, 'q0_short': 4, 'mixed_short': 4, 'moving_mix': 8,
              'hit_release': 13, 'long80': 80, 'terminal_only': 0}
GATE = F(1, 500000000000)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def blob(b):
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()


def exact_saved_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError('saved nonfinite floating-point field')
    return F.from_float(value)


def near(a, b):
    return abs(a-b) <= GATE*(1+abs(a)+abs(b))


def main(artifact, output):
    started = time.monotonic()
    output.mkdir(exist_ok=False)
    records = []
    def check(name, condition, **details):
        records.append({'check': name, 'passed': bool(condition), **details})
    original = artifact.read_bytes()
    check('whole_original_archive_identity', len(original) == 236523 and sha(original) == ARTIFACT_SHA)
    with zipfile.ZipFile(io.BytesIO(original)) as archive:
        names = archive.namelist()
        check('original_archive_crc_and_unique_members', archive.testzip() is None and len(names) == len(set(names)) == 31)
        files = {name: archive.read(name) for name in names}
    manifest = json.loads(files['MANIFEST.json'])
    check('manifest_exact_membership', set(manifest['files']) == set(files)-{'MANIFEST.json'})
    for name, row in manifest['files'].items():
        check('artifact_file:'+name, len(files[name]) == row['bytes'] and sha(files[name]) == row['sha256'])
    def document(name):
        return json.loads(files[name])
    def rows(name):
        return list(csv.DictReader(io.StringIO(files[name].decode())))
    check('wrapper_exact_identity', sha(files['RUN_FROZEN_R1.py']) == WRAPPER_SHA)
    tree = ast.parse(files['RUN_FROZEN_R1.py'])
    literal_names = {'PAYLOAD', 'ARCHIVE_SOURCES', 'RUST_DIST', 'SOURCE_ZIP_SHA256', 'SOURCE_FREEZE_SHA256'}
    literals = {n.targets[0].id: ast.literal_eval(n.value) for n in tree.body
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name)
                and n.targets[0].id in literal_names}
    check('embedded_source_roundtrip', base64.b64decode(literals['PAYLOAD'], validate=True) == files['SOURCE_INPUT.zip'])
    check('source_archive_exact_identity', sha(files['SOURCE_INPUT.zip']) == SOURCE_SHA == literals['SOURCE_ZIP_SHA256'])
    source_sets = []
    for label in ['SOURCE_INPUT.zip', 'SOURCE_AFTER.zip']:
        with zipfile.ZipFile(io.BytesIO(files[label])) as archive:
            ns = archive.namelist()
            check(label+':crc_membership', archive.testzip() is None and len(ns) == len(set(ns)) == 13)
            contents = {name: archive.read(name) for name in ns}
        source_sets.append(contents)
        check(label+':exact_member_names', set(contents) == set(literals['ARCHIVE_SOURCES']))
        for name, body in contents.items():
            check(label+':source_hash:'+name, sha(body) == literals['ARCHIVE_SOURCES'][name])
    source = source_sets[0]
    check('all_thirteen_sources_before_after_exact', source_sets[0] == source_sets[1])
    check('recorded_source_maps_exact', document('SOURCE_BEFORE.json') == document('SOURCE_AFTER.json') == literals['ARCHIVE_SOURCES'])
    frozen_bytes = source[BASE+'SOURCE_FREEZE_R1.json']
    check('scientific_freeze_exact_identity', sha(frozen_bytes) == FREEZE_SHA == literals['SOURCE_FREEZE_SHA256'])
    frozen = json.loads(frozen_bytes)
    check('five_fixed_scientific_sources', frozen['scientific_input_frozen'] and frozen['scientific_source_count'] == len(frozen['files']) == 5)
    for row in frozen['files']:
        data = source[row['path']]
        check('five_source_binding:'+row['path'], len(data) == row['bytes'] and sha(data) == row['sha256'] and blob(data) == row['git_blob'])
    check('original_primal_binding', blob(source['codex-rs/hepta-neuron/src/hcsn_qvi.rs']) == PRIMAL_BLOB)
    author = json.loads(source[BASE+'SOURCE_FREEZE_R0.json'])
    check('author_freeze_retained', blob(source[BASE+'SOURCE_FREEZE_R0.json']) == '9b908d04c08fed5fb03096b1d69356fc5b8af0f7')
    for filename in ['reference.py', 'PROTOCOL_ZH.md']:
        row = next(r for r in author['files'] if r['path'] == BASE+filename)
        check('unmodified_author_'+filename, blob(source[BASE+filename]) == row['git_blob'])
    receipt = document('WRAPPER_RECEIPT.json')
    check('single_compilation_native_reference_submission', all(receipt[name+'_process_submissions'] == 1 for name in ['compile', 'native', 'reference']))
    check('completion_and_source_binding', receipt['completed'] and receipt['scientific_panel_passed'] and receipt['source_unchanged']
          and receipt['native_science_entry_confirmed'] and receipt['reference_result_created']
          and receipt['source_freeze_sha256'] == FREEZE_SHA and receipt['source_archive_sha256'] == SOURCE_SHA)
    for stage in ['compile', 'native', 'reference']:
        limits = document(stage.upper()+'_LIMITS.json')
        config = document(stage.upper()+'_CONFIG.json')
        address = 1073741824 if stage == 'compile' else 536870912
        check(stage+':actual_pre_entry_limits', limits['RLIMIT_CPU'] == [120,120] and limits['RLIMIT_AS'] == [address,address]
              and limits['RLIMIT_FSIZE'] == [67108864,67108864] and limits['limits_verified'])
        check(stage+':actual_source_and_executable_guard', limits['source_guard_verified'] and limits['executable_guard_verified']
              and config['sources'] == literals['ARCHIVE_SOURCES'])
        observed = receipt['stages'][stage]
        check(stage+':terminal_success', observed['exit_code'] == 0 and observed['limits_verified']
              and not observed['timed_out'] and not observed['work_exceeded'])
    check('native_limit_observation_scope_preserved', document('NATIVE_LIMITS.json')['after_exec_limits_not_observed'] is True)
    ref_limits = document('REFERENCE_LIMITS.json')
    check('reference_limits_after_observed', ref_limits['reference_finally_reached'] and ref_limits['limits_after'] ==
          {'RLIMIT_CPU':[120,120], 'RLIMIT_AS':[536870912,536870912], 'RLIMIT_FSIZE':[67108864,67108864]})
    expected_args = ['--edition=2024','-C','link-arg=-Wl,--threads=1','source/'+BASE+'qualification.rs','-o','build/qvi_cost_qualification']
    check('actual_frozen_compile_flags', document('COMPILE_CONFIG.json')['arguments'] == expected_args)
    check('native_executable_identity_guard', document('NATIVE_CONFIG.json')['executable_sha256'] == receipt['compiled_binary']['sha256'])
    check('whole_science_wall_budget', 0 <= receipt['scientific_wall_seconds'] <= 120)
    check('preparation_accounted_separately', 0 <= receipt['preparation_wall_seconds'] <= 300 and receipt['preparation_wall_seconds'] > receipt['scientific_wall_seconds'])
    check('resource_scopes_not_conflated', receipt['aggregate_scientific_cpu_cgroup_enforced'] is False
          and receipt['provider_artifact_aggregate_limit_bytes'] == 33554432 and len(original) < 33554432
          and receipt['per_scientific_file_size_bytes'] == 67108864 and receipt['peak_observed_task_directory_bytes'] <= 1073741824)
    environment = document('TOOLCHAIN_ENVIRONMENT.json')
    check('private_exact_toolchain_installation', environment['task_private_prefix'] and environment['global_installations'] == 0
          and environment['pinned_distribution'] == literals['RUST_DIST'])
    check('actual_rust196_version', b'release: 1.96.0\n' in files['RUSTC_VERSION.stdout']
          and b'ac68faa20c58cbccd01ee7208bf3b6e93a7d7f96' in files['RUSTC_VERSION.stdout'])
    for component in environment['components']:
        name = component['component']
        check('compiler_component:'+name, component['archive_sha256'] == literals['RUST_DIST']['components'][name]['xz_hash']
              and component['installed_bytes'] == sum(r['bytes'] for r in component['files'].values()))
        for filename, row in component['files'].items():
            check('recorded_toolchain_file:'+name+'/'+filename, row['bytes'] > 0 and re.fullmatch('[0-9a-f]{64}', row['sha256']) is not None)
    rustc = next(c for c in environment['components'] if c['component'] == 'rustc')
    check('actual_compiler_binary_sha', rustc['files']['bin/rustc']['sha256'] == literals['RUST_DIST']['expected_rustc_binary_sha256']
          == document('COMPILE_CONFIG.json')['executable_sha256'])
    check('no_failed_package_remainders', document('PACKAGE_REMAINDERS.json') == [])
    native = document('NATIVE_SUMMARY.json')
    native_rows = rows('checks.csv')
    check('native_count_unique_complete', len(native_rows) == len({r['check'] for r in native_rows}) == 734)
    for row in native_rows:
        check('retained_native:'+row['check'], row['passed'] == 'true' and math.isfinite(float(row['value'])))
    expected_native = {'checks':734, 'failed':0, 'law_attempts':6493, 'law_successes':6491,
                       'cell_updates':51928, 'phase_observation_calls':49,
                       'new_training':0, 'parameter_gradients':0, 'feedback_bellman_solves':0}
    for name, value in expected_native.items():
        check('native_accounting:'+name, native[name] == value)
    check('native_scope_and_work', native['scope'] == 'conditional-frozen-single-cell-path-cost' and native['primal_blob'] == PRIMAL_BLOB
          and native['cell_updates'] == 8*native['law_successes'] and native['law_successes'] == 123*49+464
          and native['law_attempts']-native['law_successes'] == 2)
    guards = {'reject_FeedbackBellman','reject_ParameterGradient','reject_horizon','reject_cost_length',
              'reject_discount','reject_nonfinite_terminal','reject_nonfinite_fee','reject_negative_mass',
              'reject_mass_total','reject_velocity','reject_boundary_path'}
    check('all_frozen_rejection_records_retained', {r['check'] for r in native_rows if r['check'].startswith('reject_')} == guards)
    check('scope_guard_precedes_law', any(r['check'] == 'scope_reject_before_law' and r['passed'] == 'true'
          and exact_saved_float(r['value']) == 0 for r in native_rows))
    reference = document('REFERENCE_RESULT.json')
    check('reference_count_unique_complete', reference['checks'] == len(reference['records']) == 1090
          and len({r['check'] for r in reference['records']}) == 1090 and reference['failed'] == 0)
    for row in reference['records']:
        check('retained_reference:'+row['check'], row['passed'] is True and math.isfinite(row['absolute_error']) and row['absolute_error'] >= 0)
    columns = rows('columns.csv')
    indexed = {(r['case'], int(r['source']), int(r['target'])): r for r in columns}
    expected_keys = {(case, s, t) for case in MATRIX_CASES for s in range(49) for t in range(49)}
    check('all_16807_original_matrix_entries_retained', len(columns) == len(indexed) == 16807 and set(indexed) == expected_keys)
    maximum_column_sum_error = F(0)
    for case in MATRIX_CASES:
        for source_index in range(49):
            label = case+':'+str(source_index)
            values = [indexed[(case,source_index,t)] for t in range(49)]
            probabilities = [exact_saved_float(r['probability']) for r in values]
            lower = [exact_saved_float(r['lower_mark']) for r in values]
            escape = [exact_saved_float(r['escape_mark']) for r in values]
            check('saved_column_probability_bounds:'+label, all(0 <= p <= 1 for p in probabilities))
            error = abs(sum(probabilities)-1)
            maximum_column_sum_error = max(maximum_column_sum_error, error)
            check('saved_column_mass:'+label, error <= F(1,10**12), absolute_error=str(error))
            check('marks_repeated_without_row_drift:'+label, len(set(lower)) == len(set(escape)) == 1)
            check('lower_entrance_mark:'+label, lower[0] == (probabilities[47] if source_index == 0 else 0))
            check('escape_first_entrance_mark:'+label, escape[0] == (probabilities[48] if source_index != 48 else 0))
            if 41 <= source_index <= 47:
                check('saved_fifo_unit_shift:'+label, all(p == int(t == source_index-1) for t,p in enumerate(probabilities)))
            if source_index == 48:
                check('saved_absorbing_state_without_repeat_fee:'+case, all(p == int(t == 48) for t,p in enumerate(probabilities)) and escape[0] == 0)
            if source_index == 39:
                check('saved_upper_kill_mark_5_over_16:'+case, escape[0] == F(5,16))
    cost_rows = rows('costs.csv')
    costs = {r['case']: r for r in cost_rows}
    check('all_seven_cost_cases_retained', len(cost_rows) == len(costs) == 7 and set(costs) == set(COST_STEPS))
    vector_rows = rows('vectors.csv')
    vectors = {(r['case'],r['kind'],int(r['index'])): exact_saved_float(r['value']) for r in vector_rows}
    vector_keys = {(case,kind,i) for case in COST_STEPS for kind in ['u0','final_mass'] for i in range(49)}
    check('all_686_saved_vector_entries_retained', len(vector_rows) == len(vectors) == 686 and set(vectors) == vector_keys)
    maximum_pair_error = F(0)
    outcomes = []
    for case, steps in COST_STEPS.items():
        row = costs[case]
        forward = exact_saved_float(row['forward'])
        backward = exact_saved_float(row['backward'])
        hits = exact_saved_float(row['lower_hits'])
        escaped = exact_saved_float(row['escape_entries'])
        u = [vectors[(case,'u0',i)] for i in range(49)]
        mass = [vectors[(case,'final_mass',i)] for i in range(49)]
        initial = [F(0)]*49
        if case in {'a0_short','hit_release','long80'}:
            initial[0] = F(1)
        elif case == 'q0_short':
            initial[40] = F(1)
        else:
            for i, weight in [(0,F(1,8)),(39,F(1,8)),(40,F(1,4)),(47,F(1,4)),(48,F(1,4))]:
                initial[i] = weight
        dot = sum(p*v for p,v in zip(initial,u))
        error = abs(forward-backward)
        maximum_pair_error = max(maximum_pair_error,error)
        check(case+':original_horizon', int(row['steps']) == steps)
        check(case+':saved_forward_backward_pairing', near(forward,backward), absolute_error=str(error))
        check(case+':saved_initial_value_dot_product', near(backward,dot), absolute_error=str(abs(backward-dot)))
        check(case+':saved_final_mass', all(p >= 0 for p in mass) and abs(sum(mass)-1) <= F(1,10**9))
        check(case+':saved_counts_nonnegative', hits >= 0 and 0 <= escaped <= 1)
        check(case+':saved_native_pairing_gate_record', any(r['check'] == case+'_cost_pairing' and r['passed'] == 'true' for r in native_rows))
        if steps == 0:
            terminal = [F((3*i)%11-5,16) for i in range(49)]
            check('zero_horizon_exact_terminal_vector', u == terminal)
            check('zero_horizon_exact_initial_mass', mass == initial)
            check('zero_horizon_exact_terminal_payment', forward == backward == sum(p*v for p,v in zip(initial,terminal)) == F(7,128))
            check('zero_horizon_zero_event_fees', hits == escaped == 0)
        if case == 'long80':
            check('long80_multiple_hits_and_positive_small_escape_retained', 2 < hits <= 7 and 0 < escaped < F(1,10**18))
        outcomes.append({'case':case, 'steps':steps, 'forward':row['forward'], 'backward':row['backward'],
                         'absolute_forward_backward_error':float(error), 'exact_binary64_difference':str(error),
                         'lower_hits':row['lower_hits'], 'escape_entries':row['escape_entries']})
    paths = reference['path_enumerations']
    check('three_retained_exact_path_records', len(paths) == 3 and {p['case'] for p in paths} == {'a0_short','q0_short','mixed_short'})
    for row in paths:
        check(row['case']+':retained_exact_enumeration_work_bound', 0 < row['leaves'] <= row['nodes'] <= 20000)
        check(row['case']+':retained_exact_path_cost_pairing', near(F(row['cost_exact']), exact_saved_float(costs[row['case']]['forward'])))
    scalar_rows = rows('scalars.csv')
    scalars = {row['case']:exact_saved_float(row['value']) for row in scalar_rows}
    check('eight_retained_scalar_records', len(scalar_rows) == len(scalars) == 8)
    check('strict_original_q0_obstruction_retained', scalars['q0_legacy'] > scalars['q0_matched'] and scalars['q0_residual'] > 0)
    check('q0_residual_exact_saved_binary64_subtraction', scalars['q0_legacy']-scalars['q0_matched'] == scalars['q0_residual'])
    check('original_escape_5_over_16', scalars['escape_one_step'] == F(5,16))
    for name, expected in {'fifo_repeat':12,'first_active':1,'first_reset':4,'max_events80':7}.items():
        check('retained_original_clock:'+name, scalars[name] == expected)
    ref_index = {row['check']:row for row in reference['records']}
    for name in ['wrong_event_clock_detected','strict_q0_counterexample','exact_support_clock','native_summary_complete']:
        check('independent_reference_gate_retained:'+name, ref_index[name]['passed'] is True)
    report = {'schema':'hcsn-qvi-saved-record-readback-v1', 'checks':len(records),
              'passed':sum(r['passed'] for r in records), 'failed':sum(not r['passed'] for r in records),
              'artifact_sha256':ARTIFACT_SHA, 'script_sha256':sha(Path(__file__).read_bytes()),
              'native_scientific_checks':734, 'independent_scientific_checks':1090,
              'scientific_source_imports':0, 'native_compilations':0, 'native_executions':0,
              'reference_reexecutions':0, 'law_step_calls':0, 'nominal_matrix_reconstructions':0,
              'exact_path_reenumerations':0, 'saved_matrix_entries':len(columns), 'saved_vector_entries':len(vector_rows),
              'max_saved_column_sum_error_exact':str(maximum_column_sum_error),
              'max_saved_forward_backward_error':float(maximum_pair_error),
              'q0_legacy':float(scalars['q0_legacy']), 'q0_matched':float(scalars['q0_matched']),
              'q0_positive_residual':float(scalars['q0_residual']),
              'scope':'record integrity, exact arithmetic on saved values, immutable source and resource identities',
              'trust_boundary':'Original scientific predicates and the nominal Fraction/Decimal construction are retained, not reexecuted. Compiler-component bytes after runtime release and the compiled binary bytes are not present; pinned package digests, file inventories and binary digest are retained.',
              'native_resource_observation':'Actual RLIMIT values recorded immediately before exec; no after-exec live limit sample.',
              'python':platform.python_version(), 'wall_seconds':time.monotonic()-started}
    with (output/'CHECKS.ndjson').open('x') as f:
        for row in records:
            f.write(json.dumps(row,sort_keys=True)+'\n')
    (output/'VERIFICATION.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
    (output/'OUTCOMES.json').write_text(json.dumps({'cases':outcomes,'path_records':paths,
             'scalars':{k:str(v) for k,v in scalars.items()}},sort_keys=True,indent=2)+'\n')
    print(json.dumps(report,sort_keys=True))
    if report['failed']:
        raise SystemExit('saved record verification failed; retain all checks and original inputs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('artifact',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    options = parser.parse_args()
    main(options.artifact,options.output)
