"""Check stored runs and independently enumerate the two-group estimator."""
import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import mean

BASE=Path(__file__).resolve().parent
SHA={'train':'d918f52bf61c868941f52f013e13de29c6e6dc19a39ab3d8e73597da7ff1ca44',
     'budget':'7d325bd0f07d9865bd5c7e5972532cfd59ae3178b00465d9049e54f90cf3b418'}


def read(name):
    raw=(BASE/(name+'.json')).read_bytes()
    assert hashlib.sha256(raw).hexdigest()==SHA[name]
    return json.loads(raw)


def equal(x,y):
    assert abs(x-y)<1e-11,(x,y)


def enumerate_grad(theta):
    # Four independent draws, three possible paths each. One projected feature.
    # By linearity the same identity holds for all 22 coordinates.
    weights=[math.exp(t*theta) for t in (-1,0,1)]
    p=[v/sum(weights) for v in weights]
    score=[k-1-(p[2]-p[0]) for k in range(3)]
    f=[.2-.15*theta,.4+.1*theta,.7+.06*theta]
    df=[-.15,.1,.06]
    y=.35
    value=sum(q*u for q,u in zip(p,f))
    dvalue=sum(q*(s*u+du) for q,u,du,s in zip(p,f,df,score))
    predicted=(value-y)**2
    correct=2*(value-y)*dvalue
    loss=grad=omit=0.
    for row in itertools.product(range(3),repeat=4):
        density=math.prod(p[i] for i in row)
        a,b=row[:2],row[2:]
        A,B=[mean(f[i] for i in group) for group in (a,b)]
        loss+=density*(A-y)*(B-y)
        for group,other in ((a,B),(b,A)):
            for i in group:
                omit+=.5*density*(other-y)*df[i]
                grad+=.5*density*(other-y)*(df[i]+score[i]*(f[i]-other))
    equal(loss,predicted)
    equal(grad,correct)
    assert abs(omit-grad)>.001
    return grad,omit


def check_metrics(v,oracle):
    assert sum(v['actions'])==96 and len(v['actions'])==6
    assert 0<=v['decision_agreement']<=96 and 0<=v['ece']<=1
    equal(v['risk'],math.log(v['moment'])/1.5)
    equal(v['moment_excess'],v['moment']-oracle['moment'])
    assert v['moment_excess']>=0 and v['joint_error']>=0
    for k in ('joint_error','marginal_rmse','ece','moment_mc_se','calibrate'):
        assert math.isfinite(v[k]) and v[k]>=0


def run():
    d=read('train')
    alt=read('budget')
    assert d['train_n']==d['test_n']==96 and d['epochs']==100
    assert d['teacher_paths']==4096 and d['test_paths']==512 and alt['budget']==6144
    assert d['masks']==[list(x) for x in itertools.product((0,1),repeat=4) if sum(x)==2]
    assert d['arms']==['timed','end','ordinary']
    check_metrics(d['constant'],d['oracle'])
    check_metrics(alt['original_teacher_against_independent'],alt['oracle'])
    for train_k in ('1','4'):
        for s in map(str,d['seeds']):
            group=d['runs'][train_k][s]
            assert set(group)==set(d['arms'])
            assert len({q['initial'] for q in group.values()})==1
            for arm,row in group.items():
                assert row['initial']!=row['training']['trained']
                assert [v[0] for v in row['training']['trace']]==[1,25,50,75,100]
                check_metrics(row['pre'],d['oracle'])
                assert row['after'][train_k]['joint_error']<row['pre']['joint_error']
                for k in ('1','4','8'):
                    a=row['after'][k]
                    b=alt['runs'][train_k][s][arm][k]
                    check_metrics(a,d['oracle'])
                    check_metrics(b,alt['oracle'])
                    assert b['paths']==6144//(int(k)+(10 if arm=='timed' else 0))
                    assert int(k)*b['paths']<=b['mean_pairs']<=b['max_pairs']<=6144
                    if arm!='timed':
                        assert b['max_pairs']==6144
                    if arm!='timed' and k=='1':
                        assert a['multiple']==0
    for label,report in [('equal paths',d),('random cap',alt)]:
        for train_k,g in report['runs'].items():
            for arm in d['arms']:
                for k in ('1','4','8'):
                    rows=[v[arm].get('after',v[arm])[k] for v in g.values()]
                    print(label,train_k,arm,k,*(round(mean(t[f] for t in rows),6)
                          for f in ('joint_error','ece','calibrate','moment','risk','seconds')))


if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('run with assertions enabled')
    for theta in (-.51,.19,.67):
        print('exact vs score omitted',enumerate_grad(theta))
    run()
