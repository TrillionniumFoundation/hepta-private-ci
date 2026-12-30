"""Optical-only transfer, using every optical row in each materialized prefix."""
from pathlib import Path
import argparse, json, sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
import inputs as I
from inputs import check, digest, PLAN, G
from knowledge_distill.compress import compress, D, quant
from sensor_tiers import onescan as O, bank as B

FRONTS, MODELS = PLAN['fronts'], PLAN['models']


def matrix_digest(x):
    return digest(np.ascontiguousarray(x).tobytes())


def trace(z, fixed):
    check(z.shape[1:] == (10,) and np.isfinite(z).all(), 'class scores')
    if fixed:
        valid = (z == z.max(1, keepdims=True)).sum(1) == 1
        lead = valid
    else:
        ranks, leaders = O.statuses(z[None], O.E64)
        valid, lead = ranks[0], leaders[0]
    pred = np.where(valid, z.argmax(1), -1).astype('i1')
    meta = dict(reject=int((~valid).sum()), leader_ambiguous=int((~lead).sum()),
                score_sha256=matrix_digest(z), decision_sha256=matrix_digest(pred))
    return pred, meta


def maximum(q, w, y):
    z = q @ w.T
    return np.stack([z[:,y == j].max(1) for j in range(10)], axis=1)


def queries(images):
    ref = G.target()
    q, direct, info = [], [], {}
    for arm in FRONTS:
        grid = I.project(images, ref, arm)
        x = D.optical(grid)
        qt = B.kernel(x)
        v = D.field(x, 'full')
        check(qt.dtype == v.dtype == np.dtype('<f4'), 'query dtype')
        O.certify_norm(qt)
        O.certify_norm(v)
        check(np.max(np.abs(qt-v)) <= 2**-22, 'feature mismatch')
        q.append(qt)
        direct.append(v)
        info[arm] = dict(grid=matrix_digest(grid), query=matrix_digest(qt),
                         direct=matrix_digest(v), max_error=float(np.max(np.abs(qt-v))),
                         diff_scalars=int((qt != v).sum()))
    return np.vstack(q), np.vstack(direct), info


def base(direct, folder):
    full, ids, _, _ = compress(folder)
    x, labels = full['optical']
    v, y = D.load(folder, 'full', 'optical')
    check(np.array_equal(y,labels) and np.array_equal(quant(v),x), 'direct')
    keep = np.asarray(ids['optical']['gain']).T.ravel()
    check(len(keep) == 40 and len(set(keep)) == 40, 'four per class')
    z = quant(direct)
    # |dot| <= (Q+10)^2, using the original quant() norm checks.
    all_scores = maximum(z, x, y)
    out = {'four_Q24': maximum(z,x[keep],y[keep]), 'full_Q24': all_scores}
    check(np.all(all_scores >= out['four_Q24']), 'four nested')
    check(all_scores.dtype == np.dtype('i8'), 'Q24 dot')
    order = np.argsort(y, kind='stable')
    return out, v[order], y[order]


def scan(folder, q, n, expected, labels):
    bank_raw = (Path(B.__file__).parent / 'BANK.json').read_bytes()
    check(digest(bank_raw) == O.BANK_PIN, 'sensor bank')
    doc = json.loads(bank_raw)
    check(doc['source'] == digest(Path(B.__file__).read_bytes()), 'bank.py')
    counts = np.array(doc['classes'][1])
    check(np.array_equal(np.bincount(labels), counts), 'class order')
    check(len(q) == 2*n and n <= 2048 and len(doc['shards']) == max(B.SIZES), 'batch')
    start, stop = B.GROUP * B.ROWS[0], B.GROUP * sum(B.ROWS[:2])
    check(counts.sum() * B.GROUP == stop-start, 'row count')
    top = np.full((len(q),10), -np.inf, dtype='f8')
    # Independent dense f64 sample on every shard, both arms.
    idx = np.r_[0:8,n:n+8]
    dense_q = q[idx].astype('f8')
    dense = np.full((len(idx),10), -np.inf, dtype='f8')
    refined = consumed = dots = 0
    results, audit = {}, {}
    for i, pin in enumerate(doc['shards']):
        raw = (folder / B.name(i)).read_bytes()
        check(pin['id'] == i and digest(raw) == pin['sha256'], 'shard')
        consumed += len(raw)
        w = np.frombuffer(raw,'<f4').reshape(B.SHAPE)[start:stop]
        O.certify_norm(w)
        if i == 0:
            identity = w[::B.GROUP].copy()
            check(np.array_equal(identity,expected), 'zero program')
            results['identity'] = maximum(q.astype('f8'), identity.astype('f8'), labels)
        ref = dense_q @ w.astype('f8').T
        col = 0
        for d, count in enumerate(counts * B.GROUP):
            dense[:,d] = np.maximum(dense[:,d],ref[:,col:col+count].max(1))
            col += int(count)
        for a in (0,n):
            qb = q[a:a+n]
            s = qb @ w.T
            check(np.isfinite(s).all() and s.dtype == np.dtype('f4'), 'shard dot')
            dots += s.size
            j = 0
            for d, count in enumerate(counts * B.GROUP):
                refined += O.carry(qb,w[j:j+count],s[:,j:j+count],top[a:a+n,d])
                j += int(count)
            check(j == col == len(w), 'scan length')
        if i+1 in B.SIZES:
            key = B.SIZES[i+1]
            err = np.max(np.abs(top[idx]-dense))
            check(err <= 2 * O.E64 and np.isfinite(top).all(), 'dense f64 control')
            check(np.array_equal(trace(top[idx],False)[0],trace(dense,False)[0]),
                  'dense decisions')
            prior = results[next(reversed(results))]
            check(np.all(top >= prior-2*O.E64), 'prefix nested')
            results[key] = top.copy()
            optical_rows = (stop-start)*(i+1)
            check(dots == len(q)*optical_rows, 'complete optical scan')
            check(consumed == doc['tiers'][key]['bytes'], 'shard bytes')
            audit[key] = dict(dots=dots, refined=refined, programs=B.GROUP*(i+1),
                rows=optical_rows, optical_scalars=384*optical_rows,
                all_modal_scalars=doc['tiers'][key]['scalars'], all_bytes=consumed,
                dense_count=len(idx), dense_max_error=float(err))
        if (i+1) % 19 == 0:
            print('verified optical blocks',i+1,flush=True)
    return results, audit


