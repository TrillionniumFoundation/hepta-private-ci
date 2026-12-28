"""Read back coverage contrasts using totals. Does not require the corpus."""
from pathlib import Path
import json, math
from collections import Counter

def main():
    d=json.loads((Path(__file__).resolve().parent/'results.json').read_bytes())
    arms=d['arms']
    assert len(arms)==41 and len(d['checks'])==100
    assert sum(v['unadjusted_changes']for v in d['checks'])==6060
    for seed in d['seeds']:
        fold=[c for c in d['checks'] if c['seed']==seed]
        assert set(x['fold'] for x in fold)==set(range(20)) and sum(x['n'] for x in fold)==15607
        assert min(v['eligible'] for v in fold)>=32
    for r in arms.values():
        assert len(r['totals'])==5
        for row in r['totals']:
            h,z,e,net=row
            assert 0<=z<=h<=15607 and net==h-e and e+(h-z)==7000
        assert [sum(a)/5 for a in zip(*r['totals'])]==r['mean']
    for name,diff in d['pairs'].items():
        if name=='clone_state':a,b=['32x2/state'],'copies'
        else:
            rows,method=name.split('/')
            if rows=='sources':
                a,b=[f'source{i}/'+method for i in range(3)],'8x2/'+method
            elif method=='join':
                a,b=[rows+'/average'],rows+'/joint'
            else:
                x,y=rows.split('_to_')
                a,b=[x+'/'+method],y+'/'+method
        for field,k in [('hit',0),('false_fire',2),('net',3)]:
            r=diff[field]
            for i,delta in enumerate(r['seeds']):
                actual=arms[b]['totals'][i][k]-sum(arms[q]['totals'][i][k] for q in a)/len(a)
                assert abs(delta-actual)<1e-8
            assert abs(sum(r['seeds'])/5-r['delta'])<1e-8
            assert r['positive']+r['negative']<=87
    print('verified 41 arms, 100 splits and all per-seed paired deltas')
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    main()
