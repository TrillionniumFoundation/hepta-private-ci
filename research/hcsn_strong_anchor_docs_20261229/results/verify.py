"""Post-run arithmetic verifier. Reads aggregate evidence only."""
import json
import hashlib
import math
import sys
from pathlib import Path

BASE = Path('research/hcsn_strong_anchor_docs_20261229')
PRE = '105d325ad4e09fbf95fe26ab6cac422c988c8994041fc3e571c762cd02d2a746'
EPS = 1e-10
CAP = math.log(16/15)/64


def validate(folder):
    checks, maximum = 0, 0.

    def close(x, y):
        nonlocal checks, maximum
        delta = abs(x-y)
        assert delta <= EPS, (x,y)
        maximum = max(maximum, delta)
        checks += 1

    def avg(x):
        return math.fsum(x)/len(x)

    def read(name):
        return json.loads((folder/name).read_text())

    def stats(x, reported):
        a = sorted(x)
        n = len(a)
        close(avg(a),reported['mean'])
        close(a[0],reported['worst'])
        close(sum(y > EPS for y in a), reported['positive'])
        close(sum(y < -EPS for y in a), reported['negative'])
        close(avg(a[:-1]), reported['removeTop'])
        close(avg(a[:-math.ceil(n/10)]), reported['removeDecile'])
        close((a[(n-1)//2]+a[n//2])/2, reported['median'])

    sums = (BASE/'SHA256SUMS').read_bytes()
    assert hashlib.sha256(sums).hexdigest() == PRE
    for line in sums.decode().splitlines():
        digest, key = line.split('  ')
        assert hashlib.sha256(Path(key).read_bytes()).hexdigest() == digest
    source = read('SOURCE_IDENTITY.json')
    assert source['pre_sha256'] == PRE
    lock = json.loads((BASE/'LOCK.json').read_text())
    summary, cold = read('SUMMARY.json'), read('COLD.json')
    roles = set('ZWMABHSXDNFUGJV')
    docs = {d['topic']+'@'+d['locale']:d for d in lock['docs']}
    assert len(docs) == 56
    for lag in ['0','32','128','256']:
        z = read('LAG_'+lag+'.json')
        files = z['losses']['file']
        assert files.keys() == docs.keys()
        assert all(set(d)==roles for d in files.values())
        for arm in roles:
            for t in range(3):
                close(avg([r[arm][t] for r in files.values()]), z['average'][arm][t])
                if lag == '0':
                    total = 0.
                    for k, row in cold.items():
                        i,j = map(int,k.split('-'))
                        total += (j-i+1)*row['average'][arm][t]
                    close(total/64,z['average'][arm][t])
        for group, table in z['losses'].items():
            if group!='file':
                assert set(table) == {v[group] for v in docs.values()}
                for k, row in table.items():
                    vals = [files[p] for p,d in docs.items() if d[group]==k]
                    for arm in roles:
                        for t in range(3):
                            close(avg([val[arm][t] for val in vals]), row[arm][t])
            for (a,b), pair in z['comparisons'][group].items():
                def gains(t):
                    return [m[b][t]-m[a][t] for m in table.values()]
                actual, shifted = gains(0), gains(1)
                stats(actual, pair['exact'])
                close(avg(shifted),pair['shifted'])
                close(avg(gains(2)),pair['absent'])
                close(avg(actual)-avg(shifted),pair['gapChange'])
                close(sum(x<=EPS and x-y>EPS for x,y in zip(actual,shifted)),pair['gapUpWithoutGain'])
            for a, pref in z['contrasts'][group].items():
                for j,k in [(1,'shifted'),(2,'absent')]:
                    stats([m[a][j]-m[a][0] for m in table.values()],pref[k])
        for a,b in [('U','D'),('F','X')]:
            # Window summaries can verify a recorded bound but cannot reconstruct unseen individual paths.
            assert z['comparisons']['window'][a+b]['exact']['worst'] >= -CAP-EPS
        assert z['comparisons']['window']['UD']['exact']['negative'] > 0
        if int(lag)>=128:
            assert all(avg([m[b][0]-m['U'][0] for m in files.values()])>EPS for b in 'BDXHMW')
            gains = sorted(m['D'][0]-m['U'][0] for m in files.values())
            assert avg(gains)>CAP/4+EPS and gains[27]>EPS and avg(gains[:-6])>EPS
            for group in ['locale','topic','repo']:
                by_group = sorted(v['D'][0]-v['U'][0] for v in z['losses'][group].values())
                assert sum(x>EPS for x in by_group)*2>len(by_group)
                assert avg(by_group[:-1])>EPS
    assert summary['gates']['U']=={'bounded': True, 'strict':False, 'expanded':False}
    assert all(not any(summary['gates'][x].values()) for x in ('F','G'))
    return dict(aggregate_checks=checks, peak_disagreement=maximum,
                reran_predictors=False, independently_rechecked_bounded_U=True,
                scope='Grouped means, paired changes, cold bins, and reported worst-window bounds. No raw source bodies.')


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('requires assertions')
    print(json.dumps(validate(Path(sys.argv[1])), sort_keys=True, indent=2))
