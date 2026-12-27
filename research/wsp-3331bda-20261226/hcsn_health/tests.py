"""Portable arithmetic, response-assembly and report tests without any dataset."""
from select_edits import *


def arithmetic():
    rng=np.random.default_rng(48761190)
    n=17
    y=rng.integers(0,10,n)
    W=rng.normal(size=(9,10))
    f=rng.normal(size=(9,n,8))
    p=rng.integers(0,9,size=(25,4))
    a=gather(f,p).reshape(len(p),n,8)
    for q,trial in zip(p,a):
        manual=f[0].copy()
        for j,slot in enumerate(q):
            manual[:,[j,j+4]]=f[slot][:,[j,j+4]]
        assert np.array_equal(trial,manual)
    z=logits(f[0],W)
    expected=np.array([np.log(np.exp(v).sum())-v[o]for v,o in zip(z,y)])
    assert np.max(abs(expected-losses(z,y)))<1.e-13
    _,ce=best(f,W,y,ALL)
    _,relaxed=first_order(f,W,y)
    assert ce<=relaxed<=score(z,y)['ce']+1e-13
    fake=replace(bytes(1526),np.r_[np.zeros(76),W.ravel()])
    for family in ('cross','local'):
        assert all(np.array_equal(readout(edit(fake,family,r)),W)for r in p)
    new,ids=head_gradient(fake,f[0],y)
    assert len(ids)<=4 and score(logits(f[0],readout(new)),y)['ce']<score(z,y)['ce']
    assert params(new)[:76].tobytes()==params(fake)[:76].tobytes()
    print('Independent tests passed')


def reports():
    p=json.loads((HERE/'plan.json').read_text())
    d=json.loads((HERE/'diagnostic.json').read_text())
    assert d['plan']==sha((HERE/'plan.json').read_bytes()) and commit_hashes()==p['code']
    assert p['n']==746 and d['n']==5253 and p['ids']!=d['ids']
    for i,name in enumerate(TAGS):
        for head in ('original','newton'):
            plan=p['plans'][name][head]
            raw=d['results'][name][head]
            base=raw['base']
            phases=d['mechanism'][name]
            if head=='newton':assert base['all_fit']['hits']==(4940,5536)[i]
            assert phases['same'][head]['dce']==0
            assert phases['same']['state']['events_shift']==0
            for key in ('local','cross','linear','readout'):
                assert 0<=plan[key]['words']<=4
                assert plan[key]['ce']<=plan['base']['ce']+1e-12
                assert raw[key]['all_fit']['hits']==plan[key]['hits']+raw[key]['hits']
            assert plan['cross']['ce']<=plan['linear']['ce']+1e-12
            for row in list(raw.values())+[a[head]for a in phases.values()]:
                assert row['hits']==base['hits']+row['win']-row['loss']
                assert row['win']+row['loss']<=row['changed']<=d['n']
                assert abs(row['ce']-base['ce']-row['dce'])<1e-12
            for state in [v['state']for v in list(raw.values())+list(phases.values())]:
                assert state['max_mass']<1.e-9 and state['min_probability']>=0
    for head,table in d['gaps'].items():
        for op,g in table.items():
            left,right=[(d['results'][name][head][op]if op in d['results'][name][head]
                        else d['mechanism'][name][op][head])for name in TAGS]
            assert g['gap_hits']==right['hits']-left['hits']
            assert abs(g['dce']-(right['ce']-left['ce']))<1.e-12
            assert g['gap_hits_change']==g['gap_hits']-table['base']['gap_hits']
    z=json.loads((HERE/'decomposition.json').read_text())
    assert z['plan']==d['plan']
    for subset in ('P','D'):
        for tag in TAGS:
            for control,results in z[subset][tag].items():
                for head,item in results.items():
                    assert abs(sum(item['blocks'])-item['gain'])<1.e-12
                    if control.startswith('from_'):
                        assert abs(sum(item['rows'])-item['gain'])<1.e-12
                    if control=='from_'+head and subset=='D':
                        assert abs(item['gain']+d['results'][tag][head]['cross']['dce'])<1.e-12
    print('Plan and diagnostic reports verified')


if __name__=='__main__':
    arithmetic()
    reports()
