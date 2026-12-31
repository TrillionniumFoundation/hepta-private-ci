"""Only new synthetic adapter boundaries; complete actual success is untested."""
import argparse
import copy
import errno
import json
import os
from pathlib import Path
import struct
import sys
import time
from unittest import mock

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import checkpoint_layernorm as cp
import new_kl_parameter_patch as kp
import acquire_parameters as acquire
import synthetic_adapter_cases as fx

OBSERVATIONS = []
GROUPS = []
FIXTURES = None
FIXTURE_RECORDS = []


def summary(value):
    if type(value) is bytes:
        return fx.pin(value)
    if type(value) is dict:
        return {k: summary(v) for k, v in value.items()}
    if type(value) in (tuple, list):
        return [summary(v) for v in value]
    return value


def invoke(label, kind, thunk, trace, expected=None, expected_errno=None):
    observation = {'label': label, 'kind': kind, 'attempted': 1, 'returned': 0,
                   'expected_error': expected, 'trace': trace}
    OBSERVATIONS.append(observation)
    try:
        value = thunk()
        observation.update(returned=1, result=summary(value))
    except cp.ParameterError as error:
        observation.update(error_type=type(error).__name__, error_code=str(error))
        assert expected == str(error), (label, expected, str(error))
        observation['expected_rejection_verified'] = True
        return None
    except OSError as error:
        observation.update(error_type=type(error).__name__, error_code='OSERROR', errno=error.errno)
        assert expected == 'OSERROR' and error.errno == expected_errno, label
        observation['expected_rejection_verified'] = True
        return None
    else:
        assert expected is None, (label, 'unexpected success')
        return value


def half_hand_oracle():
    raw = fx.words([a for a, _ in fx.HALF_ORACLE] * 8, 2)
    expected = fx.words([b for _, b in fx.HALF_ORACLE] * 8, 4)
    trace = {}
    result = invoke('F16_16_hand_patterns_repeated_to_128', 'promotion_helper',
                    lambda: cp.promote_target(raw, 'F16', trace), trace)
    assert result == expected
    assert trace['target_scalar_decode_attempted'] == trace['target_scalar_decode_returned'] == 128
    assert trace['f16_elements_exactly_promoted'] == 128


def f32_bit_preservation():
    raw = fx.words(list(fx.F32_FINITE) * 8, 4)
    trace = {}
    result = invoke('F32_16_finite_patterns_repeated_to_128', 'promotion_helper',
                    lambda: cp.promote_target(raw, 'F32', trace), trace)
    assert result == raw and trace['f32_elements_preserved'] == 128


def nonfinite_and_extent():
    for dtype, width, patterns in [('F16', 2, (0x7c00, 0xfc00, 0x7e00, 0x7c01)),
                                   ('F32', 4, (0x7f800000, 0xff800000, 0x7fc00001, 0x7f800001))]:
        for index, word in enumerate(patterns):
            values = [0] * 128
            values[63] = word
            raw, trace = fx.words(values, width), {}
            invoke(dtype + '_nonfinite_' + str(index), 'promotion_helper',
                   lambda: cp.promote_target(raw, dtype, trace), trace,
                   'NONFINITE_' + dtype + '_TARGET')
            assert trace['target_scalar_decode_attempted'] == 64
            assert trace['target_scalar_decode_returned'] == 63
    for label, raw, dtype in [('wrong_dtype', bytes(512), 'BF16'),
                              ('wrong_extent', bytes(255), 'F16')]:
        trace = {}
        invoke(label, 'promotion_helper', lambda: cp.promote_target(raw, dtype, trace),
               trace, 'TARGET_RAW_EXTENT')
        assert not trace


def header_layouts():
    for mixed in (False, True):
        header, payload = fx.header_fixture(mixed)
        raw, trace = fx.json_bytes(header), {}
        selected = invoke('header76_' + str(mixed), 'header_helper',
                          lambda: cp.header_targets(raw, payload, trace), trace)
        assert trace['tensor_metadata_validated'] == 76
        assert selected['gamma_f32']['dtype'] == 'F16'
        assert selected['beta_f32']['dtype'] == ('F32' if mixed else 'F16')
    cases = fx.header_negative_cases()
    assert len(cases) == 14
    for label, code, raw, payload in cases:
        trace = {}
        invoke(label, 'header_helper', lambda: cp.header_targets(raw, payload, trace), trace, code)


