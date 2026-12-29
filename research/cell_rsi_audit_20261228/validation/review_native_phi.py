"""Independent exact replay of saved primitive and renewal records; no native calls."""

import argparse
from fractions import Fraction as F
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / 'research/cell_rsi_audit_20261228/native_phi/qualification_1/qualification'
Q, S = 1 << 30, 1 << 24
EXP = 'hcsn_exp_neg_q24_bounds_q30'
PHI = 'hcsn_phi1_neg_q24_bounds_q30'
DIV = 'hcsn_exp_divdiff_q24_bounds_q30'
WIDTHS = {EXP: 191, PHI: 102, DIV: 294}


def raw(path):
    public = BASE.parents[1] / 'public'
    manifest = public / 'PUBLIC_MANIFEST.json'
    if manifest.exists():
        logical = path.relative_to(BASE.parents[1]).as_posix()
        records = json.loads(manifest.read_bytes())['files']
        record = next(x for x in records if x['logical_path'] == logical)
        parts = []
        for part in record['parts']:
            data = (public / part['path']).read_bytes()
            require(len(data) == part['bytes'] and
                    hashlib.sha256(data).hexdigest() == part['sha256'], 'public piece identity')
            parts.append(data)
        data = b''.join(parts)
        if record['encoding'] == 'gzip':
            data = gzip.decompress(data)
        else:
            require(record['encoding'] == 'identity', 'public encoding')
        require(not record['redactions'] and record['public'] == record['original'],
                'scientific replay requires original unredacted bytes')
        require(len(data) == record['original']['bytes'] and
                hashlib.sha256(data).hexdigest() == record['original']['sha256'], 'public original identity')
        return data
    if path.exists():
        return path.read_bytes()
    return gzip.decompress(path.with_name(path.name + '.gz').read_bytes())


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    report = {'schema': 'hepta.cell-rsi.independent-native-phi-replay.v1',
              'new_native_calls': 0, 'new_training_steps': 0, 'passed': False}
    inputs = {name: raw(BASE / name) for name in [
        'NATIVE_RETURNS.jsonl', 'renewal/NATIVE_RETURNS.jsonl',
        'renewal/TRAJECTORIES.json', 'QUALIFICATION.json']}
    report['input_sha256'] = {k: hashlib.sha256(v).hexdigest() for k, v in inputs.items()}
    try:
        require(2*F(113, 88)+F(128, 2835) < 3, 'initial phi interval width')
        ew, pw = 2, 2
        for _ in range(6):
            pw = pw + (ew+1)//2 + 1
            ew = 2*ew+1
        require((ew, pw, ew+pw+1) == (191, 102, 294), 'six-step width recurrence')
        epsilon = F(319+32, Q)+F(1049+3089, 8*Q)
        require(epsilon == F(3473, 4*Q), 'row perturbation bound')
        uniform = epsilon/(1-F(122,125))
        require(uniform == F(434125,12*Q) < F(337,10_000_000), 'uniform horizon bound')
        require(F(323,332) < F(122,125) and F(40,41) < F(122,125), 'contraction')

        requests, returns = {}, {}
        events = list(map(json.loads, inputs['NATIVE_RETURNS.jsonl'].splitlines()))
        require(events[-1]['kind'] == 'terminal' and events[-1]['status'] == 'passed',
                'single successful final publication')
        for row in events[:-1]:
            table = requests if row['kind'] == 'request' else returns
            require(row['kind'] in ('request','returned') and row['sequence'] not in table,
                    'unknown or duplicated primitive event')
            table[row['sequence']] = row
        require(set(requests) == set(returns) == set(range(len(requests))), 'primitive pairing')
        observed = {k: 0 for k in WIDTHS}
        for sequence, request in requests.items():
            value = returns[sequence]['raw_u64']
            require(type(value) is int and 0 <= value < 1 << 64, 'return word')
            lo, hi = value >> 32, value & ((1 << 32)-1)
            fn = request['function']
            require(0 <= lo <= hi <= Q and hi-lo <= WIDTHS[fn], 'packed enclosure width')
            observed[fn] = max(observed[fn], hi-lo)
        qualified = json.loads(inputs['QUALIFICATION.json'])
        require(events[-1]['returned_exports'] == qualified['returned_exports'], 'terminal return counts')
        require(qualified['journal']['sha256'] == report['input_sha256']['NATIVE_RETURNS.jsonl'],
                'journal identity')
        require(sum(qualified['returned_exports'].values()) == len(requests), 'reported return count')

        r_requests, r_returns = {}, {}
        for row in map(json.loads, inputs['renewal/NATIVE_RETURNS.jsonl'].splitlines()):
            if row['kind'] in ('request', 'returned'):
                data = row['data']
                table = r_requests if row['kind'] == 'request' else r_returns
                require(data['call_sequence'] not in table, 'duplicate renewal call')
                table[data['call_sequence']] = data
        rows = json.loads(inputs['renewal/TRAJECTORIES.json'])
        require(len(rows) == 192 and len(r_requests) == len(r_returns) == 2*len(rows), 'bridge scope')
        require(set(r_requests) == set(r_returns) == set(range(1,2*len(rows)+1)), 'renewal pairing')
        cursor = len(requests)-3*len(rows)
        bounds, states = {}, {}
        for index, row in enumerate(rows):
            c,p,h,d = map(F,row['inputs'])
            require(all(0 <= x <= 1 for x in (c,p,h)) and F(1,20) <= d <= 1, 'bridge domain')
            lam, beta = F(1,2)+h, F(3,4)
            eq = F(1,2)/lam
            steady = (3*c+9*p+4*eq*h)/16
            pairs = []
            for fn, values in [(EXP,(beta*d,)),(EXP,(lam*d,)),(DIV,(beta*d,lam*d))]:
                words = [int(v*S+F(1,2)) for v in values]
                request = requests[cursor]
                require(request['function'] == fn and request['words'] == words, 'bridge primitive inputs')
                packed = returns[cursor]['raw_u64']; cursor += 1
                shift = max(abs(v-F(w,S)) for v,w in zip(values,words))
                pairs.append((max(F(0),F(packed>>32,Q)-shift),
                              min(F(1),F(packed & ((1<<32)-1),Q)+shift)))
            eb,ea,difference = pairs
            coupling = tuple(v*beta*h*d/4 for v in difference)
            rb = (max(F(0),(1-eb[1])*steady-coupling[1]*eq),
                  min(F(1),(1-eb[0])*steady-coupling[0]*eq))
            ra = ((1-ea[1])*eq,(1-ea[0])*eq)
            intervals = [eb,coupling,rb,ea,ra]
            require(intervals == [tuple(map(F,v)) for v in row['intervals']], 'exact coefficient intervals')
            coefficients = [int(lo*S) for lo,_ in intervals]
            require(coefficients == row['coefficients'], 'conservative floor')
            db,g,bias,da,abias = coefficients
            require(db+g+bias <= S and da+abias <= S and
                    F(db+g,S) <= F(122,125) and F(da,S) <= F(122,125), 'native invariants')
            scenario = row['scenario']
            require(row['step'] == index%64, 'trajectory step')
            before = states.get(scenario, [S//3,2*S//3])
            require(before == row['before'], 'native state was carried')
            arguments = [[before[0],before[1],db,g,bias],[before[1],da,abias]]
            expected = [(db*before[0]+g*before[1]+bias*S+S//2)//S,
                        (da*before[1]+abias*S+S//2)//S]
            for j, fn in enumerate(['renewal_b_q24','renewal_a_q24']):
                call = 2*index+j+1
                require(r_requests[call]['arguments'] == arguments[j] and
                        r_requests[call]['function'] == fn and
                        r_requests[call]['location'] == {'scenario':scenario,'step':row['step']},
                        'actual renewal arguments')
                require(r_returns[call]['raw_return'] == expected[j], 'actual renewal return')
            require(expected == row['after'], 'reported native state')
            states[scenario] = expected
            deficits = [hi-F(w,S) for (_,hi),w in zip(intervals,coefficients)]
            local = max(sum(deficits[:3]),sum(deficits[3:]))+F(1,2*S)
            require(local <= epsilon, 'uniform local bound')
            bound = F(122,125)*bounds.get(scenario,F(0))+local
            require(bound == F(row['bound']) and bound <= uniform, 'exact error recurrence')
            bounds[scenario] = bound
        require(cursor == len(requests), 'entire bridge primitive tail accounted for')
        report.update(passed=True, primitive_returns=len(requests), renewal_returns=len(r_returns),
                      state_transitions=len(rows), observed_widths=observed,
                      derived_widths=WIDTHS, exact_local_error_bound=str(epsilon),
                      exact_infinite_horizon_bound=str(uniform),
                      scope='Saved-byte replay and exact rational bound review; no independent compiler refinement claim.')
    except Exception as error:
        report['error'] = repr(error)
    report['reviewer_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    with args.out.open('x') as output:
        json.dump(report, output, indent=2, sort_keys=True); output.write('\n')
    print(json.dumps(report, indent=2, sort_keys=True))
    raise SystemExit(0 if report['passed'] else 1)


if __name__ == '__main__':
    main()
