"""Seal all native outcomes before opening independent finite-policy references."""
import argparse
import copy
from decimal import Decimal, getcontext
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import subprocess
import time
import traceback

from stochastic_codec import encode, need, parse
from stochastic_reference import cases, reference


def identity(path):
    raw = Path(path).read_bytes()
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write(path, value):
    with Path(path).open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False); stream.write('\n')


def malformed(valid):
    text = encode(valid[0])[0].decode()
    changes = [
        ('missing_newline', text, text[:-1]), ('crlf', '\n', '\r\n'), ('extra_record', text, text+'\n'),
        ('integer', 'GRAPH\t3', 'GRAPH\t03'), ('actions', 'GRAPH\t3\t6\t6\t16', 'GRAPH\t3\t6\t5\t16'),
        ('outcomes', 'GRAPH\t3\t6\t6\t16', 'GRAPH\t3\t6\t6\t15'),
        ('empty_law', 'ACTION\t0\t0\t0\t2', 'ACTION\t0\t0\t0\t0'),
        ('count_sum', 'OUTCOME\t0\t0\t0\t1\t1', 'OUTCOME\t0\t0\t0\t1000000001\t1'),
        ('count_overflow', 'OUTCOME\t0\t0\t0\t1\t1', 'OUTCOME\t0\t0\t0\t4294967296\t1'),
        ('skip_layer', 'OUTCOME\t0\t0\t0\t1\t1', 'OUTCOME\t0\t0\t0\t1\t3'),
        ('ordinal', 'OUTCOME\t0\t0\t1\t2\t2', 'OUTCOME\t0\t0\t0\t2\t2'),
        ('nan', '3ff0000000000000', '7ff8000000000000'),
        ('node_actions', 'NODE\t0\t0\t2', 'NODE\t0\t0\t17'),
        ('terminal_range', 'TERMINAL\t3\t-2000000000', 'TERMINAL\t3\t-40000000001'),
        ('negative_zero', 'TERMINAL\t3\t-2000000000', 'TERMINAL\t3\t-0'),
        ('law_size', 'ACTION\t0\t0\t0\t2', 'ACTION\t0\t0\t0\t129'),
        ('atom_cap', 'GRAPH\t3\t6\t6\t16', 'GRAPH\t3\t6\t6\t16385'),
        ('action_cap', 'GRAPH\t3\t6\t6\t16', 'GRAPH\t3\t6\t4097\t16'),
        ('version', 'HEPTA_STOCHASTIC_FINITE_NDU_V1', 'HEPTA_FINITE_NDU_DAG_V1')]
    result = []
    for name, old, new in changes:
        need(old in text and old != new, 'declared mutation '+name)
        result.append((name, text.replace(old, new).encode()))
    zero = text.replace('OUTCOME\t0\t0\t0\t1\t1', 'OUTCOME\t0\t0\t0\t0\t1')
    zero = zero.replace('OUTCOME\t0\t0\t1\t2\t2', 'OUTCOME\t0\t0\t1\t0\t2')
    result.append(('zero_total', zero.encode()))
    illegal = encode(next(c for c in valid if c['name'] == 'law_zero'))[0]
    changed = illegal.replace(b'OUTCOME\t0\t0\t2\t0\t2', b'OUTCOME\t0\t0\t2\t0\t0')
    need(changed != illegal, 'zero probability illegal state mutation')
    result.append(('zero_illegal_state', changed))
    fee = copy.deepcopy(valid[0]); fee['profile'][5] = math.nextafter(0.25, 0.0)
    fee['actions'][0][0] = (2_500_000_000, fee['actions'][0][0][1])
    result.append(('exact_fee_admission', encode(fee)[0]))
    need(len({raw for _, raw in result}) == 22, 'distinct malformed inputs')
    return result


def collect(binary, output, name, raw):
    directory = output/name; directory.mkdir(); (directory/'INPUT.tsv').write_bytes(raw)
    started = time.perf_counter(); timeout = False
    try:
        p = subprocess.run([str(binary)], input=raw, capture_output=True, timeout=45, check=False)
        stdout, stderr, code = p.stdout, p.stderr, p.returncode
    except subprocess.TimeoutExpired as error:
        stdout, stderr, code, timeout = error.stdout or b'', error.stderr or b'', None, True
    (directory/'STDOUT.tsv').write_bytes(stdout); (directory/'STDERR.log').write_bytes(stderr)
    receipt = dict(name=name, returncode=code, timed_out=timeout, elapsed_seconds=time.perf_counter()-started,
        files={file: identity(directory/file) for file in ('INPUT.tsv', 'STDOUT.tsv', 'STDERR.log')})
    write(directory/'RUN.json', receipt)
    with (output/'NATIVE.partial.jsonl').open('a') as stream:
        stream.write(json.dumps(receipt, sort_keys=True)+'\n')
    return receipt