def patch_layouts():
    for signed_zero in (False, True):
        raw, records, _, payloads, _ = fx.patch_fixture(signed_zero=signed_zero)
        trace = {}
        result = invoke('canonical_synthetic_patch_' + str(signed_zero), 'ZIP_helper_only',
                        lambda: kp.parse_patch(raw, records, trace), trace)
        assert result == {'candidate_rows_f32': payloads['rows'],
                          'parent_rows_f32': payloads['original_rows']}
        assert trace['zip_members_validated'] == trace['npy_headers_validated'] == 3
        assert trace['head_scalar_finiteness_attempted'] == trace['head_scalar_finiteness_returned'] == 768
    cases = fx.patch_negative_cases()
    assert len(cases) == 14
    for label, code, raw, records in cases:
        trace = {}
        invoke(label, 'ZIP_helper_only', lambda: kp.parse_patch(raw, records, trace), trace, code)
        if label == 'head_nonfinite_after_valid_CRC_SHA':
            assert trace['head_scalar_finiteness_attempted'] == 1
            assert trace.get('head_scalar_finiteness_returned', 0) == 0


def manifest_and_pin_frontdoors():
    raw, records, _, _, _ = fx.patch_fixture()
    value = fx.negative_manifest(raw, records)
    manifest_pin, patch_pin, candidate_pin = fx.pin(fx.json_bytes(value)), fx.pin(raw), records['rows']
    candidate_pin = {k: candidate_pin[k] for k in ('bytes', 'sha256')}
    paths = (str(FIXTURES / 'never_manifest.json'), str(FIXTURES / 'never_patch.npz'))
    pin_cases = [({'bytes': True, 'sha256': '0' * 64}, patch_pin, candidate_pin, 'EXTERNAL_FILE_PIN'),
                 (manifest_pin, {'bytes': 3803, 'sha256': '0' * 64}, candidate_pin, 'EXTERNAL_FILE_PIN'),
                 (manifest_pin, patch_pin, {'bytes': 1535, 'sha256': candidate_pin['sha256']}, 'EXTERNAL_EXACT_SIZE')]
    for index, (mp, pp, rp, code) in enumerate(pin_cases):
        trace = {}
        invoke('invalid_external_pin_' + str(index), 'new_KL_frontdoor_negative',
               lambda: kp.read_new_kl_patch(paths[0], mp, paths[1], pp, rp, trace), trace, code)
        assert 'manifest_io' not in trace and trace['completed'] == 0
    cases = []
    def changed(label, code, mutate):
        item = copy.deepcopy(value)
        mutate(item)
        cases.append((label, code, item))
    changed('old_schema', 'NEW_KL_FIXED_LINEAGE', lambda x: x.update(schema='synthetic-old-V3'))
    changed('wrong_parent_head', 'NEW_KL_FIXED_LINEAGE', lambda x: x.update(parent_head_sha256='0' * 64))
    changed('wrong_science_freeze', 'NEW_KL_FIXED_LINEAGE', lambda x: x.update(source_freeze_sha256='0' * 64))
    cases.append(('synthetic_parent_rows_never_match_actual', 'PATCH_ARRAY_IDENTITY', value))
    changed('bool_new32_count', 'KL_FREEZE_PRECEDES_NEW32',
            lambda x: x.update(new32_outputs_seen_at_freeze=True))
    assert len(cases) == 5
    for label, code, item in cases:
        invoke(label, 'manifest_helper_negative_only',
               lambda: kp.validate_manifest(item, patch_pin, candidate_pin), {}, code)


def write_fixture(name, raw):
    assert type(raw) is bytes and len(raw) <= 16384 and '/' not in name
    assert sum(x['bytes'] for x in FIXTURE_RECORDS) + len(raw) <= 65536
    path = FIXTURES / name
    with path.open('xb') as handle:
        written = handle.write(raw)
        assert written == len(raw)
    FIXTURE_RECORDS.append({'name': name, **fx.pin(raw)})
    return str(path)


