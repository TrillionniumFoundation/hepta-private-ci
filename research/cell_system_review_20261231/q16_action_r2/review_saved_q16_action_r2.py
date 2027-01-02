"""Read saved Q16 action bytes; never import or execute candidate code."""
from __future__ import annotations
import argparse
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import resource
import stat
import struct
import time
import zipfile

Q, K, D = 1 << 24, 1 << 16, 7372800
MAGIC = int.from_bytes(b'HD5ACR00', 'little')
OUTMAGIC = int.from_bytes(b'HD5ACOUT', 'little')
R2_SHA = 'e2fb953dd27fc20aadbe7d28ea09cfd19c2c08a34706fb2c12d89374c2511843'
INNER_SHA = '615ecf368b3b7ed31d30ece5c7f3ef8c11cdfa195bed8ce8fc4ead6f32a0d261'
R1_SHA = '6bf28482fc0cea4b5a181a275029135c700e335583fe7754d1e2ae589412afe3'
FROZEN_SHA = '38444e4c3091987117b7acd183ad3cdda165d92ecbffcc291f2d834d58105a55'
PROTOCOL_SHA = '5b6f6067e84b8f2e98c150b0c07e2f3d901c9e7070f8ac5d9d41691f86b0e3e8'
CHECKS = 0


def need(value, label):
    global CHECKS
    CHECKS += 1
    if not value:
        raise AssertionError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def unique(items):
    d = {}
    for k, v in items:
        need(k not in d, 'duplicate JSON key')
        d[k] = v
    return d


def js(b):
    return json.loads(b, object_pairs_hook=unique)


def canonical(x):
    return (json.dumps(x, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()


def ordinary(path, cap=32 << 20):
    p = Path(path)
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= cap,
         'bounded ordinary source')
    b = p.read_bytes()
    after = p.lstat()
    fields = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink,
                        s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(before) == fields(after) and len(b) == before.st_size, 'source stable')
    return b


def archive(b, index_name):
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        info = z.infolist()
        names = [i.filename for i in info]
        need(len(names) <= 12000 and len(names) == len(set(names)), 'complete unique archive')
        need(sum(i.file_size for i in info) <= 32 << 20, 'uncompressed archive bound')
        for i in info:
            p = PurePosixPath(i.filename)
            need(not p.is_absolute() and '..' not in p.parts and not i.is_dir(), 'ordinary member name')
        need(z.testzip() is None, 'all member CRCs')
        files = {n: z.read(n) for n in names}
    idx = js(files[index_name])
    rows = idx['files']
    need(len(rows) + 1 == len(files), 'manifest cardinality')
    need({r['path'] for r in rows} | {index_name} == set(files), 'manifest exact set')
    for r in rows:
        data = files[r['path']]
        need(len(data) == r['bytes'] and sha(data) == r['sha256'], 'complete original member bytes')
    return files


