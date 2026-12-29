"""Verify fixed public upstream artifacts without executing any upstream experiment."""
import argparse
import ast
import hashlib
import json
import math
import tempfile
from pathlib import Path

from collapse import diagnose
from moments import distribution, roulette, table
from replay import DATA, checked, require, run


def load(path):
    return json.loads(path.read_bytes())


def same(x, y, path=''):
    if type(x) is dict:
        require(x.keys() == y.keys(), path)
        for k in x:
            same(x[k], y[k], path+'/'+k)
    elif type(x) is list:
        require(len(x) == len(y), path)
        for j, (l, r) in enumerate(zip(x, y)):
            same(l, r, path+'/'+str(j))
    elif type(x) is float:
        require(math.isclose(x, y, rel_tol=2e-12, abs_tol=2e-12), path)
    else:
        require(x == y, path)


def differences(a, b):
    if type(a) is dict:
        require(a.keys() == b.keys(), 'keys')
        for k in a:
            yield from differences(a[k], b[k])
    elif type(a) is list:
        require(len(a) == len(b), 'list size')
        for x, y in zip(a, b):
            yield from differences(x, y)
    elif a != b:
        yield abs(a-b), not math.isclose(a, b, abs_tol=2e-12, rel_tol=2e-12)


def drift(local, cloud, comparison):
    output = {}
    for key, parts in [('fixed_theta', ['ratio_conditions', 'roulette']),
                       ('adaptive_training', ['training'])]:
        delta = [d for p in parts for d in differences(local[p], cloud[p])]
        count = sum(violated for _, violated in delta)
        report = comparison[key+'_comparison']
        require(len(delta) == report['different_fields'], 'different fields')
        require(count == report.get('fields_exceeding_2e_12_test', 0), 'violations')
        same(max(v for v, _ in delta), report['maximum_absolute_numeric_difference'])
        output[key] = dict(unequal=len(delta), exceed=count, maximum=max(v for v, _ in delta))
    shifts = []
    for x, y in zip(local['training']['runs'], cloud['training']['runs']):
        require((x['seed'], x['mode']) == (y['seed'], y['mode']), 'paired archive')
        for r in [x, y]:
            q, w, _, _ = distribution(64, r['final_theta'])
            same(math.log(q@w)/1.5, r['exact_final_root_loss'])
            same(r['exact_initial_root_loss']-r['exact_final_root_loss'], r['exact_loss_improvement'])
            require(r['updates_increasing_exact_loss'] ==
                    sum(v > u for u, v in zip(r['exact_loss_trace'], r['exact_loss_trace'][1:])),
                    'historical monotonicity')
        shifts.append(abs(x['exact_final_root_loss']-y['exact_final_root_loss']))
    output['max_final_loss_shift'] = max(shifts)
    output['paired_runs'] = len(shifts)
    return output


