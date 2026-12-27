"""Independent aggregate-only reproduction. No torch or private packets needed."""
from itertools import product
import json
import math
from pathlib import Path
from statistics import mean

ROOT=Path(__file__).resolve().parents[1]/'results'


def read(name):
    return json.loads((ROOT/(name+'.json')).read_bytes())


def run():
    if not __debug__:
        raise SystemExit('assertions required')
    acq=read('acquisition')
    pub=read('emission')
    study=read('confirmation')
    assert acq['source']['clips']==416 and acq['source']['cohort_sha256']==study['source']
    assert len(acq['source']['index_hashes'])==13
    assert [x['speaker'] for x in acq['preparation']]==study['speakers']==['s'+str(i) for i in range(22,35)]
    assert all(x['count']==32 for x in acq['preparation'])
    assert study['seeds']==[19931,22541,38371] and study['per_speaker']==32
    assert pub==dict(seal=study['seal'],files=6656,rows=4992,historical_sha_overlap=0)
    assert pub['seal']=='6145e91586eb3f6aa471013a90957c67c13ca9283499a3c454bb6b62b8d7a147'
    ref=study['arms']['post']['moments']
    passed=[]
    for name in ['post','pre','pre_max','pre_ridge']:
        arm=study['arms'][name]
        assert 0<arm['macs']<=3*26*397312 and arm['files']==1664 and 0<=arm['correct']<=416
        mom=arm['moments']
        assert len(mom)==13 and all(x>0 and math.isfinite(x) for x in mom)
        assert abs(math.log(mean(mom))/1.5-arm['scores'][0])<5.1e-10
        pooled=mean(math.exp(1.5*seed[0]) for seed in arm['seed_scores'])
        assert abs(math.log(pooled/mean(mom)))<1e-9
        if name=='post':
            continue
        r=study['comparisons'][name]
        wins=sum(a<b for a,b in zip(ref,mom))
        prob=mean(sum(seq)>=wins for seq in product((0,1),repeat=13))
        assert (wins,prob)==(r['wins'],r['upper_tail'])
        assert sum(a==b for a,b in zip(ref,mom))==r['ties']
        delta=math.log(mean(ref)/mean(mom))/1.5
        assert abs(delta-r['risk_delta'])<1.e-13
        for a,b,d in zip(ref,mom,r['signed_by_speaker'],strict=True):
            assert abs(math.log(a/b)/1.5-d)<1e-13
        passed.append(prob<=.05 and delta<0)
        assert passed[-1]==r['passes']
        kept=[math.log((sum(ref)-x)/(sum(mom)-y))/1.5 for x,y in zip(ref,mom)]
        print(name,wins,prob,delta,'leave-one-speaker-out',min(kept),max(kept))
    assert all(passed)==study['passes_all']
    print('joint criterion',all(passed))


if __name__=='__main__':
    run()
