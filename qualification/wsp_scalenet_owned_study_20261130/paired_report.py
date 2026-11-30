"""Conditional, descriptive paired summaries of complete historical HELD packs.

Only original retained arrays are read. Source/profile/provider authority and
successful external process cleanup remain the enclosing controller's duties.
The caller authenticates this module and owned_io before importing either.
"""
import hashlib
import json
import math
from pathlib import Path
import time
import numpy as np
import owned_io as IO

ARMS = ('full', 'noprice')
ROLES = ('it', 'ti', 'ia', 'ai', 'at', 'ta')
DIRECT = ('KEEP', 'CENTER', 'HEAD', 'JOINT', 'JOINT_MINIMUM_GAUGE',
          'SHUFFLE_0', 'RANDOM_0', 'SHUFFLE_1', 'RANDOM_1', 'SHUFFLE_2', 'RANDOM_2')
GROUPS = ('centers_only', 'heads_only', 'centers_and_heads')
LABELS = tuple('DIRECT/' + x for x in DIRECT) + tuple(
    'HEAD/%s/%d' % (g, s) for g in GROUPS for s in range(3)) + tuple('FULL/%d' % s for s in range(3))
BASELINES = {'KEEP': ('DIRECT/KEEP',),
    'HEAD_THREE_SEED_MEAN': tuple('HEAD/centers_and_heads/%d' % s for s in range(3)),
    'FULL_THREE_SEED_MEAN': tuple('FULL/%d' % s for s in range(3))}
N, RESAMPLES, BOOTSTRAP_SEED = 1000, 2000, 20261130


def digest(value):
    return hashlib.sha256(IO.canonical(value)).hexdigest()


def decode(raw):
    if type(raw) is not bytes or len(raw) > IO.JSON_CAP:
        raise ValueError('bounded original JSON bytes')
    value = json.loads(raw)
    if IO.canonical(value) + b'\n' != raw:
        raise ValueError('canonical unambiguous original JSON')
    return value


def charge(work, name, amount=1):
    work[name] = work.get(name, 0) + amount


def finite_cost(value):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('known nonnegative original cost')
    return value


def completion(raw, result_raw, phase, arm, observations_pin):
    c, r = decode(raw), decode(result_raw)
    if (c.get('schema') != 'hepta-scalenet-owned-phase-completion-v1'
            or r.get('schema') != 'hepta-scalenet-owned-phase-result-v1'
            or any(x.get('status') != 'COMPLETED' or x.get('phase') != phase
                   or x.get('arm') != arm for x in (c, r))
            or c.get('soft_budget_satisfied') is not True or c.get('packaging_error') is not None
            or r.get('error') is not None or c.get('science_result_pin') != IO.pin(result_raw)):
        raise ValueError('complete original phase science and packaging commitments')
    packs = {p['path']: p for p in c['packs']}
    if (len(c['packs']) != 3 or set(packs) != {'OBSERVATIONS.zip', 'WEIGHTS.zip', 'CAUSAL.zip'}
            or {k: packs['OBSERVATIONS.zip'][k] for k in ('bytes', 'sha256')} != observations_pin):
        raise ValueError('completion binds all three original packs and exact observations')
    if any(finite_cost(c['entry_through_packaging_' + k + '_seconds']) > 3000 for k in ('cpu', 'wall')):
        raise ValueError('original phase soft budget')
    return c, r


def costs(c, r):
    phases, rows = r['phases'], {}
    for name, row in phases.items():
        parent, seen = row['parent_phase'], {name}
        while parent is not None:
            if parent not in phases or parent in seen:
                raise ValueError('complete acyclic original phase-cost hierarchy')
            seen.add(parent)
            parent = phases[parent]['parent_phase']
        rows[name] = dict(parent_phase=row['parent_phase'])
        for kind in ('cpu', 'wall'):
            inclusive = finite_cost(row['outer_phase_' + kind + '_seconds'])
            exclusive = finite_cost(row['outer_phase_' + kind + '_excluding_children'])
            if exclusive > inclusive:
                raise ValueError('exclusive phase cost exceeds its inclusive cost')
            rows[name][kind + '_seconds_inclusive'] = inclusive
            rows[name][kind + '_seconds_excluding_children'] = exclusive
    nonleaves = {r['parent_phase'] for r in phases.values() if r['parent_phase'] is not None}
    leaves = [name for name in phases if name not in nonleaves]
    return dict(entry_through_packaging={k + '_seconds': c['entry_through_packaging_' + k + '_seconds']
                for k in ('cpu', 'wall')}, phases=rows, leaf_phases=leaves,
        leaf_phase_cpu_seconds=sum(rows[n]['cpu_seconds_inclusive'] for n in leaves),
        all_phase_cpu_seconds_excluding_children=sum(v['cpu_seconds_excluding_children'] for v in rows.values()),
        overlapping_inclusive_costs_summed=False, phase_costs_added_to_entry_cost=False,
        outer_owner_cost=dict(status='NOT_AUTHENTICATED_HERE', cpu_seconds=None, wall_seconds=None,
            cleanup_fetch_and_release_not_inferred_from_pack=True))


