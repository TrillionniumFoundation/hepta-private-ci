"""Independent exact counting for the binary storage and external-read theorem."""
import itertools, json, math, time, hashlib
from pathlib import Path


def direct(d,a,b,p,fee):
    total=reads=n1=0
    for i in range(a+1):
        for j in range(b-a+1):
            fac=math.comb(a,i)*math.comb(b-a,j)
            for k in range(d-b+1):
                mult=fac*math.comb(d-b,k); ones=i+j+k
                m0=32*ones-p*i+fee*a
                m1=32*(d-ones)-p*(b-i-j)+fee*b
                if (m1,b)<(m0,a):
                    total+=m1*mult;reads+=b*mult;n1+=mult
                else:
                    total+=m0*mult;reads+=a*mult
    return total,reads,n1


def unrestricted(d,prices):
    best=[None]*len(prices)
    for config in itertools.product(range(8),repeat=d):
        xor,u,v=[sum((1<<j) for j,s in enumerate(config) if s&k) for k in (4,2,1)]
        a,b=u.bit_count(),v.bit_count()
        results=[[0,0] for _ in prices]
        for word in range(1<<d):
            err0=32*word.bit_count();err1=32*(word^xor).bit_count()
            can0=(word&u).bit_count();can1=((word^xor)&v).bit_count()
            for k,(p,fee) in enumerate(prices):
                loss,reads=min((err0-p*can0+fee*a,a),(err1-p*can1+fee*b,b))
                results[k][0]+=loss;results[k][1]+=reads
        for k,row in enumerate(results):
            if best[k] is None or row<best[k]:best[k]=row
    return best


def main():
    t=time.monotonic();cpu=time.process_time();data=Path('nested-spectrum.json').read_bytes();result=json.loads(data)
    prices=result['price_grid']; dims=result['dims'];rows=result['rows']
    by={(r['d'],r['availability'],r['fee']):r for r in rows}
    assert len(by)==len(rows)==len(dims)*len(prices)
    small={d:unrestricted(d,prices) for d in dims if d<=4}
    seen=complete=checked=analytical=literal_better=0
    for r in rows:
        d,p,fee=r['d'],r['availability'],r['fee']
        pair=(r['total_risk'],r['total_attempts'])
        a,b=r['smaller_read'],r['larger_read']
        assert direct(d,a,b,p,fee)==(*pair,r['message1_words'])
        if d<=16:
            choices=((u,v) for u in range(d+1) for v in range(u,d+1))
            complete+=1
        else:
            choices=sorted(set([(a,b),(0,0),(0,d),(d,d),(d-1,d-1),(d//3,2*d//3),(0,min(1,d))]))
        for u,v in choices:
            candidate=direct(d,u,v,p,fee)
            assert (*pair,a,b)<=(*candidate[:2],u,v)
            checked+=1
        n=2**d
        if d<=4:assert list(pair)==small[d][prices.index([p,fee])];seen+=1
        if 2*fee>=p:
            assert pair==(32*d*(2**(d-1)-math.comb(d-1,(d-1)//2)),0);analytical+=1
        if (p,fee)==(32,0):
            assert pair==(0,(d-1)*n);analytical+=1
        literal=(n*(d-1)*(16 if 2*fee>=p else (32-p)//2+fee),0 if 2*fee>=p else n*(d-1))
        assert pair<=literal
        literal_better+=pair<literal
    report=dict(passed=True,rows=len(rows),unrestricted_price_points=seen,
                unrestricted_configurations=sum(8**d for d in small),all_nested_independent_price_points=complete,
                binomial_candidate_checks=checked,analytic_certificates=analytical,strictly_above_literal_in_lexicographic_utility=literal_better,
                original_sha256=hashlib.sha256(data).hexdigest(),wall=time.monotonic()-t,cpu=time.process_time()-cpu)
    Path('nested-independent.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)


if __name__=='__main__':main()
