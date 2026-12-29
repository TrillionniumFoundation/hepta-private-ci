"""Independently replay saved five-word cell calls and exact numerical bounds.

No implementation modules, native libraries, model weights or remote resources
are imported. This checks saved execution evidence; it does not prove an x86
compiler refinement theorem or produce new native execution observations.
"""

import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from math import factorial
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / 'research/cell_rsi_audit_20261228/native_cell_step'
S, Q = 2**24, 2**30
NAMES = ('db', 'g', 'rb', 'da', 'ra')
WIDTHS = dict(db=255, da=255, equilibrium=1, hit_duration=1,
              g=69, steady=2, rb=329, ra=257)


def require(condition, description):
    if not condition:
        raise ValueError(description)


def read_original(logical):
    manifest = BASE / 'public/PUBLIC_MANIFEST.json'
    if not manifest.exists():
        return (BASE / logical).read_bytes()
    item = next(x for x in json.loads(manifest.read_bytes())['files']
                if x['logical_path'] == logical)
    pieces = []
    for part in item['parts']:
        data = (BASE / 'public' / part['path']).read_bytes()
        require(len(data) == part['bytes'] and hashlib.sha256(data).hexdigest() == part['sha256'],
                'published part identity: ' + part['path'])
        pieces.append(data)
    data = b''.join(pieces)
    if item['encoding'] == 'gzip':
        data = gzip.decompress(data)
    else:
        require(item['encoding'] == 'identity', 'known part encoding')
    require(not item['redactions'] and item['public'] == item['original'],
            'original scientific bytes, not a redacted projection')
    require(len(data) == item['original']['bytes'] and
            hashlib.sha256(data).hexdigest() == item['original']['sha256'],
            'reconstructed original identity: ' + logical)
    return data


