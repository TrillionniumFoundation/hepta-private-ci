"""Single actual integer proof + independent Fraction parity + admission controls.

This never runs Torch, a head capture, an optimizer, a graph DP or a backbone.
All stdout/stderr and failed runs are retained. There is no retry path.
"""
from fractions import Fraction as F
from pathlib import Path
import copy
import hashlib
import json
import math
import os
import resource
import signal
import struct
import subprocess
import sys
import time


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False,
                      allow_nan=False).encode()


def pack(raw):
    return dict(sha256=sha(raw), bytes_hex=raw.hex())


def blob(value):
    raw = bytes.fromhex(value['bytes_hex'])
    assert sha(raw) == value['sha256']
    return raw


def put(path, value):
    with path.open('xb') as f:
        f.write(value)


def snapshot(path, value):
    path.write_bytes(json.dumps(value, sort_keys=True, indent=2).encode() + b'\n')


def cpu_children():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return r.ru_utime + r.ru_stime


def exact(value):
    assert set(value) == {'coefficient_hex', 'denominator_hex', 'exponent'}
    numerator, denominator = int(value['coefficient_hex'], 16), int(value['denominator_hex'], 16)
    assert denominator > 0 and type(value['exponent']) is int
    return F(numerator, denominator) * F(2) ** value['exponent']


def target(value):
    assert set(value) == {'numerator', 'denominator'}
    return F(int(value['numerator']), int(value['denominator']))


def mutate_tensor(item, name, offset, replacement):
    raw = bytearray(blob(item))
    length = int.from_bytes(raw[:8], 'little')
    d = json.loads(raw[8:8 + length])[name]
    lo, hi = d['data_offsets']
    assert 0 <= offset <= hi - lo - len(replacement)
    start = 8 + length + lo + offset
    raw[start:start + len(replacement)] = replacement
    return pack(bytes(raw))


def control(original, label):
    changed = copy.deepcopy(original)
    if label == 'unexpected_caller_margin':
        changed['caller_margin'] = 999999
    elif label == 'hidden_sha_mismatch':
        changed['hidden_f32']['sha256'] = '0' * 64
    elif label in ('hidden_extent', 'hidden_nonfinite', 'hidden_coordinate_cap'):
        raw = bytearray(blob(changed['hidden_f32']))
        if label == 'hidden_extent':
            del raw[-4:]  # Remain inside the byte cap, reach the exact shape check.
        else:
            raw[:4] = struct.pack('<I', 0x7fc00000 if label == 'hidden_nonfinite' else 0x4f800001)
        changed['hidden_f32'] = pack(bytes(raw))
    elif label in ('capture_scope', 'capture_source', 'capture_input_sha'):
        capture = json.loads(blob(changed['capture_report']))
        if label == 'capture_scope':
            capture['production_eligible'] = True
        elif label == 'capture_source':
            capture['capture_source_sha256'] = '0' * 64
        else:
            capture['outputs']['INPUT772.f32le']['sha256'] = '0' * 64
        changed['capture_report'] = pack(encode(capture))
    elif label in ('feature_order', 'factor_a_excess', 'factor_b_vector_excess', 'wrong_k'):
        model = json.loads(blob(changed['model_request']))
        if label == 'feature_order':
            model['features'][0], model['features'][1] = model['features'][1], model['features'][0]
        elif label == 'wrong_k':
            model['features'][0] = mutate_tensor(model['features'][0], 'act_input', 771 * 4, b'\0' * 4)
        else:
            name = 'model.act_head.2.A' if label == 'factor_a_excess' else 'model.act_head.2.B'
            replacement = struct.pack('<f', 2.) if label == 'factor_a_excess' else struct.pack('<2f', 1., 1.)
            model['adapter'] = mutate_tensor(model['adapter'], name, 0, replacement)
            capture = json.loads(blob(changed['capture_report']))
            capture['input_identities']['current_adapter.safetensors']['sha256'] = model['adapter']['sha256']
            changed['capture_report'] = pack(encode(capture))
        changed['model_request'] = pack(encode(model))
    else:
        raise AssertionError(label)
    return encode(changed)


