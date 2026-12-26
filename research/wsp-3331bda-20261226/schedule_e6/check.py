"""Validate source pins, seals, timing counts and metric identities."""
from pathlib import Path
from hashlib import sha256
from statistics import median
import json

HERE = Path(__file__).resolve().parent


def digest(obj):
    return sha256(json.dumps(obj,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def check(file):
    data = json.loads(file.read_bytes())
    assert not data['smoke'] and not data['deployed']
    for name, sig in data['sources'].items():
        assert sig == sha256((HERE/name).read_bytes()).hexdigest()
    panels = data['panels']
    recorded = {k:{'actions':v['actions'],'counts':v['counts']} for k,v in panels.items()}
    assert digest([data['sources'],recorded]) == data['seal']
    assert panels['stress']['counts']['reordered_paths'] == 0
    checked = 0
    for name,record in panels.items():
        counts = record['counts']
        assert counts['paths'] >= counts['worlds']
        assert counts['joint_paths'] <= min(counts['early_paths'],counts['reordered_paths'])
        for results in record['metrics'].values():
            assert results['compact'] == results['adapter'] == results['previous']
            for k,v in results.items():
                x = v['absolute']
                assert x['accuracy'] == results['e6']['absolute']['accuracy']
                assert abs(x['mean']-x['CVaR95']/4-x['calls']/100-x['J']) < 1.e-14
                if k in ('adapter','compact','previous'):
                    d = v['vs_streaming']['delta']
                    assert d['mean'] >= 0 and d['CVaR95'] <= 0 and d['calls'] == 0
                checked += 1
    timing = data['timing']
    methods = timing['methods']
    n = timing['n']
    assert n == panels['iid']['counts']['worlds']
    for k,v in methods.items():
        assert median(v['round_us']) == v['median_cpu_us']
        assert v['forward_mean'] == v['forwards']/n
        assert len(v['round_us']) == timing['rounds']
        if k not in ('previous','tree'):
            assert v['forwards'] == methods['e6']['forwards']
    print('Validated',checked,'metric records,',len(methods),'CPU records and joint seal.')


if __name__ == '__main__':
    check(HERE/'results.json')
