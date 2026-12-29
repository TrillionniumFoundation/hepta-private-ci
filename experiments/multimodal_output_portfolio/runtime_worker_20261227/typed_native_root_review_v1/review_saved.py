"""Independent saved-word arithmetic and delivery review; no candidate imports."""
from pathlib import Path
from fractions import Fraction as F
from collections import Counter
import hashlib
import json
import struct
import zipfile

B = Path(__file__).resolve().parents[1]
R = B / 'repo_audit_runtime_v3_typed_delivery_v2'
OUT = Path(__file__).resolve().parent
checks = []


def load(p):
    return json.loads(p.read_bytes())


def check(label, condition):
    checks.append({'label': label, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(label)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def exact(row):
    return F(int(row['numerator']), int(row['denominator']))


def word(hexadecimal):
    return F.from_float(struct.unpack('>d', bytes.fromhex(hexadecimal))[0])


def tool(path):
    result = load(path)
    if result.get('structuredContent') is not None:
        return result['structuredContent']
    return json.loads(result['content'][0]['text'])


def main():
    index = load(R / 'PUBLICATION_INDEX.json')
    check('all145 delivery names distinct', len(index['files']) == 145
          and len({x['name'] for x in index['files']}) == 145)
    for row in index['files']:
        check('complete delivery ' + row['name'], Path(row['path']) == R / row['name']
              and pin(Path(row['path']).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')})
    hand = load(R / 'FINAL_HANDOFF.json')
    a = hand['actual_readonly']
    status = tool(Path(a['status']['path']))
    logs = tool(Path(a['logs']['path']))
    check('same successful actual original job', status['job_id'] == logs['job_id'] == a['job']
          and status['state'] == 'succeeded' and status['exit_code'] == 0
          and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
          and not any(status[k] for k in ('automatic_retry', 'timed_out', 'cancelled')))
    for name, size in (('stdout', 268), ('stderr', 0)):
        row = logs[name]
        raw = bytes.fromhex(row['bytes_hex'])
        check(name + ' whole durable original', len(raw) == size and raw == row['text'].encode()
              and row['offset'] == 0 and row['next_offset'] == row['size'] == size and row['eof']
              and status['log_bytes'][name] == {'seen': size, 'stored': size}
              and status['log_synced'][name] and not status['log_truncated'][name]
              and status['log_errors'][name] is None)
    for version, record in (('v1', hand['prior_readonly_failure']), ('v2', a)):
        folder = R / version / 'originals'
        archive = Path(record['archive']['path'])
        check(version + ' complete archive', pin(archive.read_bytes()) == {
            k: record['archive'][k] for k in ('bytes', 'sha256')})
        manifest = load(folder / 'FILE_MANIFEST.json')['files']
        with zipfile.ZipFile(archive) as z:
            check(version + ' complete members', len(z.namelist()) == record['archive_members']
                  and len(set(z.namelist())) == len(z.namelist())
                  and set(z.namelist()) == set(manifest) | {'FILE_MANIFEST.json'})
            for name in z.namelist():
                raw = z.read(name)
                check(version + ' full member ' + name, raw == (folder / name).read_bytes())
                if name != 'FILE_MANIFEST.json':
                    check(version + ' manifest ' + name, pin(raw) == manifest[name])
    previous = load(R / 'v1/originals/PROCESS.json')
    check('old reader failure retained', previous['passed'] is False and previous['error'] is not None)
    original_checks = load(R / 'v2/originals/ALL_CHECKS.json')
    check('all original9167 checks', original_checks['passed'] and original_checks['first_error'] is None
          and len(original_checks['checks']) == 9167 and all(r['passed'] for r in original_checks['checks']))
    inherited = hand['inherited_root_review']
    inherited_raw = Path(inherited['path']).read_bytes()
    check('prior full science archive and array review unchanged', pin(inherited_raw) == {
        'bytes': 11861, 'sha256': '2ec03c6f866c28cbac2b8d5920fc3ba687099bd4ef267e54690a65b9cf72a96b'})
    native = load(R / 'v2/originals/NATIVE_WIRE_AND_LOCAL_ARITHMETIC.json')
    chain = load(R / 'v2/originals/TYPED_CHAIN_AND_NUMERIC_ARRAYS.json')
    error_max = []
    for name, rows, expected in (
        ('native', native['exact_saved_word_comparisons'], 960),
        ('chain', chain['local_actor_and_C0_bookkeeping'], 614)):
        check(name + ' complete local records', len(rows) == expected)
        maximum = F(0)
        for row in rows:
            ref = exact(row['exact_reference'])
            actual = word(row['actual_f64_be'])
            difference = abs(actual - ref)
            tolerance = F(1, 2**42) * (1 + abs(ref))
            check(name + ':' + row['label'], row['passed'] and difference == exact(row['absolute_error'])
                  and tolerance == exact(row['tolerance']) and difference <= tolerance)
            maximum = max(maximum, difference)
        error_max.append({'group': name, 'maximum_error_numerator': str(maximum.numerator),
                          'maximum_error_denominator': str(maximum.denominator), 'approximate': float(maximum)})
    comparisons = {r['label']: r for r in native['exact_saved_word_comparisons']}
    states = {}
    formula_count = 0
    commands = Counter()
    for transaction in native['transactions']:
        raw = bytes.fromhex(transaction['request_raw_hex'])
        response = bytes.fromhex(transaction['return_raw_hex'])
        fields = raw[:-1].decode('ascii').split('\t')
        command = fields[0]
        seq = int(fields[1])
        commands[command] += 1
        check('wire complete original ' + str(seq), raw.endswith(b'\n') and response.endswith(b'\n')
              and hashlib.sha256(raw[:-1]).hexdigest() == transaction['request_sha256']
              and hashlib.sha256(response).hexdigest() == transaction['return_sha256'])
        if command == 'LINEARIZE':
            w0, w1, x0, x1, y0, y1 = map(word, fields[3:])
            total = w0 + w1
            left, right = w0 / total, w1 / total
            delta_x, delta_y = x1 - x0, y1 - y0
            mx = (w0*x0 + w1*x1) / total
            my = (w0*y0 + w1*y1) / total
            variance = left*(x0-mx)**2 + right*(x1-mx)**2
            cross = left*(x0-mx)*(y0-my) + right*(x1-mx)*(y1-my)
            refs = {'mean_increment': mx, 'mean_utility': my, 'covariance': variance,
                    'cross_moment': cross, 'z': cross/variance,
                    'normalized_weight_minus': left, 'normalized_weight_plus': right,
                    'maximum_weight': max(w0, w1), 'scaled_total_weight': total/max(w0, w1),
                    'normalization_residual': F(0), 'condition_estimate': F(1),
                    'increment_eigenvalue_lower_estimate': variance, 'maximum_relative_residual': F(0)}
            states[seq] = (total, left, right, delta_x, delta_y, my, y0, y1)
            prefix = 'L' + str(seq) + '/'
        elif command == 'VJP':
            total, left, right, dx, dy, mean, y0, y1 = states[int(fields[2])]
            mean_bar, z_bar = map(word, fields[4:])
            refs = {'weight_minus': mean_bar*(y0-mean)/total,
                    'weight_plus': mean_bar*(y1-mean)/total,
                    'increment_minus': z_bar*dy/dx**2, 'increment_plus': -z_bar*dy/dx**2,
                    'utility_minus': mean_bar*left-z_bar/dx,
                    'utility_plus': mean_bar*right+z_bar/dx,
                    'duration_seconds': F(0), 'maximum_relative_linear_residual': F(0)}
            prefix = 'V' + str(seq) + '/'
        else:
            continue
        for name, value in refs.items():
            check('independent centered law ' + prefix + name,
                  exact(comparisons[prefix+name]['exact_reference']) == value)
            formula_count += 1
    check('original20L20V only', commands == {'HELLO': 1, 'LINEARIZE': 20, 'VJP': 20, 'QUIT': 1})
    result = {'schema': 'ndu.runtime-typed.root-review.v1', 'passed': True, 'checks': len(checks),
              'all_delivery_files': 145, 'archive_member_counts': [25, 30], 'normal_job': a['job'],
              'complete_durable_stream_bytes': [268, 0], 'saved_local_comparisons': 1574,
              'independent_raw_wire_law_and_vjp_formulas': formula_count, 'maximum_errors': error_max,
              'new_model_native_target_or_fixture_calls': 0,
              'scope': 'Complete compact delivery and saved local word consistency; no full IEEE graph enclosure or new performance claim'}
    (OUT / 'CHECKS.json').write_text(json.dumps(checks, indent=2) + '\n')
    (OUT / 'RESULT.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
