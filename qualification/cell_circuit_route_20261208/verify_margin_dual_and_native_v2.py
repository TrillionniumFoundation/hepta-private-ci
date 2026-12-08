#!/usr/bin/env python3
"""Independent integer dual replay and archived native-output verification.

No solver import, training, native process restart or fresh task is involved.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import tarfile
import time

Q = 1 << 24
ARCHIVE_SHA = '97be8d5bfdd2177ac39895e6b870c2182098f09abb7f1f3943ef6636faf381b1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def trunc(value):
    return value // Q if value >= 0 else -((-value) // Q)


def quantize(value):
    number, denominator = abs(float(value)).as_integer_ratio()
    result = (2 * number * Q + denominator) // (2 * denominator)
    return result if value >= 0 else -result


def outputs(head, vector):
    assert head['input_width'] == 3072 and head['action_width'] == 4
    assert len(head['weights_q24']) == 6 * 3072 and len(head['bias_q24']) == 6
    assert all(type(x) is int and -8 * Q <= x <= 8 * Q for x in head['weights_q24'] + head['bias_q24'])
    values = []
    for a in range(6):
        weights = head['weights_q24'][a * 3072:(a + 1) * 3072]
        total = head['bias_q24'][a] * Q + sum(x * w for x, w in zip(vector, weights, strict=True))
        values.append(trunc(total))
    assert all(-8 * Q <= v <= 8 * Q for v in values)
    assert values[5] >= 0
    # Native numerical abstention is independent of the explicit action tie rule.
    assert values[5] != head['abstain_threshold_q24'], 'existing row lies on uncertainty boundary; cannot transfer v1 equality-absence claim'
    abstain = values[5] > head['abstain_threshold_q24']
    maxima = [a for a, v in enumerate(values[:4]) if v == max(values[:4])]
    action = 'ABCD'[maxima[0]] if not abstain and len(maxima) == 1 else None
    return values[:4], abstain, action


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--archive', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter_ns()
    assert sha(args.archive.read_bytes()) == ARCHIVE_SHA
    intent_raw = (args.study / 'INTENT.json').read_bytes()
    intent = json.loads(intent_raw)
    assert not intent['final_data'] and intent['new_semantic_samples'] == 0
    sources = {}
    for name, expected in intent['source_sha256'].items():
        raw = Path(name).read_bytes()
        assert sha(raw) == expected
        sources[Path(name).name] = json.loads(raw)
    rows = sources['NATIVE_COMMON_VALID_ROWS.json']['rows'] + sources['NATIVE_RETENTION_ROWS.json']['rows']
    assert len(rows) == 119 and len({r['observation_digest'] for r in rows}) == 119
    for row in rows:
        assert len(row['features_q24']) == 3072
        assert all(type(v) is int and -Q <= v <= Q for v in row['features_q24'])
    designs = [[[Q] + r['features_q24'][a * 512:(a + 1) * 512] for r in rows] for a in range(4)]
    guards = [[(sum(abs(x) for x in row) + 2 * Q - 1) // (2 * Q) + 1 for row in q] for q in designs]
    native_input = json.loads((args.study / 'NATIVE_QUALIFICATION_INPUT.json').read_text())
    archive_members = {}
    with tarfile.open(args.archive, 'r:xz') as archive:
        for member in archive:
            assert not Path(member.name).is_absolute() and '..' not in Path(member.name).parts
            if member.isfile() and member.name.startswith('margin-edit-native-v1/'):
                archive_members[member.name] = archive.extractfile(member).read()
    qualification_raw = archive_members['margin-edit-native-v1/QUALIFICATION.json']
    qualification = json.loads(qualification_raw)
    assert qualification['status'] == 'passed' and qualification['actual_head_rows'] == 476
    assert qualification['binary_sha256'] == native_input['binary_sha256']
    assert len(qualification['processes']) == 8 and all(r['exit'] == 0 for r in qualification['processes'])
    directions = []
    for parent, target in (('A', 'B'), ('B', 'A')):
        name = parent + '-to-' + target + '-bounded_margin'
        source_raw = (args.study / (name + '.json')).read_bytes()
        study = json.loads(source_raw)
        fit = study['fit']
        assert fit['success'] and (fit['inequalities'], fit['equalities'], fit['variables']) == (1285, 32, 2053)
        proof = fit['exact_dual_upper']
        u, t, denominator = proof['inequality_dual_integer'], proof['equality_dual_integer'], proof['dual_denominator']
        assert len(u) == 1285 and len(t) == 32 and denominator == 2 ** 40
        assert all(type(x) is int and x >= 0 for x in u) and all(type(x) is int for x in t)
        residual = [0] * 2053
        residual[-1] = Q * denominator
        labels = ['ABCD'.index(r['teacher_actions'][('A', 'B').index(target)]) for r in rows[:111]]
        cursor, h_dot_u = 0, 0
        for i, label in enumerate(labels):
            for other in range(4):
                if other == label:
                    continue
                weight = u[cursor]
                cursor += 1
                for j in range(513):
                    residual[other * 513 + j] -= designs[other][i][j] * weight
                    residual[label * 513 + j] += designs[label][i][j] * weight
                residual[-1] -= Q * weight
        assert cursor == 333
        for sign in (1, -1):
            for action in range(4):
                for i in range(119):
                    weight = u[cursor]
                    cursor += 1
                    h_dot_u += (8 * Q - guards[action][i]) * weight
                    for j, value in enumerate(designs[action][i]):
                        residual[action * 513 + j] -= sign * value * weight
        assert cursor == 1285
        old = sources['hybrid_' + parent + '_ridge_lambda0.01.json']
        b_dot_t, cursor = 0, 0
        parent_rows = []
        for action in range(4):
            weights = old['weights_q24'][action * 3072:(action + 1) * 3072]
            assert all(x == 0 for x in weights[:action * 512] + weights[(action + 1) * 512:])
            parent_row = [old['bias_q24'][action]] + weights[action * 512:(action + 1) * 512]
            parent_rows.append(parent_row)
            for i in range(111, 119):
                multiplier = t[cursor]
                cursor += 1
                b = sum(x * w for x, w in zip(designs[action][i], parent_row, strict=True))
                b_dot_t += b * multiplier
                for j, value in enumerate(designs[action][i]):
                    residual[action * 513 + j] -= value * multiplier
        assert cursor == 32
        support = 8 * sum(abs(x) for x in residual[:-1]) + 16 * abs(residual[-1])
        bound = Fraction(Q * (h_dot_u + support) + b_dot_t, denominator * Q * Q)
        assert str(support) == proof['residual_box_support_integer']
        assert bound == Fraction(int(proof['upper_numerator']), int(proof['upper_denominator']))
        head = study['head']
        for a, coefficients in enumerate(study['continuous_parameters']):
            assert len(coefficients) == 513 and all(-8 <= v <= 8 for v in coefficients)
            expected = [head['bias_q24'][a]] + head['weights_q24'][a * 3072 + a * 512:a * 3072 + (a + 1) * 512]
            assert expected == [quantize(v) for v in coefficients]
        archived = {}
        for head_name in (name, 'parent-' + parent):
            member_name = 'margin-edit-native-v1/' + head_name + '/resume.jsonl'
            archived[head_name] = [json.loads(row) for row in archive_members[member_name].splitlines()]
            assert len(archived[head_name]) == 119
            for phase in ('prepare', 'resume'):
                process = json.loads(archive_members['margin-edit-native-v1/' + head_name + '.' + phase + '.process.json'])
                assert process['exit'] == 0
        parent_head = native_input['heads']['parent-' + parent]['head']
        successes, preserved, min_margin, max_difference = 0, 0, None, 0
        for i, row in enumerate(rows):
            logits, abstain, action = outputs(head, row['features_q24'])
            old_logits, old_abstain, old_action = outputs(parent_head, row['features_q24'])
            recorded = study['evaluations'][i]
            assert logits == recorded['logits_q24'] and old_logits == recorded['parent_logits_q24']
            assert action == recorded['action'] and old_action == recorded['parent_action']
            for head_name, selected_head, expected_logits, expected_abstain in (
                    (name, head, logits, abstain), ('parent-' + parent, parent_head, old_logits, old_abstain)):
                native = archived[head_name][i]
                assert native['case'] == i and native['child_logits_q24'] == expected_logits
                assert native['child_abstain'] == expected_abstain
                assert native['child_head_digest'] == selected_head['expected_head_digest']
                assert native['circuit_state'] == 'succeeded' and native['child_evaluations'] == 1
                assert native['recovered_exact_decision'] and not native['task_success_claimed']
            if i < 111:
                margin = logits[labels[i]] - max(v for a, v in enumerate(logits) if a != labels[i])
                assert margin == recorded['target_margin_q24'] and margin > 0
                min_margin = margin if min_margin is None else min(min_margin, margin)
                successes += action == 'ABCD'[labels[i]]
            else:
                differences = [abs(a - b) for a, b in zip(logits, old_logits, strict=True)]
                assert differences == recorded['native_logit_differences']
                assert all(d <= b for d, b in zip(differences, recorded['proved_per_logit_integer_bounds'], strict=True))
                max_difference = max(max_difference, max(differences))
                preserved += action == old_action
        assert successes == 111 and preserved == 8
        assert min_margin == study['minimum_training_native_margin_q24']
        directions.append({'name': name, 'source_sha256': sha(source_raw),
            'upper_numerator': str(bound.numerator), 'upper_denominator': str(bound.denominator),
            'upper_display': float(bound), 'original_reported_gamma': fit['gamma'],
            'residual_support_integer': str(support), 'nonzero_stationarity_residual': any(residual),
            'dual_exactly_recomputed': True, 'native_training_teacher_actions': successes,
            'native_protected_actions_preserved': preserved, 'native_minimum_training_margin_q24': min_margin,
            'native_maximum_protected_logit_difference': max_difference,
            'actual_archived_head_rows_checked': 238,
            'primal_float_gamma_claimed_exactly_feasible': False,
            'raw_quantized_artifact_changed': False})
    output = {'schema': 'independent-margin-dual-and-actual-native-recheck-v2',
        'study_intent_sha256': sha(intent_raw), 'source_sha256': intent['source_sha256'],
        'original_native_archive_sha256': ARCHIVE_SHA,
        'original_native_qualification_sha256': sha(qualification_raw),
        'original_native_binary_sha256': native_input['binary_sha256'],
        'verifier_sha256': sha(Path(__file__).read_bytes()), 'directions': directions,
        'actual_archived_head_rows_checked': 476, 'original_native_processes': 8,
        'original_process_child_cpu_seconds': sum(p['child_cpu_seconds'] for p in qualification['processes']),
        'original_process_wall_ns': sum(p['wall_ns'] for p in qualification['processes']),
        'native_processes_restarted': 0, 'optimizers_run': 0, 'training_run': False,
        'new_samples': 0, 'future_generalization_proved': False,
        'whole_episode_utility_proved': False, 'original_owner_publication_proved': False,
        'uncertainty_boundary_correction': {'native_rule': 'strictly-greater-than-threshold', 'v1_auxiliary_verifier_used_greater_or_equal': True, 'all_476_actual_rows_proved_off_equality_boundary': True, 'v1_result_sha256': 'e34806445d62f2d5bc45e480ca8440f6cce2d80eddc7c06d902e05ecd66d39af', 'v1_verifier_sha256': 'b403fdde1b1c313a9146b8b7a09a15dce36f14415b7361f33cd69b8dc819553b', 'original_v1_result_preserved': True, 'actual_quantized_heads_unchanged': True},
        'wall_ns': time.perf_counter_ns() - started}
    with args.output.open('x') as handle:
        json.dump(output, handle, sort_keys=True, indent=2, allow_nan=False)
        handle.write('\n')
    print(json.dumps({'path': str(args.output), 'sha256': sha(args.output.read_bytes()),
                      'directions': directions}, indent=2))


if __name__ == '__main__':
    main()
