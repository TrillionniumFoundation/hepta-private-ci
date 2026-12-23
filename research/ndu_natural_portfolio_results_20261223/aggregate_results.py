"""Read-only aggregation of every sealed original portfolio graph; no solver import."""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import zipfile

ARMS = ('plain', 'phase_fixed', 'phase_trainable')
PREFIXES = ('train_initial', 'round_01/actual', 'round_02/actual', 'round_03/actual', 'round_04/actual')
ZIP_SHA = {
    'plain': '3c9374578fc37f3c250810e7d1465fef6fd0b44b0b2673c62404b8aec7aea50b',
    'phase_fixed': 'eb6b516b142f69c460c4a9fd92266bb0e77dbea1c7d420892656dac584a44ef9',
    'phase_trainable': '8bf32ef74e991afad20ac9f67172484720093e4c42bab6d58f131796ee2ea2db',
}
EXECUTION_SHA = '1cda37748c34dd38af1a748a1d041efdcb068911f0d35f6405b33e5fb8e21004'
DRIVER = '56f8c739ebeb7cc63b28e4f2bb80eaa423f7f731a5f6f487cc10cb0f6c682550'
SOLVER = '6f921f0f1d170624c78c9ea7a31f205c6b83332aa85b06aafd08ac52b4ef020b'
METRICS = ('failure_mass', 'modal_means', 'joint_quality', 'fee', 'reward', 'depth_masses', 'explicit_stop_mass')


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n').encode()