def panel_order(raw, barrier):
    p = decode(raw)
    if (p.get('schema') != 'hepta-scalenet-prespecified-panels-v1'
            or digest(p) != barrier['shared']['panels_sha256']
            or p.get('held_rows_by_view') != [1000, 5000, 5000]):
        raise ValueError('same original HELD panel commitment')
    expected = [np.arange(7000, 8000, dtype='<i8'), np.arange(35000, 40000, dtype='<i8')]
    descriptors = p['panels']['HELD']
    if len(descriptors) != 3:
        raise ValueError('three original HELD index views')
    for desc, values in zip(descriptors, (expected[0], expected[1], expected[1])):
        if desc != dict(shape=list(values.shape), dtype='<i8', **IO.pin(values.tobytes())):
            raise ValueError('original image-group and caption order; no reordered or replicated image panel')


def selected_id(label, selected):
    allowed = [label] if label.startswith('DIRECT/') else [label + '/' + str(t)
        for t in ((0, 32, 128, 512) if label.startswith('HEAD/') else (0, 32, 128))]
    if selected not in allowed:
        raise ValueError('prespecified DEV-selected candidate in each fixed family and seed')


def read_parent(arm, spec, work, budget):
    charge(work, 'observation_packs_attempted'); budget()
    pack = IO.Pack(spec['observations_path'], spec['observations_pin'], 'observations')
    try:
        charge(work, 'observation_packs_completed')
        charge(work, 'observation_bytes_verified', spec['observations_pin']['bytes'])
        path = Path(spec['completion_path'])
        if path.is_symlink() or not path.is_file() or path.stat().st_size > IO.JSON_CAP:
            raise ValueError('bounded original whole PACKS receipt')
        raw = path.read_bytes()
        if IO.pin(raw) != spec['completion_pin']:
            raise ValueError('whole original PACKS receipt commitment')
        charge(work, 'completion_bytes_verified', len(raw)); budget()
        c, r = completion(raw, pack.read('RESULT.json'), 'B', arm, spec['observations_pin'])
        barrier_raw, panel_raw = pack.read('ALL_DEV_GLOBAL_SEAL.json'), pack.read('PANELS.json')
        barrier = decode(barrier_raw)
        if (barrier.get('schema') != 'hepta-scalenet-global-dev-barrier-v1'
                or barrier.get('complete_records_per_parent') != 56
                or barrier.get('prespecified_held_records_per_parent') != 23
                or set(barrier['parent_seals']) != set(ARMS) or set(barrier['selected']) != set(ARMS)
                or barrier.get('no_post_held_reselection') is not True):
            raise ValueError('complete original two-parent all-DEV barrier')
        panel_order(panel_raw, barrier)
        held = decode(pack.read('HELD_RESULTS.json'))
        if (held.get('arm') != arm or set(held['results']) != set(LABELS)
                or held.get('global_dev_barrier_sha256') != digest(barrier)
                or held.get('no_post_held_reselection') is not True
                or held.get('historical_panel') is not True or held.get('fresh_confirmation') is not False
                or r['result'].get('global_dev_barrier_sha256') != digest(barrier)
                or r['result'].get('selected_held_arms') != 23):
            raise ValueError('all23 original historical HELD arms and global barrier')
        if any(set(barrier['selected'][a]) != set(LABELS) for a in ARMS):
            raise ValueError('all three seeds for every fixed family')
        data, metrics, bindings = {}, {}, {}
        for label in LABELS:
            budget(); row = held['results'][label]
            if (row.get('id') != label or row.get('status') != 'COMPLETED' or row.get('panel') != 'HELD'
                    or row.get('all30_original_tensor_words_restored') is not True
                    or row.get('selected_dev_id') != barrier['selected'][arm][label]):
                raise ValueError('complete restored HELD result for the fixed DEV choice')
            selected_id(label, row['selected_dev_id'])
            pin = row['metric']; metric_raw = pack.read(pin['path'])
            if IO.pin(metric_raw) != {k: pin[k] for k in ('bytes', 'sha256')}:
                raise ValueError('original HELD metric path and whole bytes')
            m = decode(metric_raw)
            if m.get('panel') != 'HELD' or set(m['directions']) != set(ROLES):
                raise ValueError('original six HELD directions')
            values = []
            for role in ROLES:
                charge(work, 'direction_arrays_attempted'); budget()
                a = pack.array(m['directions'][role])
                if a.dtype != np.dtype('<f8') or a.shape != (N, 4) or not ((a[:, 1] >= 0) & (a[:, 1] <= 1)).all():
                    raise ValueError('complete finite F64[1000,4] original image-group rank records')
                values.append(a[:, 1]); charge(work, 'direction_arrays_completed')
            scalar = m['metrics']['mean_r10']
            if type(scalar) is not float or not math.isfinite(scalar) or not 0 <= scalar <= 1 or pin['mean_r10'] != scalar:
                raise ValueError('unchanged original six mean_r10 scalar')
            data[label] = np.stack(values)
            metrics[label] = m['metrics']
            bindings[label] = dict(metric={k: pin[k] for k in ('path', 'bytes', 'sha256')},
                selected_dev_id=row['selected_dev_id'], candidate_sha256=row['candidate_sha256'],
                direction_arrays=m['directions'], reused_identical_words_from=row['reused_identical_words_from'])
            charge(work, 'held_arm_records_completed')
        originals, original_costs = {}, {}
        for parent in ARMS:
            original = {name: pack.read('parents/' + parent + '/' + name + '.json')
                        for name in ('RESULT', 'PACKS', 'PROVENANCE')}
            provenance = decode(original['PROVENANCE'])
            if (provenance['result_pin'] != IO.pin(original['RESULT'])
                    or provenance['completion_pin'] != IO.pin(original['PACKS'])):
                raise ValueError('original phaseA cost provenance commitments')
            ac, ar = completion(original['PACKS'], original['RESULT'], 'A', parent,
                                provenance['original_observations_pack'])
            if ar['result'].get('all_dev_seal_sha256') != barrier['parent_seals'][parent]:
                raise ValueError('original phaseA completion belongs to this all-DEV barrier')
            originals[parent], original_costs[parent] = original, costs(ac, ar)
        budget()
        return dict(barrier=barrier_raw, panels=panel_raw, data=data, metrics=metrics,
            bindings=bindings, phase_a_originals=originals, phase_a_costs=original_costs, phase_b_cost=costs(c, r))
    finally:
        pack.close()


