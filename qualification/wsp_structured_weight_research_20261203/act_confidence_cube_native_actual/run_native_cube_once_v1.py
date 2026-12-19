"""One native 42-row cube proof, exact saved-evidence parity and 12 refusals.

No network, training, model capture, graph DP or retry. Mutated refusal inputs
are deterministic temporary admission probes, not model-edit candidates.
"""
import time
MODULE_ENTRY = time.monotonic()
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
import traceback

BOUNDS = {'aggregate_child_CPU_seconds': 20, 'combined_CPU_seconds': 30,
          'owner_wall_seconds': 60, 'owner_watchdog_seconds': 65,
          'actual_child_CPU_seconds': 15, 'actual_child_wall_seconds': 30,
          'control_child_CPU_seconds': 2, 'control_child_wall_seconds': 5,
          'child_address_space_bytes': 805306368, 'file_size_bytes': 16777216}
CONTROLS = [
    ('unexpected_teacher', 'unknown field'),
    ('unreviewed_upstream', 'unreviewed confidence feature semantics'),
    ('model_request_digest', 'complete SHA-256 binding mismatch'),
    ('unreviewed_resident', 'unreviewed source semantics'),
    ('duplicate_feature', 'duplicate retained feature file'),
    ('wrong_k_word', 'fixed F32 k/255 must encode actual k=7'),
    ('nonfinite_feature', 'nonfinite F32 word'),
    ('unsupported_dyadic_precision', 'retained dyadics exceed checked-i128 arithmetic profile'),
    ('coordinate_cap_excess', 'retained coordinate magnitude exceeds arithmetic profile'),
    ('nonfinite_factor', 'nonfinite F32 word'),
    ('wrong_rank', 'wrong dtype/shape for model.act_head.2.A'),
    ('stored_product_overflow', 'nonfinite F32 word')]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unique(pairs):
    obj = {}
    for key, value in pairs:
        need(key not in obj, 'duplicate JSON key')
        obj[key] = value
    return obj


def strict(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, allow_nan=False).encode()


def pack(raw):
    return {'sha256': sha(raw), 'bytes_hex': raw.hex()}


def blob(value):
    raw = bytes.fromhex(value['bytes_hex'])
    need(sha(raw) == value['sha256'], 'source pinned bytes')
    return raw


def pin(path):
    need(path.is_file() and not path.is_symlink(), 'regular fixed file')
    raw = path.read_bytes()
    return {'bytes': len(raw), 'sha256': sha(raw)}


def read_pin(path, identity):
    need(path.is_file() and not path.is_symlink() and path.stat().st_size <= 32*1024*1024,
         'bounded regular fixed input')
    raw = path.read_bytes()
    need({'bytes': len(raw), 'sha256': sha(raw)} == identity, 'complete fixed input identity '+path.name)
    return raw


def snapshot(path, value):
    path.write_bytes(json.dumps(value, sort_keys=True, indent=2, allow_nan=False).encode()+b'\n')


def cpu(kind):
    value = resource.getrusage(kind)
    return value.ru_utime+value.ru_stime