def expected(packet, output_size, work_size, alias):
    """Independent integer statement of the public input and action contract."""
    if max(len(packet), output_size, work_size) > 576:
        return 1, 0, None, None, None
    if alias:
        return 4, 0, None, None, None
    if (len(packet), output_size, work_size) != (576, 128, 64):
        return 0, 0xffffffff, None, None, None
    words = struct.unpack('<72Q', packet)
    a, t, h = words[4:7]
    if words[:4] != (MAGIC, 1, D, Q) or words[7] != 32:
        return 0, 0xffffffff, None, None, None
    if not (Q // 4 <= a <= 3 * Q // 4 and 0 <= t <= 4 and h < 1 << t):
        return 0, 0xffffffff, None, None, None
    u, v = words[8::2], words[9::2]
    if not (all(1 <= n <= D for n in u + v) and sum(u) == sum(v) == D and u != v):
        return 0, 0xffffffff, None, None, None
    rows = [i for i in range(32) if i >> (5 - t) == h]
    total = sum((Q - a) * u[i] + a * v[i] for i in rows)
    plus = sum((Q - a) * u[i] + a * v[i] for i in rows if (i >> (4 - t)) & 1)
    need(0 < plus < total <= Q * D, 'strict causal mass')
    signed = 2 * plus - total
    numerator = abs(signed)
    scaled = numerator * K
    floor, remainder = divmod(scaled, total)
    up = int(2 * remainder > total or (2 * remainder == total and floor % 2 == 1))
    magnitude = floor + up
    sign = 0 if signed == 0 else (1 if signed > 0 else 2)
    need(scaled < 1 << 63 and 2 * remainder < 1 << 48, 'declared finite intermediate widths')
    if magnitude >= K:
        return 0, 0xfffffffe, None, None, None
    output = struct.pack('<16Q', OUTMAGIC, 1, Q, K, a, t, h, total, plus,
                         sign if magnitude else 0, magnitude, numerator, floor, remainder, up, 0)
    work = struct.pack('<8Q', D, D, len(rows), scaled, 2 * remainder, sign, 0, 0)
    action = Fraction((1 if signed >= 0 else -1) * magnitude, K)
    exact = Fraction(signed, total)
    need(abs(action - exact) <= Fraction(1, 2 * K), 'RNE absolute action error')
    detail = dict(total_mass=total, plus_mass=plus, absolute_numerator=numerator,
                  scaled_numerator=scaled, quotient=floor, remainder=remainder,
                  round_up=up, magnitude=magnitude, exact_sign=sign, matched_rows=len(rows),
                  status=128, exact_action=[str(exact.numerator), str(exact.denominator)],
                  quantized_action=[str(action.numerator), str(action.denominator)])
    return 0, 128, output, work, detail


def inspect_calls(files, frozen):
    native, reference = js(files['NATIVE_RESULT.json']), js(files['REFERENCE_RESULT.json'])
    positives = {r['id']: r for r in native['positive']}
    negatives = {r['id']: r for r in native['negative']}
    refs = {r['id']: r for r in reference['cases']}
    need(len(positives) == len(native['positive']) == len(refs) == 1812, 'all original positive records')
    need(len(negatives) == len(native['negative']) == 35, 'all original refusal records')
    folders = {n.split('/')[1] for n in files if n.startswith('calls/')}
    expected_folders = set(positives) | {'reject_' + n for n in negatives}
    need(folders == expected_folders and len(folders) == 1847, 'complete actual call set')
    leafs = {'input.bin', 'CALL_INTENT.json', 'CALL_RETURN.json',
             'source_after.bin', 'output_after.bin', 'work_after.bin'}
    records, maximum_error, domain_count, unit_count, abi_count = [], Fraction(), 0, 0, 0
    for label in sorted(folders):
        prefix = 'calls/' + label + '/'
        need({n[len(prefix):] for n in files if n.startswith(prefix)} == leafs, 'six complete call records')
        packet = files[prefix + 'input.bin']
        intent, ret = js(files[prefix + 'CALL_INTENT.json']), js(files[prefix + 'CALL_RETURN.json'])
        alias = intent['alias_source_output']
        need(type(alias) is bool and intent['source_bytes'] == len(packet), 'actual original intent')
        before_source = b'\xc7' * 32 + packet + b'\xc7' * 32
        before_output = before_source if alias else b'\xc7' * 32 + b'\xa5' * intent['output_bytes'] + b'\xc7' * 32
        before_work = b'\xc7' * 32 + b'\xa5' * intent['work_bytes'] + b'\xc7' * 32
        need(intent['before_complete_sha256'] == list(map(sha, (before_source, before_output, before_work))),
             'all complete before allocations')
        source, output, work = (files[prefix + n + '_after.bin'] for n in ('source', 'output', 'work'))
        need(source == before_source, 'whole immutable source and guards')
        need(len(output) == len(before_output) and len(work) == len(before_work), 'whole mutable allocation sizes')
        need(all(a[:32] == b'\xc7' * 32 and a[-32:] == b'\xc7' * 32 for a in (source, output, work)),
             'all actual redzones')
        abi, core, out_expected, work_expected, detail = expected(packet, intent['output_bytes'], intent['work_bytes'], alias)
        need(ret['raw_return'] == ((abi << 32) | core) and ret['abi_status'] == abi and ret['core_result'] == core,
             'independently computed ABI and Core returns')
        need(ret['source_unchanged'] and ret['redzones_unchanged'] and ret['output_capture_is_source_allocation'] == alias,
             'stored return facts and aliases')
        need(ret['output_unchanged'] == (output == before_output) and ret['work_unchanged'] == (work == before_work),
             'stored mutation facts match full bytes')
        if core == 128 and abi == 0:
            need(label in positives and not alias, 'successful call label')
            need(output[32:-32] == out_expected and work[32:-32] == work_expected, 'every output and work byte')
            row = positives[label]
            need(all(row[k] == v for k, v in ret.items()), 'native aggregate exact return')
            need(row['output_sha256'] == refs[label]['output_sha256'] == sha(out_expected)
                 and row['work_sha256'] == refs[label]['work_sha256'] == sha(work_expected)
                 and refs[label]['input_sha256'] == sha(packet), 'whole original reference binding')
            need(refs[label]['reference'] == detail, 'all independent reference fields')
            need(row['quantized_action'] == detail['quantized_action'], 'native action')
            exact = Fraction(*map(int, detail['exact_action']))
            actual = Fraction(*map(int, detail['quantized_action']))
            maximum_error = max(maximum_error, abs(actual - exact))
        else:
            need(label.startswith('reject_') and label[7:] in negatives, 'refusal label')
            row = negatives[label[7:]]
            need(all(row[k] == v for k, v in ret.items()), 'refusal aggregate exact return')
            need(output == before_output and work == before_work, 'every refusal allocation unchanged')
            abi_count += int(abi != 0)
            domain_count += int(abi == 0 and core == 0xffffffff)
            unit_count += int(abi == 0 and core == 0xfffffffe)
        records.append({'id': label, 'abi_status': abi, 'core_result': core, 'input_sha256': sha(packet),
                        'complete_output_sha256': sha(output), 'complete_work_sha256': sha(work)})
    need((domain_count, unit_count, abi_count) == (26, 6, 3), 'exact refusal layers')
    words = sorted({Q // 2} | {r['shrink_word'] for r in frozen['records']})
    need(len(words) == 55 and len(frozen['records']) == 96, 'all saved policy parameters')
    packed_catalog = struct.pack('<64Q', *(v for pair in frozen['catalog'] for v in pair))
    for origin, values in (('saved_candidate_or_baseline', words), ('full_parameter_domain_endpoint', (Q // 4, 3 * Q // 4))):
        required = set()
        for a in values:
            for t in range(5):
                for h in range(1 << t):
                    label = f'{origin}_{a}_{t}_{h}'
                    required.add(label)
                    need(label in positives and files['calls/' + label + '/input.bin'] ==
                         struct.pack('<8Q', MAGIC, 1, D, Q, a, t, h, 32) + packed_catalog,
                         'original frozen policy and complete causal prefix input')
        need({n for n in positives if n.startswith(origin + '_')} == required, 'exact named prefix family')
    rne = [n for n in positives if n.startswith('rne_')]
    need(len(rne) == 44 and 'exact_zero_action' in positives, 'RNE and zero finite boundaries')
    intended_rne = set()
    for lower in (0, 1, 2, 3, 32767, 32768, 65534, 65535):
        for side in (-1, 0, 1):
            for negative in (0, 1):
                name = f'rne_{lower}_{side}_{negative}'
                rejected = lower == 65535 and side >= 0
                label = ('reject_' if rejected else '') + name
                intended_rne.add(label)
                delta = 4 * lower + 2 + side
                pair = (262144 - delta, 262144 + delta)
                if negative:
                    pair = pair[::-1]
                tail, extra = divmod(D - sum(pair), 30)
                u = list(pair) + [tail + int(i < extra) for i in range(30)]
                v = list(u)
                v[2], v[3] = v[2] + 1, v[3] - 1
                wanted = struct.pack('<8Q', MAGIC, 1, D, Q, Q // 2, 4, 0, 32)
                wanted += struct.pack('<64Q', *(n for row in zip(u, v) for n in row))
                need(files['calls/' + label + '/input.bin'] == wanted, 'complete intended RNE tie-side input')
    need({n for n in folders if n.startswith(('rne_', 'reject_rne_'))} == intended_rne,
         'all 48 named rounding boundaries')
    return {'actual_ABI_calls': len(folders), 'positive': len(positives), 'refusals': len(negatives),
            'Core_domain_refusals': domain_count, 'Core_unit_action_refusals': unit_count,
            'ABI_pre_Core_refusals': abi_count,
            'full_positive_payload_bytes': 1812 * (128 + 64),
            'maximum_action_error': [str(maximum_error.numerator), str(maximum_error.denominator)],
            'all_original_1705_saved_prefix_inputs_equal': True,
            'records': records}


def original_mode(args):
    raw = ordinary(args.archive)
    need(len(raw) == 6166106 and sha(raw) == R2_SHA, 'fixed original R2 archive')
    outer = archive(raw, 'OUTER_MEMBERS.json')
    inner_raw = outer['original/CLOSED_RAW.zip']
    need(len(inner_raw) == 4429197 and sha(inner_raw) == INNER_SHA, 'original closed inner archive')
    inner = archive(inner_raw, 'CLOSED_MEMBER_INDEX.json')
    need(len(inner) == 11094 and len(outer) == 32, 'fixed nested archive cardinalities')
    protocol_bytes = outer['inputs/PROTOCOL_R0.json']
    need(sha(protocol_bytes) == PROTOCOL_SHA, 'actual frozen R2 protocol')
    protocol = js(protocol_bytes)
    frozen_raw = outer['inputs/source/FROZEN_LEARNING_INPUTS_R0.json']
    need(sha(frozen_raw) == FROZEN_SHA, 'fixed saved learning data')
    frozen = js(frozen_raw)
    result, terminal = js(inner['RESULT.json']), js(outer['original/TERMINAL.json'])
    need(result['status'] == terminal['status'] == 'passed_pending_outer', 'original child status')
    need(result['inputs_before'] == result['inputs_after'] == protocol['inputs'], 'all original source guards')
    for name, expected_id in protocol['inputs'].items():
        b = outer['inputs/source/' + name]
        need({'bytes': len(b), 'sha256': sha(b)} == expected_id, 'actual source file identity')
    need(result['native_counts'] == terminal['native_counts'] == {'native_entered': 1847, 'native_returned': 1847},
         'both actual counter files')
    need(result['reference_counts'] == protocol['expected_reference_counts'], 'original reference count contract')
    methods = result['compiler_method_observations']
    for method, count in (('assemble_program', 1), ('emit_program_machine', 2), ('compile_program_machine', 1), ('verify_program', 5)):
        need(methods[method + '_entered'] == methods[method + '_returned'] == count, 'actual compiler observations')
    need(js(inner['MACHINE_ABI_BEFORE_CHECK.json'])['foreign_buffer_exports'] == [['f0', 576]], 'actual common ABI extent')
    before, after = (js(outer['custody/INPUT_ENVIRONMENT_' + s + '.private.json']) for s in ('BEFORE', 'AFTER'))
    need(before['compiler'] == after['compiler'] and before['payloads'] == after['payloads'], 'complete source inventory guards')
    phase = js(outer['custody/OUTER_PHASE_TERMINAL.private.json'])
    need(phase['pre_custody_exit_code'] == phase['child']['returncode'] == 0 and phase['failure'] is None
         and phase['original_leader_reaped'] and phase['child']['original_group_observed_empty'], 'outer original child lifecycle')
    need(outer['custody/CHILD.stderr'] == b'', 'original child stderr empty')
    return inner, frozen, outer, result, terminal, methods


def controls(path):
    p = Path(path)
    controller = js(ordinary(p / 'R2_CONTROLLER_TERMINAL_TOOL.private.json'))
    wrapped = js(ordinary(p / 'R2_RUN_READ_TOOL.private.json'))
    need(controller['state'] == 'succeeded' and controller['exit_code'] == 0
         and controller['output_complete'] and controller['output_durable'], 'authoritative controller terminal')
    need(bytes.fromhex(wrapped['stdout']['bytes_hex']) == wrapped['stdout']['text'].encode(), 'original stdout byte identity')
    provider = js(wrapped['stdout']['text'])
    receipt = provider['cloud_receipt']
    need(provider['state'] == receipt['state'] == 'succeeded' and receipt['exit_code'] == 0
         and provider['submit_attempts'] == 1 and provider['cloud_execution_stopped']
         and receipt['cloud_execution_stopped'] and receipt['cloud_process_group_alive'] is False,
         'original provider final exit and actual stopped group')
    need(provider['code_sha256'] == 'ec46d1e15182fc63e9d3f5a21953821084e84e3def4cc51bb4be0bc6e94f8a93'
         and provider['artifacts']['Q16_ACTION_RAW.zip']['sha256'] == R2_SHA, 'actual execution input and output binding')
    small = js(ordinary(p / 'R2_ORIGINAL_SMALL_TOOL.private.json'))
    outer_record = next(r for r in small['files'] if r['path'].endswith('Q16_R2_OUTER_RESULT.json'))
    need(len(outer_record['text'].encode()) == outer_record['size'] and sha(outer_record['text'].encode()) == outer_record['sha256'],
         'complete original outer result bytes')
    outer = js(outer_record['text'])
    need(outer['exit_code_candidate'] == outer['child']['returncode'] == 0 and outer['failure'] is None
         and outer['archive']['sha256'] == R2_SHA, 'original outer result and archive')
    return {'controller_exit': 0, 'provider_exit': 0, 'outer_exit': 0, 'child_exit': 0,
            'provider_stopped': True, 'provider_group_alive': False, 'dispatches': 1,
            'child_wall_seconds': outer['child']['elapsed_seconds'],
            'outer_wall_seconds': outer['wall_through_archive_readback_seconds']}


def failed_r1(path):
    b = ordinary(path)
    need(len(b) == 3416817 and sha(b) == R1_SHA, 'original R1 failure archive')
    files = archive(b, 'OUTER_MEMBERS.json')
    failure = js(files['partial/evidence/FAILURE.json'])
    need(failure['native_counts'] == {'native_entered': 1, 'native_returned': 1}, 'R1 original first-call counters')
    need(js(files['partial/evidence/MACHINE_ABI_BEFORE_CHECK.json'])['foreign_buffer_exports'] == [['f0', 64]],
         'R1 actual wrong extent')
    base = 'partial/evidence/calls/saved_candidate_or_baseline_6291456_0_0/'
    packet = files[base + 'input.bin']
    ret = js(files[base + 'CALL_RETURN.json'])
    need(len(packet) == 576 and ret['abi_status'] == 1 and ret['core_result'] == 0
         and ret['raw_return'] == 1 << 32, 'R1 actual ABI rejection before Core')
    for name, payload in [('source', packet), ('output', b'\xa5' * 128), ('work', b'\xa5' * 64)]:
        need(files[base + name + '_after.bin'] == b'\xc7' * 32 + payload + b'\xc7' * 32, 'R1 complete unchanged allocation')
    return {'actual_ABI_calls': 1, 'abi_status': 1, 'core_result': 0,
            'foreign_extent': 64, 'input_bytes': 576, 'all_buffers_unchanged': True,
            'remains_failed': True, 'original_archive_sha256': R1_SHA}


def main():
    start, cpu = time.monotonic(), time.process_time()
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--controls')
    parser.add_argument('--r1')
    parser.add_argument('--public-capture', action='store_true')
    args = parser.parse_args()
    if args.public_capture:
        files = archive(ordinary(args.archive), 'PUBLIC_MEMBERS.json')
        frozen_raw = files.pop('FROZEN_LEARNING_INPUTS_R0.json')
        need(sha(frozen_raw) == FROZEN_SHA, 'public capture original frozen data')
        frozen = js(frozen_raw)
        original = None
    else:
        files, frozen, outer, original, terminal, methods = original_mode(args)
    call_result = inspect_calls(files, frozen)
    actual_terminals = controls(args.controls) if args.controls else None
    predecessor = failed_r1(args.r1) if args.r1 else None
    result = {'schema': 'hepta.q16-action.saved-byte-review.r0', 'status': 'passed',
              'scope': 'saved-byte arithmetic and custody review; no candidate execution',
              'calls': call_result, 'authoritative_terminals': actual_terminals,
              'retained_first_failure': predecessor, 'new_HIA_calls': 0, 'new_samples': 0,
              'new_fits': 0, 'owner_adoptions': 0, 'original_archive_sha256': None if args.public_capture else R2_SHA,
              'checks': CHECKS, 'elapsed_before_result_seconds': time.monotonic() - start,
              'CPU_before_result_seconds': time.process_time() - cpu}
    out = Path(args.output)
    need(not out.exists(), 'new saved review destination')
    out.mkdir(mode=0o700)
    (out / 'RESULT.json').open('xb').write(canonical(result))
    if not args.public_capture:
        captured = {n: b for n, b in files.items() if n.startswith('calls/') or n in
                    ('NATIVE_RESULT.json', 'REFERENCE_RESULT.json', 'RESULT.json', 'MACHINE_ABI_BEFORE_CHECK.json')}
        captured['TERMINAL.json'] = outer['original/TERMINAL.json']
        captured['FROZEN_LEARNING_INPUTS_R0.json'] = outer['inputs/source/FROZEN_LEARNING_INPUTS_R0.json']
        manifest = {'schema': 'hepta.q16-action.public-capture-members.r0',
                    'derived_archive': True, 'original_numerical_member_bytes_unchanged': True,
                    'files': [{'path': n, 'bytes': len(b), 'sha256': sha(b)} for n, b in sorted(captured.items())]}
        captured['PUBLIC_MEMBERS.json'] = canonical(manifest)
        dest = out / 'PUBLIC_CAPTURED_CALLS_R2.zip'
        with zipfile.ZipFile(dest, 'x', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
            for n, b in sorted(captured.items()):
                info = zipfile.ZipInfo(n, (1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100600 << 16
                z.writestr(info, b)
        readback = archive(ordinary(dest), 'PUBLIC_MEMBERS.json')
        need(readback == captured, 'all derived capture bytes exact')
        custody = {'derived_archive': True, 'members': len(captured), 'bytes': dest.stat().st_size,
                   'sha256': sha(ordinary(dest)), 'all_member_bytes_exact': True,
                   'original_inner_archive_sha256': INNER_SHA}
        (out / 'PUBLIC_CAPTURE_CUSTODY.json').open('xb').write(canonical(custody))
    print(json.dumps({'status': result['status'], 'checks_before_result': result['checks'],
                      'checks_through_capture_readback': CHECKS, 'actual_ABI_calls': 1847,
                      'positive': 1812, 'refusals': 35, 'new_HIA_calls': 0,
                      'elapsed_seconds': time.monotonic() - start}, sort_keys=True), flush=True)


if __name__ == '__main__':
    main()
