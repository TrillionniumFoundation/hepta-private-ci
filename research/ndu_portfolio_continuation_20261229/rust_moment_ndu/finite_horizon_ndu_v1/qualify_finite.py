"""Collect first, seal, then independently evaluate every finite policy."""
import argparse
from decimal import Decimal, getcontext
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import subprocess
import time
import traceback

from finite_reference import SCALE, cases, reference, words


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True)+'\n')


def encode(case):
    bindings = [hashlib.sha256((case['name']+':'+label).encode()).hexdigest()
                for label in ('objective', 'model', 'cost', 'states')]
    lines = [['HEPTA_FINITE_NDU_DAG_V1'], ['BIND']+bindings, ['PROFILE']+words(case),
             ['GRAPH', 4, len(case['layers']), sum(map(len, case['actions'])), 0, SCALE]]
    for s, (layer, actions) in enumerate(zip(case['layers'], case['actions'])):
        lines.append(['NODE', s, layer, len(actions)])
        if actions:
            lines.extend(['ACTION', s, a, fee, target] for a, (fee, target) in enumerate(actions))
        else:
            lines.append(['TERMINAL', s, case['terminal'][s]])
    return ('\n'.join('\t'.join(map(str, row)) for row in lines)+'\n').encode(), bindings


def parse(raw, case, bindings, input_sha):
    need(raw and len(raw) <= 8_388_608 and raw.endswith(b'\n') and not raw.endswith(b'\n\n'), 'output framing')
    rows = iter(line.split('\t') for line in raw.decode('ascii')[:-1].split('\n'))

    def take(tag, count):
        row = next(rows)
        need(len(row) == count and row[0] == tag, 'output record '+tag)
        return row[1:]

    def integer(word):
        need(re.fullmatch(r'0|[1-9][0-9]*', word) is not None, 'canonical integer')
        return int(word)

    def number(word):
        need(re.fullmatch(r'-?[0-9]\.[0-9]{17}e[+-]?[0-9]{1,3}', word) is not None, 'endpoint format')
        value = float(word)
        need(math.isfinite(value), 'finite endpoint')
        return value

    take('HEPTA_FINITE_NDU_DAG_RESULT_V1', 1)
    need(take('BIND', 5) == bindings and take('INPUT', 2) == [input_sha], 'immutable digest')
    need(take('PROFILE', 7) == words(case), 'profile bits')
    need(list(map(integer, take('COUNTS', 4))) == [4, len(case['layers']), sum(map(len, case['actions']))], 'counts')
    row = take('ROOT', 8)
    need(integer(row[0]) == 0, 'initial state')
    root, gap, work = list(map(number, row[1:5])), number(row[5]), integer(row[6])
    need(0 <= gap <= case['profile'][4] and 0 < work <= 10_000_000, 'gap/work bounds')
    need(take('AUTHORITY', 2) == ['DENY_ALL'], 'authority')
    states, actions, choices = [], [], []
    for s, edges in enumerate(case['actions']):
        row = take('STATE', 8)
        need([integer(row[0]), integer(row[1])] == [s, case['layers'][s]], 'state identity')
        choice = None if row[2] == '-' else integer(row[2])
        value = list(map(number, row[3:]))
        need(all(-case['profile'][4] <= value[k] <= value[k+1] <= 0 for k in (0, 2)), 'state interval')
        current = []
        for a in range(len(edges)):
            row = take('ACTION', 5)
            need([integer(row[0]), integer(row[1])] == [s, a], 'action identity')
            item = list(map(number, row[2:]))
            need(-case['profile'][4] <= item[0] <= item[1] <= 0, 'action interval')
            current.append(item)
        if edges:
            best = max(range(len(edges)), key=lambda a: current[a][0])
            need(choice == best and value[:2] == [current[best][0], max(a[1] for a in current)], 'max lower/tie/value')
        else:
            need(choice is None and value[:2] == value[2:], 'terminal policy')
        states.append(value); actions.append(current); choices.append(choice)
    need(next(rows, None) is None and states[0] == root, 'complete result/root echo')
    need(gap >= max(0.0, root[1]-root[2]), 'gap covers its reported interval')
    return states, actions, choices, gap, work


def malformed(valid, near):
    text = valid.decode()
    mutated = [text[:-1], text.replace('\n', '\r\n'), text+'\n', text.replace('GRAPH\t4', 'GRAPH\t04'),
               text.replace('GRAPH\t4\t7\t10', 'GRAPH\t4\t7\t9'),
               text.replace('ACTION\t0\t0\t0\t1', 'ACTION\t0\t0\t0\t0'),
               text.replace('ACTION\t0\t0\t0\t1', 'ACTION\t0\t0\t0\t5'),
               text.replace('3fe0000000000000', '7ff8000000000000', 1),
               text.replace('NODE\t0\t0\t2', 'NODE\t0\t0\t17'),
               text.replace('TERMINAL\t5\t-5000000000', 'TERMINAL\t5\t5000000000'),
               text.replace('TERMINAL\t5\t-5000000000', 'TERMINAL\t5\t-40000000001')]
    changed = dict(near, profile=near['profile'][:]); changed['profile'][5] = math.nextafter(0.25, 0.0)
    return [s.encode() for s in mutated]+[encode(changed)[0]]


