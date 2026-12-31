"""CPU verification against frozen reference weights and pinned local data."""
import argparse
import json
from pathlib import Path
import subprocess
import numpy as np

from decode import Reader, Q, SENSORS, definite, possible, choose
from fixtures import E, real, synthetic, digest
from seed.sense import G, Digit
from confluence.reader import Readout

HERE = Path(__file__).resolve().parent
NAMES = ('point', 'box', 'shell')


def outcomes(labels, y):
    if y is None:
        return dict(accepted=int((labels >= 0).sum()), refused=int((labels < 0).sum()))
    return dict(correct=int((labels == y).sum()),
                wrong=int(((labels >= 0) & (labels != y)).sum()),
                refused=int((labels < 0).sum()))


def effects(old, new, y):
    def n(mask):
        return int(mask.sum())
    result = dict(changed=n(old != new),
                  lost=n((old >= 0) & (new < 0)),
                  newlyAccepted=n((old < 0) & (new >= 0)),
                  switched=n((old >= 0) & (new >= 0) & (new != old)))
    if y is not None:
        result.update(lostCorrect=n((old == y) & (new != y)),
                      gainedCorrect=n((old != y) & (new == y)))
    return result


def compare(old, pred, no, y, prove):
    if prove:
        assert not np.any((pred >= 0) & (pred != old))
        assert not np.any(no & (old >= 0))
    assert not np.any(no & (pred >= 0))
    return dict(**outcomes(pred, y), **effects(old, pred, y),
                certainRefusal=int(no.sum()) if prove else None,
                uncertain=int(((pred < 0) & ~no).sum()) if prove else None)


def original(sense, i, x):
    w, y = sense.rows[i]
    return np.stack([G.scores(x, w[:n], y[:n]) for n in (40, len(w))])


def checks(old, sensor):
    assert tuple(old.tau) == sensor.tau
    metrics = {}
    for i, name in enumerate(SENSORS):
        w, y = old.rows[i]
        c, radius, labels = sensor.keys[i]
        step = sensor.steps[i]
        assert np.array_equal(y, labels)
        assert (int(abs(w).max())+126)//127 == step
        assert np.all(abs(c-w) <= radius)
        assert np.array_equal(np.rint(w.astype('f8')/step)*step, c)
        sq = (w.astype('i8')**2).sum(1)
        assert sq.min() >= (Q-2)**2 and sq.max() <= (Q+2)**2
        metrics[name] = dict(count=len(w), step=step, threshold=old.tau[i],
                             peakCoordinateError=int(np.max(abs(w-c))),
                             maxSquaredNormDeviation=int(np.max(abs(sq-Q*Q))),
                             reconstructedSHA256=digest(c.astype('<i4').tobytes()))
    return metrics


def single(ref, values, y):
    output = {}
    for title, u, row in zip(('parent', 'augmented'), ref, values, strict=True):
        old = G.high(u)
        delta = row[0]-u
        report = dict(n=len(y), original=outcomes(old, y),
                      scoreCount=u.size, maxScoreError=int(np.max(abs(delta))),
                      maxPairGapError=int(np.max(np.ptp(delta, axis=1))),
                      maxTopGapError=int(np.max(abs(G.top_margin(row[0])-G.top_margin(u)))))
        assert np.all(row[1] <= row[3]) and np.all(row[2] >= row[4])
        assert np.all(row[3] <= u) and np.all(row[4] >= u)
        for name, low, high in zip(NAMES, (0, 1, 3), (0, 2, 4), strict=True):
            pred = choose(definite(row[low], row[high]))
            no = ~possible(row[low], row[high]).any(1)
            report[name] = compare(old, pred, no, y, name != 'point')
        output[title] = report
    return output


def refinement(sensor, i, x, y, u, row):
    # Extra ratios only evaluated on the initially uncertain augmented cases.
    pred = choose(definite(row[3], row[4]))
    no = ~possible(row[3], row[4]).any(1)
    idx = np.flatnonzero((pred < 0) & ~no)
    if len(idx):
        s = sensor.scores(i, x[idx], refine=True)[1]
        assert np.all(s[3] >= row[3,idx]) and np.all(s[4] <= row[4,idx])
        assert np.all(s[3] <= u[idx]) and np.all(u[idx] <= s[4])
        pred[idx] = choose(definite(s[3], s[4]))
        no[idx] = ~possible(s[3], s[4]).any(1)
    return dict(revisited=len(idx), **compare(G.high(u), pred, no, y, True))


