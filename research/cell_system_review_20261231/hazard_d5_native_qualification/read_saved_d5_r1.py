"""Read-only exact checks of the public D5 saved-output archive.

This program imports neither the candidate, its oracle, HIA compiler nor a
native library. It evaluates integers/Fractions from immutable saved inputs.
It does not change the original provider's artifact-contract failure.
"""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct
import time
import zipfile

ARCHIVE_BYTES = 422735
ARCHIVE_SHA = 'f8a9a0bdf57ec0daf6a8f565fa1c67f20e7e265004de3a8fa2265a3371ddce85'
D5 = 7372800
EXPECTED_COUNTS = {
    'complete_grid_objectives': 2637, 'component_histories': 63,
    'component_values': 126, 'exact_adapter_rejections': 12,
    'hidden_path_visits_including_seed': 1366, 'limb_add_cases': 20,
    'limb_multiply_cases': 120, 'limb_subtract_cases': 20,
    'positive_selectors': 110,
}
REASONS = ('uninformative_keep_incumbent', 'lower_boundary',
           'upper_boundary', 'bracket_and_compare')
CHECKS = Counter()
RED = b'\xc7' * 32


def require(ok, group):
    CHECKS[group] += 1
    if not ok:
        raise ValueError('saved-output check failed: ' + group)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def strict_json(data):
    def unique(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                raise ValueError('duplicate JSON key')
            out[key] = value
        return out
    return json.loads(data, object_pairs_hook=unique,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def fraction(pair):
    require(type(pair) is list and len(pair) == 2
            and all(type(x) is str for x in pair), 'fraction_encoding')
    a, b = map(int, pair)
    require(b > 0 and math.gcd(a, b) == 1, 'canonical_fraction')
    return Fraction(a, b)


def sign(value):
    return (value > 0) - (value < 0)


def target(rows, q, j):
    return math.prod(((q - j) * a + j * b) ** n for a, b, n, _ in rows)


def slope(rows, q, j):
    return -q * sum((Fraction(n * (b - a), (q - j) * a + j * b)
                     for a, b, n, _ in rows), Fraction())


def input_bytes(row):
    rows, bits, incumbent = row['rows'], row['bits'], row['incumbent']
    require(type(bits) is int and 2 <= bits <= 24, 'positive_domain')
    q = 1 << bits
    require(type(incumbent) is int and q // 4 <= incumbent <= 3 * q // 4
            and 1 <= len(rows) <= 32, 'positive_domain')
    for a, b, n, t in rows:
        require(all(type(x) is int for x in (a, b, n, t))
                and 1 <= a <= D5 and 1 <= b <= D5 and 1 <= n <= 256
                and 0 <= t <= 5, 'positive_domain')
    total = sum(r[2] for r in rows)
    require(1 <= total <= 256, 'positive_domain')
    words = [int.from_bytes(b'HD5INR00', 'little'), 1, D5, bits,
             incumbent, len(rows), total, 0]
    words.extend(x for r in rows for x in r)
    words.extend([0] * (136 - len(words)))
    return struct.pack('<136Q', *words)


def call_saved(data, name, result):
    prefix = 'calls/' + name + '/'
    intent = strict_json(data[prefix + 'CALL_INTENT.json'])
    returned = strict_json(data[prefix + 'CALL_RETURN.json'])
    source = data[prefix + 'input.bin']
    source_after = data[prefix + 'source_after.bin']
    output_after = data[prefix + 'output_after.bin']
    work_after = data[prefix + 'work_after.bin']
    require(intent['source_bytes'] == len(source), 'call_extents')
    source_before = RED + source + RED
    alias = intent['alias_source_output']
    require(type(alias) is bool, 'call_alias')
    output_before = source_before if alias else RED + b'\xa5' * intent['output_bytes'] + RED
    work_before = RED + b'\xa5' * intent['work_bytes'] + RED
    require(intent['before_complete_sha256'] == [sha(source_before), sha(output_before), sha(work_before)],
            'call_initial_bytes')
    require(source_after == source_before, 'call_source_immutable')
    require(len(output_after) == len(output_before) and len(work_after) == len(work_before), 'call_extents')
    require(all(b[:32] == RED and b[-32:] == RED for b in (source_after, output_after, work_after)),
            'call_redzones')
    computed = {
        'abi_status': returned['raw_return'] >> 32,
        'core_result': returned['raw_return'] & 0xffffffff,
        'output_capture_is_source_allocation': alias,
        'output_unchanged': output_after == output_before,
        'source_unchanged': source_after == source_before,
        'work_unchanged': work_after == work_before,
        'redzones_unchanged': True,
    }
    for key, value in computed.items():
        require(returned[key] == value and result[key] == value, 'call_report_vs_bytes')
    require(result['raw_return'] == returned['raw_return'], 'call_return_binding')
    return source, output_after[32:-32], work_after[32:-32], intent, returned


def positive_saved(data, native, row):
    source, output, work, intent, returned = call_saved(data, row['id'], native)
    require(source == input_bytes(row) and sha(source) == row['input_sha256'], 'positive_input')
    require(intent['output_bytes'] == 512 and intent['work_bytes'] == 22336
            and intent['alias_source_output'] is False, 'positive_extents')
    require(returned['abi_status'] == 0 and returned['core_result'] == 512, 'positive_status')
    q, rows = 1 << row['bits'], row['rows']
    candidates, queries = row['candidates'], row['queries']
    oracle = row['fraction_oracle']
    require(1 <= len(candidates) <= 2 and len(queries) <= 25, 'positive_inventory')
    require(oracle['bits'] == row['bits'] and oracle['word'] == row['word']
            and oracle['reason'] == row['reason'] and oracle['candidates'] == candidates,
            'saved_oracle_binding')
    require([j for j, _ in oracle['sign_queries']] == [j for j, _ in queries], 'query_binding')
    for (j, s), (_, f) in zip(queries, oracle['sign_queries']):
        value = slope(rows, q, j)
        require(q // 4 <= j <= 3 * q // 4 and s == sign(value)
                and fraction(f) == value, 'exact_query_derivative')
    if row['reason'] == REASONS[0]:
        require(all(a == b for a, b, _, _ in rows) and not queries
                and candidates == [row['incumbent']], 'global_optimum_certificate')
    elif row['reason'] == REASONS[1]:
        require(candidates == [q // 4] and slope(rows, q, candidates[0]) >= 0,
                'global_optimum_certificate')
    elif row['reason'] == REASONS[2]:
        require(candidates == [3 * q // 4] and slope(rows, q, candidates[0]) <= 0,
                'global_optimum_certificate')
    else:
        require(row['reason'] == REASONS[3] and len(candidates) == 2
                and candidates[1] == candidates[0] + 1
                and q // 4 <= candidates[0] < candidates[1] <= 3 * q // 4
                and slope(rows, q, candidates[0]) < 0 <= slope(rows, q, candidates[1]),
                'global_optimum_certificate')
    products = [target(rows, q, j) for j in candidates]
    require(products == [int(x) for x in row['integer_products']], 'exact_integer_products')
    best = max(products)
    winner = min((j for j, value in zip(candidates, products) if value == best),
                 key=lambda j: (abs(j - row['incumbent']), j))
    require(winner == row['word'], 'exact_winner_and_tie')
    den = (q * D5) ** sum(r[2] for r in rows)
    require(fraction(oracle['likelihood']) == Fraction(target(rows, q, winner), den), 'exact_winning_likelihood')
    grid = row['complete_small_grid']
    if grid is not None:
        require([j for j, _ in grid] == list(range(q // 4, 3 * q // 4 + 1)), 'complete_grid_inventory')
        values = []
        for j, f in grid:
            value = Fraction(target(rows, q, j), den)
            require(fraction(f) == value, 'exact_complete_grid_objective')
            values.append(value)
        maximum = max(values)
        full_winner = min((j for (j, _), v in zip(grid, values) if v == maximum),
                          key=lambda j: (abs(j - row['incumbent']), j))
        require(full_winner == winner, 'complete_grid_global_winner')
    words = [0] * 64
    compare = 0 if len(products) == 1 else sign(products[0] - products[1]) + 2
    words[:10] = [int.from_bytes(b'HD5OUTR0', 'little'), 1, row['bits'], winner,
                  REASONS.index(row['reason']), len(queries), len(candidates), compare,
                  candidates[0], candidates[1] if len(candidates) == 2 else 0]
    for i, (j, s) in enumerate(queries):
        words[10 + 2 * i:12 + 2 * i] = [j, s + 1]
    words[60] = 1
    require(output == struct.pack('<64Q', *words), 'complete_output_bytes')
    require(sha(output) == native['output_sha256'] == row['expected_output_sha256'], 'output_hash')
    require(sha(work) == native['work_sha256'], 'work_hash')
    limbs = struct.unpack('<2792Q', work)
    require(all(x <= 65535 for x in limbs[:2726]), 'work_limb_range')
    for i, start in enumerate((470, 1222)):
        value = products[i] if i < len(products) else 0
        expected = tuple((value >> (16 * k)) & 65535 for k in range(752))
        require(value.bit_length() <= 12032 and limbs[start:start + 752] == expected,
                'whole_752_limb_integer_product')
    query_words = [x for j, s in queries for x in (j, s + 1)] + [0] * (50 - 2 * len(queries))
    require(list(limbs[2726:2776]) == query_words and not any(limbs[2776:]), 'work_query_and_unused')
    require(limbs[187] == 0, 'signed_derivative_high_limb_zero')
    return {'id': row['id'], 'bits': row['bits'], 'word': winner, 'reason': row['reason'],
            'query_count': len(queries), 'product_bits': [value.bit_length() for value in products],
            'all_saved_output_and_752_limb_products_match': True}


def negative_saved(data, row):
    source, output, work, intent, returned = call_saved(data, 'reject_' + row['id'], row)
    special = {'actual_alias': (4, 0), 'work_above_foreign_extent': (1, 0)}
    expected = special.get(row['id'], (0, 0xffffffff))
    require((returned['abi_status'], returned['core_result']) == expected, 'negative_exact_status')
    require(returned['source_unchanged'] is True and returned['output_unchanged'] is True
            and returned['work_unchanged'] is True, 'negative_complete_bytes_unchanged')
    require(output == (source if intent['alias_source_output'] else b'\xa5' * intent['output_bytes'])
            and work == b'\xa5' * intent['work_bytes'], 'negative_initial_payloads')
    return {'id': row['id'], 'abi_status': expected[0], 'core_result': expected[1],
            'all_source_output_work_and_redzones_unchanged': True}


def review(archive_path, source_directory, source_index):
    raw = archive_path.read_bytes()
    require(len(raw) == ARCHIVE_BYTES and sha(raw) == ARCHIVE_SHA, 'public_archive_identity')
    with zipfile.ZipFile(archive_path) as archive:
        infos = archive.infolist()
        names = [info.filename for info in infos]
        require(len(names) == len(set(names)) == 835 and sum(i.file_size for i in infos) < 8 * 1024 * 1024,
                'archive_bounded_unique_inventory')
        require(archive.testzip() is None, 'archive_crc')
        index = strict_json(archive.read('PUBLIC_MEMBER_INDEX.json'))
        require(index['payload_count'] == len(index['members']) == 834, 'manifest_inventory')
        require(set(names) == {'PUBLIC_MEMBER_INDEX.json'} | {r['path'] for r in index['members']},
                'manifest_exact_member_set')
        data = {}
        for row in index['members']:
            b = archive.read(row['path'])
            require(len(b) == row['bytes'] and sha(b) == row['sha256'], 'member_hash')
            data[row['path']] = b
    result, ref, native = [strict_json(data[n]) for n in ('RESULT.json', 'REFERENCE_RESULT.json', 'NATIVE_RESULT.json')]
    terminal = strict_json(data['TERMINAL.json'])
    require(result['status'] == terminal['status'] == 'passed_pending_outer', 'original_status_retained')
    require(result['inputs_before'] == result['inputs_after'], 'original_scientific_source_unchanged')
    original_sources = strict_json(source_index.read_bytes())
    require(len(original_sources['files']) == 15, 'source_inventory')
    for row in original_sources['files']:
        relative = Path(row['path']).relative_to('source_snapshot')
        b = (source_directory / relative).read_bytes()
        require(len(b) == row['bytes'] and sha(b) == row['sha256'], 'source_full_byte_identity')
        require(hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest() == row['git_blob'],
                'source_git_content_identity')
        if relative.parts[0] == 'source' and relative.name in result['inputs_before']:
            require(result['inputs_before'][relative.name] == {'bytes': len(b), 'sha256': sha(b)},
                    'executed_source_binding')
    require(ref['counts'] == result['reference_counts'] == EXPECTED_COUNTS, 'frozen_counts')
    require(result['native_counts'] == native['native_calls'] == terminal['native_counts']
            == {'native_entered': 138, 'native_returned': 138}, 'native_count_binding')
    require(len(ref['selectors']) == len(native['positive']) == result['native_positive'] == 110
            and len(native['negative']) == result['native_refusals'] == 28, 'native_case_inventory')
    selectors = {row['id']: row for row in ref['selectors']}
    require(len(selectors) == 110 and {r['id'] for r in native['positive']} == set(selectors), 'unique_positive_ids')
    positive = [positive_saved(data, n, selectors[n['id']]) for n in native['positive']]
    negative = [negative_saved(data, n) for n in native['negative']]
    require(len({r['id'] for r in negative}) == 28, 'unique_negative_ids')
    ids = set(selectors) | {'reject_' + r['id'] for r in negative}
    require({p.split('/')[1] for p in data if p.startswith('calls/')} == ids, 'complete_call_directory_set')
    require(sum(len(r['complete_small_grid'] or ()) for r in ref['selectors']) == 2637, 'grid_count')
    histories = ref['evidence']
    require(len(histories) == len({tuple(r['history']) for r in histories}) == 63, 'history_count')
    require(Counter(len(r['history']) for r in histories) == {t: 1 << t for t in range(6)}, 'history_length_count')
    for row in histories:
        t = len(row['history'])
        require(all(x in (-1, 1) and type(x) is int for x in row['history'])
                and row['hidden_path_visits'] == (2 if t == 0 else 1 << t), 'saved_history_inventory')
        for key in ('low', 'high'):
            value = fraction(row[key])
            require(0 < value <= 1 and value * D5 == row[key + '_units'], 'saved_component_exact_adapter')
    require(sum(r['hidden_path_visits'] for r in histories) == 1366, 'saved_hidden_path_count')
    primitive = ref['primitive_cases']
    require(Counter(r['operation'] for r in primitive) == {'multiply': 120, 'add': 20, 'subtract': 20},
            'primitive_case_count')
    for row in primitive:
        op = row['operation']
        value = int(row['value']) * row['factor'] if op == 'multiply' else (
            int(row['a']) + int(row['b']) if op == 'add' else int(row['a']) - int(row['b']))
        require(int(row['expected']) == value and row['overflow'] is
                (value < 0 or value.bit_length() > 16 * row['capacity']), 'primitive_exact_integer_record')
    require(len(ref['adapter_rejections']) == 12
            and len({r['id'] for r in ref['adapter_rejections']}) == 12, 'adapter_rejection_count')
    for row in ref['adapter_rejections']:
        a, b, n, t = row['inputs']
        def valid_value(x):
            if not isinstance(x, list):
                return False
            v = fraction(x)
            return 0 < v <= 1 and max(v.numerator.bit_length(), v.denominator.bit_length()) <= 256 and D5 % v.denominator == 0
        valid = type(n) is int and 1 <= n <= 256 and type(t) is int and 0 <= t <= 5
        valid = valid and valid_value(a) and valid_value(b)
        require(not valid and bool(row['error']), 'adapter_refusal_mathematically_required')
    core, receipt = strict_json(data['CANONICAL_CORE.json']), strict_json(data['CORE_RECEIPT.json'])
    functions = core['functions']
    blocks = [b for f in functions for b in f['blocks']]
    require(len(functions) == 14 and len(blocks) == 92
            and sum(len(b['ops']) + 1 for b in blocks) == 677, 'canonical_program_inventory')
    require(receipt['ok'] is True and receipt['functions_checked'] == 14 and receipt['blocks_checked'] == 92
            and receipt['program_sha256'] == sha(data['CANONICAL_CORE.json']), 'saved_verifier_receipt_binding')
    return {
        'schema': 'hepta.hazard-d5.independent-saved-output-review.r1',
        'status': 'passed_saved_output_review', 'archive': {'bytes': len(raw), 'sha256': sha(raw)},
        'checks': dict(sorted(CHECKS.items())), 'check_count': sum(CHECKS.values()),
        'source_files_verified': 15, 'scientific_source_files_bound': 7,
        'original_native_counts': result['native_counts'], 'reference_counts': EXPECTED_COUNTS,
        'positive': positive, 'negative': negative,
        'new_native_calls': 0, 'new_compiler_calls': 0, 'new_model_calls': 0,
        'candidate_or_oracle_imported': False,
        'scope': 'Saved-byte and exact integer/Fraction checks. No new hidden-path simulation, provider reconciliation, owner adoption, or independent task-benefit evidence.',
        'provider_artifact_failure_changed': False,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--source-directory', type=Path, required=True)
    parser.add_argument('--source-index', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    result = review(args.archive, args.source_directory, args.source_index)
    result['readonly_elapsed_before_result_write_seconds'] = time.monotonic() - started
    result['checker_sha256'] = sha(Path(__file__).read_bytes())
    with args.output.open('x') as stream:
        json.dump(result, stream, indent=2, sort_keys=True)
        stream.write('\n')
    print(json.dumps({'status': result['status'], 'checks': result['check_count'],
                      'original_native_calls': 138, 'new_native_calls': 0}))


if __name__ == '__main__':
    main()