def ceil_ratio(n, d):
    return -((-n)//d)


def multiply(x, y, denominator=Q):
    return x[0]*y[0]//denominator, ceil_ratio(x[1]*y[1], denominator)


def polynomial_interval(word, degree, offset):
    pair = Q, Q
    for index in reversed(range(1, degree+1)):
        denominator = (index+offset)*Q
        pair = Q-ceil_ratio(word*pair[1], denominator), Q-word*pair[0]//denominator
    return pair


def exponential_phi(word):
    require(0 <= word <= 16*S, 'primitive represented domain')
    e = polynomial_interval(word, 7, 0)[0], polynomial_interval(word, 8, 0)[1]
    p = polynomial_interval(word, 7, 1)[0], polynomial_interval(word, 8, 1)[1]
    for _ in range(6):
        p = multiply(p, (Q+e[0], Q+e[1]), 2*Q)
        e = multiply(e, e)
    return e, p


def broaden(pair):
    return max(0, pair[0]-32), min(Q, pair[1]+32)


def integer_step(values):
    require(len(values) == 5 and all(type(x) is int and 0 <= x < 2**64 for x in values),
            'five unsigned ABI words')
    c, p, h, d, packed = values
    b, a = packed >> 32, packed % 2**32
    require(all(0 <= x <= S for x in (c, p, h, b, a)) and (S+19)//20 <= d <= S,
            'complete-step domain')
    args = (3*d+2)//4, ((S//2+h)*d+S//2)//S
    db, da = (broaden(exponential_phi(x)[0]) for x in args)
    dd = broaden(multiply(exponential_phi(min(args))[0],
                          exponential_phi(abs(args[0]-args[1]))[1]))
    equilibrium = Q*S//(S+2*h), ceil_ratio(Q*S, S+2*h)
    hd = h*d//(S//64), ceil_ratio(h*d, S//64)
    product = multiply(hd, dd)
    g = 3*product[0]//16, ceil_ratio(3*product[1], 16)
    eh = multiply(equilibrium, (64*h, 64*h))
    steady = (64*(3*c+9*p)+4*eh[0])//16, ceil_ratio(64*(3*c+9*p)+4*eh[1], 16)
    positive = multiply((Q-db[1], Q-db[0]), steady)
    negative = multiply(g, equilibrium)
    rb = max(0, positive[0]-negative[1]), max(0, positive[1]-negative[0])
    ra = multiply((Q-da[1], Q-da[0]), equilibrium)
    pairs = dict(db=db, da=da, g=g, rb=rb, ra=ra,
                 equilibrium=equilibrium, hit_duration=hd, steady=steady)
    for name, (lower, upper) in pairs.items():
        require(0 <= lower <= upper <= Q and upper-lower <= WIDTHS[name], 'interval: ' + name)
    coefficients = [pairs[name][0]//64 for name in NAMES]
    wdb, wg, wrb, wda, wra = coefficients
    require(wdb+wg+wrb <= S and wda+wra <= S, 'positive invariant square')
    require(wdb+wg <= S*122//125 and wda <= S*122//125, 'uniform contraction')
    output = [(wdb*b+wg*a+wrb*S+S//2)//S, (wda*a+wra*S+S//2)//S]
    deficits = [pairs[name][1]-64*word for name, word in zip(NAMES, coefficients)]
    epsilon = max(sum(deficits[:3]), sum(deficits[3:]))+32
    require(epsilon <= 877 and all(0 <= x <= S for x in output), 'local error and bounded state')
    return dict(argument_words=list(args), coefficients=coefficients,
                intervals={name: list(pair) for name, pair in pairs.items()},
                state=output, packed=output[0]*2**32+output[1], epsilon_words=epsilon)


def taylor_pair(x, offset=0):
    """Odd/even Taylor enclosure via integral remainder, using exact rationals."""
    even = sum(((-x)**k/F(factorial(k+offset)) for k in range(81)), F(0))
    odd = even + (-x)**81/F(factorial(81+offset))
    return odd, even


def rational_coefficients(controls):
    c, p, h, t = (F(x, S) for x in controls)
    first, second = F(3, 4)*t, (F(1, 2)+h)*t
    db, da = taylor_pair(first), taylor_pair(second)
    e = 1/(1+2*h)
    exponential, phi = taylor_pair(min(first, second)), taylor_pair(abs(first-second), 1)
    dd = exponential[0]*phi[0], exponential[1]*phi[1]
    g = tuple(F(3, 16)*h*t*x for x in dd)
    steady = (3*c+9*p+4*e*h)/16
    rb = (1-db[1])*steady-g[1]*e, (1-db[0])*steady-g[0]*e
    ra = (1-da[1])*e, (1-da[0])*e
    return dict(db=db, da=da, g=g, rb=(max(F(0), rb[0]), rb[1]), ra=ra)


def prior_replay(data, rows, primitives, renewal):
    require(primitives[-1]['kind'] == 'terminal' and primitives[-1]['status'] == 'passed',
            'prior primitive terminal')
    requests, returns, r_requests, r_returns = {}, {}, {}, {}
    for event in primitives[:-1]:
        require(event['kind'] in ('request', 'returned'), 'prior primitive event')
        table = requests if event['kind'] == 'request' else returns
        require(event['sequence'] not in table, 'unique prior primitive call')
        table[event['sequence']] = event
    for event in renewal:
        if event['kind'] in ('request', 'returned'):
            table = r_requests if event['kind'] == 'request' else r_returns
            item = event['data']
            require(item['call_sequence'] not in table, 'unique prior state call')
            table[item['call_sequence']] = item
    require(set(requests) == set(returns) == set(range(3*len(rows))), 'all prior primitive calls')
    require(set(r_requests) == set(r_returns) == set(range(1, 2*len(rows)+1)), 'all prior state calls')
    carried = {t['name']: t['initial_state'] for t in data['trajectories']}
    bounds = {}
    for index, row in enumerate(rows):
        c, p, h, t = (F(x,S) for x in row['control'])
        first, second = F(3,4)*t, (F(1,2)+h)*t
        target_args = [(first,), (second,), (first, second)]
        names = ['hcsn_exp_neg_q24_bounds_q30']*2+['hcsn_exp_divdiff_q24_bounds_q30']
        pairs = []
        for j, (fn, real) in enumerate(zip(names, target_args)):
            words = [int(x*S+F(1,2)) for x in real]
            sequence = 3*index+j
            require(requests[sequence]['function'] == fn and requests[sequence]['words'] == words,
                    'prior actual coefficient request')
            if j < 2:
                integer = exponential_phi(words[0])[0]
            else:
                integer = multiply(exponential_phi(min(words))[0],
                                   exponential_phi(abs(words[0]-words[1]))[1])
            require(returns[sequence]['raw_u64'] == integer[0]*2**32+integer[1],
                    'prior primitive matches independent specification')
            allowance = max(abs(x-F(w,S)) for x,w in zip(real,words))
            pairs.append((max(F(0),F(integer[0],Q)-allowance),
                          min(F(1),F(integer[1],Q)+allowance)))
        db, da, dd = pairs
        equilibrium = 1/(1+2*h)
        steady = (3*c+9*p+4*equilibrium*h)/16
        g = tuple(F(3,16)*h*t*v for v in dd)
        rb = (max(F(0),(1-db[1])*steady-g[1]*equilibrium),
              min(F(1),(1-db[0])*steady-g[0]*equilibrium))
        ra = ((1-da[1])*equilibrium,(1-da[0])*equilibrium)
        intervals = [db, g, rb, da, ra]
        require(intervals == [tuple(map(F,pair)) for pair in row['intervals']], 'prior exact interval arithmetic')
        coeff = [int(pair[0]*S) for pair in intervals]
        require(coeff == row['coefficients'], 'prior conservative coefficient words')
        wdb, wg, wrb, wda, wra = coeff
        before = carried[row['name']]
        require(before == row['before'], 'prior feedback continuity')
        after = [(wdb*before[0]+wg*before[1]+wrb*S+S//2)//S,
                 (wda*before[1]+wra*S+S//2)//S]
        arguments = [[before[0], before[1], wdb, wg, wrb], [before[1], wda, wra]]
        for j, fn in enumerate(['renewal_b_q24', 'renewal_a_q24']):
            sequence = 2*index+j+1
            request = r_requests[sequence]
            require(request['function'] == fn and request['arguments'] == arguments[j] and
                    request['location'] == dict(name=row['name'], step=row['step']), 'prior actual state request')
            require(r_returns[sequence]['raw_return'] == after[j], 'prior actual state return')
        require(after == row['after'], 'prior saved state')
        carried[row['name']] = after
        deficits = [pair[1]-F(word,S) for pair, word in zip(intervals, coeff)]
        epsilon = max(sum(deficits[:3]), sum(deficits[3:]))+F(1,2*S)
        require(epsilon <= F(3473,4*Q), 'original bridge uniform local bound')
        bound = F(122,125)*bounds.get(row['name'],F(0))+epsilon
        require(bound == F(row['bound']) and bound <= F(434125,12*Q), 'prior independent error propagation')
        bounds[row['name']] = bound
    return len(returns), len(r_returns)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    report = dict(schema='hepta.cell-rsi.independent-native-cell-step-review.v1',
                  passed=False, new_native_calls=0, new_training_steps=0)
    originals = {}
    def get(name, lines=False):
        logical = 'qualification_1/qualification/'+name
        data = read_original(logical); originals[logical] = hashlib.sha256(data).hexdigest()
        return [json.loads(line) for line in data.splitlines()] if lines else json.loads(data)
    try:
        data = get('INPUTS.json'); rows = get('OBSERVATIONS.json')
        journal = get('NATIVE_RETURNS.jsonl', True); qualification = get('QUALIFICATION.json')
        invalid = get('INVALID.json'); prior = get('prior_bridge/TRAJECTORIES.json')
        require(journal[-1]['kind'] == 'terminal' and journal[-1]['status'] == 'passed', 'terminal result')
        requests, returns = {}, {}
        for event in journal[:-1]:
            require(event['kind'] in ('request', 'returned'), 'recognized journal event')
            table = requests if event['kind'] == 'request' else returns
            require(event['sequence'] not in table, 'unique native sequence')
            table[event['sequence']] = event
        expected_count = len(data['cases'])+sum(len(t['controls']) for t in data['trajectories'])
        require(set(requests) == set(returns) == set(range(expected_count)), 'complete ABI pairing')
        require(len(rows) == expected_count == 2983, 'grid and trajectory scope')
        require(qualification['journal']['sha256'] == originals['qualification_1/qualification/NATIVE_RETURNS.jsonl'],
                'reported journal digest')
        width_max = {name: 0 for name in WIDTHS}
        bounds, carried, expected_inputs = {}, {}, []
        for index, values in enumerate(data['cases']):
            expected_inputs.append((values, dict(kind='grid', index=index), None))
        for trajectory in data['trajectories']:
            name = trajectory['name']; require(name not in carried, 'unique trajectory')
            carried[name] = trajectory['initial_state']
            for index, values in enumerate(trajectory['controls']):
                expected_inputs.append((values, dict(kind='trajectory', name=name, step=index), name))
        local_max = 0
        for sequence, (supplied, location, name) in enumerate(expected_inputs):
            values = list(supplied)
            if name is not None:
                values.append(carried[name][0]*2**32+carried[name][1])
            row = rows[sequence]
            require(row['sequence'] == sequence and row['location'] == location and row['arguments'] == values,
                    'frozen controls and actual state feedback')
            require(requests[sequence]['arguments'] == values, 'actual ABI request')
            calculated = integer_step(values)
            require(calculated == row['specification'], 'independent integer specification')
            require(returns[sequence]['raw_u64'] == row['native_packed'] == calculated['packed'],
                    'recorded machine return equals independent integer result')
            local = F(calculated['epsilon_words'], Q); local_max = max(local_max, calculated['epsilon_words'])
            bound = (F(122,125)*bounds.get(name, F(0)) if name is not None else F(0))+local
            require(bound == F(row['bound']) and bound <= F(109625,3*Q), 'exact error propagation')
            require(F(row['error']) <= bound, 'saved high precision error within independently reconstructed bound')
            for key, (low, high) in calculated['intervals'].items():
                width_max[key] = max(width_max[key], high-low)
            if name is not None:
                bounds[name] = bound; carried[name] = calculated['state']
        for index in data['rational_case_indices']:
            row = rows[index]; pairs = rational_coefficients(row['arguments'][:4])
            for name, (low, high) in pairs.items():
                lower, upper = row['specification']['intervals'][name]
                require(F(lower,Q) <= low <= high <= F(upper,Q), 'exact rational inclusion: '+name)
        require(len(invalid) == len(data['invalid']) == 10, 'illegal input scope')
        for observed, values in zip(invalid, data['invalid']):
            require(observed['arguments'] == values and observed['ok'] and observed['returncode'] == -6,
                    'recorded native abort')
            try:
                integer_step(values)
            except ValueError:
                pass
            else:
                raise ValueError('illegal probe unexpectedly admitted by independent specification')
        new_rows = rows[len(data['cases']):]
        require(len(prior) == len(new_rows) == 384, 'prior comparison scope')
        maximum_difference = F(0)
        for old, new in zip(prior, new_rows):
            require((old['name'], old['step'], old['control']) ==
                    (new['location']['name'], new['location']['step'], new['arguments'][:4]), 'prior alignment')
            gap = max(F(abs(a-b),S) for a,b in zip(old['after'],new['specification']['state']))
            require(gap <= F(old['bound'])+F(new['bound']), 'prior and new path discrepancy')
            maximum_difference = max(maximum_difference, gap)
        require(maximum_difference == F(qualification['maximum_native_vs_prior_difference']) == F(3,S),
                'reported cross-path maximum')
        primitive_count, renewal_count = prior_replay(data, prior,
            get('prior_bridge/NATIVE_RETURNS.jsonl', True),
            get('prior_bridge/renewal/NATIVE_RETURNS.jsonl', True))
        require(width_max == qualification['specified_interval_max_widths'], 'all-record observed widths')
        require(319+133+393+32 == 877 and 319+321+32 == 672, 'row deficit sums')
        require(F(877,Q)/(1-F(122,125)) == F(109625,3*Q), 'uniform infinite horizon derivation')
        report.update(passed=True, native_returns=expected_count, grid_cases=len(data['cases']),
                      prior_primitive_returns=primitive_count, prior_renewal_returns=renewal_count,
                      total_recorded_native_returns=expected_count+primitive_count+renewal_count,
                      feedback_steps=len(new_rows), exact_rational_cases=len(data['rational_case_indices']),
                      illegal_native_probes=len(invalid), observed_interval_widths=width_max,
                      observed_local_epsilon_max_words=local_max,
                      uniform_local_error=str(F(877,Q)), uniform_infinite_horizon_error=str(F(109625,3*Q)),
                      maximum_native_vs_prior_difference=str(maximum_difference),
                      scope='Original saved-byte replay, exact integer arithmetic and 81/80 Taylor enclosures. '
                            'No new native execution, no independent all-input compiler refinement theorem.')
    except Exception as error:
        report['error'] = repr(error)
    report['input_sha256'] = originals
    report['reviewer_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with args.out.open('x') as stream:
        json.dump(report, stream, indent=2, sort_keys=True); stream.write('\n')
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