def validate_results(root, lookup, analytic):
    home = 'experiments/multimodal_output_portfolio/'
    i = home+'initial_state_hcsn_sampling_20261228/'
    s = home+'sampled_root_training_20261228/'
    blobs = json.loads(checked(DATA/'BLOBS.json',
        'e9d08f1a4702065ed6fbfa75a87cf05f647a9ccad447ac8547163dcbe3543bfb'))
    total = modules = 0
    for path, expected in blobs.items():
        data = (root/path).read_bytes()
        git = hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
        require(git == expected, path)
        total += len(data)
        if path.endswith('.py'):
            ast.parse(data, filename=path)
            modules += 1
    source = [root]+lookup
    def match(path, sha):
        p = next((base/path for base in source if (base/path).is_file()), None)
        require(p is not None, path)
        return checked(p, sha)
    def entry(path, row):
        require(len(match(path, row['sha256'])) == row['bytes'], path)
    im, sm = [load(root/folder/'ARTIFACTS_SHA256.json') for folder in (i, s)]
    linked = set()
    for folder, manifest, name in [(i, im, 'INDEPENDENT_REVIEW.json'),
                                    (s, sm, 'independent_review_receipt.json')]:
        for path, row in manifest['files'].items():
            entry(folder+path, row)
            linked.add(folder+path)
        linked.add(folder+'ARTIFACTS_SHA256.json')
        for path, sha in load(root/folder/name)['source_sha256'].items():
            match(folder+path, sha)
    rec = im['related_execution_receipt']
    shared = sm['shared_public_execution_receipt']
    require((rec['path'], rec['sha256']) == (shared['repository_path'], shared['sha256']), 'receipt')
    receipt = json.loads(match(rec['path'], rec['sha256']))
    require(linked | {rec['path']} == set(blobs), 'manifest inventory')
    q = load(root/i/'QUALIFICATION.json')
    ver = load(root/i/'CLOUD_VERIFICATION.json')
    for item in ver['source_identity']:
        path = item['path']
        entry(path, item)
        require(item['sha256'] == q['source_sha256'][path] ==
                receipt['scientific_source_sha256']['torch_repo/'+path], 'links')
    for path, row in im['dependencies'].items():
        match(path, row['sha256'])
    for path, row in ver['qualified_artifacts'].items():
        entry(i+path, row)
    for name, row in ver['archives'].items():
        m = receipt['artifact_manifest'][name]
        require(m['size'] == row['bytes'] and m['sha256'] == row['sha256'], 'archive link')
    require(sm['colab_bundle_sha256'] == ver['archives']['sampled_root_results.zip']['sha256'], 'bundle')
    require(receipt['bundle_all_passed'] and receipt['outcome']['compute_succeeded']
            and receipt['outcome']['accelerator_requested'] == 'cpu', 'archived CPU receipt')
    comp = load(root/s/'cloud_comparison.json')
    pairs, errors = [], []
    for filename in ('results_local.json', 'results_colab.json'):
        doc = json.loads(match(s+filename, comp['source_results_sha256'][filename]))
        pairs.append(doc)
        for path, sha in doc['sources_sha256'].items():
            match(s+path, sha)
        require(len(doc['ratio_conditions']) == 3 and len(doc['roulette']['conditions']) == 3, 'grid')
        for result, own in zip(doc['ratio_conditions'], analytic['direct']):
            require(own['h'] == result['horizon'], 'horizon')
            for key in ('partition', 'root_loss', 'root_gradient', 'partition_gradient'):
                errors.append(abs(own[key]-result['oracle'][key]))
            for k, field in [('one', 'exact_n1_gradient_expectation'), ('two', 'exact_n2_gradient_expectation'),
                             ('omitted_path', 'omit_pathwise_population_gradient'),
                             ('omitted_score', 'omit_score_population_gradient')]:
                errors.append(abs(result[field]-own[k]))
        for ours, case in zip(analytic['roulette']['cases'], doc['roulette']['conditions']):
            require((ours['n'], ours['cap']) == (case['numerator_samples'], case['hard_cap']), 'RR setup')
            for k, field in [('sd', 'exact_standard_deviation_gradient'), ('expected_gradient', 'expected_gradient'),
                             ('expected_draws', 'expected_trajectory_draws'), ('bias', 'exact_cap_bias')]:
                errors.append(abs(case[field]-ours[k]))
    require(max(errors) < 2e-12, 'independent sums')
    grad = q['full_parameter_gradient_checks']
    old = q['actual_four_step_training_update']
    long = q['long_horizon']
    return dict(blobs=len(blobs), bytes=total, python_asts=modules, manifest_sizes=[len(m['files']) for m in (im, sm)],
                dependencies=len(im['dependencies']), linked_archives=len(ver['archives']),
                numerical_checks=len(errors), peak_absolute_error=max(errors), drift=drift(*pairs, comp),
                archived_hcsn=dict(h2_paths_per_context=q['exhaustive_horizon2_equivalence']['paths_per_context'],
                    horizon=long['horizon'], forced_steps=long['forced_steps'],
                    invariance_requests=long['hidden_label_invariance_requests'],
                    gradient_paths=[r['sampled_paths'] for r in grad],
                    max_error=max(r['parameter_gradient_max_error'] for r in grad),
                    update_refinements=old['sample_count']*old['mean_refinements'],
                    norm_ratio=old['parameter_displacement_norm']/old['gradient_norm']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, help='Fixed 89d163d tree or 31-blob snapshot')
    parser.add_argument('--repo', type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument('--dependency', type=Path, action='append', default=[])
    parser.add_argument('--out', type=Path, help='Write fresh results to a separate directory, otherwise verify')
    args = parser.parse_args()
    checked(DATA/'PROTOCOL.md', '481ca8b2a1330f2ac8af643319696c2b1bc3b7b03639dd036bb398abc42554b8')
    checked(Path(__file__).with_name('replay.py'), 'e1e5ea0bd933c2ba0b46b774c6a7df9c370f1345e8036a40aa9453db720eea85')
    calc = dict(direct=[table(h) for h in (4, 64, 256)], roulette=roulette())
    generated = {'MOMENTS.json': calc}
    if args.source:
        generated['AUDIT.json'] = validate_results(args.source, args.dependency+[args.repo], calc)
    with tempfile.TemporaryDirectory() as tmp:
        generated['READOUT.json'] = run(args.repo, Path(tmp))
        generated['COLLAPSE.json'] = diagnose(args.repo, Path(tmp))
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        require(args.out.resolve() != DATA, 'choose a separate output directory')
    for name, result in generated.items():
        raw = json.dumps(result, indent=2, allow_nan=False)+'\n'
        if args.out:
            (args.out/name).write_text(raw)
        else:
            same(load(DATA/name), json.loads(raw))
        print(name, 'generated' if args.out else 'verified')
    if not args.source:
        print('Upstream checks skipped. Use --source for full verification.')


if __name__ == '__main__':
    main()
