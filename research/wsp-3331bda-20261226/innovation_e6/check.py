"""Receipt and algebra checks. Full evaluation is separate."""
import json
from pathlib import Path
from fractions import Fraction
from hashlib import sha256
import math

HERE = Path(__file__).resolve().parent


def read(name):
    data = json.loads((HERE/name).read_text())
    assert not data['adopted']
    for src, expected in data['sources'].items():
        assert sha256((HERE/src).read_bytes()).hexdigest() == expected
    return data


def metric(x):
    assert 1 <= x['calls'] <= 7
    assert 0 <= x['accuracy'] <= 1
    assert x['mean'] <= 2*x['accuracy']-1+1.e-14
    assert math.isclose(x['J'],x['mean']-.25*x['CVaR95']-.01*x['calls'],abs_tol=1.e-13)


def difference(x,y,r):
    for k in x:
        assert abs(x[k]-y[k]-r['delta'][k]) < 1.e-14
    d = r['delta']
    better = d['mean'] >= 0 and d['CVaR95'] <= 0 and d['calls'] <= 0
    assert (r['verdict'] == 'pass') == (better and d['J'] > 0)


def main():
    result = read('results.json')
    fresh = read('confirmation.json')
    assert not result['smoke']
    assert result['test'][1] == fresh['n'] == 2048
    assert result['test'][0] != fresh['seed']
    assert result['fit']['direct']['objective'] <= result['fit']['adam']['objective']
    for k in ('direct','adam'):
        assert Fraction(result['fit'][k]['receipt']['saved_squared']) <= Fraction(25,64)
    count = 0
    for panel in result['panels'].values():
        for law in ('learned','independent'):
            group = panel[law]
            for arm, record in group.items():
                count += 1
                metric(record['metrics'])
                for ref in ('e6','suffix'):
                    if arm == 'e6' and ref == 'suffix':
                        continue
                    difference(record['metrics'],group[ref]['metrics'],record['vs_'+ref])
            assert group['dual']['metrics'] == group['belief']['metrics'] == group['learned']['metrics']
            assert group['schedule']['metrics'] == group['schedule_decode']['metrics']
            for arm in ('schedule','schedule_decode','full_subtree'):
                assert group[arm]['vs_suffix']['world_counts']['cdf_fail'] == 0
                assert group[arm]['vs_suffix']['world_counts']['strong_fail'] == 0
    assert fresh['max_norm'] <= .625
    assert fresh['J_lower95'] == fresh['cp_lower95']*.03
    for group in fresh['results'].values():
        for arm,record in group.items():
            count += 1
            metric(record['metrics'])
            difference(record['metrics'],group['suffix']['metrics'],record['vs_suffix'])
        assert group['scalar']['metrics'] == group['decoder']['metrics']
    print('Validated source pins and', count, 'aggregate metric rows.')


if __name__ == '__main__':
    main()
