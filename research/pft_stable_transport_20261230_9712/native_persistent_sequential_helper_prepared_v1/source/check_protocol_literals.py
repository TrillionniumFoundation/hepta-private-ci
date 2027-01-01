"""Sixteen finite wire-only cases. SOURCE_ONLY; no helper, ELF, or model import."""
import argparse
from copy import deepcopy
import os
from pathlib import Path
import resource
import signal
import struct
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_contract import BODY_PIN, Rejected, canonical, need, pin
import sequential_wire as w


def fixture():
    session = 'a' * 64
    query_pin = {'bytes': 512, 'sha256': '1' * 64}
    buffers = [{'argument': 0, 'kind': 'readbuf', 'byte_length': 512, 'sha256': '1' * 64},
               {'argument': 1, 'kind': 'readbuf', 'byte_length': 6272, 'sha256': BODY_PIN['sha256']}]
    reply = {**w.envelope('reply', session), 'ordinal': 1, 'query': query_pin,
        'body': BODY_PIN, 'native_u64_hex': '000000000000000c', 'abi_status_u32': 0,
        'core_u32': 12, 'elapsed_ns': '123', 'buffers': buffers,
        'buffer_bytes_unchanged': True, 'mappings_closed': True, 'native_attempted': 1,
        'native_returned': 1, 'reply_state': 'reply_observed', 'helper_terminal': False}
    final = {**w.envelope('final', session), 'status': 'normal', 'queries_seen': 88,
        'native_attempted': 88, 'native_returned': 88, 'replies_written': 88,
        'ctypes_ns_sum': '123', 'sealed_context_closed': True, 'source_after_verified': True,
        'runtime_after_verified': True, 'input_eof_observed': True,
        'helper_terminal': False, 'error': None, 'io': {'reads_returned': 1}}
    return session, query_pin, buffers, reply, final


def run(result):
    session, qp, buffers, reply, final = fixture()
    q = w.query(session, 1, qp)

    def check(name, operation, expected_error=None, expected_value=None):
        record = {'name': name, 'expected_error': expected_error, 'passed': False}
        result['records'].append(record)
        try:
            value = operation()
            record['returned'] = value
            need(expected_error is None, 'UNEXPECTED_RETURN')
            need(value == expected_value, 'UNEXPECTED_VALUE')
        except Rejected as error:
            record['error'] = str(error)
            if expected_error is None or str(error) != expected_error:
                raise
        record['passed'] = True

    def frame_roundtrip():
        value = w.finish(session)
        raw = w.encode_frame(value, 'finish')
        need(struct.unpack('<I', raw[:4])[0] == len(raw) - 4, 'LENGTH_PREFIX')
        decoded = w.decode_payload(raw[4:], 'finish')
        w.validate_finish(decoded, session)
        return {'payload_same': decoded == value, 'prefix_bytes': 4}

    def altered_query(**updates):
        v = deepcopy(q)
        v.update(updates)
        return lambda: w.validate_query(v, session, 1)

    def altered_reply(expected_code=12, **updates):
        v = deepcopy(reply)
        v.update(updates)
        return lambda: w.validate_reply(v, session, 1, qp, buffers, expected_code)

    check('01_canonical_finish', frame_roundtrip,
          expected_value={'payload_same': True, 'prefix_bytes': 4})
    check('02_exact_query', lambda: w.validate_query(q, session, 1))
    check('03_full_u32_twelve', lambda: w.validate_reply(reply, session, 1, qp, buffers, 12),
          expected_value=123)
    check('04_final_requires_external_wait4', lambda: w.validate_final(final, session, 123))
    check('05_duplicate_key', lambda: w.decode_payload(b'{"kind":"finish","kind":"finish"}', 'finish'),
          'DUPLICATE_JSON_KEY')
    check('06_float_forbidden', lambda: w.decode_payload(b'{"kind":"finish","queries":1.5}', 'finish'),
          'WIRE_VALUE_TYPE')
    check('07_bool_ordinal', altered_query(ordinal=True), 'QUERY_ORDINAL')
    check('08_skipped_ordinal', altered_query(ordinal=2), 'QUERY_BINDING')
    check('09_wrong_generation', altered_query(generation='3'), 'WIRE_ENVELOPE')
    check('10_unknown_field', altered_query(extra=0), 'WIRE_FIELDS')
    check('11_abi_high_word', altered_reply(native_u64_hex='000000010000000c', abi_status_u32=1),
          'NATIVE_ABI_HIGH_WORD')
    check('12_other_core_error', altered_reply(native_u64_hex='0000000080000001', core_u32=0x80000001),
          'NATIVE_CORE_ERROR')
    check('13_domain_error_is_not_saved_miss',
          altered_reply(expected_code=0, native_u64_hex='0000000080000000', core_u32=0x80000000),
          'SAVED_FULL_U32_MISMATCH')
    changed = deepcopy(buffers)
    changed[0]['sha256'] = '2' * 64
    check('14_changed_readbuf', altered_reply(buffers=changed), 'REPLY_READBUF')
    check('15_unclosed_mapping', altered_reply(mappings_closed=False), 'REPLY_READBUF')
    check('16_early_terminal', altered_reply(helper_terminal=True), 'PREMATURE_TERMINAL_CLAIM')
    need(len(result['records']) == 16 and all(r['passed'] for r in result['records']), 'CONTROLS_COUNT')
    result.update(status='completed', requests=16, returns=4, expected_refusals=12,
                  live_process_or_crash_controls_executed=0)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent,
         'CONTROL_OUTPUT_PATH')
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (3, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def alarm(_sig, _frame):
        raise Rejected('CONTROL_WALL_LIMIT')
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 5)
    start, cpu = time.monotonic_ns(), time.process_time_ns()
    record = {'schema': 'pft.native-sequential-wire-controls.v1', 'status': 'running',
        'records': [], 'new_helper_children': 0, 'new_native_calls': 0,
        'new_model_calls': 0, 'source_closure_imports': 0, 'actual_cases_loaded': 0}
    code = 1
    try:
        run(record)
        code = 0
    except BaseException as error:
        record.update(status='failed', error=w.err(error, 'controls'))
    record['requests_entered'] = len(record['records'])
    record['returns_observed'] = sum('returned' in r for r in record['records'])
    record['refusals_observed'] = sum('error' in r for r in record['records'])
    record['passed_groups'] = sum(r['passed'] for r in record['records'])
    record['observed_cost'] = {'wall_ns': str(time.monotonic_ns() - start),
                               'self_cpu_ns': str(time.process_time_ns() - cpu)}
    raw = canonical(record) + b'\n'
    w.create_bytes(output, raw, 65536, {})
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    signal.setitimer(signal.ITIMER_REAL, 0)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
