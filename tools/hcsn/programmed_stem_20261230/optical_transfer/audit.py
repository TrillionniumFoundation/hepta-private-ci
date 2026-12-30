"""Independent dense F64 replay of ALL optical rows. Does not call carry()."""
from pathlib import Path
import argparse, json, sys
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inputs import check, digest, G, PLAN, FREEZE, usps, qmnist, fetch_usps, project
from knowledge_distill.compress import D, quant, compress
from sensor_tiers import bank as B, selective as S
from rehearsal import edit as E

EQUANT = np.sqrt(384)/(2*2**24)
LIMIT = 2*np.sqrt(1.001)*EQUANT + EQUANT**2
ARMS = PLAN['fronts']


def qualify(a,b,y,m):
    n = np.stack([np.sum((a != k) & (b == k) & (y == k)) for k in range(10)])
    x = np.stack([np.sum((a == k) & (b != k) & (y == k)) for k in range(10)])
    delta = n-x
    check((n.tolist(), x.tolist(), delta.tolist()) ==
          (m['new_by_class'], m['lost_by_class'], m['delta']), 'class transfers')
    check(m['gain']==n.sum() and m['loss']==x.sum() and
          m['changed']==np.count_nonzero(a!=b), 'paired totals')
    check(m['class_pass'] == (min(delta)>=0 and sum(delta)>0), 'class protection')
    check(m['item_pass'] == (sum(x)==0 and sum(n)>0), 'individual protection')


def evaluate(part, images, labels, report, knowledge, shards):
    n = len(images)
    check(report['protocol']==FREEZE and report['n']==n, 'audit input')
    inputs = []
    ref = G.target()
    for arm in ARMS:
        a = project(images, ref, arm)
        if arm=='whole' and part=='USPS':
            # Equivalent vertical-then-horizontal half sums with different indexing.
            pairs = (images[:,0::2,:]+images[:,1::2,:])*.5
            block = (pairs[:,:,0::2]+pairs[:,:,1::2])*.5
            check(np.array_equal(np.rint(block*16).astype('u1'),a), 'USPS area')
        check(digest(a.tobytes()) == report['features'][arm]['grid'], 'grid')
        v = D.field(D.optical(a), 'full')
        check(digest(v.tobytes()) == report['features'][arm]['query'], 'query')
        inputs.append(v)
    q = np.vstack(inputs).astype('f8')
    S.certify_norm(q)
    full, ids, _, _ = compress(knowledge)
    q24 = quant(q)
    bank = full['optical']
    raw_scores = E.scores(q24, *bank)
    predictions = dict(four_Q24=E.leaders(E.scores(q24,*E.table(bank,ids['optical'],[]))),
                       full_Q24=E.leaders(raw_scores))
    w,y = D.load(knowledge, 'full', 'optical')
    S.certify_norm(w)
    identity = E.scores(q, w.astype('f8'), y)
    discrepancy = np.max(np.abs(raw_scores * 2.**-48 - identity))
    check(discrepancy <= LIMIT+S.E64, 'quantization envelope')
    sorted_scores = np.sort(identity,axis=1)
    margin = sorted_scores[:,-1] - sorted_scores[:,-2]
    robust = margin > 2*(LIMIT+S.E64)
    record = {}
    def add(key, z):
        order = np.argsort(z, axis=1)
        gaps = np.diff(np.take_along_axis(z, order, 1), axis=1)
        passed = gaps.min(axis=1) > 2*S.E64
        predictions[key] = np.where(passed, order[:,-1], -1)
        record[key] = dict(min_full_gap=float(gaps.min()),
                           min_top_gap=float(gaps[:,-1].min()))
    add('identity',identity)
    check(np.array_equal(predictions['identity'][robust],predictions['full_Q24'][robust]),
          'Q24 certified winners')
    base = Path(B.__file__).parent
    data = (base/'BANK.json').read_bytes()
    check(digest(data)==PLAN['pins']['sensor_tiers/BANK.json'],'bank')
    config = json.loads(data)
    counts = np.array(config['classes'][1])
    offsets = np.r_[0,np.cumsum(counts)]*B.GROUP
    pos = B.ROWS[0]*B.GROUP
    top = np.full((len(q),10),-np.inf)
    used = 0
    for i,pin in enumerate(config['shards']):
        raw = (shards/B.name(i)).read_bytes()
        check(pin['sha256']==digest(raw), 'shard')
        w = np.frombuffer(raw,'<f4').reshape(B.SHAPE)[pos:pos+offsets[-1]].astype('f8')
        S.certify_norm(w)
        # Full double-precision multiplies, no F32 screening or candidate removal.
        for row in range(0,2*n,512):
            target = top[row:row+512]
            values = q[row:row+512] @ w.T
            used += values.size
            for d in range(10):
                best = np.max(values[:,offsets[d]:offsets[d+1]], axis=1)
                target[:,d] = np.maximum(target[:,d],best)
        if i+1 in B.SIZES:
            k = B.SIZES[i+1]
            check(used==report['scan'][k]['dots'], 'audit cardinality')
            add(k,top)
            print(part, k, 'dense f64', used, flush=True)
    decisions = {}
    for j,arm in enumerate(ARMS):
        for k,v in predictions.items():
            key = arm+'/'+k
            out = v[j*n:(j+1)*n]
            decisions[key] = out
            check(digest(out.astype('i1').tobytes())==report['stats'][key]['decision_sha256'],
                  'dense decision '+key)
    y,label_pin = labels()
    check(report['label_source']==label_pin, 'labels')
    for k,out in decisions.items():
        m = report['stats'][k]
        check(m['correct']==np.sum(y==out) and m['reject']==np.sum(out==-1), 'counts')
        check(m['by_class']==np.bincount(y[y==out],minlength=10).tolist(), 'per class')
    for key,counts in report['compare'].items():
        a,b = key.split(' -> ')
        qualify(decisions[a], decisions[b], y, counts)
    return dict(models=record, n=n, dense_dots=used, decision_matches=2*n*len(predictions),
        pair_reviews=len(report['compare']), q24_max_score_error=float(discrepancy),
        q24_max_bound=float(LIMIT+S.E64), q24_certified=int(robust.sum()),
        q24_queries=len(robust), q24_disagreements=int(np.count_nonzero(
            predictions['identity'] != predictions['full_Q24'])))