def small_file_and_io_faults():
    raw = b'ONLY_SYNTHETIC_NEW_BYTES\n'
    path = write_fixture('SMALL_SYNTHETIC_BYTES.bin', raw)
    good = fx.pin(raw)
    trace = {}
    result = invoke('read_small_synthetic_success', 'small_file_helper',
                    lambda: kp.read_small(path, good, 64, trace), trace)
    assert result == raw and trace['file_bytes_returned'] == trace['bytes_hashed'] == len(raw)
    assert trace['close_attempted'] == trace['close_returned'] == 1
    bad = {'bytes': len(raw), 'sha256': '0' * 64}
    trace = {}
    invoke('small_wrong_SHA', 'small_file_helper_negative',
           lambda: kp.read_small(path, bad, 64, trace), trace, 'SMALL_FILE_SHA256')
    assert trace['hash_returned'] == 1 and trace.get('hash_validated', 0) == 0
    assert trace['file_bytes_returned'] == len(raw) and trace['close_returned'] == 1
    wrong_size = {'bytes': len(raw) + 1, 'sha256': good['sha256']}
    trace = {}
    invoke('small_wrong_size', 'small_file_helper_negative',
           lambda: kp.read_small(path, wrong_size, 64, trace), trace, 'FILE_KIND_OR_SIZE')
    assert trace.get('read_attempted', 0) == 0 and trace['close_returned'] == 1
    link = FIXTURES / 'SYNTHETIC_LINK'
    link.symlink_to(Path(path).name)
    trace = {}
    invoke('last_component_symlink', 'small_file_helper_negative',
           lambda: kp.read_small(str(link), good, 64, trace), trace, 'OSERROR', errno.ELOOP)
    assert trace['open_attempted'] == 1 and trace.get('open_returned', 0) == 0
    trace = {}
    with mock.patch.object(cp.os, 'read', return_value=b''):
        invoke('injected_premature_EOF', 'explicit_IO_fault_injection',
               lambda: kp.read_small(path, good, 64, trace), trace, 'PREMATURE_EOF')
    assert trace['read_attempted'] == trace['read_returned'] == 1
    assert trace['file_bytes_returned'] == 0 and trace.get('bytes_hashed', 0) == 0
    assert trace['close_returned'] == 1
    real_close = os.close
    closed = []
    def close_then_fail(fd):
        real_close(fd)
        closed.append(fd)
        raise OSError(errno.EIO, 'synthetic close error after real close')
    trace = {}
    with mock.patch.object(cp.os, 'close', close_then_fail):
        invoke('injected_close_after_returned_bytes', 'explicit_IO_fault_injection',
               lambda: kp.read_small(path, good, 64, trace), trace, 'OSERROR', errno.EIO)
    assert trace['file_bytes_returned'] == len(raw) and trace['hash_validated'] == 1
    assert trace['close_attempted'] == 1 and trace.get('close_returned', 0) == 0
    trace = {}
    with mock.patch.object(cp.os, 'close', close_then_fail):
        invoke('primary_SHA_error_survives_close_error', 'explicit_IO_fault_injection',
               lambda: kp.read_small(path, bad, 64, trace), trace, 'SMALL_FILE_SHA256')
    assert trace['error_code'] == 'SMALL_FILE_SHA256' and trace['cleanup_close_errno'] == errno.EIO
    assert len(closed) == 2
    for fd in closed:
        try:
            os.fstat(fd)
        except OSError as error:
            assert error.errno == errno.EBADF
        else:
            raise AssertionError('injected-close descriptor not actually closed')


