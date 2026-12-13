"""Only stdlib. Verify the public aggregates and run independent sign and order checks."""
import hashlib
import json
import math
from pathlib import Path
import statistics

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/'results'


def load(k):
    return json.loads((ROOT/(k+'.json')).read_bytes())


def compare(x,y):
    if isinstance(x,dict):
        assert x.keys()==y.keys()
        for k in x:
            compare(x[k],y[k])
    elif isinstance(x,list):
        for a,b in zip(x,y,strict=True):
            compare(a,b)
    elif isinstance(x,float):
        assert math.isclose(x,y,rel_tol=1e-10,abs_tol=2.e-10)
    else:
        assert x==y


def cloud(k,part):
    rec=load(k+'_colab')
    source=b'\n'.join((HERE/x).read_bytes() for x in ('recourse.py',part+'.py'))
    assert hashlib.sha256(source).hexdigest()==rec[0]['source_sha256']
    assert rec[-3]['state']=='COLLECTED' and rec[-2]==dict(compute_succeeded=True,release='confirmed')
    data=(ROOT/(k+'_cloud.json')).read_bytes()
    assert hashlib.sha256(data).hexdigest()==rec[-1]['result_sha256'] and len(data)==rec[-1]['result_bytes']
    remote,local=json.loads(data),load(k+'_local')
    if k=='sweep':
        for trial in (remote,local):
            for row in trial['rows']:
                for name in ('fast','full'):
                    assert row.pop(name)>0.
    compare(remote,local)
    return json.loads(data)


def run():
    sweep=cloud('sweep','sweep')
    assert sweep['check']<1.e-12 and len(sweep['rows'])==8
    assert all(x['finished'] and abs(x['lower']-x['value'])<1.e-10 for x in sweep['rows'])
    d=cloud('analytic','train_exact')
    assert d['check']['brute_max']<1.e-11 and d['check']['max_error']<1.e-7
    ts=[r for s in d['train'] for r in s['tests']]
    assert len(ts)==6 and all(r['roots']==12870 and r['adaptive']<=r['pre']+1e-12 for r in ts)
    print('analytic',*[statistics.mean(t[k] for t in ts) for k in ['initial','adaptive','pre']])
    p=cloud('prices','prices')
    assert abs(p['exact_sanity']-36)<1.e-8 and len(p['blocks'])==16
    for v in p['blocks']:
        assert v['lower']<=v['exact']+1.e-9<=v['price_first']+2.e-9<=v['price_both']+3.e-9
        assert v['exact']<=v['fixed']+1.e-9
    for k in (16,32,64,128,256):
        g=p['groups'][str(k)]
        assert abs(g['upper']*k-sum(z['exact'] for z in p['blocks'][:k//16]))<1.e-9
        assert g['lower']<=g['upper'] and math.isclose(g['log_gap'],math.log(g['upper']/g['lower']))
        print('n',k,'log gap',g['log_gap'])
    print('mean relative penalty (two priced decisions)',
          statistics.mean(b['price_both']/b['exact']-1 for b in p['blocks']))


if __name__=='__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    run()