def collect(binary, directory, raw):
    directory.mkdir(); (directory/'INPUT.tsv').write_bytes(raw)
    started = time.perf_counter(); timeout = False
    try:
        p = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=45, check=False)
        stdout, stderr, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timeout = error.stdout or b'', error.stderr or b'', None, True
    (directory/'STDOUT.tsv').write_bytes(stdout); (directory/'STDERR.log').write_bytes(stderr)
    record = dict(returncode=code, timed_out=timeout, elapsed_seconds=time.perf_counter()-started,
                  files={name: identity(directory/name) for name in ('INPUT.tsv', 'STDOUT.tsv', 'STDERR.log')})
    write(directory/'RUN.json', record)
    return record


def run(binary, output):
    getcontext().prec = 100
    limits = resource.getrlimit(resource.RLIMIT_AS)
    need(len(os.sched_getaffinity(0)) == 1 and 0 < limits[0] <= limits[1] <= 536_870_912, 'actual resource limits')
    before = identity(binary); source_before = {n: identity(Path(__file__).with_name(n)) for n in ('qualify_finite.py', 'finite_reference.py')}
    write(output/'RESOURCE_LIMITS.json', dict(affinity=sorted(os.sched_getaffinity(0)), rlimit_as=limits))
    valid = cases(); need(len(valid) == 20, 'valid case count')
    native, bindings = [], []
    for c in valid:
        raw, bind = encode(c); bindings.append(bind)
        item = collect(binary, output/c['name'], raw); native.append(item)
        need(item['returncode'] == 0 and not item['timed_out'], 'valid native completion '+c['name'])
    bad = malformed(encode(valid[0])[0], valid[-1]); need(len(bad) == 12, 'malformed count')
    rejected = [collect(binary, output/f'reject_{i:02}', raw) for i, raw in enumerate(bad)]
    write(output/'NATIVE_SEAL.json', dict(binary=before, sources=source_before,
          valid=[dict(name=c['name'], **r) for c, r in zip(valid, native)], malformed=rejected, references_opened=False))
    comparisons = []; exact_policies = decimal_policies = 0
    for c, bind, receipt in zip(valid, bindings, native):
        states, actions, selected, gap, work = parse((output/c['name']/'STDOUT.tsv').read_bytes(), c, bind, receipt['files']['INPUT.tsv']['sha256'])
        optimal, policy, action_values, detail = reference(c, selected)
        write(output/c['name']/'REFERENCES.json', detail)
        linear = c['profile'][2] == 0.0
        allowance = Fraction(0) if linear else Decimal('1e-75')
        convert = Fraction.from_float if linear else Decimal.from_float
        def contains(bounds, value):
            need(convert(bounds[0])-allowance <= value <= convert(bounds[1])+allowance, 'independent value outside enclosure')
        for s in range(len(states)):
            contains(states[s][:2], optimal[s]); contains(states[s][2:], policy[s])
            for bounds, value in zip(actions[s], action_values[s]):
                contains(bounds, value)
        true_gap = optimal[0]-policy[0]
        need(-allowance <= true_gap <= convert(gap)+allowance, 'true selected-policy loss')
        item = dict(name=c['name'], passed=True, work=work, root_gap_upper=gap, true_root_gap=str(true_gap),
                    maximum_width=max(row[k+1]-row[k] for row in states for k in (0, 2)),
                    policy_count=detail['policy_count'], reference_roots=detail['root_count'], arithmetic=detail['arithmetic'])
        comparisons.append(item)
        exact_policies += detail['policy_count'] if linear else 0
        decimal_policies += 0 if linear else detail['policy_count']
        with (output/'COMPARISONS.partial.jsonl').open('a') as stream:
            stream.write(json.dumps(item, sort_keys=True)+'\n')
    for i, item in enumerate(rejected):
        need(item['returncode'] not in (None, 0) and not item['timed_out'] and item['files']['STDOUT.tsv']['bytes'] == 0, f'malformed rejection {i}')
    for i in range(0, 16, 2):
        a = json.loads((output/valid[i]['name']/'REFERENCES.json').read_text())
        b = json.loads((output/valid[i+1]['name']/'REFERENCES.json').read_text())
        need(a['optimal'] == b['optimal'], 'beta pair true values')
    for name, receipt in [(c['name'], r) for c, r in zip(valid, native)]+[(f'reject_{i:02}', r) for i, r in enumerate(rejected)]:
        need(all(identity(output/name/file) == h for file, h in receipt['files'].items()), 'native artifacts immutable')
    need(before == identity(binary) and all(identity(Path(__file__).with_name(n)) == h for n, h in source_before.items()), 'source/binary immutable')
    return dict(passed=True, valid_cases=20, malformed_cases=12, exact_policy_evaluations=exact_policies,
                decimal_policy_evaluations=decimal_policies, comparisons=comparisons, binary=before,
                training_steps=0, natural_model_calls=0, authority='DENY_ALL')


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--binary', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); output = Path(args.output); output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        report = run(Path(args.binary).resolve(), output)
    except Exception as error:
        report = dict(passed=False, error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    report['elapsed_seconds'] = time.perf_counter()-started
    write(output/'QUALIFICATION.json', report)
    print(json.dumps({k: v for k, v in report.items() if k != 'comparisons'}, sort_keys=True))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