def full_path_failures():
    small_path = write_fixture('NOT_A_CHECKPOINT.bin', b'SYNTHETIC_SHORT_FILE\n')
    trace = {}
    invoke('extract_rejects_tiny_noncheckpoint', 'full_extract_negative_only',
           lambda: cp.extract_layernorm(small_path, trace), trace, 'FILE_KIND_OR_SIZE')
    assert trace['open_returned'] == trace['close_returned'] == 1
    assert trace.get('read_attempted', 0) == trace.get('full_file_hash_attempted', 0) == 0
    absent_checkpoint = str(FIXTURES / 'never_checkpoint.safetensors')
    absent_patch = str(FIXTURES / 'never_KL_PATCH.npz')
    absent_manifest = str(FIXTURES / 'never_manifest.json')
    trace = {}
    invoke('acquire_missing_pin_before_any_open', 'full_acquire_negative_only',
           lambda: acquire.acquire_new_kl_parameters(
               absent_checkpoint, absent_manifest, None, absent_patch, None, None, trace),
           trace, 'EXTERNAL_FILE_PIN')
    assert 'new_kl_patch' not in trace and 'layernorm_checkpoint' not in trace
    raw, records, _, _, _ = fx.patch_fixture()
    negative = fx.negative_manifest(raw, records)
    manifest_raw = fx.json_bytes(negative)
    manifest_path = write_fixture('NEGATIVE_SYNTHETIC_MANIFEST.json', manifest_raw)
    candidate_pin = {k: records['rows'][k] for k in ('bytes', 'sha256')}
    trace = {}
    invoke('acquire_synthetic_parent_rejected_before_patch_checkpoint',
           'full_acquire_negative_only',
           lambda: acquire.acquire_new_kl_parameters(
               absent_checkpoint, manifest_path, fx.pin(manifest_raw), absent_patch,
               fx.pin(raw), candidate_pin, trace), trace, 'PATCH_ARRAY_IDENTITY')
    assert trace['status'] == 'failed' and trace['completed'] == 0
    assert 'layernorm_checkpoint' not in trace
    nested = trace['new_kl_patch']
    assert nested['status'] == 'failed' and nested['completed'] == 0
    assert nested['manifest_io']['completed'] == 1
    assert nested['manifest_io']['file_bytes_returned'] == len(manifest_raw)
    assert 'patch_io' not in nested and 'manifest_lineage_validated' not in nested


def nonempty_traces():
    sentinel = {'caller': 'must remain unchanged'}
    trace = dict(sentinel)
    invoke('extract_rejects_nonempty_trace_unchanged', 'entry_trace_negative',
           lambda: cp.extract_layernorm(str(FIXTURES / 'never_checkpoint'), trace),
           trace, 'TRACE_MUST_BE_EMPTY_EXACT_DICT')
    assert trace == sentinel
    trace = dict(sentinel)
    invoke('acquire_rejects_nonempty_trace_unchanged', 'entry_trace_negative',
           lambda: acquire.acquire_new_kl_parameters(
               str(FIXTURES / 'never_checkpoint'), str(FIXTURES / 'never_manifest'),
               None, str(FIXTURES / 'never_patch'), None, None, trace),
           trace, 'TRACE_MUST_BE_EMPTY_EXACT_DICT')
    assert trace == sentinel


def fixed_constants():
    return copy.deepcopy({
        'checkpoint_bytes': cp.CHECKPOINT_BYTES, 'checkpoint_sha256': cp.CHECKPOINT_SHA256,
        'tensor_count': cp.TENSOR_COUNT, 'target_identities': cp.TARGETS,
        'header_cap': cp.HEADER_CAP, 'read_chunk': cp.READ_CHUNK,
        'patch_cap': kp.PATCH_CAP, 'manifest_cap': kp.MANIFEST_CAP,
        'source_freeze': kp.SOURCE_FREEZE_SHA256, 'capsule': kp.CAPSULE_PIN,
        'parent_head': kp.PARENT_HEAD_SHA256, 'parent_rows': kp.PARENT_ROWS_SHA256,
        'row_ids': kp.ROW_IDS_SHA256, 'rows': kp.ROWS, 'layout': kp.LAYOUT,
        'acquisition_max_input_bytes': acquire.MAX_INPUT_FILE_BYTES})


def prohibit_children_and_network(event, arguments):
    if event in ('subprocess.Popen', 'os.system', 'os.fork', 'os.forkpty',
                 'os.posix_spawn', 'os.posix_spawnp', 'os.exec') or event.startswith('socket.'):
        raise RuntimeError('qualification forbids additional process or network: ' + event)


def io_leaves(value):
    if type(value) is not dict:
        return []
    if 'open_attempted' in value:
        return [value]
    result = []
    for nested in value.values():
        result.extend(io_leaves(nested))
    return result