def finite_nonnegative(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


def mutate_tensor(item, name, offset, word):
    raw = bytearray(blob(item))
    length = int.from_bytes(raw[:8], 'little')
    entry = strict(raw[8:8+length])[name]
    lo, hi = entry['data_offsets']
    need(type(offset) is int and 0 <= offset <= hi-lo-4, 'bounded one-word mutation')
    start = 8+length+lo+offset
    raw[start:start+4] = struct.pack('<I', word)
    return pack(bytes(raw))


def control(request, name):
    changed = copy.deepcopy(request)
    if name == 'unexpected_teacher':
        changed['caller_hidden_box'] = []
    elif name == 'unreviewed_upstream':
        changed['upstream_source']['sha256'] = '0'*64
    elif name == 'model_request_digest':
        changed['model_request']['sha256'] = '0'*64
    else:
        model = strict(blob(changed['model_request']))
        if name == 'unreviewed_resident':
            model['resident_source']['sha256'] = '0'*64
        elif name == 'duplicate_feature':
            model['features'][1] = copy.deepcopy(model['features'][0])
        elif name in ('wrong_k_word', 'nonfinite_feature', 'unsupported_dyadic_precision', 'coordinate_cap_excess'):
            word = {'wrong_k_word': 0, 'nonfinite_feature': 0x7fc00000,
                    'unsupported_dyadic_precision': 1, 'coordinate_cap_excess': 0x46000400}[name]
            offset = 771*4 if name == 'wrong_k_word' else 0
            model['features'][0] = mutate_tensor(model['features'][0], 'act_input', offset, word)
        elif name == 'nonfinite_factor':
            model['adapter'] = mutate_tensor(model['adapter'], 'model.act_head.2.A', 0, 0x7fc00000)
        elif name == 'wrong_rank':
            raw = blob(model['adapter']); length = int.from_bytes(raw[:8], 'little')
            header = strict(raw[8:8+length]); header['model.act_head.2.A']['shape'] = [2, 32]
            new_header = encode(header)
            model['adapter'] = pack(len(new_header).to_bytes(8, 'little')+new_header+raw[8+length:])
        elif name == 'stored_product_overflow':
            model['adapter'] = mutate_tensor(model['adapter'], 'model.act_head.2.A', 0, 0x7f7fffff)
            model['adapter'] = mutate_tensor(model['adapter'], 'model.act_head.2.B', 0, 0x7f7fffff)
        else:
            raise ValueError('unregistered refusal input')
        changed['model_request'] = pack(encode(model))
    return encode(changed)


def main():
    need(not sys.flags.optimize and len(sys.argv) == 3, 'unoptimized fixed owner invocation')
    root = Path(sys.argv[1]).resolve(strict=True)
    plan_raw = (root/'NATIVE_ACTUAL_PROTOCOL_v1.json').read_bytes()
    need(sha(plan_raw) == sys.argv[2], 'externally frozen protocol identity')
    plan = strict(plan_raw)
    need(plan['schema'] == 'hepta.act.confidence-cube.native-actual-plan.v1'
         and plan['status'] == 'FROZEN_AFTER_INDEPENDENT_REVIEW', 'frozen native qualification protocol')
    need(plan['budget'] == BOUNDS and plan['negative_controls'] == [list(x) for x in CONTROLS], 'fixed budgets and refusal program')
    need(pin(Path(__file__)) == plan['owner_source'], 'executed owner identity')
    out = root/'native_actual_v1'
    out.mkdir(exist_ok=False)
    start_child = cpu(resource.RUSAGE_CHILDREN)
    calls, controls = [], []
    result = {'schema': 'hepta.act.confidence-cube.native-actual-result.v1', 'status': 'RUNNING',
        'protocol_sha256': sha(plan_raw), 'calls': calls, 'negative_controls': controls,
        'actual_head_capture_calls': 0, 'new_neural_calls': 0, 'new_GELU_calls': 0,
        'new_backbone_calls': 0, 'new_graph_DP_calls': 0, 'new_optimizer_calls': 0,
        'production_eligible': False, 'full_runtime_built_here': False,
        'automatic_retries': 0, 'failed_attempts_preserved': True,
        'negative_inputs_are_private_temporary_admission_probes_not_candidates': True}
    snapshot(out/'RESULT.json', result)

    def alarm(signum, frame):
        raise TimeoutError('fixed native qualification watchdog; no retry')

    signal.signal(signal.SIGALRM, alarm)
    remaining = BOUNDS['owner_watchdog_seconds']-(time.monotonic()-MODULE_ENTRY)
    need(remaining > 0, 'startup exceeded fixed watchdog')
    signal.setitimer(signal.ITIMER_REAL, remaining)
    error = None
    binary = Path(plan['binary_path'])

    def invoke(name, data, actual=False):
        used_cpu = cpu(resource.RUSAGE_CHILDREN)-start_child
        wall_left = BOUNDS['owner_wall_seconds']-(time.monotonic()-MODULE_ENTRY)
        need(used_cpu < BOUNDS['aggregate_child_CPU_seconds'] and wall_left > 0, 'remaining complete qualification budget')
        cap = BOUNDS['actual_child_CPU_seconds' if actual else 'control_child_CPU_seconds']
        cap = min(cap, max(1, math.ceil(BOUNDS['aggregate_child_CPU_seconds']-used_cpu)))
        wall_cap = min(wall_left, BOUNDS['actual_child_wall_seconds' if actual else 'control_child_wall_seconds'])

        def limits():
            resource.setrlimit(resource.RLIMIT_CPU, (cap, cap+1))
            resource.setrlimit(resource.RLIMIT_AS, (BOUNDS['child_address_space_bytes'],)*2)
            resource.setrlimit(resource.RLIMIT_FSIZE, (BOUNDS['file_size_bytes'],)*2)
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

        before_cpu, before_wall = cpu(resource.RUSAGE_CHILDREN), time.monotonic()
        stdout, stderr = out/(name+'.stdout'), out/(name+'.stderr')
        process = None
        failure = None
        cleanup_error = None
        child_reaped = False
        try:
            with stdout.open('xb') as so, stderr.open('xb') as se:
                process = subprocess.Popen([str(binary)], stdin=subprocess.PIPE, stdout=so, stderr=se,
                                           preexec_fn=limits, start_new_session=True)
                try:
                    process.communicate(data, timeout=wall_cap)
                except BaseException as exc:
                    failure = type(exc).__name__+': '+str(exc)
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    try:
                        process.communicate(timeout=5)
                    except BaseException as cleanup_exc:
                        cleanup_error = type(cleanup_exc).__name__+': '+str(cleanup_exc)
                    finally:
                        child_reaped = process.returncode is not None
                    raise
        finally:
            child_reaped = process is not None and process.returncode is not None
            cleanup_incomplete = process is not None and not child_reaped
            waited_wall = time.monotonic()-before_wall
            row = {'name': name, 'exit_code': None if process is None else process.returncode,
                   'full_waited_child_CPU_seconds': cpu(resource.RUSAGE_CHILDREN)-before_cpu,
                   'full_waited_wall_seconds': waited_wall, 'wall_acceptance_seconds': wall_cap,
                   'request': {'bytes': len(data), 'sha256': sha(data)},
                   'stdout': pin(stdout) if stdout.exists() else None,
                   'stderr': pin(stderr) if stderr.exists() else None,
                   'exception': failure, 'child_reaped': child_reaped,
                   'cleanup_error': cleanup_error, 'cleanup_incomplete': cleanup_incomplete,
                   'cost_partial': cleanup_incomplete}
            calls.append(row); snapshot(out/'RESULT.json', result)
        need(process is not None and child_reaped and failure is None and waited_wall <= wall_cap, 'complete per-invocation wall gate')
        need(row['full_waited_child_CPU_seconds'] <= cap, 'complete per-invocation CPU gate')
        return process.returncode, stdout.read_bytes()

    try:
        need(pin(binary) == plan['binary'], 'qualified executable identity')
        module_raw = read_pin(root/'verify_native_cube_v1.py', plan['verification_source'])
        inputs = {name: read_pin(root/name, identity) for name, identity in plan['input_pins'].items()}
        namespace = {'__name__': 'pinned_cube_parity'}
        exec(compile(module_raw, str(root/'verify_native_cube_v1.py'), 'exec'), namespace)
        request_raw = inputs['ACTUAL_REQUEST.private.json']
        request = strict(request_raw)
        need(len(request_raw) < BOUNDS['file_size_bytes'], 'complete native input byte cap')
        model_raw = blob(request['model_request'])
        need(sha(model_raw) == plan['original_model_request_sha256'], 'unaltered original full request')
        need(request['upstream_source']['sha256'] == plan['upstream_source_sha256'], 'reviewed upstream witness')
        snapshot(out/'STARTED.json', {'protocol_sha256': sha(plan_raw), 'owner_source': plan['owner_source'],
            'verification_source': plan['verification_source'], 'binary': plan['binary'],
            'request': plan['input_pins']['ACTUAL_REQUEST.private.json'], 'max_actual_proof_invocations': 1,
            'max_refusal_invocations': 12, 'automatic_retry': False})
        code, response_raw = invoke('actual_42', request_raw, True)
        need(code == 0, 'single actual native proof rejected or failed; retained without retry')
        parity = namespace['verify'](response_raw, request_raw, inputs, plan)
        result['exact_parity'] = parity
        result['actual_proof_invocations'] = 1
        for name, message in CONTROLS:
            data = control(request, name)
            code, raw = invoke(name, data)
            rejected = strict(raw)
            need(code == 2 and rejected.get('schema') == 'hepta.laya.act.native-rejection.v1'
                 and rejected.get('outcome') == 'REJECTED' and message in rejected.get('error', ''), 'expected typed refusal '+name)
            need(rejected.get('source_modified') is False and rejected.get('durable_receipt') is False
                 and rejected.get('production_eligible') is False, 'refusal scope '+name)
            controls.append({'name': name, 'expected_error_fragment': message, 'request': calls[-1]['request'],
                             'result': calls[-1]['stdout'], 'typed_rejection_verified': True})
        need(len(calls) == 13 and len(controls) == 12, 'all fixed proof and refusal invocations')
        for name, identity in plan['input_pins'].items():
            need(pin(root/name) == identity, 'unchanged complete input '+name)
        need(pin(binary) == plan['binary'] and pin(root/'verify_native_cube_v1.py') == plan['verification_source']
             and pin(Path(__file__)) == plan['owner_source'], 'unchanged executed sources and binary')
        result['all_fixed_completion_gates_passed'] = True
        result['status'] = 'COMPLETE_QUALIFIED_NATIVE_CUBE_PARITY_AND_REFUSALS'
    except BaseException as exc:
        error = exc
        result['status'] = 'FAILED_PRESERVED_NO_RETRY'
        result['failure'] = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        snapshot(out/'FAILURE.json', result['failure'])
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        members = {}
        for path in sorted(out.iterdir()):
            if path.name not in ('RESULT.json', 'COMPLETE_COST.json'):
                members[path.name] = pin(path)
        snapshot(out/'OUTPUT_MEMBERS_BEFORE_FINAL_RECEIPT.json', members)
        child_cpu = cpu(resource.RUSAGE_CHILDREN)-start_child
        owner_cpu = cpu(resource.RUSAGE_SELF)
        wall = time.monotonic()-MODULE_ENTRY
        cost = {'complete_waited_child_CPU_seconds': child_cpu, 'full_owner_CPU_seconds': owner_cpu,
                'combined_CPU_seconds': child_cpu+owner_cpu, 'owner_wall_seconds_since_module_entry': wall,
                'maximum_owner_rss_KiB': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
        cost_partial = any(call['cost_partial'] for call in calls)
        within = (not cost_partial and all(finite_nonnegative(v) for v in cost.values())
                  and child_cpu <= BOUNDS['aggregate_child_CPU_seconds']
                  and child_cpu+owner_cpu <= BOUNDS['combined_CPU_seconds']
                  and wall <= BOUNDS['owner_wall_seconds'])
        result['complete_cost'] = cost
        result['cost_partial'] = cost_partial
        result['all_launched_children_reaped'] = not cost_partial
        result['final_aggregate_budget_gate_passed'] = within
        result['cost_scope'] = 'Full owner RUSAGE_SELF includes startup/imports, full input validation, all complete waited child commands, exact comparison, refusal construction, all output file hashes and input rechecks. Wall starts at first module time call. Final small RESULT/COMPLETE_COST serialization/hash/print/exit excluded; evidence archive and transfer are separately measured. Child costs are not added twice.'
        result['temporary_refusal_request_storage'] = 'Complete original ACTUAL_REQUEST is pinned once; each exact mutated input is deterministically reconstructed by the pinned owner source and its name. Whole request SHA/bytes and complete stdout/stderr are retained. No unretained model selection or edit is attempted.'
        if not within:
            result['status'] = ('FAILED_INCOMPLETE_CHILD_CLEANUP' if cost_partial
                                else 'FAILED_FINAL_COMPLETE_BUDGET_GATE')
            error = RuntimeError('unreaped owned child; cost partial' if cost_partial
                                 else 'complete final budget exceeded')
        snapshot(out/'RESULT.json', result)
        snapshot(out/'COMPLETE_COST.json', {'status': result['status'], 'protocol_sha256': sha(plan_raw),
            'result': pin(out/'RESULT.json'), 'owner_source': plan['owner_source'],
            'verification_source': plan['verification_source'], 'cost': cost,
            'complete_invocation_count': len(calls), 'typed_refusals': len(controls),
            'within_budgets': within, 'cost_partial': cost_partial,
            'all_launched_children_reaped': not cost_partial, 'work': result.get('exact_parity', {}).get('native_work'),
            'exact_comparisons': result.get('exact_parity', {}).get('comparisons')})
        print(json.dumps({'status': result['status'], 'cost': cost, 'result': pin(out/'RESULT.json'),
                          'complete_cost': pin(out/'COMPLETE_COST.json')}, sort_keys=True), flush=True)
    if error is not None:
        raise error


if __name__ == '__main__':
    main()