def run(binary, output):
    getcontext().prec = 100
    limits = resource.getrlimit(resource.RLIMIT_AS)
    need(len(os.sched_getaffinity(0)) == 1 and 0 < limits[0] <= limits[1] <= 536_870_912, 'actual resource limits')
    names = ('qualify_stochastic.py', 'stochastic_reference.py', 'stochastic_codec.py')
    before = identity(binary); sources = {n: identity(Path(__file__).with_name(n)) for n in names}
    write(output/'RESOURCE_LIMITS.json', dict(affinity=sorted(os.sched_getaffinity(0)), rlimit_as=limits))
    valid = cases(); bad = malformed(valid)
    need(len(valid) == 26 and len(bad) == 22, 'fixed qualification count')
    native = [collect(binary, output, c['name'], encode(c)[0]) for c in valid]
    rejected = [collect(binary, output, 'reject_'+name, raw) for name, raw in bad]
    write(output/'NATIVE_SEAL.json', dict(binary=before, sources=sources, valid=native, malformed=rejected,
                                        independent_references_opened=False))
    comparisons, parsed, references = [], {}, {}
    exact_count = decimal_count = 0
    for case, receipt in zip(valid, native):
        name = case['name']; directory = output/name
        need(receipt['returncode'] == 0 and not receipt['timed_out'], 'valid native completion '+name)
        states, actions, selected, gap, work = parse((directory/'STDOUT.tsv').read_bytes(), case,
            encode(case)[1], receipt['files']['INPUT.tsv']['sha256'])
        optimal, policy, action_values, detail = reference(case, selected)
        write(directory/'REFERENCES.json', detail)
        exact = case['profile'][2] == case['profile'][3] == 0.0
        convert = Fraction.from_float if exact else Decimal.from_float
        allowance = Fraction(0) if exact else Decimal('1e-75')
        def contains(bounds, value):
            need(convert(bounds[0])-allowance <= value <= convert(bounds[1])+allowance, 'independent value enclosure '+name)
        for state, row in enumerate(states):
            contains(row[:2], optimal[state]); contains(row[2:], policy[state])
            for bounds, value in zip(actions[state], action_values[state]):
                contains(bounds, value)
        loss = optimal[0]-policy[0]
        need(-allowance <= loss <= convert(gap)+allowance, 'selected complete-policy loss '+name)
        item = dict(name=name, enclosures_passed=True, precision_passed=gap <= 1e-8, work=work,
            root_gap_upper=gap, true_root_gap=str(loss), policy_count=detail['policy_count'],
            arithmetic=detail['arithmetic'], maximum_width=max(row[k+1]-row[k] for row in states for k in (0, 2)))
        comparisons.append(item); parsed[name] = (actions, selected); references[name] = detail
        exact_count += detail['policy_count'] if exact else 0
        decimal_count += 0 if exact else detail['policy_count']
        with (output/'COMPARISONS.partial.jsonl').open('a') as stream:
            stream.write(json.dumps(item, sort_keys=True)+'\n')
    strict_reversal = True
    for beta, winner in ((0, 1), (1, 0)):
        actions, choices = parsed[f'risk_reversal_b{beta}']
        strict_reversal &= choices[0] == winner and actions[0][winner][0] > actions[0][1-winner][1]
        need(any(Decimal(b['variance']) == Decimal('0.9604') for b in references[f'risk_reversal_b{beta}']['backups']),
             'actual independent nonzero variance')
    joint = parsed['joint_correlation_b1'][0][0]
    joint_order = joint[2][0] > joint[1][1] and joint[1][0] > joint[0][1]
    need(all(Fraction(b['root']) == Fraction(-1, 2) for b in references['joint_correlation_b0']['backups']),
         'zero beta joint-law true tie')
    for name in ('scaled', 'split', 'reversed', 'zero'):
        a = references['law_'+name]['optimal']; b = references['nonlinear_0_b1']['optimal']
        need(all(abs(Decimal(x)-Decimal(y)) <= Decimal('1e-75') for x, y in zip(a, b)), 'equivalent count law')
    budget = next(c for c in valid if c['name'] == 'budget_feedback')
    need(all(0 <= budget['budget'][target] <= budget['budget'][state]
             for state, actions in enumerate(budget['actions']) for _, law in actions for _, target in law), 'declared budget feasibility')
    for receipt in rejected:
        need(receipt['returncode'] not in (None, 0) and not receipt['timed_out']
             and receipt['files']['STDOUT.tsv']['bytes'] == 0, 'malformed rejection '+receipt['name'])
    for receipt in native+rejected:
        need(all(identity(output/receipt['name']/name) == expected for name, expected in receipt['files'].items()), 'native originals changed')
    need(before == identity(binary) and all(identity(Path(__file__).with_name(n)) == expected for n, expected in sources.items()), 'source/binary identity')
    need((exact_count, decimal_count) == (36, 139), 'fixed exhaustive policy counts')
    return dict(passed=strict_reversal and joint_order and all(c['precision_passed'] for c in comparisons),
        valid_cases=26, malformed_cases=22, exact_policy_evaluations=exact_count, decimal_policy_evaluations=decimal_count,
        strict_risk_choice_reversal_passed=strict_reversal, joint_correlation_order_passed=joint_order,
        comparisons=comparisons, binary=before, training_steps=0, natural_model_calls=0,
        model_or_statistical_error_bound_included=False, authority='DENY_ALL')


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--binary', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); output = Path(args.output); output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    try:
        result = run(Path(args.binary).resolve(), output)
    except Exception as error:
        result = dict(passed=False, error_type=type(error).__name__, error=str(error), traceback=traceback.format_exc())
    result['elapsed_seconds'] = time.perf_counter()-started
    write(output/'QUALIFICATION.json', result)
    print(json.dumps({k: v for k, v in result.items() if k != 'comparisons'}, sort_keys=True))
    raise SystemExit(0 if result['passed'] else 1)


if __name__ == '__main__':
    main()