def main():
    global FIXTURES
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    output = Path(args.out).resolve()
    if output.exists():
        raise RuntimeError('create-only controls path already exists')
    FIXTURES = output.parent / 'synthetic_fixtures'
    FIXTURES.mkdir(exist_ok=False)
    sys.addaudithook(prohibit_children_and_network)
    wall0, cpu0 = time.perf_counter(), time.process_time()
    before = fixed_constants()
    functions = (half_hand_oracle, f32_bit_preservation, nonfinite_and_extent,
                 header_layouts, patch_layouts, manifest_and_pin_frontdoors,
                 small_file_and_io_faults, full_path_failures, nonempty_traces)
    for function in functions:
        group = {'name': function.__name__, 'status': 'entered',
                 'first_observation': len(OBSERVATIONS)}
        GROUPS.append(group)
        try:
            function()
            group['status'] = 'passed'
        except Exception as error:
            group.update(status='failed', error_type=type(error).__name__,
                         message=str(error)[:2048])
        finally:
            group['observation_count'] = len(OBSERVATIONS) - group['first_observation']
    after = fixed_constants()
    returned = sum(x['returned'] for x in OBSERVATIONS)
    rejected = sum(x.get('expected_rejection_verified') is True for x in OBSERVATIONS)
    counts_match = (len(GROUPS), len(OBSERVATIONS), returned, rejected) == (9, 64, 7, 57)
    passed = counts_match and before == after and all(x['status'] == 'passed' for x in GROUPS)
    leaves = [leaf for observation in OBSERVATIONS for leaf in io_leaves(observation['trace'])]
    controls = {
        'schema': 'pft.lnparam.synthetic-qualification.v1',
        'status': 'passed' if passed else 'failed', 'groups': GROUPS,
        'api_calls': len(OBSERVATIONS), 'returned': returned,
        'expected_rejections_observed': rejected, 'expected_counts_match': counts_match,
        'observations': OBSERVATIONS,
        'fixed_production_constants_before': before, 'fixed_production_constants_after': after,
        'fixed_production_constants_unchanged': before == after,
        'synthetic_files': FIXTURE_RECORDS,
        'synthetic_symlinks': ['SYNTHETIC_LINK'] if (FIXTURES / 'SYNTHETIC_LINK').is_symlink() else [],
        'synthetic_regular_file_bytes': sum(x['bytes'] for x in FIXTURE_RECORDS),
        'production_io_leaf_trace_count': len(leaves),
        'production_io_totals': {key: sum(x.get(key, 0) for x in leaves) for key in
                                ('open_attempted', 'open_returned', 'read_attempted', 'read_returned',
                                 'file_bytes_returned', 'bytes_hashed', 'close_attempted', 'close_returned')},
        'scope': {'synthetic_only': True, 'full_extract_successes': 0,
                  'full_acquire_successes': 0, 'real_checkpoint_or_parameter_reads': 0,
                  'old_npz_decodes': 0, 'old_suite_runs': 0, 'model_calls': 0,
                  'envelope_core_calls': 0, 'network_requests': 0,
                  'production_expected_identity_monkeypatches': 0,
                  'complete_real_acquisition_success_covered': False,
                  'fault_injection': 'Only os.read/os.close, restored at context exit; no production pins changed'},
        'test_body_cpu_seconds': time.process_time() - cpu0,
        'test_body_wall_seconds': time.perf_counter() - wall0,
        'cost_scope': 'Body-only subset; owned-child import, output and complete cost are in parent operator'}
    raw = (json.dumps(controls, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=True, allow_nan=False) + '\n').encode('ascii')
    if len(raw) > 262144:
        raise RuntimeError('controls output exceeds fixed 256 KiB cap')
    with output.open('xb') as handle:
        if handle.write(raw) != len(raw):
            raise OSError('short controls write')
    print(json.dumps({'status': controls['status'], 'groups': len(GROUPS),
                      'api_calls': len(OBSERVATIONS), 'returned': returned,
                      'expected_rejections_observed': rejected}, sort_keys=True))
    return 0 if passed else 1


if __name__ == '__main__':
    raise SystemExit(main())