def run(args):
    out, reports = {}, {}
    for part in ('USPS','QMNIST'):
        raw = (args.reports/(part+'.json')).read_bytes()
        r = json.loads(raw)
        reports[part] = r
        if part == 'USPS':
            src = fetch_usps() if args.usps=='fetch' else Path(args.usps).read_bytes()
            a,labels,pin = usps(src)
        else:
            a,labels,pin = qmnist(args.data)
        check(r['source']==pin, 'source')
        out[part] = evaluate(part,a,labels,r,args.templates,args.shards)
        out[part]['results_sha256'] = digest(raw)
    pairs = [v['compare'] for v in reports.values()]
    check(all(len(x)==24 and x.keys()==pairs[0].keys() for x in pairs), 'comparisons')
    for key in ('item_pass','class_pass'):
        out[key] = {p:sum(int(z[key]) for z in v['compare'].values()) for p,v in reports.items()}
        out[key]['both'] = sorted(k for k in pairs[0] if all(r[k][key] for r in pairs))
    return out


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('usps', help='zip.test.gz or explicit fetch')
    parser.add_argument('data', type=Path)
    parser.add_argument('--templates', type=Path, default=Path('knowledge_weights'))
    parser.add_argument('--shards', type=Path, default=Path('sensor_weights'))
    parser.add_argument('--reports', type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument('--output', type=Path)
    a = parser.parse_args()
    result = json.dumps(run(a), sort_keys=True, indent=1)+'\n'
    if a.output:
        with a.output.open('x') as f:
            f.write(result)
    else:
        print(result)