def paired(y, old, new):
    gain = np.bincount(y[(old != y) & (new == y)], minlength=10)
    loss = np.bincount(y[(old == y) & (new != y)], minlength=10)
    delta = gain-loss
    return dict(gain=int(gain.sum()), loss=int(loss.sum()),
        changed=int(np.sum(old != new)), new_by_class=gain.tolist(),
        lost_by_class=loss.tolist(), delta=delta.tolist(),
        class_pass=bool(delta.min() >= 0 and delta.sum() > 0),
        item_pass=bool(loss.sum() == 0 and gain.sum() > 0))


def run(part, source, original, weights):
    if part == 'USPS':
        blob = I.fetch_usps() if source == 'fetch' else Path(source).read_bytes()
        x, get_labels, src = I.usps(blob)
    else:
        x, get_labels, src = I.qmnist(Path(source))
    n = len(x)
    check(n == PLAN[part]['rows'], 'panel')
    q, direct, features = queries(x)
    scores, templates, labels = base(direct, original)
    print(part, 'starting scan, n per front', n, flush=True)
    extended, scan_log = scan(weights,q,n,templates,labels)
    scores.update(extended)
    check(list(scores) == MODELS, 'model set')
    pred, stats = {}, {}
    for i, arm in enumerate(FRONTS):
        for k, values in scores.items():
            name = arm + '/' + k
            pred[name], stats[name] = trace(values[n*i:n*(i+1)], k.endswith('_Q24'))
    # Only now convert or load true labels.
    y, label_digest = get_labels()
    check(len(y) == n and set(y) == set(range(10)), 'classes')
    for key, out in pred.items():
        good = out == y
        stats[key].update(correct=int(good.sum()),
            by_class=np.bincount(y[good],minlength=10).tolist())
    pairs = [(f'{arm}/{a}',f'{arm}/{b}') for arm in FRONTS for a,b in PLAN['comparisons']]
    pairs += [('whole/'+k,'height/'+k) for k in MODELS]
    comparisons = {a+' -> '+b:paired(y,pred[a],pred[b]) for a,b in pairs}
    return dict(protocol=I.FREEZE,panel=part,n=n,source=src,label_source=label_digest,
        classes=np.bincount(y).tolist(), features=features, scan=scan_log,
        identity=matrix_digest(templates), stats=stats, compare=comparisons,
        authority='DENY_ALL',external_actions=0)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('panel', choices=('USPS','QMNIST'))
    parser.add_argument('source', help='zip.test.gz or explicit fetch, or QMNIST directory')
    parser.add_argument('--templates', type=Path, default=Path('knowledge_weights'))
    parser.add_argument('--shards', type=Path, default=Path('sensor_weights'))
    parser.add_argument('--output', type=Path)
    a = parser.parse_args()
    result = run(a.panel, a.source, a.templates, a.shards)
    raw = json.dumps(result, sort_keys=True, separators=(',',':'))+'\n'
    if a.output:
        with a.output.open('x') as f:
            f.write(raw)
    else:
        print(raw)
