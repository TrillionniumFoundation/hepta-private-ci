"""Quick public consistency checks. With a local archive, regenerate every result."""
from pathlib import Path
import sys
import json
import math

HERE=Path(__file__).resolve().parent

def read(key):
    def invalid(x): raise ValueError(x)
    return json.loads((HERE/(key+'.json')).read_text(),parse_constant=invalid)

def audit():
    b,w,g,m=[read(x) for x in ('bounds','witness','grid','matched')]
    assert set(b)=={'independent_delete','cash_delete','lost','late','changes','odd','pair',
                    'linear_eighth','linear_flat','linear_scrambled',
                    'any_lag_linear_prior','any_lag_linear_flat','any_lag_linear_scrambled','any_lag_linear_eighth'}
    for key,v in b.items():
        n=1
        assert v['domain']==[0,0,8] and v['depth']==len(v['reasons'])-1
        for row in v['reasons']:
            assert len(row)==11 and min(row)>=0 and sum(row)==n
            n=4*row[0]
        assert v['excludes_all'] and n==v['remaining']==0 and v['first'] is None
    assert b['changes']['rule'][-1]+1==w['changes']['all_changes']==306
    assert b['lost']['rule'][1]+1==w['lost']['old_lost']==6
    assert b['late']['rule'][2]+1==w['lost']['test']['lost']==4
    assert math.log(2)<b['pair']['threshold']<w['pair']['test']['pair']<.694163
    for v in w.values():
        assert v['radius']>0 and v['C']['hour'][0]==v['F']['hour'][0]==12
        assert min(v[x]['hour'][1] for x in 'CF')==0
        assert all(min(v[x]['worst_cash_hour_day'][:2])>0 for x in 'CF')
    assert all(w['classification'][x]['day']==[12,0] for x in 'CF')
    assert g['even']['by_C']['xy']==w['C_even']['xy']
    assert all(t['points']==16641 and t['both_delete']==t['survivors']==0 for t in g.values())
    assert [g[k]['both'] for k in ['linear_prior','even','linear','linear_flat','linear_eighth','linear_scrambled']]==[250,1512,0,0,332,0]
    assert m['direct_labels']==m['adam_labels']
    assert m['adam_cross_entropy']['gaps_ls_ce'][1]<2e-7
    assert m['noop']['test']['hits']==9 and m['adam_cross_entropy']['test']['hits']==60
    return b,w,g,m

def full(path,expected):
    import solve,witness,grid,matched
    from common import load,np,score_actions,calc
    def regenerate(obj,ref):
        assert json.loads(json.dumps(obj,allow_nan=False))==ref
    b,w,g,m=expected
    regenerate(solve.prove(path),b)
    regenerate(witness.run(path),w)
    regenerate(matched.run(path),m)
    c,d,h=load(path)
    v=solve.tangent(c,h,w['pair']['xy'])[1]
    assert abs(v-w['pair']['test']['pair'])<1e-13
    # Differential point tests for the C++ action relaxation and integer DP.
    rng=np.random.default_rng(981772)
    q=np.vstack(([x['xy'] for x in w.values()],rng.integers(-8192,8193,(512,2))/1024))
    boxes=np.ascontiguousarray(np.c_[q,np.zeros(len(q))])
    fun=solve.library()
    data=solve.problem(c,d,h)
    paths=np.vstack([score_actions(d,c.a.z0[None]+np.einsum('sja,ka->ksj',h,t)) for t in np.array_split(q,4)])
    C=calc(paths[:,30:60],d['Y_pay'][120:240])
    F=calc(paths[:,60:],d['Y_pay'][240:])
    valid=(C[:,0]==12)&(F[:,0]==12)
    assert valid[:len(w)].all()
    pred=np.zeros(len(q),np.int32)
    fun(*data,0,348,348,348,len(q),boxes,pred)
    assert np.array_equal(pred==0,valid)
    regenerate(grid.experiment(path),g)

if __name__=='__main__':
    if not __debug__:raise SystemExit('need assertions')
    refs=audit()
    if len(sys.argv)>1:full(Path(sys.argv[1]),refs)
    print('PASS', 'regenerated' if len(sys.argv)>1 else 'manifest')