def joint_report(sensor, raw, decoded, truth):
    p, q = [[v[j] for v in raw] for j in range(2)]
    orig = G.fuse(p, q, sensor.tau)
    old = orig['selective']
    z = sensor.fuse_scores(decoded)
    u, v = [[s[j, 0] for s in decoded] for j in range(2)]
    assert np.array_equal(G.fuse(u, v, sensor.tau)['selective'], z['point'])
    assert not np.any((z['box'] >= 0) & (z['box'] != z['shell']))
    stats = dict(n=len(old), parent=outcomes(orig['parent'], truth),
                 original=outcomes(old, truth))
    for name in NAMES:
        stats[name] = compare(old, z[name], z[name+'_no'], truth, name != 'point')
    return stats


def combined(sensor, raw, decoded, labels):
    # Balanced, synthetic recombinations of independently collected observations.
    # Two voice tokens per class, ten pen and ten optical samples each.
    pools = [np.stack([np.flatnonzero(y == d)[:count] for d in range(10)])
             for y, count in zip(labels, (10, 10, 2), strict=True)]
    goal, i, j, k = np.indices((10, 10, 10, 2)).reshape(4, -1)
    def trial(shifted=None):
        ids = [pool[(goal+1) % 10 if t == shifted else goal, idx]
               for t, (idx, pool) in enumerate(zip((i, j, k), pools, strict=True))]
        a = [r[:, ind] for r, ind in zip(raw, ids, strict=True)]
        b = [c[:, :, ind] for c, ind in zip(decoded, ids, strict=True)]
        return joint_report(sensor, a, b, goal if shifted is None else None)
    out = {'matched':trial()}
    out.update({'wrong_'+name:trial(t) for t, name in enumerate(SENSORS)})
    return out


def cycled(sensor, raw, decoded, labels):
    # Use all three old corpora. Group by class in file order, then cycle
    # through the two shorter streams. Pairing is a fixture, not a predictor.
    pools = [[np.flatnonzero(y == d) for d in range(10)] for y in labels]
    ids = [np.concatenate([ind[np.arange(len(pools[0][d])) % len(ind)]
                           for d, ind in enumerate(p)]) for p in pools]
    for y, ind in zip(labels, ids, strict=True):
        assert np.array_equal(np.unique(ind), np.arange(len(y)))
        assert np.array_equal(y[ind], labels[0][ids[0]])
    a = [r[:, ind] for r, ind in zip(raw, ids, strict=True)]
    b = [c[:, :, ind] for c, ind in zip(decoded, ids, strict=True)]
    return joint_report(sensor, a, b, labels[0][ids[0]])


def near_ties(sensor, old, seeds):
    # Deliberately move one Q24 field between two source exemplars.
    # Labels do not define a ground truth for these interpolated vectors.
    a, b = np.triu_indices(10, 1)
    grid = np.array([120, 124, 126, 127, 128, 129, 130, 132, 136])
    left, right = np.repeat(a, len(grid)), np.repeat(b, len(grid))
    fraction = np.tile(grid, len(a))[:, None]
    out = {}
    for i, mode in enumerate(SENSORS):
        values = seeds[i].astype('i8')
        part = ((256-fraction)*values[left] + fraction*values[right])//256
        base = original(old, i, part)[1]
        ref = G.high(base)
        row = sensor.scores(i, part)[1]
        approx = G.high(row[0])
        cert = choose(definite(row[3], row[4]))
        assert not np.any((cert >= 0) & (ref != cert))
        info = dict(n=len(ref), switched=int((ref != approx).sum()), refused=int((cert < 0).sum()))
        changes = np.flatnonzero(ref != approx)
        if len(changes):
            t = changes[0]
            info['first'] = dict(left=int(left[t]), right=int(right[t]), right256=int(fraction[t, 0]),
                                 old=int(ref[t]), point=int(approx[t]), guarded=int(cert[t]))
        out[mode] = info
    return out


