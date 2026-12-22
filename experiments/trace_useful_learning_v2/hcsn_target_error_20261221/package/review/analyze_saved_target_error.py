#!/usr/bin/env python3
"""Audit target-relative head error using saved HCSN rows, without model calls."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import math
import struct
import time
import zipfile
from pathlib import Path


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def dot(a, b):
    return math.fsum(x * y for x, y in zip(a, b, strict=True))


def norm(a):
    return math.sqrt(dot(a, a))


def stats(logits, label):
    maximum = max(logits)
    terms = [math.exp(x - maximum) for x in logits]
    log_z = maximum + math.log(math.fsum(terms))
    probs = [x / math.fsum(terms) for x in terms]
    return log_z - logits[label], probs, [x - log_z for x in logits]


def tol(*values):
    return 1e-11 * (1.0 + math.fsum(abs(x) for x in values))


def main():
    begin_wall, begin_cpu = time.perf_counter(), time.process_time()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--prior-rows', type=Path, required=True)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    need(not args.output.exists(), 'output must be a new directory')
    protocol_bytes = args.protocol.read_bytes()
    protocol = json.loads(protocol_bytes)
    need(protocol['schema'] == 'hepta.hcsn.saved-target-error.protocol.v1', 'protocol schema')
    archive = args.archive.read_bytes()
    old_rows_bytes = args.prior_rows.read_bytes()
    for raw, key in [(archive, 'archive'), (old_rows_bytes, 'prior_rows')]:
        need(len(raw) == protocol['inputs'][key]['bytes'] and
             sha(raw) == protocol['inputs'][key]['sha256'], 'input identity ' + key)
    need(protocol['candidate_indices'] == [0, 1, 2, 3] and
         protocol['scales'] == [1, 0.5, 0.25, 0.125], 'candidate protocol')
    need(protocol['scaled_arithmetic_tolerance'] == 1e-11, 'arithmetic tolerance')
    zfile = zipfile.ZipFile(io.BytesIO(archive))
    need(len(zfile.namelist()) == len(set(zfile.namelist())) == 133, 'archive members')
    used = {}

    def read(name):
        raw = zfile.read(name)
        used[name] = {'path': name, 'bytes': len(raw), 'sha256': sha(raw)}
        return raw

    order = [(37 * i + 17) % 1000 for i in range(256)]

    def feature_rows(name):
        reader = csv.DictReader(io.StringIO(read(name).decode()))
        need(reader.fieldnames == ['sample', 'label'] + [f'f{i}' for i in range(8)] +
             [f'l{i}' for i in range(10)], 'feature schema')
        result = {}
        for row in reader:
            sample, label = int(row['sample']), int(row['label'])
            feature = [float(row[f'f{i}']) for i in range(8)]
            logits = [float(row[f'l{i}']) for i in range(10)]
            need(sample not in result and 0 <= label < 10, 'sample identity')
            need(all(math.isfinite(x) for x in feature + logits), 'finite saved values')
            result[sample] = {'label': label, 'feature': feature, 'logits': logits}
        need(list(result) == order, 'complete original panel and order')
        return result

    old_rows = {}
    for row in csv.DictReader(io.StringIO(old_rows_bytes.decode())):
        key = int(row['candidate']), int(row['sample'])
        need(key not in old_rows, 'duplicate prior comparison')
        old_rows[key] = row
    need(len(old_rows) == 1024, 'complete prior diagnostic')
    raw_model = read('codex-rs/hepta-neuron/fixtures/hcsn_qvi/trained_raw.hcsnq')
    need(len(raw_model) == 1526 and raw_model[:8] == b'HCSNQ001' and
         sha(raw_model) == '143327a76405958b17ccf3ea6f7c3db50b5f4f9efca4c7f339104562a7b39299',
         'original model identity')
    weights = struct.unpack('<166d', raw_model[-166 * 8:])
    head = [list(weights[76 + 10 * i:76 + 10 * (i + 1)]) for i in range(8)]
    bias = list(weights[156:166])
    columns = [[head[j][k] for j in range(8)] for k in range(10)]
    pair_constant = max(norm([x - y for x, y in zip(a, b, strict=True)])
                        for i, a in enumerate(columns) for b in columns[i + 1:])
    need(pair_constant > 0, 'nondegenerate fixed head')

    def head_logits(feature):
        return [bias[k] + dot(feature, columns[k]) for k in range(10)]

    baseline = feature_rows('inverse_output/initial_fit_features.csv')
    displacements = {}
    for row in csv.reader(io.StringIO(read(
            'inverse_output/round_0/reachable_feature_displacements.csv').decode())):
        need(len(row) == 9, 'headerless target schema')
        sample = int(row[0])
        need(sample not in displacements, 'duplicate target')
        displacements[sample] = [float(x) for x in row[1:]]
    need(list(displacements) == order, 'complete target panel, including first row')
    original = json.loads(read('inverse_output/RESULTS.json'))
    targets = json.loads(read('inverse_output/round_0/FEATURE_TARGETS.json'))
    need(original['candidate_count'] == 4 and len(original['rounds']) == 1, 'original candidates')
    candidates = original['rounds'][0]['candidates']
    need([x['index'] for x in candidates] == protocol['candidate_indices'], 'candidate order')
    need([x['scale'] for x in candidates] == protocol['scales'], 'candidate scales')
    max_head_error = 0.0
    for row in baseline.values():
        row['ce'], row['p'], row['logp'] = stats(row['logits'], row['label'])
        rebuilt = head_logits(row['feature'])
        max_head_error = max(max_head_error, max(abs(a - b) for a, b in
                             zip(rebuilt, row['logits'], strict=True)))
    need(max_head_error <= tol(max_head_error), 'baseline fixed head')
    all_rows, summaries = [], []
    for candidate in candidates:
        index, scale = candidate['index'], candidate['scale']
        stem = f'inverse_output/round_0/candidate_{index}'
        candidate_model = read(stem + '/candidate.hcsnq')
        need(len(candidate_model) == len(raw_model) and candidate_model[:198] == raw_model[:198]
             and candidate_model[-90 * 8:] == raw_model[-90 * 8:], 'unchanged schema and 90-value head')
        free = feature_rows(stem + '/fit_features.csv')
        rows = []
        for position, sample in enumerate(order):
            base, actual, old = baseline[sample], free[sample], old_rows[index, sample]
            label = base['label']
            need(actual['label'] == label and float(old['scale']) == scale and int(old['label']) == label,
                 'paired identity')
            delta = [scale * x for x in displacements[sample]]
            target_logits = [base['logits'][k] + dot(delta, columns[k]) for k in range(10)]
            target_ce, pt, logpt = stats(target_logits, label)
            free_ce, _, logpf = stats(actual['logits'], label)
            target_drop = base['ce'] - target_ce
            actual_change = free_ce - base['ce']
            need(abs(actual_change - float(old['free_ce_change'])) <= tol(actual_change), 'prior CE identity')
            saved_drop = -targets['fixed_head_diagnostics'][index]['per_example_ce_change'][position]
            need(abs(target_drop - saved_drop) <= tol(target_drop, saved_drop), 'original target CE')
            logit_error = [a - t for a, t in zip(actual['logits'], target_logits, strict=True)]
            error = [actual['feature'][j] - base['feature'][j] - delta[j] for j in range(8)]
            error_logits_from_features = [dot(error, columns[k]) for k in range(10)]
            relation_error = max(abs(a - b) for a, b in zip(logit_error, error_logits_from_features, strict=True))
            rebuilt = head_logits(actual['feature'])
            head_error = max(abs(a - b) for a, b in zip(rebuilt, actual['logits'], strict=True))
            max_head_error = max(max_head_error, head_error)
            need(head_error <= tol(*actual['logits']) and relation_error <= tol(*logit_error),
                 'fixed-head saved-feature relation')
            q = pt[:]
            q[label] -= 1.0
            linear = dot(q, logit_error)
            kl = math.fsum(p * (a - b) for p, a, b in zip(pt, logpt, logpf, strict=True))
            identity_gap = actual_change - (-target_drop + linear + kl)
            width = max(logit_error) - min(logit_error)
            range_bound = width * width / 8.0
            center = math.fsum(logit_error) / len(logit_error)
            centered_bound = math.fsum((x - center) ** 2 for x in logit_error) / 4.0
            class_bound = max(logit_error) - logit_error[label]
            error_bound = min(linear + range_bound, class_bound)
            upper = -target_drop + error_bound
            old_upper = float(old['free_ce_upper_bound'])
            combined_upper = min(old_upper, upper)
            budget = tol(actual_change, target_drop, linear, kl, upper, old_upper)
            need(abs(identity_gap) <= budget, 'exact decomposition diagnostic')
            need(-budget <= kl <= range_bound + budget and range_bound <= centered_bound + budget,
                 'KL remainder bounds')
            need(actual_change <= upper + budget and actual_change <= combined_upper + budget,
                 'new upper bound')
            need(target_drop > 0, 'positive saved target budget')
            g = [dot(row, q) for row in head]
            sy = max(norm([a - b for a, b in zip(col, columns[label], strict=True)]) for col in columns)
            need(sy > 0, 'nondegenerate true-class head')
            gnorm = norm(g)
            radius_h = 2 * target_drop / (gnorm + math.sqrt(gnorm * gnorm + pair_constant * pair_constant * target_drop / 2))
            radius_l = target_drop / sy
            radius = max(radius_h, radius_l)
            error_norm = norm(error)
            signed_pass = upper <= 0
            combined_pass = combined_upper <= 0
            radius_pass = error_norm <= radius
            if signed_pass or radius_pass or combined_pass:
                need(actual_change <= budget, 'sufficient condition contradicts saved CE')
            row = {'candidate': index, 'scale': scale, 'sample': sample, 'label': label,
                   'target_drop': target_drop, 'actual_ce_change': actual_change,
                   'target_error_linear': linear, 'target_error_kl': kl,
                   'logit_error_range': width, 'kl_range_bound': range_bound,
                   'kl_centered_bound': centered_bound, 'true_class_error_bound': class_bound,
                   'target_error_bound': error_bound, 'new_ce_upper_bound': upper,
                   'old_ce_upper_bound': old_upper, 'combined_ce_upper_bound': combined_upper,
                   'identity_gap': identity_gap, 'new_bound_excess': actual_change - upper,
                   'old_signed_condition_pass': old['oriented_condition_pass'] == 'True',
                   'new_signed_condition_pass': signed_pass, 'combined_condition_pass': combined_pass,
                   'realization_error_norm': error_norm, 'range_radius': radius_h,
                   'class_radius': radius_l, 'new_sufficient_radius': radius,
                   'new_radius_condition_pass': radius_pass,
                   'feature_logit_relation_error': relation_error, 'head_reconstruction_error': head_error}
            need(all(math.isfinite(x) for x in row.values() if isinstance(x, float)), 'finite diagnostics')
            rows.append(row)
        mean = lambda key: math.fsum(x[key] for x in rows) / len(rows)
        summary = {'candidate': index, 'scale': scale, 'rows': 256,
                   **{'mean_' + key: mean(key) for key in [
                       'target_drop', 'actual_ce_change', 'target_error_linear', 'target_error_kl',
                       'kl_range_bound', 'new_ce_upper_bound', 'old_ce_upper_bound',
                       'combined_ce_upper_bound', 'realization_error_norm', 'new_sufficient_radius']},
                   **{key + '_rows': sum(x[key] for x in rows) for key in [
                       'old_signed_condition_pass', 'new_signed_condition_pass',
                       'combined_condition_pass', 'new_radius_condition_pass']},
                   'new_strictly_tighter_rows': sum(x['new_ce_upper_bound'] < x['old_ce_upper_bound'] for x in rows),
                   'actual_strict_decrease_rows': sum(x['actual_ce_change'] < 0 for x in rows),
                   'maximum_absolute_identity_gap': max(abs(x['identity_gap']) for x in rows),
                   'maximum_bound_excess': max(x['new_bound_excess'] for x in rows),
                   'maximum_feature_logit_relation_error': max(x['feature_logit_relation_error'] for x in rows),
                   'original_candidate_accepted': candidate['acceptable']}
        summaries.append(summary)
        all_rows.extend(rows)
    need(len(all_rows) == 1024, 'all saved sample-candidate pairs')
    args.output.mkdir()
    with (args.output / 'PER_SAMPLE.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(all_rows[0]))
        writer.writeheader()
        writer.writerows(all_rows)
    (args.output / 'USED_INPUTS.json').write_text(json.dumps({'archive_sha256': sha(archive),
        'prior_rows_sha256': sha(old_rows_bytes), 'members': list(used.values())}, indent=2) + '\n')
    result = {'schema': 'hepta.hcsn.saved-target-error.result.v1',
              'scope': 'post-outcome arithmetic on historical absorbing-profile v3; not the new reflected comparison',
              'source_archive_sha256': sha(archive), 'prior_rows_sha256': sha(old_rows_bytes),
              'protocol_sha256': sha(protocol_bytes), 'program_sha256': sha(Path(__file__).read_bytes()),
              'sample_candidate_pairs': 1024, 'distinct_samples': 256, 'candidates': summaries,
              'head_column_pair_l2_constant': pair_constant,
              'maximum_head_reconstruction_error': max_head_error, 'checked_bound_violations': 0,
              'new_model_or_dynamics_forwards': 0, 'new_regression_solves': 0, 'new_training_steps': 0,
              'new_development_evaluations': 0, 'candidate_or_parameter_changes': 0,
              'head_reconstructions': 1280, 'target_logit_calculations': 1024,
              'softmax_ce_calculations': 2304, 'kl_error_calculations': 1024,
              'original_files_unchanged': sha(args.archive.read_bytes()) == sha(archive) and
                                          sha(args.prior_rows.read_bytes()) == sha(old_rows_bytes),
              'arithmetic': 'Python binary64; 1e-11 scaled checking tolerance; no interval enclosure or KL clamping',
              'body_wall_seconds': time.perf_counter() - begin_wall,
              'body_cpu_seconds': time.process_time() - begin_cpu,
              'timing_excludes': 'Python startup/imports, prior retrieval and protocol preparation, final result serialization'}
    (args.output / 'SUMMARY.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
