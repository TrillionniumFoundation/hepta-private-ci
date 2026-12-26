"""Read-only E6 structure audit. Constructed probes are not quality estimates."""
import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path
import time

GZIP_SHA = "da7e77018f55126fe75cb83b1013ac117b444314228438a1e1abde866b620e3d"
RAW_SHA = "8ce611d55876c97f12f97679decc610c7d2e1c0756fe081f6d3f6bb45101eb49"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def word(x):
    return F.from_float(float(x))


def describe(x):
    x = F(x)
    return dict(numerator=str(x.numerator), denominator=str(x.denominator), display=float(x))


def bareiss(a):
    a = [list(r) for r in a]
    n, sign, previous, count = len(a), 1, 1, 0
    assert n and all(len(r) == n for r in a)
    for k in range(n - 1):
        if not a[k][k]:
            replacement = next((i for i in range(k + 1, n) if a[i][k]), None)
            if replacement is None:
                return 0, count
            a[k], a[replacement] = a[replacement], a[k]
            sign = -sign
        pivot = a[k][k]
        for i in range(k + 1, n):
            for j in range(k + 1, n):
                q, r = divmod(a[i][j] * pivot - a[i][k] * a[k][j], previous)
                assert r == 0
                a[i][j] = q
                count += 1
            a[i][k] = 0
        previous = pivot
    return sign * a[-1][-1], count


