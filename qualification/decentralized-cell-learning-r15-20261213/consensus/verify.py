"""Reproduce R15 delayed-delivery controls and check the previously frozen sources."""
import argparse
from itertools import product
import json
from pathlib import Path

from delayed import (F, P, Q, finite, growth, risk_bounds, root, round_out, scale,
                     tail_certificate, vertices)
import delivery
import outages
import source

if not __debug__:
    raise RuntimeError('run with assertions enabled')


def policy_solution(p, q, delay, upper, choices):
    """Dense linear solve at each stationary policy. Enumerate every busy-slot word."""
    rows=[]
    for d,t in enumerate(choices,1):
        row=[F(int(d==k)) for k in range(1,upper)]+[F(0)]
        for x,y in product(range(2),repeat=2):
            a = [[1-p-q+t,q-t],[p-t,t]][x][y]
            for trail in product(range(2),repeat=(delay-1)*y):
                paid=x
                w=a
                for bit in trail:
                    w*=p if bit else 1-p
                    paid+=bit
                if paid>=d:
                    row[-1]+=w
                elif d-paid+y<upper:
                    row[d-paid+y-1]-=w
        rows.append(row)
    for i in range(upper-1):
        row=rows[i]
        rows[i]=[v/row[i] for v in row]
        for j,r in enumerate(rows):
            if j!=i:
                rows[j]=[u-r[i]*v for u,v in zip(r,rows[i],strict=True)]
    return [r[-1] for r in rows]


def checks(coupling, quality):
    dense,policies,tails,lowers=0,0,0,0
    for p,q in [(P,Q),(F(2,5),F(4,5)),(F(1,4),F(1,2)),(F(1,3),F(2,3))]:
        for delay in range(1,5):
            for cap in (2,3,4,5):
                u,_=scale(p,q,delay,cap)
                scores=[]
                for chosen in product(vertices(p,q),repeat=cap-1):
                    scores.append(policy_solution(p,q,delay,cap,chosen))
                    policies+=1
                assert [1-x/u[-1] for x in u[1:-1]]==list(map(max,zip(*scores,strict=True)))
                dense+=cap-1
    for den in (5,10):
        for a in range(1,den):
            for b in range(a+1,den):
                p,q=F(a,den),F(b,den)
                for delay in range(1,7):
                    z=root(p,q,delay)
                    u,policy=scale(p,q,delay,70)
                    cert=tail_certificate(p,q,delay,u,policy)
                    if z:
                        for d in (1,2,5):
                            lo,hi=risk_bounds(u,z[0],d)
                            assert lo<=hi<=1
                            assert finite(p,q,delay,6,d)<=hi
                            if delay==1:
                                assert lo<=coupling.infinite(p,q,d)<=hi
                            if cert:
                                assert lo<=1-u[d]/cert[-1]<=hi
                                tails+=1
                        if cert:
                            m, coeff, limit=cert
                            assert u[-1]<limit and 'H' not in policy[m:]
                            diff=[v-w for v,w in zip(u[1:],u)]
                            for i in range(m,len(diff)):
                                assert diff[i]==sum(c*diff[i-j] for j,c in enumerate(coeff,1))
                    else:
                        assert cert is None
                    for m in (1,2,5):
                        assert growth(p,q,delay,6,m)==finite(p,q,delay,6,mode='growth',minimum=m)
                        lowers+=1
    for n,m,beta,stock,r in [(32,12,0,0,F(5,8)),(14,6,4,3,F(2,3))]:
        raw,_=quality.robust(n,4,13,20,lambda i,j: j<m or 2*i+stock>r*(2*j-beta))
        assert finite(P,Q,1,n,mode='quality',minimum=m,ratio=r,deficit=beta,stock=stock)==F(raw,20**n)
    return dict(dense_policy_solves=policies,distances_checked=dense,
                exact_tail_intersections=tails,binomial_checks=lowers,r13_quality=2)


def case(delay):
    u,policy=scale(P,Q,delay,217)
    z=root(P,Q,delay)
    cert=tail_certificate(P,Q,delay,u,policy)
    update=dict(delay=delay,progress_rate=str(Q/(1+Q*(delay-1))),
                finite_32={},initial_gap=7)
    for name in ('prefix','growth','quality','joint'):
        score=finite(P,Q,delay,32,7,name,0 if name=='prefix' else 12,F(5,8))
        update['finite_32'][name]=str(score)
    assert F(update['finite_32']['growth'])==growth(P,Q,delay,32,12)
    if z is None:
        assert delay==5
        update.update(lifetime='1',lifetime_rounded=['1','1'])
        return update
    m,coeff,limit=cert
    risk=1-u[7]/limit
    lo,hi=risk_bounds(u,z[0],7)
    assert lo<=risk<=hi and hi-lo<F(1,10**18)
    thresholds={}
    spent=F(0)
    d=1
    for k in range(1,10001):
        cap=F(1,10000*k*(k+1))
        while 1-u[d]/limit>cap:
            d+=1
        assert 1-u[d]/limit<=cap<1-u[d-1]/limit
        spent+=1-u[d]/limit
        if k in (1,10,100,1000,10000):
            thresholds[k]=d
    assert spent<=F(1,10001)
    update.update(lifetime=str(risk),lifetime_rounded=round_out(risk,risk),
                  enclosures_217=round_out(lo,hi,18),root_bracket=round_out(*z),
                  policy_first_8=policy[:8],certificate_at=m,
                  recurrence=list(map(str,coeff)),scale_limit=str(limit),
                  minimum_gap_by_registration=thresholds,
                  first_10000_spent=round_out(spent,spent))
    return update


def main():
    args=argparse.ArgumentParser()
    args.add_argument('--chain',type=Path)
    args.add_argument('--emit',action='store_true')
    opts=args.parse_args()
    coupling, frontier, quality, manifest=source.hepta()
    if opts.chain:
        rows=source.compare(opts.chain,manifest)
        print('Chain 37 files at',source.REV,'with retained Cargo.lock drift')
        print('Results from the original joint checker',json.dumps(rows,sort_keys=True))
    answer=dict(scope='conditional finite-state model',qualification='HOLD_NO_GO',
                actual_lifetime_failure_bound=None,native_to_model_proved=False,
                activation=False,pauses=outages.verify(),checks=checks(coupling,quality),pipeline=delivery.controls(frontier),
                examples=[case(d) for d in range(1,6)])
    raw=json.dumps(answer,sort_keys=True,indent=2)+'\n'
    if opts.emit:
        print(raw,end='')
    else:
        assert raw==(source.HERE/'results.json').read_text()
        print('Exact results match, original qualification remains HOLD_NO_GO.')


if __name__=='__main__':
    main()
