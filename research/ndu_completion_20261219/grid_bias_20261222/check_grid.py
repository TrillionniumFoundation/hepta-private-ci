"""Exact finite validation of midpoint-law bounds, independent of the Torch sampler."""
import argparse
from fractions import Fraction as F
import hashlib
import itertools
import json
from pathlib import Path
import time
import traceback


PLAN = dict(cases=702, categorical_sizes=[2, 3, 4], grids=[4, 8, 16],
            positive_weights=[1, 2, 3], cdf_profiles=2, rare_event_cases=2,
            source_score_coordinates=2538, model_forwards=0, optimizer_updates=0)


def identity(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('ordinary frozen file required')
    data = path.read_bytes()
    return dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())


def verify(root):
    freeze = json.loads((root / 'SOURCE_FREEZE.json').read_text())
    expected = freeze['sources']
    if freeze['schema'] != 'hepta.ndu.grid-bias-freeze.v1' or any(Path(n).name != n for n in expected):
        raise ValueError('invalid freeze')
    actual = {n: identity(root / n) for n in expected}
    if actual != expected or {p.name for p in root.glob('*.py')} != {n for n in expected if n.endswith('.py')}:
        raise ValueError('source bytes or dependency closure differ')
    return dict(sources=actual, freeze=identity(root / 'SOURCE_FREEZE.json'))


def write(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2, allow_nan=False)+'\n')


def count_below(t, grid):
    x = grid*t-F(1, 2)
    return min(grid, max(0, -(-x.numerator//x.denominator)))


def finite(output):
    cases, coordinates, checks, largest_tv = 0, 0, 0, F(0)
    def require(condition, label):
        nonlocal checks
        checks += 1
        if not condition:
            raise AssertionError(label)
    with (output / 'cases.jsonl').open('x') as stream:
        for size in PLAN['categorical_sizes']:
            for weights in itertools.product(PLAN['positive_weights'], repeat=size):
                p = [F(x, sum(weights)) for x in weights]
                target = [F(0)] + [sum(p[:i], F(0)) for i in range(1, size)] + [F(1)]
                for grid in PLAN['grids']:
                    for profile in range(2):
                        actual = [F(0)]+[v + (F((-1)**i, 64) if profile else 0)
                                                for i, v in enumerate(target[1:-1], 1)]+[F(1)]
                        require(all(a < b for a, b in zip(actual, actual[1:])), 'strict cdf')
                        counts = [0]*size
                        for cell in range(grid):
                            u = F(2*cell+1, 2*grid)
                            selected = next(i for i in range(size) if actual[i] <= u < actual[i+1])
                            counts[selected] += 1
                        q = [F(x, grid) for x in counts]
                        formula = [F(count_below(actual[i+1], grid)-count_below(actual[i], grid), grid)
                                   for i in range(size)]
                        require(q == formula, 'independent enumeration matches ceil mass')
                        require(sum(q, F(0)) == 1 and min(q) >= 0, 'probability law')
                        errors = [F(count_below(t, grid), grid)-t for t in actual]
                        require(max(abs(x) for x in errors) <= F(1, 2*grid), 'midpoint cdf error')
                        interval_p = [b-a for a, b in zip(actual, actual[1:])]
                        midpoint_tv = sum((abs(a-b) for a, b in zip(q, interval_p)), F(0))/2
                        require(midpoint_tv <= min(1, F(size-1, 2*grid)), 'G2 midpoint bound')
                        rounding = sum((abs(a-b) for a, b in zip(actual, target)), F(0))
                        tv = sum((abs(a-b) for a, b in zip(q, p)), F(0))/2
                        require(tv <= min(1, F(size-1, 2*grid)+rounding), 'G3 combined bound')
                        reward = [F((-1)**i*(i+1)**2) for i in range(size)]
                        difference = sum(((a-b)*r for a, b, r in zip(q, p, reward)), F(0))
                        require(abs(difference) <= tv*(max(reward)-min(reward)), 'G5 value bound')
                        score_means = []
                        for coordinate in range(size):
                            expected_p = sum((mass*(int(i == coordinate)-p[coordinate])
                                              for i, mass in enumerate(p)), F(0))
                            expected_q = sum((mass*(int(i == coordinate)-p[coordinate])
                                              for i, mass in enumerate(q)), F(0))
                            require(expected_p == 0 and expected_q == q[coordinate]-p[coordinate]
                                    and abs(expected_q) <= tv, 'source score expectation and bound')
                            score_means.append(str(expected_q))
                            coordinates += 1
                        record = dict(size=size, weights=weights, grid=grid, profile=profile,
                                      p=[str(x) for x in p], target_cdf=[str(x) for x in target],
                                      actual_cdf=[str(x) for x in actual], q=[str(x) for x in q],
                                      total_variation=str(tv), cdf_rounding_sum=str(rounding),
                                      combined_bound=str(min(1, F(size-1, 2*grid)+rounding)),
                                      reward_difference=str(difference), source_score_means=score_means)
                        stream.write(json.dumps(record, sort_keys=True)+'\n')
                        stream.flush()
                        cases += 1
                        largest_tv = max(largest_tv, tv)
    grid, p = 2**52, F(1, 2**54)
    q = F(count_below(p, grid), grid)
    require(p > 0 and q == 0 and abs(p-q) <= F(1, 2*grid), 'positive mass has no midpoint support')
    require(p*(1/p) == 1 and q*(1/p) == 0, 'small TV does not control unbounded reward families')
    write(output / 'NEGATIVE.json', dict(grid=grid, p=str(p), q=str(q), total_variation=str(p),
          required_uniform_minimum=str(F(1, 2*grid)), rare_reward=str(1/p),
          target_reward_expectation='1', grid_reward_expectation='0', cases=2))
    require(cases == PLAN['cases'] and coordinates == PLAN['source_score_coordinates'], 'declared scope')
    return dict(cases=cases, named_checks=checks, source_score_coordinates=coordinates,
                largest_total_variation=str(largest_tv), rare_event_cases=2,
                model_forwards=0, optimizer_updates=0,
                scope='Exact finite categorical enumeration; path/OCE bounds are mathematical derivations, not model runs')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    parser.add_argument('--publication', required=True)
    args = parser.parse_args()
    if len(args.publication) != 40 or any(c not in '0123456789abcdef' for c in args.publication):
        raise ValueError('publication identity required')
    root, output = Path(__file__).resolve().parent, Path(args.output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    start, code = time.perf_counter_ns(), 1
    result = dict(schema='hepta.ndu.grid-bias-qualification.v1', passed=False, plan=PLAN, publication=args.publication)
    try:
        result['identity_before'] = verify(root)
        result['actual'] = finite(output)
        result['identity_after'] = verify(root)
        if result['identity_before'] != result['identity_after']:
            raise AssertionError('sources changed')
        result['passed'], code = True, 0
    except BaseException:
        result['failure'] = traceback.format_exc()
        (output / 'FAILED.txt').write_text(result['failure'])
    result['elapsed_ns'] = time.perf_counter_ns()-start
    write(output / 'RESULT.json', result)
    write(output / 'MANIFEST.json', {p.name: identity(p) for p in sorted(output.iterdir()) if p.is_file()})
    print(json.dumps(dict(passed=result['passed'], code=code, actual=result.get('actual'))), flush=True)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