def exact_rank(x, linalg):
    _, _, pivots = linalg.qr(x.T, mode="economic", pivoting=True)
    rows = [int(i) for i in pivots[:x.shape[1]]]
    values = [[word(v) for v in x[i]] for i in rows]
    e = max(v.denominator.bit_length() - 1 for row in values for v in row)
    assert all(v.denominator & (v.denominator - 1) == 0 for row in values for v in row)
    integers = [[v.numerator * ((1 << e) // v.denominator) for v in row] for row in values]
    determinant, divisions = bareiss(integers)
    return dict(shape=list(x.shape), selected_rows=rows, minor_order=x.shape[1],
        common_dyadic_exponent=e, integer_determinant_nonzero=determinant != 0,
        integer_determinant_sign=(determinant > 0) - (determinant < 0),
        integer_determinant_bits=abs(determinant).bit_length(),
        integer_determinant_decimal_sha256=sha(str(determinant).encode()),
        exact_divisions_verified=divisions,
        rank_conclusion=int(x.shape[1]) if determinant else None,
        floating_pivots_only_propose_the_minor=True)


def normalize(matrix):
    rows, change = [], F(0)
    for raw in matrix:
        row = [word(v) for v in raw]
        assert all(v >= 0 for v in row)
        total = sum(row)
        assert total > 0
        change = max(change, abs(total - 1))
        rows.append([v / total for v in row])
    return rows, change


def mv(matrix, vector):
    return [sum(a * b for a, b in zip(row, vector)) for row in matrix]


def observation_probe(a):
    selected = [t for t in a['core']['tables'] if t['drive'] == 0 and t['dt'] == .5]
    assert len(selected) == 1
    transition, t_change = normalize(selected[0]['matrix'])
    confusion, c_change = normalize(a['confusion'])
    signs = [int(x > 0) for x in a['coordinates']]
    n, reliability = len(signs), F(9, 10)
    noise = [[reliability, 1 - reliability], [1 - reliability, reliability]]
    emission = [[sum(noise[sign][k] * confusion[k][y] for k in range(2))
                 for y in range(2)] for sign in signs]
    future = mv(transition, signs)
    deadline = mv(transition, future)
    event = [mv(transition, [row[y] for row in emission]) for y in range(2)]
    joint = [mv(transition, [emission[z][y] * future[z] for z in range(n)]) for y in range(2)]
    assert all(event[0][i] + event[1][i] == 1 for i in range(n))
    assert all(joint[0][i] + joint[1][i] == deadline[i] for i in range(n))
    low = min(range(n), key=lambda i: (deadline[i], i))
    high = max(range(n), key=lambda i: (deadline[i], -i))
    pairs = []
    for k in range(n):
        if not deadline[low] < deadline[k] < deadline[high]:
            continue
        weight = (deadline[high] - deadline[k]) / (deadline[high] - deadline[low])
        assert weight * deadline[low] + (1 - weight) * deadline[high] == deadline[k]
        first = sum(abs(2 * joint[y][k] - event[y][k]) for y in range(2))
        second = sum(abs(2 * (weight * joint[y][low] + (1 - weight) * joint[y][high])
                         - (weight * event[y][low] + (1 - weight) * event[y][high])) for y in range(2))
        pairs.append((abs(first - second), k, weight, first, second))
    out = dict(schema='constructed-e6-two-step-observation-probe-v1',
        law='exact row-normalized dyadic checkpoint transition and confusion words',
        deployed_binary64_law_equivalence_claim=False, drive=0, duration_each_step=.5, steps=2,
        reliability_exact=describe(reliability), maximum_transition_row_l1_change=describe(t_change),
        maximum_confusion_row_l1_change=describe(c_change), bounded_pairs_examined=len(pairs),
        selection_rule='maximum absolute exact VOI difference, smallest middle index on ties',
        constructed_beliefs_not_claimed_reachable=True,
        payoff='Call/Put terminal +1/-1; one observation after first step; no fees',
        fresh_model_or_world_evaluations=0, counterexample_found=False)
    if pairs:
        gap, k, weight, first, second = max(pairs, key=lambda x: (x[0], -x[1]))
        out.update(counterexample_found=gap > 0, first_belief_basis_index=k,
            second_belief_basis_indices=[low, high], second_belief_first_weight=describe(weight),
            exactly_equal_deadline_probability=describe(deadline[k]),
            first_observed_terminal_value=describe(first), second_observed_terminal_value=describe(second),
            exact_absolute_value_difference=describe(gap),
            equal_without_observation_value=describe(abs(2 * deadline[k] - 1)))
    return out


def main():
    cpu, wall = time.process_time(), time.monotonic()
    import numpy as np
    from scipy import linalg
    p = argparse.ArgumentParser()
    for name in ['checkpoint', 'source-root', 'output']:
        p.add_argument('--' + name, required=True)
    args = p.parse_args()
    output = Path(args.output)
    assert not output.exists()
    compressed = Path(args.checkpoint).read_bytes()
    assert sha(compressed) == GZIP_SHA
    raw = gzip.decompress(compressed)
    assert sha(raw) == RAW_SHA
    a = json.loads(raw)
    w1 = np.asarray(a['network']['w1'], dtype=np.float64)
    assert w1.shape == (48, 85) and len(a['coordinates']) == 33
    assert a['family'] == 'renewal' and a['core']['kind'] == 'full_distribution_ctmc'
    sources = {}
    for name in ['joint_deploy.py', 'legacy_task.py', 'joint_task.py', 'planning.py']:
        body = (Path(args.source_root) / name).read_bytes()
        sources[name] = dict(sha256=sha(body), bytes=len(body))
    combined = w1[:, 43:85]
    rank = exact_rank(combined, linalg)
    singular = np.linalg.svd(combined, compute_uv=False)
    rank['descriptive_floating_singular_values'] = dict(maximum=float(singular[0]),
        minimum=float(singular[-1]), condition_number=float(singular[0] / singular[-1]),
        rigorous_singular_value_bound_claim=False)
    groups = [[i for i, x in enumerate(a['coordinates']) if (x > 0) == positive]
              for positive in [False, True]]
    tables = []
    for table in a['core']['tables']:
        exact, change = normalize(table['matrix'])
        positive = [sum(row[j] for j in groups[1]) for row in exact]
        spreads = []
        for group in groups:
            low = min(group, key=lambda i: (positive[i], i))
            high = max(group, key=lambda i: (positive[i], -i))
            spreads.append(dict(low_row=low, high_row=high,
                exact_positive_mass_spread=describe(positive[high] - positive[low])))
        tables.append(dict(drive=table['drive'], dt=table['dt'],
            law='exact row-normalized checkpoint table', row_normalization_max_l1_change=describe(change),
            partition_spreads=spreads,
            sign_partition_lumpable=all(x['exact_positive_mass_spread']['numerator'] == '0' for x in spreads)))
    result = dict(schema='hepta-e6-readonly-representation-audit-v1',
        checkpoint=dict(compressed_sha256=sha(compressed), compressed_bytes=len(compressed), raw_sha256=sha(raw), raw_bytes=len(raw)),
        source_closure=sources, input_partition=dict(public=[0, 43], full_distribution=[43, 76], forecast_bank=[76, 85]),
        combined_mass_bank_exact_rank=rank,
        public_charges_column=dict(index=3, all_48_words_numerically_zero=bool(np.all(w1[:, 3] == 0)), holding_other_coordinates_fixed=True),
        conditional_real_arithmetic_mass_bank_injective=rank['integer_determinant_nonzero'],
        global_85_to_48_injectivity_claim=False, binary64_tanh_nonsaturation_or_conditioned_inverse_claim=False,
        transition_sign_lumpability=tables, deadline_belief_probe=observation_probe(a),
        new_actor_calls=0, new_training_steps=0, new_checkpoint_candidates=0,
        new_holdout_worlds_or_labels_read=0, production_mutations=0,
        prior_exploration='Two earlier descriptive floating SVD reads; no retained exact-minor result. This is a structural audit, not unseen quality evaluation.',
        numpy_version=np.__version__, source_sha256=sha(Path(__file__).read_bytes()))
    assert Path(args.checkpoint).read_bytes() == compressed
    result.update(checkpoint_unchanged=True, cpu_seconds=time.process_time() - cpu, wall_seconds=time.monotonic() - wall)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(output_bytes=output.stat().st_size, output_sha256=sha(output.read_bytes()),
        rank=rank['rank_conclusion'], fee_column_zero=result['public_charges_column']['all_48_words_numerically_zero'],
        nonlumpable_tables=sum(not t['sign_partition_lumpable'] for t in tables),
        equal_deadline_unequal_observation_counterexample=result['deadline_belief_probe']['counterexample_found'],
        cpu_seconds=result['cpu_seconds'], actor_calls=0)))


if __name__ == '__main__':
    main()