def load(raw):
    def pairs(rows):
        result = {}
        for key, value in rows:
            need(key not in result, 'Duplicate original JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def fraction(value):
    need(type(value) is list and len(value) == 2 and all(type(x) is str for x in value), 'Exact rational word pair')
    result = F(int(value[0]), int(value[1]))
    need([str(result.numerator), str(result.denominator)] == value, 'Canonical reduced rational')
    return result


def pair(value):
    return [str(value.numerator), str(value.denominator)]


def decimal(value, places=12, scientific=False):
    v = fraction(value)
    with localcontext() as ctx:
        ctx.prec = 110
        number = Decimal(v.numerator) / Decimal(v.denominator)
        return format(number, '.5E' if scientific else '.' + str(places) + 'f')


def identity(raw):
    return dict(bytes=len(raw), sha256=sha(raw))


def read(path):
    need(path.resolve() == path and path.is_file() and not path.is_symlink(), 'Canonical original regular file')
    before = path.stat()
    raw = path.read_bytes()
    after = path.stat()
    need((before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
         == (after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns), 'Original unchanged during read')
    return raw


def metric_difference(new, old):
    result = {}
    for key in METRICS:
        if key in ('modal_means', 'depth_masses'):
            result[key] = [pair(fraction(a) - fraction(b)) for a, b in zip(new[key], old[key])]
        else:
            result[key] = pair(fraction(new[key]) - fraction(old[key]))
    return result


def checks(metrics):
    need(set(metrics) == set(METRICS) | {'phase_compute_in_fee'} and metrics['phase_compute_in_fee'] is False,
         'Complete original physical metric schema and fee scope')
    for key in METRICS:
        values = metrics[key] if key in ('modal_means', 'depth_masses') else [metrics[key]]
        for value in values:
            fraction(value)
    need(len(metrics['modal_means']) == 4 and len(metrics['depth_masses']) == 3, 'Four modalities and three depths')
    need(sum(map(fraction, metrics['depth_masses'])) == 1, 'Depth mass')
    need(fraction(metrics['explicit_stop_mass']) == sum(map(fraction, metrics['depth_masses'][:2])), 'Explicit stop mass')
    need(fraction(metrics['reward']) == fraction(metrics['joint_quality']) - fraction(metrics['fee']), 'Mean reward decomposition')


def graph(words, arm, index):
    stem = 'driver_output/graphs/graph_%02d/' % index
    names = ('BINDING.private.json', 'BASELINE.private.json', 'FREE.private.json', 'HARD_ZERO.private.json')
    binding, baseline, free, hard = [load(words[stem + name]) for name in names]
    need(binding['checkpoint_index'] == index and binding['prefix'] == PREFIXES[index]
         and binding['contracts'] == ['free_CE', 'hard_failure_zero'] and binding['reconstructed_posterior_byte_equal'] is True,
         'Every fixed proposal graph is included and its original posterior is byte equal')
    need(baseline['original_projection_proof'] == dict(empirical_or_iid_observations_created=False,
         exact_original_projection_equal=True, original_terminal_count=584), 'Original584 mass identity')
    b, f, h = baseline['projection']['metrics'], free['result'], hard['result']
    checks(b); checks(f['projection']['metrics'])
    need(free['contract'] == 'free_CE' and hard['contract'] == 'hard_failure_zero', 'Both fixed requests')
    need(f['model_identity'] == h['model_identity'] == binding['model_identity'], 'Same fixed graph')
    expected = [pair(fraction(f['selected_ce_interval'][0]) - fraction(baseline['ce_interval'][1])),
                pair(fraction(f['selected_ce_interval'][1]) - fraction(baseline['ce_interval'][0]))]
    need(expected == free['candidate_minus_baseline_ce_interval']
         == binding['candidate_minus_baseline_ce_intervals'][0], 'Exact interval subtraction')
    differences = metric_difference(f['projection']['metrics'], b)
    need(differences == free['metric_differences'], 'All saved physical differences agree')
    need(fraction(f['selected_ce_gap_upper']) <= fraction(f['required_ce_gap'])
         and fraction(f['selected_ce_interval'][0]) <= fraction(f['selected_ce_interval'][1])
         <= fraction(f['unconstrained_optimal_ce_upper']), 'Reported interval and requested gap bounds')
    histogram = Counter(tuple(row[1]) for row in f['policy']['rows'])
    need(all(len(counts) == 5 and sum(counts) == 16 and min(counts) >= 1 for counts in histogram), 'Recorded positive action floor')
    minimum_failure = h['necessary_bounds']['minimum_failure']['optimum']
    fraction(minimum_failure)
    row = dict(arm=arm, checkpoint_index=index, prefix=PREFIXES[index],
        original_projection_exact=True, reconstructed_posterior_byte_equal=True, terminal_sources=584, conditional_atoms=648,
        baseline=dict(ce_interval=baseline['ce_interval'], metrics=b),
        free=dict(status=f['status'], ce_interval=f['selected_ce_interval'],
            optimum_ce_upper=f['unconstrained_optimal_ce_upper'], optimum_gap_upper=f['selected_ce_gap_upper'],
            required_gap=f['required_ce_gap'], exact_policy_optimality_reported=f['exact_unconstrained_policy_optimality_proved'],
            continuous_floor_same_optimum_reported=f['continuous_floor_unconstrained_optimum_has_same_value'],
            metrics=f['projection']['metrics'], policy_count_histogram=[dict(counts=list(k), public_states=v) for k, v in sorted(histogram.items())]),
        free_minus_baseline=dict(ce_interval=expected, metrics=differences),
        hard_zero=dict(status=h['status'], infeasible_for_both_floor_and_count16=h.get('infeasible_for_both_floor_and_count16', False),
            minimum_failure=minimum_failure, candidate_metrics=None if h['policy'] is None else h['projection']['metrics'],
            constraints=h['constraints']),
        display=dict(baseline_ce=[decimal(v) for v in baseline['ce_interval']],
            free_ce=[decimal(v) for v in f['selected_ce_interval']], delta_ce=[decimal(v) for v in expected],
            optimum_gap_upper=decimal(f['selected_ce_gap_upper'], scientific=True)))
    descriptors = {name: identity(words[stem + name]) for name in (*names, 'SOLVER_MODEL.private.json')}
    mapping = dict(arm=arm, checkpoint_index=index, prefix=PREFIXES[index], archive_members={stem + name: item for name, item in descriptors.items()},
        checkpoint={key: binding['checkpoint'][key] for key in ('base_sha256', 'body_sha256', 'descriptor', 'layout_descriptor')},
        original_model_identity=binding['original_model_identity'], solver_model_identity=binding['model_identity'])
    return row, mapping


def run(root):
    execution_raw = read(root / 'THREE_ARM_EXECUTION.private.json')
    need(sha(execution_raw) == EXECUTION_SHA, 'Pinned complete actual three-arm execution receipt')
    execution = load(execution_raw)
    need(execution['passed'] is True and execution['execution_order'] == list(ARMS), 'Actual fixed schedule')
    rows, source_map, identities = [], [], {}
    for arm, executed in zip(ARMS, execution['arms']):
        base = root / arm
        need(not (base / 'CONTROL_FINALIZATION_FAILURE.private.json').exists(), 'No late outer failure')
        package_raw = read(base / 'PACKAGE_RECEIPT.private.json'); package = load(package_raw)
        outer_raw = read(root / (arm + '.OUTER_EXECUTION.private.json')); outer = load(outer_raw)
        index_raw = read(base / 'RAW_MEMBERS.private.json'); index = load(index_raw)
        archive_raw = read(base / 'complete_originals.private.zip')
        need(identity(package_raw) == executed['package_receipt'] and identity(outer_raw) == executed['outer_execution']
             and identity(index_raw) == package['member_manifest'] and identity(archive_raw) == package['archive']
             and sha(archive_raw) == ZIP_SHA[arm], 'Externally sealed actual complete originals and control')
        need(package['passed'] is True and package['driver_exit_code'] == package['gate_exit_code'] == outer['returncode'] == 0,
             'Actual driver, gate and outer successful exits')
        for stream in ('stdout', 'stderr'):
            raw = read(root / (arm + '.outer.' + stream + '.original.txt'))
            need(identity(raw) == outer['logs'][stream], 'Full original outer log')
        import io
        with zipfile.ZipFile(io.BytesIO(archive_raw)) as archive:
            need(archive.testzip() is None and len(archive.namelist()) == len(set(archive.namelist()))
                 and set(archive.namelist()) == set(index['files']), 'Whole actual ZIP CRC and exact namespace')
            words = {name: archive.read(name) for name in archive.namelist()}
        for name, raw in words.items():
            need(identity(raw) == {key: index['files'][name][key] for key in ('bytes', 'sha256')}, 'Every original member byte identity')
        gate = load(words['gate.stdout.original.txt'])
        need(gate['passed'] is True and gate['arm'] == arm and gate['training_graphs'] == 5 and gate['fixed_results'] == 10
             and gate['external_identities']['driver_source_manifest_sha256'] == DRIVER, 'Original complete-artifact gate, not replayed')
        for checkpoint in range(5):
            row, mapping = graph(words, arm, checkpoint)
            rows.append(row); source_map.append(mapping)
        spec = load(words['controls/INPUT_' + arm.upper() + '.private.json'])
        identities[arm] = dict(complete_original_archive=identity(archive_raw), member_manifest=identity(index_raw),
            package_receipt=identity(package_raw), outer_execution=identity(outer_raw),
            original_training_archive={key: spec['archive'][key] for key in ('bytes', 'sha256')},
            original_b86_audit={key: spec['audit'][key] for key in ('bytes', 'sha256')},
            process_times_nanoseconds={key: executed[key] for key in ('outer_wall_nanoseconds','driver_wall_nanoseconds','gate_wall_nanoseconds')})
    need(len(rows) == 15, 'All fifteen graphs; no selection')
    summary = dict(schema='all-original-portfolio-graphs-aggregate-v1', passed_record_integrity=True,
        source_manifest_sha256=DRIVER, solver_manifest_sha256=SOLVER, execution_receipt=identity(execution_raw),
        fixed_arm_order=list(ARMS), checkpoint_indices=[0,1,2,3,4], graphs=rows,
        graph_count=15, fixed_request_count=30, optimization_contexts_per_graph=8,
        objective=dict(eta=1, reward='sum(g_text,g_image,g_audio,g_video)/8 + min(g)/2 - terminal_fee',
            terminal_fees=[['5','32'],['15','64'],['19','64']], reward_quantized=False, phase_compute_in_fee=False),
        scope=dict(read_only_aggregation=True, solver_reexecuted=False, neural_or_codec_executed=False,
            evaluation_optimized=False, outcome_selection=False, independent_optimizer_proof=False,
            independent_path_reader_actual_run_claimed=False, private_media_or_per_context_records_published=False,
            path_probabilities_are_not_iid_samples=True),
        native_q32_comparison=dict(per_policy_CE_absolute_error_bound=['1',str(2**33)],
            two_policy_gain_absolute_error_bound=['1',str(2**32)], endpoints_expected_bitwise_equal=False),
        facts=dict(all_original_baseline_projections_exact=all(r['original_projection_exact'] for r in rows),
            all_free_CE_lower_exceeds_baseline_upper=all(fraction(r['free_minus_baseline']['ce_interval'][0])>0 for r in rows),
            all_text_means_exactly_zero=all(fraction(r[s]['metrics']['modal_means'][0])==0 for r in rows for s in ('baseline','free')),
            all_failure_masses_exactly_one=all(fraction(r[s]['metrics']['failure_mass'])==1 for r in rows for s in ('baseline','free')),
            all_hard_zero_infeasible=all(r['hard_zero']['infeasible_for_both_floor_and_count16'] for r in rows)))
    mapping = dict(schema='all-original-portfolio-aggregate-source-map-v1',
        public_freeze_commit='d04e924d7392308954911b34d70460bc4c0b2280',
        control_manifest_sha256=execution['control_manifest_sha256'], wrapper_sha256=execution['wrapper_sha256'],
        source_manifest_sha256=DRIVER, solver_manifest_sha256=SOLVER, arms=identities, graphs=source_map,
        private_originals_not_republished=True, no_host_paths_or_context_identifiers=True)
    return summary, mapping


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    root=args.original_root.resolve(); output=args.output.absolute()
    need(output.resolve()==output and not output.exists() and not output.is_relative_to(root), 'New separate report directory')
    before=identity(read(Path(__file__).resolve()))
    summary,mapping=run(root)
    need(identity(read(Path(__file__).resolve()))==before, 'Aggregation source unchanged')
    output.mkdir(mode=0o700,parents=True,exist_ok=False)
    files={}
    for name,value in (('SUMMARY.json',summary),('SOURCE_MAP.json',mapping)):
        raw=canonical(value)
        need(b'/mnt/' not in raw and b'/workspace/' not in raw and b'/home/' not in raw, 'No private host paths in public aggregate')
        with (output/name).open('xb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        files[name]=identity(raw)
    print(json.dumps(dict(passed=True,source=before,files=files,graphs=15,solver_executed=False),sort_keys=True))


if __name__=='__main__':
    main()