def paired_stats(delta):
    return dict(mean_image_delta=float(np.mean(delta)), worst_image_delta=float(np.min(delta)),
        improved=int(np.count_nonzero(delta > 0)), worsened=int(np.count_nonzero(delta < 0)),
        tied=int(np.count_nonzero(delta == 0)), exact_numeric_comparison_no_tolerance=True)


def evaluate(inputs, work, budget=lambda: None):
    """Read complete packs and return private arrays plus descriptive scalar/hash data.

    Inputs have exactly full/noprice, each with observations_path/pin and
    completion_path/pin. Work is caller-owned and retains an attempted prefix
    on failure. No file is written and no model, selection or provider is used.
    """
    if type(inputs) is not dict or set(inputs) != set(ARMS) or work or np.__version__ != '2.3.5':
        raise ValueError('both original parents, fresh work mapping and frozen NumPy2.3.5')
    cpu, wall = time.process_time(), time.monotonic()
    work.update(completed=False, models_called=0, new_worlds=0, new_training=0)
    results = {a: read_parent(a, inputs[a], work, budget) for a in ARMS}
    x, y = (results[a] for a in ARMS)
    if x['barrier'] != y['barrier'] or x['panels'] != y['panels']:
        raise ValueError('both HELD packs must bind the same exact global barrier and image order')
    for parent in ARMS:
        if x['phase_a_originals'][parent] != y['phase_a_originals'][parent]:
            raise ValueError('duplicated original phaseA cost bytes must be identical before deduplication')
    comparisons, private, bootstrap = {}, {}, {}
    for arm in ARMS:
        comparisons[arm], private[arm] = {}, {}
        for name, labels in BASELINES.items():
            budget()
            data = results[arm]['data']
            baseline = np.mean(np.stack([data[label] for label in labels]), axis=0)
            direction_delta = data['DIRECT/JOINT'] - baseline
            delta = np.mean(direction_delta, axis=0)
            metric = results[arm]['metrics']
            comparisons[arm][name] = dict(baseline_labels=list(labels), candidate='DIRECT/JOINT',
                **paired_stats(delta), directions={role: paired_stats(direction_delta[i]) for i, role in enumerate(ROLES)},
                original_six_scalar_difference=metric['DIRECT/JOINT']['mean_r10'] - float(np.mean(
                    [metric[label]['mean_r10'] for label in labels])),
                image_delta_words=IO.pin(delta.tobytes()), direction_delta_words=IO.pin(direction_delta.tobytes()))
            delta.flags.writeable = direction_delta.flags.writeable = False
            private[arm][name] = dict(image_delta=delta, direction_delta=direction_delta)
            bootstrap[(arm, name)] = np.empty(RESAMPLES, dtype='<f8')
            charge(work, 'fixed_comparisons_completed')
    rng = np.random.Generator(np.random.PCG64(BOOTSTRAP_SEED))
    for b in range(RESAMPLES):
        charge(work, 'bootstrap_replicates_attempted'); budget()
        indices = rng.integers(0, N, size=N, dtype=np.int64)
        charge(work, 'image_indices_resampled', N)
        for (arm, name), values in bootstrap.items():
            values[b] = np.mean(private[arm][name]['image_delta'][indices])
            charge(work, 'paired_bootstrap_means_completed')
        charge(work, 'bootstrap_replicates_completed')
    for (arm, name), values in bootstrap.items():
        budget(); values.flags.writeable = False
        private[arm][name]['bootstrap_means'] = values
        comparisons[arm][name]['historical_gallery_conditional_percentiles'] = {
            'probabilities': [.025, .975], 'values': np.quantile(values, [.025, .975], method='linear').tolist(),
            'method': 'NumPy2.3.5 linear', 'bootstrap_mean_words': IO.pin(values.tobytes())}
    report = dict(schema='hepta-scalenet-paired-historical-report-v1',
        original_input_pins={a: {k: inputs[a][k] for k in ('observations_pin', 'completion_pin')} for a in ARMS},
        global_barrier_pin=IO.pin(x['barrier']), original_metrics={a: results[a]['metrics'] for a in ARMS},
        original_metric_bindings={a: results[a]['bindings'] for a in ARMS}, comparisons=comparisons,
        costs=dict(phase_a_once=x['phase_a_costs'], phase_b={a: results[a]['phase_b_cost'] for a in ARMS},
            duplicated_phase_a_bytes_identical=True, phase_a_counted_once=True,
            outer_owner_complete_costs_require_original_controller_receipts=True),
        descriptive_resampling=dict(seed=BOOTSTRAP_SEED, generator='PCG64', replicates=RESAMPLES,
            image_groups=N, shared_indices_for_all_comparisons_and_parents=True,
            scope='Historical gallery conditional description; fixed candidate sets and fixed training seeds.',
            gallery_or_training_seeds_resampled=False, fresh_pvalue=False,
            statistical_significance_claimed=False, confidence_coverage_claimed=False),
        mean_definition='Per-image arithmetic mean of six R10 column1 differences; seed baselines average all three seeds.',
        original_six_mean_r10_replaced=False, held_selection_performed=False,
        model_source_or_provider_authority_established=False, production_adoption=False,
        private_arrays=private, work=work)
    work['body_cpu_seconds'] = time.process_time() - cpu
    work['body_wall_seconds'] = time.monotonic() - wall
    budget(); work['completed'] = True
    return report
