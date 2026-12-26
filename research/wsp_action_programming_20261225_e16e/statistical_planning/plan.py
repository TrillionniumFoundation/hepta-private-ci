import argparse
from fractions import Fraction
import gzip
import hashlib
import json
import math
from pathlib import Path
import resource
import time


def identity(payload):
    return dict(bytes=len(payload), sha256=hashlib.sha256(payload).hexdigest())


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def enclosure(value):
    scale = 1 << 80
    numerator = value.numerator * scale
    lower = numerator // value.denominator
    upper = -((-numerator) // value.denominator)
    return Fraction(lower, scale), Fraction(upper, scale)


def sufficient_at(sample_count, margin, variance, width, logarithm):
    remaining = margin - Fraction(7 * width * logarithm, 3 * (sample_count - 1))
    return remaining > 0 and remaining * remaining > 2 * variance * logarithm / sample_count


def first_even_count(predicate):
    lower, upper = 1, 2
    while not predicate(2 * upper):
        lower, upper = upper, upper * 2
        assert upper < (1 << 40)
    while upper - lower > 1:
        midpoint = (lower + upper) // 2
        if predicate(2 * midpoint):
            upper = midpoint
        else:
            lower = midpoint
    count = 2 * upper
    assert predicate(count)
    assert count == 4 or not predicate(count - 2)
    return count


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--saved-evaluation', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(exist_ok=False)
    started_cpu, started_wall = time.process_time(), time.monotonic()
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    root = Path(__file__).resolve().parent
    protocol_bytes = (root / 'PROTOCOL.json').read_bytes()
    protocol = json.loads(protocol_bytes)
    source_bytes = Path(__file__).read_bytes()
    manifest_bytes = (options.saved_evaluation / 'ALL_PMFS.json').read_bytes()
    execution_bytes = (options.saved_evaluation / 'RESULT.json').read_bytes()
    assert identity(manifest_bytes) == protocol['saved_manifest']
    assert identity(execution_bytes) == protocol['saved_execution']
    save(options.output / 'FREEZE.json', dict(source=identity(source_bytes), protocol=identity(protocol_bytes),
         saved_manifest=identity(manifest_bytes), saved_execution=identity(execution_bytes),
         purpose='Exposed pilot moments for prospective resource planning only; no new confidence claim'))
    manifest = json.loads(manifest_bytes)
    assert manifest['complete'] and len(manifest['records']) == 512
    records = []
    for entry in manifest['records']:
        payload = (options.saved_evaluation / entry['file']).read_bytes()
        assert identity(payload) == {key: entry[key] for key in ('bytes', 'sha256')}
        records.append(json.loads(gzip.decompress(payload)))
    assert sum(record['split'] == 'iid' for record in records) == 256
    assert sum(record['split'] == 'ood' for record in records) == 256
    family_size, logarithm = 16, 7
    alpha = Fraction(1, 20)
    exponential_lower = sum((Fraction(logarithm ** degree, math.factorial(degree))
                             for degree in range(25)), Fraction())
    assert exponential_lower > 2 * family_size / alpha
    rows = []
    for label in protocol['candidate_labels']:
        for law in ('learned', 'independent'):
            for baseline in ('e6', 'zero159'):
                for metric, orientation, width in (('mean', 1, 8), ('calls', -1, 12)):
                    intervals = []
                    for record in records:
                        candidate = Fraction(record['laws'][law][label][metric])
                        parent = Fraction(record['laws'][law][baseline][metric])
                        assert (-3 <= candidate <= 1 and -3 <= parent <= 1) if metric == 'mean' else (1 <= candidate <= 7 and 1 <= parent <= 7)
                        intervals.append(enclosure(orientation * (candidate - parent)))
                    mean_lower = sum((value[0] for value in intervals), Fraction()) / len(intervals)
                    mean_upper = sum((value[1] for value in intervals), Fraction()) / len(intervals)
                    center = (mean_lower + mean_upper) / 2
                    variance_upper = sum((max((value[0] - center) ** 2, (value[1] - center) ** 2)
                                          for value in intervals), Fraction()) / (len(intervals) - 1)
                    assert mean_lower > 0
                    scenarios = []
                    for effect_fraction in (Fraction(1), Fraction(1, 2), Fraction(1, 4)):
                        margin = mean_lower * effect_fraction
                        count = first_even_count(lambda number: sufficient_at(number, margin, variance_upper, width, logarithm))
                        hoeffding_count = first_even_count(lambda number: 2 * number * margin * margin > width * width * logarithm)
                        scenarios.append(dict(effect_fraction=str(effect_fraction),
                             empirical_Bernstein_planning_n=count, Hoeffding_planning_n=hoeffding_count,
                             minimal_even_integer_verified=True))
                    rows.append(dict(label=label, law=law, baseline=baseline, metric=metric,
                         pilot_mean_lower=float(mean_lower), pilot_mean_upper=float(mean_upper),
                         pilot_variance_upper=float(variance_upper), range_width=width, scenarios=scenarios))
    execution = json.loads(execution_bytes)
    scenarios = []
    for scenario_index, fraction in enumerate(('1', '1/2', '1/4')):
        required = max(row['scenarios'][scenario_index]['empirical_Bernstein_planning_n'] for row in rows)
        hoeffding = max(row['scenarios'][scenario_index]['Hoeffding_planning_n'] for row in rows)
        scenarios.append(dict(effect_fraction=fraction, maximum_empirical_Bernstein_planning_n=required,
             maximum_Hoeffding_planning_n=hoeffding,
             old_15_label_pipeline_linear_CPU_hours=execution['CPU_seconds'] * required / 512 / 3600))
    result = dict(schema='hepta.wsp.pilot-resource-planning.v1', completed=True, planning_only=True,
         previous_primary_family_size=96, previous_primary_statistics_unchanged=True,
         proposed_future_mean_call_family_size=family_size, future_log_upper=logarithm,
         log_upper_exact_positive_series_verified=True, pilot_worlds=len(records), rows=rows,
         scenarios=scenarios, new_worlds=0, new_Actor_calls=0, new_PMFS=0, new_fits=0,
         new_bootstrap_runs=0, population_CVaR_or_J_qualification=False,
         future_sample_size_authorized_or_launched=False,
         cost_projection_scope='Linear extrapolation of the old15-label pipeline, not measured future5-label or cloud cost',
         inference_scope='Future sample estimates are unknown. Pilot moments and shrunk effects are planning assumptions, not a probability of success or current population guarantee.',
         CPU_seconds=time.process_time() - started_cpu, wall_seconds=time.monotonic() - started_wall)
    save(options.output / 'RESULT.json', result)
    print(json.dumps({key: value for key, value in result.items() if key != 'rows'}, sort_keys=True))


if __name__ == '__main__':
    main()
