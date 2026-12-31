"""Streaming calendar normalizer and independent exact replay. Python standard library."""
import argparse
from collections import defaultdict
import csv
from datetime import date, timedelta
from fractions import Fraction as F
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
W = '0845078a290b48e3149ab8639966824110a251db4e06fc144c06ebb534af23be'
G = 'c3d18f552d83382cd4b6b21127adbbfe38e7f8618ddc979fb5404f2df07d0a75'
BASIC = ['fixed', 'abstain', 'count', 'last', 'flip', 'positive', 'negative', 'adaptive']
CONTROLS = ['metadata', 'wrong_metadata']
MIXED = BASIC+CONTROLS+['year_cache']
RANDOM = BASIC+CONTROLS+['known_h']
UNIT = 10**9


def check(ok, message):
    if not ok:
        raise ValueError(message)


def parsed(text):
    match = re.fullmatch(r'([0-9]{2})/([0-9]{2})/([0-9]{4})', text)
    if not match:
        return {}
    x, y, year = map(int, match.groups())
    values = {}
    for sign, day, month in ((1, x, y), (-1, y, x)):
        try:
            values[sign] = date(year, month, day).isoformat()
        except ValueError:
            pass
    return values


def category(row):
    if not row:
        return 'invalid'
    if len(row) == 1:
        return 'unique'
    return 'same' if row[1] == row[-1] else 'conflict'


def update_state(state, age, evidence):
    d, g, previous = state
    if previous and age % 2:
        g = min(3, max(-3, g+previous*evidence))
    return min(3, max(-3, d+evidence)), g, evidence


def choices(state, age):
    d, g, last = state
    flip = -last if age % 2 else last
    count = 1 if d >= 2 else -1 if d <= -2 else 0
    adaptive = 0
    if age == 2:
        adaptive = last
    elif age == 1 and abs(g) >= 2:
        adaptive = last if g > 0 else -last
    return [1, 0, count, last, flip, last if age <= 2 else 0, flip if age <= 2 else 0, adaptive]


class Normalizer:
    """Causal parse. Supply YYYY-MM-DD output or None for every source row."""
    def __init__(self, method='adaptive'):
        check(method in BASIC+['year_cache'], 'method requires hidden information')
        self.method, self.state, self.age, self.cache = method, (0, 0, 0), 0, {}

    def step(self, text):
        row = parsed(text)
        status = category(row)
        self.age += 1
        if status == 'unique':
            side = next(iter(row))
            self.state = update_state(self.state, self.age, side)
            if self.method == 'year_cache':
                self.cache[text[-4:]] = side
            self.age = 0
            return row[side]
        if status == 'conflict':
            if self.method == 'year_cache':
                side = self.cache.get(text[-4:], 0)
            else:
                side = choices(self.state, self.age)[BASIC.index(self.method)]
            return row.get(side)
        return row.get(1)


def encode(iso, side):
    year, m, d = iso.split('-')
    return f'{d}/{m}/{year}' if side == 1 else f'{m}/{d}/{year}'


def counts():
    return dict(unique=0, same=0, conflict=0, invalid=0)


def calendar_check():
    total = counts()
    t, stop = date(2000, 1, 1), date(2400, 1, 1)
    while t < stop:
        value = t.isoformat()
        for side in (1, -1):
            row = parsed(encode(value, side))
            check(row[side] == value, 'canonical date')
        total[category(row)] += 1
        t += timedelta(days=1)
    for bad in ('29/02/1900', '31/04/2020', '2014-02-01', '1/2/2014', '01/01/0000', '01/01/2020\n'):
        check(not parsed(bad), 'invalid grammar or date')
    check(parsed('29/02/2000') == {1: '2000-02-29'}, 'leap year')
    check(category(parsed('05/05/2020')) == 'same', 'diagonal')
    check(category(parsed('01/02/2014')) == 'conflict', 'two interpretations')
    num = sum(total.values())
    rate, conflict = F(total['unique'], num), F(total['conflict'], num)
    laws = {}
    for h in (0, 1, 4, 7, 8):
        alpha = abs(1-F(h, 4))
        forced = conflict*(1-rate*alpha/(1-(1-rate)*alpha))/2
        selective = F(0)
        if alpha != 1:
            k = 1
            while 2*alpha**k >= 1:
                selective += rate*(1-rate)**(k-1)*(1-alpha**k)/2
                k += 1
            selective = conflict*(selective+(1-rate)**(k-1)/4)
        laws[str(h)] = {name: f'{v.numerator}/{v.denominator}'
                        for name, v in [('forced', forced), ('abstain', selective)]}
    return dict(counts=total, optimal=laws)


