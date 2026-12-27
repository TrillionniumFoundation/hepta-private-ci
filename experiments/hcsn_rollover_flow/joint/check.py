"""Recompute aggregate results, inference and conditioning controls."""
from pathlib import Path
import argparse
import csv
import numpy as np
from .frame import data, make_views, MODES
from .study import PRIMARY, HERE
from .inference import comparisons, flip, holm


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def check_extra(root,prefix,pairs):
    summary=read(root/(prefix+'summary.csv'))
    paired=read(root/(prefix+'paired.csv'))
    datasets={}
    for role in ('all','familiar','new'):
        bank={}
        for r in read(root/(prefix+'actors_'+role+'.csv')):
            z=bank.setdefault(r['model'],np.full((27,2),np.nan))
            z[int(r['actor'])]=float(r['accuracy']),float(r['risk'])
        datasets[role]=bank
        for r in summary:
            if r['split']==role:
                np.testing.assert_allclose(bank[r['model']].mean(0),
                    [float(r['accuracy']),float(r['risk'])],atol=1.e-12,rtol=0.)
        expected=comparisons(role,bank,pairs)
        for left,right in zip(expected,[r for r in paired if r['split']==role],strict=True):
            for k,v in left.items():
                if isinstance(v,str):
                    assert v==right[k]
                else:
                    assert abs(float(right[k])-v)<1.e-11
    weight=.5 if prefix=='support_' else .6
    for k,r in datasets['all'].items():
        np.testing.assert_allclose(r,weight*datasets['familiar'][k]+(1-weight)*datasets['new'][k],
                                   atol=1.e-12,rtol=0.)
    if prefix=='increment_':
        scales={(r['base'],r['extra']):float(r['weight'])for r in read(root/'increment_scale.csv')}
        for r in read(root/'increment_breakdown.csv'):
            a,b=datasets[r['split']][r['base']+'/base'],datasets[r['split']][r['base']+'/'+r['added']]
            gain=float(r['alignment'])-float(r['energy'])
            assert abs((a-b)[:,1].mean()-gain)<1.e-12
            s=scales[r['base'],r['added']]
            assert 0<=s<=1
            val=s*float(r['alignment'])-s*s*float(r['energy'])
            assert abs(a[:,1].mean()-val-float(r['shrink_risk']))<1.e-12
    print('Verified',prefix,len(paired),'paired results.')


def check(root=HERE,inputs=None):
    from .calibrate import TESTS
    from .increment import PAIRS
    check_extra(root,'support_',TESTS)
    check_extra(root,'increment_',PAIRS)
    rows=read(root/'summary.csv')
    paired=read(root/'paired.csv')
    people=[r for tag in ('development_0','development_1','all','familiar','new') for r in read(root/('actors_'+tag+'.csv'))]
    locks=read(root/'lock.csv')
    assert len(rows)==4*(7+11*len(MODES))
    assert len(locks)==5*(7+11*len(MODES))
    assert len(paired)==6*len(PRIMARY)
    assert all(float(r['last_block_gain'])>=-1.e-11 for r in locks if r['last_block_gain'])
    assert len(people)==(64+27*3)*(7+11*len(MODES))
    bank={}
    for t in people:
        key=t['split'],t['model']
        d=bank.setdefault(key,{})
        assert int(t['actor']) not in d
        d[int(t['actor'])]=[float(t['accuracy']),float(t['risk'])]
    totals={}
    for t in rows:
        key=t['split'],t['model']
        d=bank[key]
        p=np.array([d[i] for i in range(int(t['actors']))])
        totals.setdefault(t['split'],{})[t['model']]=p
        np.testing.assert_allclose(p.mean(0),[float(t['accuracy']),float(t['risk'])],atol=1e-12,rtol=0.)
    for k,p in totals['all'].items():
        np.testing.assert_allclose(p,.6*totals['familiar'][k]+.4*totals['new'][k],atol=1e-12,rtol=0.)
    for name in ['all','familiar','new']:
        rows1=comparisons(name,totals[name],PRIMARY)
        original=[p for p in paired if p['split']==name]
        for left,right in zip(rows1,original,strict=True):
            for k,v in left.items():
                if isinstance(v,str):
                    assert v==right[k]
                else:
                    assert abs(float(right[k])-v)<1e-11
    for t in read(root/'shuffle.csv'):
        key=t['mode']+'/'+t['training']
        p=totals['all'][key].mean(0)
        assert abs(p[0]-float(t['aligned_acc']))<1e-12
        assert abs(p[1]-float(t['aligned_risk']))<1e-12
        assert abs(float(t['shuffled_risk'])-p[1]-float(t['residual_covariance_twice']))<1e-12
    # Independently enumerate the null for ties, zeroes and unequal differences.
    import itertools
    for v in ([0,0,0],[1,2,-2,1,0],[1,2,3,-2,9],[.1,-.2,.4,.8,.5,.5]):
        null=np.array(list(itertools.product([-1,1],repeat=len(v))))@v
        assert abs(flip(v)-np.mean(abs(null)>=abs(sum(v))-1e-11))<1e-12
    np.testing.assert_allclose(holm(np.array([.001,.03,.007,.5])),[.004,.06,.021,.5])
    if inputs:
        x,y,a=data(inputs)
        # Perturb unrelated evaluation rows. Every score on the untouched one must stay fixed.
        x=x[:130].copy()
        z=make_views(x,y[:95])
        x[96:]=np.random.default_rng(350).uniform(35,155,x[96:].shape)
        b=make_views(x,y[:95])
        for k,v in z.items():
            np.testing.assert_allclose(b[k][0],v[0],atol=1e-11,rtol=0.)
        raw=np.fromfile(inputs/'model'/'clips.u8',np.uint8).reshape(-1,243)[767:,:3].reshape(-1,4,3)
        assert np.all(raw[:,:,:2]==raw[:,0:1,:2])
        assert np.all(np.sort(raw[:,:,2],axis=1)==np.arange(4))
    print("Verified",len(rows),"summary rows,",len(paired),"paired comparisons and",len(people),"actor records.")


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=HERE)
    p.add_argument('--inputs',type=Path)
    opt=p.parse_args()
    check(opt.root,opt.inputs)