def bridge(path, codes, sensor):
    # No truth labels enter the two readout classes.
    db = Readout.open(path)
    assert db.digest == sensor.digest
    observations = codes[:, [3, 8, 6, 7]].copy()
    def trigger(x):
        reads = [sensor.predict(x[:, i]) for i in range(4)]
        valid = all(v['status'] == 'hypothesis' for v in reads)
        stamp = dict(authority='DENY_ALL', external_actions=0, version=2, sequence=2)
        if not valid:
            return dict(**stamp, status='rejected', answer=None, note=None)
        a,b,c,d = [v['digit'] for v in reads]
        units, carry = db.digit('add', b, d)
        tens, high = db.digit('add', a, c, carry)
        amount = str(high)+str(tens)+str(units)
        assert (amount.lstrip('0') or '0') == db.run('add', str(10*a+b), str(10*c+d))
        answer = f'0.{a}{b}+0.{c}{d}={high}.{tens}{units}'
        note = '向整数位进一' if high else '向十分位进一' if carry else '本次相加无进位'
        return dict(**stamp, status='hypothesis', answer=answer, note=note)
    conflict = observations.copy()
    conflict[2, 0] = codes[2, 6]
    missing = observations.copy()
    missing[0, 0] = 0
    payload = [trigger(x) for x in (observations, conflict, missing)]
    assert [v['answer'] for v in payload] == ['0.38+0.67=1.05', None, None]
    r = subprocess.run(['node', str(HERE/'bridge.mjs')], input=json.dumps(payload).encode(),
                       capture_output=True, check=True)
    report = json.loads(r.stdout)
    previous = json.loads((E/'modal_receipt/RESULTS.json').read_bytes())['expressions'][0]
    assert report[0]['wav'] == previous['wavSHA256'] and report[0]['poster'] == previous['posterSHA256']
    return report


def faults(sensor, payload):
    rejected = 0
    for blob in (payload[:-1], bytes([payload[0] ^ 1])+payload[1:],
                 payload[:24]+bytes([payload[24] ^ 1])+payload[25:],
                 bytes([2])+payload[1:]):
        try:
            Reader(blob)
        except ValueError:
            rejected += 1
    assert rejected == 4
    for x in (np.zeros((3, 384), 'f4'), np.ones((384,), 'i4'),
              np.full((3, 384), Q+1, 'i4')):
        try:
            sensor.predict(x)
        except ValueError:
            rejected += 1
    assert rejected == 7
    zero = sensor.predict(np.zeros((3, 384), 'i4'))
    assert zero['verdict'] == 'refusal'
    high = np.full((3, 384), Q, 'i4')
    bounds = (high, -high, high * np.where(np.arange(384) % 2, 1, -1))
    for x in bounds:
        sensor.predict(x, refine=True)
    return dict(invalidRejected=rejected, tie=zero['verdict'], domainEdges=len(bounds))


def audit(path, codes, labels, info):
    payload = path.read_bytes()
    sensor = Reader(payload)
    dense = json.loads((E/'confluence/DENSE.json').read_bytes())
    assert sensor.digest == dense['decoded']
    old = Digit()
    out = dict(decoded=sensor.digest, sensor=sensor.sensor_digest,
               parent=old.parent_hash, augmented=old.child_hash, inputs=info,
               weights=checks(old, sensor), faults=faults(sensor, payload))
    refs = [original(old, i, x) for i, x in enumerate(codes)]
    decoded = [sensor.scores(i, x) for i, x in enumerate(codes)]
    out['real'] = {name:single(a, b, y) for name, a, b, y in zip(
                       SENSORS, refs, decoded, labels, strict=True)}
    for i, mode in enumerate(SENSORS):
        out['real'][mode]['augmented']['refined'] = refinement(
            sensor, i, codes[i], labels[i], refs[i][1], decoded[i][1])
    out['recombined'] = combined(sensor, refs, decoded, labels)
    out['cycled'] = cycled(sensor, refs, decoded, labels)
    bundles = synthetic()
    out['fixtures'] = {}
    for name, v in zip(('authored','seed0','seed1'), bundles, strict=True):
        raw = [original(old, i, x) for i, x in enumerate(v)]
        scores = [sensor.scores(i, x) for i, x in enumerate(v)]
        reference = G.fuse([x[0] for x in raw], [x[1] for x in raw], old.tau)
        assert np.array_equal(reference['parent'], old.classify(v, False))
        assert np.array_equal(reference['selective'], old.classify(v, True))
        measured = joint_report(sensor, raw, scores, np.arange(10))
        assert measured['parent']['correct']==9 and measured['shell']['correct']==10
        out['fixtures'][name] = measured
    out['nearTies'] = near_ties(sensor, old, bundles[1])
    out['bridge'] = bridge(path, bundles[0], sensor)
    return out


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    parser = argparse.ArgumentParser()
    for name in ('decoded','pen','optic','voice'):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    inputs = real(args.pen,args.optic,args.voice)
    print(json.dumps(audit(args.decoded,*inputs),indent=2))
