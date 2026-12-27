"""Recompute the six-task summary without a model, data download or external packages."""
import hashlib,json,math,statistics
from pathlib import Path
D=Path(__file__).resolve().parent
PLAN='151e2af1c6ab0a192cb8a3b677c49ae2da1811b0b15324e811d2d501744ee7fc'
REPORT='7ba06c582f2a3b61f252095e6c5f765675e36975c4c1f8b8d1b42e0c256ef4cb'
def data(file,pin):
    x=(D/file).read_bytes()
    assert hashlib.sha256(x).hexdigest()==pin
    return json.loads(x)
def run():
    assert __debug__
    p=data('fit-v1/seal.json',PLAN)
    q=data('score-v1/report.json',REPORT)
    assert not q['active'] and q['binds']['fit']==PLAN
    assert p['model']==q['model'] and len(p['tasks'])==6
    assert list(p['tasks'])==list(q['tasks'])
    assert q['restored']==q['model']['projection']
    for k,v in {**p['inputs'],**q['binds']['code']}.items():
        assert hashlib.sha256((D/k).read_bytes()).hexdigest()==v,k
    ref=json.loads((D/'public-check.json').read_bytes())
    counts={}
    for key,digest in p['tasks'].items():
        fit=data('fit-v1/'+key+'.json',digest)
        score=data('score-v1/'+key+'.json',q['tasks'][key])
        assert fit['name']==key==score['task'] and fit['code']==p['inputs']
        assert q['binds']==score['binds'] and q['baseline']==score['baseline']
        assert q['restored']==fit['rollback']==score['restored']
        assert score['sizes']==ref[key]['sizes'] and score['input']==ref[key]['inputs']
        assert score['original']['equal'] and score['methods']['full']['parity']['equal']
        assert set(fit['arms'])==set(score['methods']) and len(fit['arms'])==7
        for arm,r in fit['arms'].items():
            assert [t['gain'] for t in r['grid']]==[1,1.5,2,3]
            best=max(r['grid'],key=lambda t:t['value'])
            assert r['selected']==best['gain'] and best['sha']==r['sha']==score['methods'][arm]['sha']
            assert r['check']['equal']
        for name,v in dict(before=score['before'],decoder=score['decoder'],**score['methods']).items():
            assert v['right']==sum(v['by_group']) and v['n']==sum(score['sizes'][:-1])
            assert v['false']==sum(v['odd_even']) and v['neg']==60
            assert v['hit']==v['right']/v['n'] and v['fp']==v['false']/60
            assert v['nll']-score['baseline'][0]==v['delta']
            quality=100*v['hit']*(1-v['fp'])*min(1,max(0,1-v['delta']/.25))
            assert abs(quality-v['quality'])<1.e-10
            counts.setdefault(name,[]).append(v)
        for k,v in score['methods']['full'].items():
            if k not in ('ms','parity'):assert v==score['methods']['bp4096'][k]
    return {name:dict(right=sum(v['right'] for v in s),fp=sum(v['false'] for v in s),
                      quality=statistics.mean(v['quality'] for v in s),
                      delta=statistics.mean(v['delta'] for v in s),
                      stress=statistics.mean(v['stress'] for v in s)) for name,s in counts.items()}
if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
