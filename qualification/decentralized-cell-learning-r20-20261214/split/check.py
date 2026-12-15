"""Verify the published summaries with only the Python standard library."""
import json,hashlib
from pathlib import Path
D=Path(__file__).resolve().parent
V=D.parent/'views'
if not V.exists():V=D.parent/'r20/views'

def read(name):
    data=json.loads((D/name).read_bytes())
    for k,s in data['pins'].items():
        path=D/k if (D/k).exists() else V/k
        assert hashlib.sha256(path.read_bytes()).hexdigest()==s,k
    return data

def add(a,b):
    return {k:a[k]+b[k]for k in a}

def main():
    a=read('report.json')
    b=read('channel.json')
    c=read('quant.json')
    alias=read('alias.json')
    assert alias['frequencies']==c['frequencies']==[19,1]
    assert all(row['compatible']==1 for row in alias['folds'])
    assert sum(row['mixed_groups'] for row in alias['folds'])==38
    assert sum(row['all_state_test_floor'] for row in alias['folds'])==41
    assert sum(row['nearest_test_errors'] for row in alias['folds'])==996
    assert sum(row['exact'] for row in c['folds'])==174
    assert sum(row['total'] for row in c['folds'])==458367084
    assert sum(row['prefix_62']['exact'] for row in b['folds'])==4033
    assert sum(row['prefix_0']['exact'] for row in b['folds'])==8346
    assert sum(row['base'] for row in c['folds'])==3104311392
    for row in json.loads((D/'memory.json').read_bytes()):
        d=row['d']
        assert row['triples']==d*(d-1)*(d-2)//6
        assert row['distinct']==(2*row['q'])**row['triples']
        assert row['exact_score_terms']==row['distinct']*row['append_choices']*d
    stream=json.loads((D/'online.json').read_bytes())
    assert stream['score_checks']==stream['comparisons']*11==33792
    assert stream['switches']<stream['separated']<=stream['comparisons']
    panel=json.loads((V/'words.json').read_bytes())
    assert len(a['folds'])==20 and a['weights']==dict(active=15498,compiled=30996)
    assert a['panel']['rows']==15607
    assert sum(c['frequencies'])==20 and len(c['frequencies'])==c['distinct']
    assert sum(m*(m-1)//2 for m in c['frequencies'])==c['agreements']
    unit=3*8*574*27
    for i,(x,y,z) in enumerate(zip(a['folds'],b['folds'],c['folds'],strict=True)):
        assert x['fold']==y['fold']==z['fold']==i
        assert x['train']==panel['sizes'][i][-1]
        assert abs(x['frozen_gain']-y['gain'])<1e-5 and abs(z['gain']-y['gain'])<1e-5
        assert x['joint_gain']>=x['frozen_gain']>0
        assert x['selector']['learned']==y['gate']
        assert (y['gate']=='word')==(z['kind']!='bit')
        n=x['candidates']
        assert a['first_pass_dense_upload_bytes'][i]==y['dense']==z['base']==n*unit
        assert z['candidates']==n and 1<=z['exact']<=n
        assert z['quant']==n*3*(574*27+8*(27+1))
        assert z['total']==z['quant']+z['exact']*unit
        for k in (0,62):
            p=y['prefix_'+str(k)]
            assert p['candidates']==n and 1<=p['exact']<=n
            assert p['initial']==3*8*(k*27+1)*n
            assert p['total']==p['initial']+3*8*(574-k)*27*p['exact']
    m=a['metrics']
    assert m['branch_1']['learned']['n']==sum(x['split_test']for x in a['folds'])
    for key,v in m['all'].items():
        assert v=={k:sum(x['metrics'][key][k]for x in a['folds'])for k in v}
        assert v['n']==15607 and v['hit']-v['net']==v['false_fire']
        assert v['hit']-v['nonempty_hit']==7000-v['false_fire']
        assert v==add(m['branch_0'][key],m['branch_1'][key])==add(m['airline'][key],m['retail'][key])
        for domain in ('airline','retail'):
            assert m[domain][key]==add(m[domain+'_0'][key],m[domain+'_1'][key])
        if key=='learned':continue
        r=a['vs'][key]
        assert r['hit_delta']==r['gained']-r['lost']==m['all']['learned']['hit']-v['hit']
        assert r['net_delta']==m['all']['learned']['net']-v['net']
    print('PASS design and source hashes, fold totals, controls, partition sums and communication')
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    main()
