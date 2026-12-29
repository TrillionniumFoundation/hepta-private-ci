"""Pair true-prefix losses before looking at control separation."""
import json
import sys
import math
import hashlib
from pathlib import Path

NATIVE = Path('research/hcsn_byte_role_native_20261229')
NATIVE_PIN = '10c5daedf80a9a7c2464f4cf9d6a179ec5d6aadffcf05d232972207dbca6fdee'
PLAN = Path('research/hcsn_strong_anchor_20261229/PRE_RUN.json')
PLAN_PIN = '8242e8bbdfe25dc0b685cf8a152519563df120035f420c1b6b4951a4ff216e4d'
TOL = 1e-10
LAGS = ('0', '32', '128', '256')
ARMS = 'ABCDXFUG'
RULES = 'FUG'
BASES = 'BDX'
PAIRS = ['D:A', 'D:B', 'D:X', 'D:W']+[x+':'+y for x in RULES for y in BASES]


def digest(b):
    return hashlib.sha256(b).hexdigest()


def mean(v):
    return math.fsum(v)/len(v)


def average(rows):
    return {arm: [mean(col) for col in zip(*(r[arm] for r in rows), strict=True)]
            for arm in rows[0]}


def stat(values):
    return dict(mean=mean(values), worst=min(values), positive=sum(x > TOL for x in values),
                negative=sum(x < -TOL for x in values),
                without_best=(math.fsum(values)-max(values))/(len(values)-1))


def gaps(rows, arm):
    return {name: stat([r[arm][p]-r[arm][0] for r in rows])
            for name, p in [('shifted', 1), ('absent', 2)]}


def pair(rows, id):
    arm, ref = id.split(':')
    triples = [[r[ref][j]-r[arm][j] for j in range(3)] for r in rows]
    changes = [a-b for a,b,_ in triples]
    for r,v in zip(rows, changes, strict=True):
        assert abs(v-((r[arm][1]-r[arm][0])-(r[ref][1]-r[ref][0]))) < TOL
    return dict(true=stat([a for a,_,_ in triples]),
                shifted=mean([b for _,b,_ in triples]), absent=mean([c for _,_,c in triples]),
                gap_change=mean(changes),
                gap_rises_without_true_gain=sum(a <= TOL and a-b > TOL for a,b,_ in triples))


def block(native, stream, lag_idx):
    by_window = {}
    by_file = {}
    scripts = {}
    lag = LAGS[lag_idx]
    for i, (nat, obs) in enumerate(zip(native, stream, strict=True)):
        lang, group = nat['language'], nat['group']
        assert lang == obs['language'] and group == obs['group']
        assert len(obs['rows']) == len(nat['q52_windows']) == 192
        part = []
        for j in range(16):
            z = 48*lag_idx+3*j
            cols = [nat['q52_windows'][z+k]+obs['rows'][z+k] for k in range(3)]
            assert all(len(v) == 8 and all(0 <= a < 100 for a in v) for v in cols)
            row = {a:list(col) for a,col in zip(ARMS, zip(*cols, strict=True), strict=True)}
            for t in range(3):
                # Independent closed form, evaluated using the original native D.
                for arm, src, opt, k in [('F','X','D',t), ('U','D','D',2)]:
                    x, y = row[src][t], row[opt][k]
                    lo = min(x, y)
                    val = lo - math.log((15*math.exp(64*(lo-x))+math.exp(64*(lo-y)))/16)/64
                    assert abs(row[arm][t]-val) < TOL
                    assert 64*(row[arm][t]-x) <= math.log(16/15)+TOL
                assert min(abs(row['G'][t]-row['D'][k]) for k in [t, 2]) < TOL
            by_window[(i,j)] = row
            part.append(row)
        doc = average(part)
        for arm, idx in zip('ABCDX', [20,21,22,18,16], strict=True):
            for t in range(3):
                assert abs(doc[arm][t]-nat['means'][lag][t][idx]) < TOL
        doc['W'] = [v[1] for v in nat['means'][lag]]
        by_file[lang] = doc
        scripts.setdefault(group, []).append(doc)
    by_script = {name:average(docs) for name,docs in scripts.items()}
    assert (len(by_window),len(by_file),len(by_script)) == (768,48,10)
    summaries = {}
    for name, rows in [('file',by_file), ('script',by_script)]:
        allrows = list(rows.values())
        summaries[name] = dict(average=average(allrows), gap={a:gaps(allrows,a) for a in ARMS+'W'},
                               pairs={p:pair(allrows,p) for p in PAIRS})
    summaries['window'] = {p:pair(list(by_window.values()), p) for p in PAIRS if p != 'D:W'}
    failures = {r:[] for r in RULES}
    for rule in RULES:
        for base in BASES:
            key = rule+':'+base
            if summaries['window'][key]['true']['negative']:
                failures[rule].append('window/'+base)
            for name in ['file','script']:
                x = summaries[name]['pairs'][key]['true']
                if x['negative'] or x['mean'] <= TOL:
                    failures[rule].append(name+'/'+base)
        for name, n in [('file',48),('script',10)]:
            for p,x in summaries[name]['gap'][rule].items():
                if x['positive'] <= n//2 or x['mean'] <= TOL or (name=='script' and x['without_best']<=TOL):
                    failures[rule].append(name+'/'+p)
    return dict(loss_by_script=by_script, loss_by_file=by_file, **summaries, failures=failures)


def evaluate(rows):
    assert digest(PLAN.read_bytes()) == PLAN_PIN
    manifest = (NATIVE/'SHA256SUMS').read_bytes()
    assert digest(manifest) == NATIVE_PIN
    pins = {k:h for h,k in (l.split('  ') for l in manifest.decode().splitlines())}
    data = []
    for i in range(48):
        p = NATIVE/f'{i:02}.json'
        b = p.read_bytes()
        assert digest(b) == pins[str(p)]
        data.append(json.loads(b))
    blocks = {lag:block(data, rows, i) for i,lag in enumerate(LAGS)}
    counter = {k:sum(r[k] for r in rows) for k in ('consumed','issued','mixtureUpdates')}
    counter.update({k:max(r[k] for r in rows) for k in ('worstClosedForm','worstNative')})
    counter['worstExcess'] = [max(r['worstExcess'][j] for r in rows) for j in range(2)]
    counter['gates'] = [sum(r['gates'][j] for r in rows) for j in range(3)]
    assert counter['issued'] == 48*16*3*320
    assert counter['consumed'] == counter['issued']+48*16*128
    assert counter['mixtureUpdates'] == 48*16*3*4*64*2
    assert max(counter['worstExcess']) <= math.log(16/15)+TOL
    assert max(counter['worstNative'], counter['worstClosedForm']) < TOL
    return dict(plan_sha256=PLAN_PIN, native_manifest=NATIVE_PIN, counters=counter,
                development_only=True, strict={r:all(not b['failures'][r] for b in blocks.values())
                                               for r in RULES}, by_lag=blocks)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('requires assertions')
    rows = [json.loads(line) for line in sys.stdin]
    print(json.dumps(evaluate(rows), sort_keys=True, separators=(',', ':'), allow_nan=False))