def main():
    owner_start, wall_start, child_start = time.process_time(), time.monotonic(), cpu_children()
    root = Path(sys.argv[1]).resolve(strict=True)
    plan_raw = (root / 'ACTUAL_PROTOCOL_v1.json').read_bytes()
    plan = json.loads(plan_raw)
    assert plan['schema'] == 'hepta.act.factor-f32.actual-qualification-plan.v1'
    assert sha(Path(__file__).read_bytes()) == plan['owner_source_sha256']
    assert sha((root / 'fraction_reference_v1.py').read_bytes()) == plan['reference_source_sha256']
    binary = Path(plan['binary_path'])
    assert sha(binary.read_bytes()) == plan['binary_sha256']
    assert sha((root / 'source/crates/laya-act-reachability-native/SOURCE_BINDING.json').read_bytes()) == plan['named_source_binding_sha256']
    model_raw = Path(plan['original_model_request_path']).read_bytes()
    assert sha(model_raw) == plan['original_model_request_sha256']
    capture_raw = (root / 'CAPTURE_RESULT.private.json').read_bytes()
    hidden_raw = (root / 'H256.f32le').read_bytes()
    assert sha(capture_raw) == plan['capture_report_sha256']
    assert sha(hidden_raw) == plan['hidden_f32_sha256']
    request = dict(schema='hepta.laya.act.factor-f32-fixed-h-request.v1',
                   model_request=pack(model_raw), capture_report=pack(capture_raw), hidden_f32=pack(hidden_raw))
    request_raw = encode(request)
    assert sha(request_raw) == plan['request_sha256'] and len(request_raw) == plan['request_bytes']
    out = root / 'actual_f32_v1'
    out.mkdir(exist_ok=False)
    put(out / 'ACTUAL_REQUEST.private.json', request_raw)
    calls, controls = [], []
    result = dict(schema='hepta.act.factor-f32.actual-qualification-result.v1', status='RUNNING',
                  protocol_sha256=sha(plan_raw), binary_sha256=plan['binary_sha256'],
                  named_source_binding_sha256=plan['named_source_binding_sha256'],
                  request_sha256=sha(request_raw), calls=calls, negative_controls=controls,
                  new_neural_forward_calls=0, new_head_capture_calls=0, new_graph_dp_calls=0,
                  holdout_rows=0, full_runtime_built=False, production_eligible=False)
    snapshot(out / 'RESULT.json', result)

    def invoke(label, command, stdin_bytes):
        remaining_cpu = plan['aggregate_child_cpu_limit_seconds'] - (cpu_children() - child_start)
        remaining_wall = plan['aggregate_wall_limit_seconds'] - (time.monotonic() - wall_start)
        assert remaining_cpu > 0 and remaining_wall > 0
        def limits():
            cap = min(plan['per_child_cpu_limit_seconds'], max(1, math.ceil(remaining_cpu)))
            resource.setrlimit(resource.RLIMIT_CPU, (cap, cap + 1))
            resource.setrlimit(resource.RLIMIT_AS, (plan['per_child_address_space_bytes'],) * 2)
            resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        stdout, stderr = out / (label + '.stdout'), out / (label + '.stderr')
        before_cpu, before_wall = cpu_children(), time.monotonic()
        timed_out = False
        with stdout.open('xb') as so, stderr.open('xb') as se:
            process = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=so, stderr=se,
                                       preexec_fn=limits, start_new_session=True)
            try:
                process.communicate(stdin_bytes, timeout=min(plan['per_child_wall_limit_seconds'], remaining_wall))
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(process.pid, signal.SIGKILL)
                process.communicate()
        cost = dict(label=label, command=command, exit_code=process.returncode, timed_out=timed_out,
                    child_cpu_seconds=cpu_children() - before_cpu, wall_seconds=time.monotonic() - before_wall,
                    stdout_sha256=sha(stdout.read_bytes()), stderr_sha256=sha(stderr.read_bytes()))
        if stdin_bytes is not None:
            cost['request_sha256'] = sha(stdin_bytes)
            cost['request_bytes'] = len(stdin_bytes)
        calls.append(cost)
        snapshot(out / 'RESULT.json', result)
        assert not timed_out, 'child timeout retained; no retry'
        return process.returncode, stdout.read_bytes()

    try:
        code, _ = invoke('fraction_reference', [sys.executable, str(root / 'fraction_reference_v1.py'),
                         str(out / 'ACTUAL_REQUEST.private.json'), str(out / 'REFERENCE.private.json')], None)
        assert code == 0, 'independent reference failed'
        reference_raw = (out / 'REFERENCE.private.json').read_bytes()
        reference = json.loads(reference_raw)
        assert reference['request_sha256'] == sha(request_raw)
        code, native_raw = invoke('actual_42', [str(binary)], request_raw)
        assert code == 0, 'actual native proof rejected; preserved'
        native = json.loads(native_raw)
        assert native['schema'] == 'hepta.laya.act.factor-f32-fixed-h-certificate.v1'
        assert native['request_sha256'] == sha(request_raw)
        assert native['named_source_binding_sha256'] == plan['named_source_binding_sha256']
        unsigned = dict(native)
        payload_sha = unsigned.pop('complete_result_payload_sha256')
        assert sha(encode(unsigned)) == payload_sha
        assert native['complete_model_request_sha256'] == plan['original_model_request_sha256']
        assert native['capture_report_sha256'] == plan['capture_report_sha256']
        assert native['hidden_f32_sha256'] == plan['hidden_f32_sha256']
        assert native['capture_input_cross_bindings_checked'] is True
        for key in ['capture_protocol_sha256', 'capture_source_sha256', 'math_profile_sha256']:
            assert native[key] == plan[key]
        original = json.loads(model_raw)
        assert native['identities'] == {
            'head_sha256': original['head']['sha256'], 'adapter_sha256': original['adapter']['sha256'],
            'parent_adapter_sha256': original['parent_adapter']['sha256'],
            'resident_source_sha256': original['resident_source']['sha256'],
            'original_model_source_sha256': original['original_model_source']['sha256'],
            'ordered_feature_sha256': [item['sha256'] for item in original['features']]}
        assert native['primitive_rounding_expression_conformance_assumed'] is True
        assert native['factor_norm_cap_is_new_profile_constraint'] is True
        assert native['hidden_coordinate_cap_is_interface_constraint'] is True
        assert native['outcome'] == reference['outcome']
        comparisons = 0
        for key in plan['global_fraction_fields']:
            assert exact(native[key]) == target(reference[key]), key
            comparisons += 1
        for key in ['original_family_all_rows_proved', 'current_family_all_rows_proved',
                    'current_reference_inside_original_exact_ball']:
            assert native[key] == reference[key]
        assert len(native['rows']) == len(reference['rows']) == 42
        for n, f in zip(native['rows'], reference['rows']):
            for key in ['index', 'editable_hidden_norm_cap_numerator', 'editable_hidden_norm_cap_denominator',
                        'original_family_action_zero_proved', 'current_family_action_zero_proved']:
                assert n[key] == f[key], (n['index'], key)
            for key in plan['row_fraction_fields']:
                assert exact(n[key]) == target(f[key]), (n['index'], key)
                comparisons += 1
            for key in ['base_absolute_monomial_sums', 'logit_rounding_error_upper']:
                assert len(n[key]) == len(f[key]) == 2
                for a, b in zip(n[key], f[key]):
                    assert exact(a) == target(b), (n['index'], key)
                    comparisons += 1
        assert comparisons == plan['expected_exact_fraction_comparisons'] == 475
        for key in plan['required_false_claims']:
            assert native[key] is False, key
        assert native['work'] == dict(integer_only_readout_bounds=42, new_neural_forward_calls=0,
                                    new_gelu_calls=0, gradient_calls=0, candidate_edits=0)
        result.update(native_outcome=native['outcome'], actual_response_sha256=sha(native_raw),
                      reference_sha256=sha(reference_raw), exact_fraction_comparisons=comparisons,
                      exact_hidden_grid_caps_compared=42, actual_native_proof_calls=1,
                      original_minimum_remaining_margin=native['original_minimum_remaining_margin'],
                      current_minimum_remaining_margin=native['current_minimum_remaining_margin'])
        for label, expected_error in plan['negative_controls']:
            negative_raw = control(request, label)
            code, reply = invoke(label, [str(binary)], negative_raw)
            rejection = json.loads(reply)
            assert code == 2 and rejection['outcome'] == 'REJECTED', label
            assert expected_error in rejection['error'], (label, rejection['error'])
            assert rejection['source_modified'] is False and rejection['production_eligible'] is False
            controls.append(dict(label=label, rejected=True, error=rejection['error'],
                                 request_sha256=sha(negative_raw), response_sha256=sha(reply)))
            snapshot(out / 'RESULT.json', result)
        result['status'] = 'PASS_CONDITIONAL_FIXED_H_ARITHMETIC_AND_ADMISSION'
    except BaseException as error:
        result['status'] = 'FAILED_RETAINED_NO_RETRY'
        result['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        result['aggregate_child_cpu_seconds'] = cpu_children() - child_start
        result['owner_cpu_seconds'] = time.process_time() - owner_start
        result['aggregate_wall_seconds'] = time.monotonic() - wall_start
        budget_ok = (result['aggregate_child_cpu_seconds'] <= plan['aggregate_child_cpu_limit_seconds']
                     and result['aggregate_wall_seconds'] <= plan['aggregate_wall_limit_seconds'])
        result['final_aggregate_cost_gate_passed'] = budget_ok
        result['measurement_boundary'] = 'Owner from entry through final cost gate; child complete wait includes stdin delivery but excludes parent request construction; final receipt serialization excluded. Child and owner CPU are disjoint.'
        budget_failed = result['status'].startswith('PASS_') and not budget_ok
        if budget_failed:
            result['status'] = 'FAILED_FINAL_AGGREGATE_BUDGET'
        snapshot(out / 'RESULT.json', result)
        print(json.dumps({k: v for k, v in result.items() if k not in ('calls', 'negative_controls')}), flush=True)
        if budget_failed:
            raise RuntimeError('final aggregate budget exceeded; no retry')


if __name__ == '__main__':
    main()