def summarize(names, totals, n, denominator):
    result = {}
    for method, (ok, wrong, reject) in zip(names, totals):
        check(ok+wrong+reject == denominator*n, 'coverage')
        cost = F(4*wrong+reject, 4*denominator)
        result[method] = [v*UNIT//denominator for v in (ok, wrong, reject)]
        result[method].extend([cost*UNIT//1, cost*UNIT//n])
    return result


def exact(rows, h):
    n = len(rows)
    states = {(sign, (0, 0, 0)): 1 for sign in (1, -1)}
    totals = [[0, 0, 0] for _ in RANDOM]
    types, age, denom = counts(), 0, 2
    for i, iso in enumerate(rows):
        if i:
            nxt = defaultdict(int)
            for (sign, st), weight in states.items():
                if h < 8:
                    nxt[(sign, st)] += (8-h)*weight
                if h:
                    nxt[(-sign, st)] += h*weight
            states = nxt
            denom *= 8
            for row in totals:
                for j in range(3):
                    row[j] *= 8
        check(sum(states.values()) == denom, 'hidden chain')
        age += 1
        forms = {side: parsed(encode(iso, side)) for side in (1, -1)}
        status = category(forms[1])
        check(status == category(forms[-1]) and status != 'invalid', 'date category')
        types[status] += 1
        if status == 'conflict':
            for (sign, st), weight in states.items():
                factor = F(4-h, 4)**age
                target = st[2]*(1 if factor > 0 else -1) if 2*abs(factor) >= 1 else 0
                options = choices(st, age)+[sign, -sign, target]
                for tally, choice in zip(totals, options):
                    out = forms[sign].get(choice)
                    tally[2 if out is None else int(out != iso)] += weight
        else:
            for tally in totals:
                tally[0] += denom
            if status == 'unique':
                nxt = defaultdict(int)
                for (sign, st), weight in states.items():
                    evidence = next(iter(forms[sign]))
                    nxt[(sign, update_state(st, age, evidence))] += weight
                states = nxt
                age = 0
    costs = [F(4*t[1]+t[2], 4*denom) for t in totals]
    return dict(rows=n, counts=types, metrics=summarize(RANDOM, totals, n, denom)), costs


def cross(source, side, mode):
    agents = {k: Normalizer(k) for k in BASIC+['year_cache']}
    totals = [[0, 0, 0] for _ in MIXED]
    counts_by_type, transcript = counts(), sha256()
    for i, (iso, origin) in enumerate(source, 1):
        if mode == 'mask':
            iso = '2000'+iso[4:]
        layout = side*origin
        text = encode(iso, layout)
        if mode == 'damage':
            if i % 29 == 0:
                text = '31/02/'+iso[:4]
            if i % 31 == 0:
                text = iso
        row = parsed(text)
        flag = category(row)
        counts_by_type[flag] += 1
        decisions = {k: agent.step(text) for k, agent in agents.items()}
        for name, hint in [('metadata', layout), ('wrong_metadata', -layout)]:
            decisions[name] = row.get(hint) if flag == 'conflict' else next(iter(row.values()), None)
        for key, tally in zip(MIXED, totals):
            answer = decisions[key]
            tally[2 if answer is None else int(answer != iso)] += 1
        transcript.update((','.join(decisions[k] or '-' for k in MIXED)+'\n').encode())
    return dict(rows=len(source), counts=counts_by_type,
                metrics=summarize(MIXED, totals, len(source), 1),
                normalized_sha256=transcript.hexdigest())


def read_inputs(root):
    def checked(name, expected):
        raw = (root/name).read_bytes()
        check(sha256(raw).hexdigest() == expected, 'source digest '+name)
        return raw.decode('utf-8')
    weather = [r['date'] for r in csv.DictReader(StringIO(checked('seattle-weather.csv', W)))]
    fixtures = [r['date'] for r in json.loads(checked('en.1.json', G))['matches']]
    return weather, fixtures


def replay(root):
    weather, fixtures = read_inputs(root)
    experiments, scores, history = {}, [[] for _ in BASIC], {}
    for key, rows in [('weather', weather), ('fixtures', fixtures)]:
        experiments[key] = {}
        for h in (0, 1, 4, 7, 8):
            result, costs = exact(rows, h)
            experiments[key][str(h)] = result
            for values, v in zip(scores, costs):
                values.append(v)
    strict = {name: [other for other, b in zip(BASIC, scores) if all(x < y for x, y in zip(a, b))]
              for name, a in zip(BASIC, scores)}
    w, f = [(t, 1) for t in weather], [(t, -1) for t in fixtures]
    pairs = [z for duo in zip(w, f) for z in duo]
    weave = pairs+w[len(f):]+f[len(w):]
    for layout, rows in [('WF', w+f), ('FW', f+w), ('weave', weave)]:
        for side in (1, -1):
            for mode in ('raw', 'mask', 'damage'):
                history[f'{layout}/{side}/{mode}'] = cross(rows, side, mode)
    return dict(schema='hepta.route.dates.v1', protocol='d61825f3bafdb645764b203ee67fbcac854c5d76',
                weather_sha256=W, fixtures_sha256=G,
                unit='counts and losses multiplied by 1e9, rounded down',
                calendar=calendar_check(), experiments=experiments, strict=strict, historical=history)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, default=HERE)
    cli.add_argument('--check', type=Path)
    cli.add_argument('--normalize', choices=BASIC+['year_cache'], help='read one raw date per stdin line')
    args = cli.parse_args()
    if args.normalize:
        agent = Normalizer(args.normalize)
        for text in sys.stdin:
            print(agent.step(text.rstrip('\r\n')) or '-')
    else:
        result = replay(args.root)
        if args.check:
            reference = json.loads(args.check.read_bytes())
            for section, observed in result.items():
                check(observed == reference[section], 'difference in '+section)
            check(result == reference, 'schema')
        print(json.dumps(result, separators=(',', ':')))
