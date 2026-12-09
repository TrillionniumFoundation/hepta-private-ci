"""Portable, no-Torch verification of complete derived evidence and exact tables."""
from pathlib import Path, PurePosixPath
from fractions import Fraction as F
from collections import Counter, defaultdict
import argparse
import gzip
import hashlib
import io
import json
import tarfile

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def archive(root):
    spec = json.loads((root / 'COMPLETE_READBACK_MANIFEST.json').read_bytes())
    raw = (root / 'COMPLETE_READBACK.tar.xz').read_bytes()
    need({'bytes': len(raw), 'sha256': sha(raw)} == spec['archive'], 'Archive changed')
    files = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:xz') as handle:
        for member in handle.getmembers():
            name = PurePosixPath(member.name)
            need(member.isfile() and not name.is_absolute() and '..' not in name.parts
                 and member.name not in files, 'Unsafe or repeated archive member')
            data = handle.extractfile(member).read()
            need({'bytes': len(data), 'sha256': sha(data)} == spec['files'][member.name], 'Member changed')
            files[member.name] = data
    need(set(files) == set(spec['files']), 'Archive population changed')
    return files, spec

def json_lines(raw):
    return [json.loads(line) for line in gzip.decompress(raw).splitlines()]

def main():
    need(__debug__, 'Optimization mode is disallowed')
    p = argparse.ArgumentParser()
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parent)
    p.add_argument('--output', type=Path)
    args = p.parse_args()
    original, a = archive(args.root)
    grad, g = archive(args.root / 'grad-law-readback')
    replay, e = archive(args.root / 'replay-emission')
    result = json.loads(original['output/RESULT.json'])
    cases = json_lines(original['output/CASES.jsonl.gz'])
    owned = json_lines(original['output/OWNED_INNOVATIONS.jsonl.gz'])
    need(result['status'] == 'complete' and len(cases) == 240 and len(owned) == 4414,
         'Original fixed diagnostic population changed')
    need({r['endpoint'] for r in cases} == {'ancestor', 'cv_fixed_risk-seed202612091801'}, 'Wrong fixed models')
    need(len({(r['endpoint'], r['index']) for r in cases}) == 240, 'Repeated old case')
    need(all(Counter(r['index'] for r in cases if r['endpoint'] == model) == Counter(range(120))
             for model in result['models']), 'Old population is not complete 0..119')
    profiles = ('joint', 'marginal', 'image', 'audio', 'video', 'text')
    checked_forms, exact_delta_checks = 0, 0
    for row in cases:
        need(F(row['target_dependence']['exact_Q_head_product_TV']) == 0,
             'Observed Q head dependence conclusion changed')
        for profile in profiles:
            for estimator in ('target_rb', 'target_text_rb'):
                form = row['forms'][profile + '/' + estimator]
                pp, pq, qq, risk = (F(form[name]) for name in ('PP', 'PQ', 'QQ', 'risk'))
                need(pp - 2*pq + qq == risk, 'Exact finite table risk identity failed')
                need(sum(map(F, form['PP_four_pattern_parts']), F()) == pp
                     and sum(map(F, form['PQ_four_pattern_parts']), F()) == pq, 'Pattern decomposition changed')
                checked_forms += 1
            for part in ('PP', 'PQ', 'QQ', 'risk'):
                diff = F(row['forms'][profile + '/target_rb'][part]) - F(row['forms'][profile + '/target_text_rb'][part])
                need(diff == F(row['sampled_minus_student_text_integrated'][profile][part]), 'Exact difference changed')
                exact_delta_checks += 1
    coordinates, multiplicities = {}, Counter()
    for row in owned:
        key = json.dumps(row['owned_coordinate'], sort_keys=True, separators=(',', ':'))
        seed = int(row['seed_decimal_string'])
        need(key not in coordinates or coordinates[key] == seed, 'Paired CRN seed changed')
        coordinates[key] = seed
        multiplicities[key] += 1
    need(len(coordinates) == 2207 and set(multiplicities.values()) == {2}, 'Paired coordinate population changed')
    need(len(set(coordinates.values())) == 2207 and len({seed % (1 << 32) for seed in coordinates.values()}) == 2207,
         'Distinct-coordinate full or low32 seed collision')
    gr = json.loads(grad['output/RESULT.json'])
    need(gr['status'] == 'passed' and gr['old_core_packets'] == 3268 and gr['main_core_packets'] == 14672
         and gr['main_execution_snapshots_checked'] == 1082, 'Complete grad trace audit changed')
    need(all(v['counts']['core_packets'] == v['counts']['training_gradient_representation_available_true']
             for v in gr['trace_population'].values()), 'A no-grad trace entered the population')
    rr = json.loads(replay['output/RESULT.json'])
    replay_rows = json_lines(replay['output/REPLAY_ROWS.jsonl.gz'])
    need(rr['status'] == 'passed' and len(replay_rows) == 960 and rr['tensor_and_rng_bit_comparisons'] == 9600,
         'Original deterministic replay incomplete')
    need(len({(r['endpoint'], r['case_index'], r['root_index']) for r in replay_rows}) == 960,
         'Repeated deterministic replay row')
    need(all(len(r['exact_comparisons']) == 10 for r in replay_rows), 'Missing primitive bit comparison')
    need(rr['new_scientific_samples'] == rr['new_seeds'] == rr['neural_forward_calls']
         == rr['autograd_calls'] == rr['optimizer_updates'] == 0, 'Diagnostic execution scope changed')
    report = {'schema': 'hepta.complete-old-risk-diagnostic.portable-readback.v1', 'status': 'passed',
        'archive_sha256': {'risk_and_innovations': a['archive']['sha256'],
                          'grad_law': g['archive']['sha256'], 'emission_replay': e['archive']['sha256']},
        'archive_members': [len(original), len(grad), len(replay)], 'cases': len(cases),
        'exact_finite_table_forms': checked_forms, 'exact_delta_checks': exact_delta_checks,
        'owned_coordinate_records': len(owned), 'distinct_owned_coordinates': len(coordinates),
        'distinct_low32_values': len(coordinates), 'old_core_packets': 3268, 'main_core_packets': 14672,
        'original_designated_emissions_replayed': 960, 'primitive_tensor_and_rng_comparisons': 9600,
        'new_NN_or_random_execution_in_this_portable_reader': False,
        'diagnostic_conclusion': 'Checked implementation inconsistencies excluded; PP discrepancy remains unattributed.'}
    if args.output:
        with args.output.open('x') as handle:
            json.dump(report, handle, indent=2, sort_keys=True)
            handle.write('\n')
    print(json.dumps(report, sort_keys=True))

if __name__ == '__main__':
    main()
