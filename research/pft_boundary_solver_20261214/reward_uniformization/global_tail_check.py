"""90-digit check of the identical-generator global substep bounds.

The protocol is fixed in source: 4 rational cases * 4 substep counts *
6 truncation orders. This checks exact-arithmetic expressions numerically;
it is not a floating-point enclosure or a native HCSN execution.
"""

import argparse
import hashlib
import json
from pathlib import Path
import platform
import sys
import time

import mpmath as mp


def problems():
    return [
        ("conservative", [[-2, 2], [1, -1]], [[1, -2], [3, 1]],
         [[-1, 1], [0, 0]], [[mp.mpf(1)/5, 0], [0, -mp.mpf(1)/7]],
         [[mp.mpf(2)/3, mp.mpf(1)/3]], [[mp.mpf(1)/7, -mp.mpf(1)/5]], 4, mp.mpf(3)/5),
        ("killed", [[-3, 2], [1, -2]], [[1], [-3]],
         [[0, mp.mpf(1)/3], [-mp.mpf(1)/5, 0]], [[mp.mpf(1)/5], [0]],
         [[mp.mpf(2)/3, -mp.mpf(1)/3]], [[mp.mpf(1)/7, -mp.mpf(1)/5]], 4, mp.mpf(3)/5),
        ("growth", [[-1, 2], [1, -mp.mpf(1)/2]], [[1], [-2]],
         [[mp.mpf(1)/4, -mp.mpf(1)/3], [mp.mpf(1)/7, 0]], [[0], [mp.mpf(1)/9]],
         [[mp.mpf(2)/3, mp.mpf(1)/3]], [[mp.mpf(1)/7, -mp.mpf(1)/5]], 4, mp.mpf(3)/5),
        ("sharp_scalar", [[0]], [[1]], [[1]], [[0]], [[1]], [[0]], 1, mp.mpf(1)),
    ]


def fmt(value):
    return mp.nstr(value, 40)


def check_problem(item):
    name, q, r, e, dr, p, dp, rate, t = item
    q,r,e,dr,p,dp = map(mp.matrix, (q,r,e,dr,p,dp))
    rate=mp.mpf(rate)
    n,s = q.rows,r.cols
    d=n+s
    a,da = mp.zeros(d),mp.zeros(d)
    for i in range(n):
        for j in range(n):
            a[i,j],da[i,j]=q[i,j],e[i,j]
        for j in range(s):
            a[i,n+j],da[i,n+j]=r[i,j],dr[i,j]
    doubled=mp.zeros(2*d)
    for i in range(d):
        for j in range(d):
            doubled[i,j]=doubled[d+i,d+j]=t*a[i,j]
            doubled[i,d+j]=t*da[i,j]
    ee=mp.expm(doubled)
    x0=mp.matrix([[*list(p),*([0]*s)]])
    dx0=mp.matrix([[*list(dp),*([0]*s)]])
    exact=x0*ee[:d,:d]
    dexact=dx0*ee[:d,:d]+x0*ee[:d,d:]
    transition=mp.eye(d)+a/rate
    dtransition=da/rate
    base=mp.eye(n)+q/rate
    c=max(mp.mpf(1),max(sum(abs(base[i,j]) for j in range(n)) for i in range(n)))
    growth=mp.exp((c-1)*rate*t)
    pn,vn=sum(abs(x) for x in p),sum(abs(x) for x in dp)
    en=max(sum(abs(e[i,j]) for j in range(n)) for i in range(n))
    rn,dn=max(abs(x) for x in r),max(abs(x) for x in dr)
    rows=[]
    for m in (1,2,4,8):
        z=rate*t/m
        mu=c*z
        def cdf(k):
            if k<0:
                return mp.mpf(0)
            return mp.gammainc(k+1,mu,mp.inf)/mp.factorial(k)
        for order in (0,1,2,4,8,16):
            x,dx=x0.copy(),dx0.copy()
            for _ in range(m):
                term,dterm=x.copy(),dx.copy()
                w=mp.exp(-z)
                total,dtotal=w*term,w*dterm
                for k in range(1,order+1):
                    dterm,term=dterm*transition+term*dtransition,term*transition
                    w*=z/k
                    total,dtotal=total+w*term,dtotal+w*dterm
                x,dx=total,dtotal
            f0,f1,f2=cdf(order),cdf(order-1),cdf(order-2)
            t0=1-f0**m
            t1=1-f1*f0**(m-1)
            t2=1-f2 if m==1 else 1-(f2*f0**(m-1)/m+(mp.mpf(m-1)/m)*f1*f1*f0**(m-2))
            errors=[sum(abs(x[j]-exact[j]) for j in range(n)),
                    sum(abs(dx[j]-dexact[j]) for j in range(n)),
                    max(abs(x[n+j]-exact[n+j]) for j in range(s)),
                    max(abs(dx[n+j]-dexact[n+j]) for j in range(s))]
            bounds=[pn*growth*t0,
                    growth*(vn*t0+pn*t*en*t1),
                    pn*growth*t*rn*t1,
                    growth*(t*(vn*rn+pn*dn)*t1+mp.mpf(1)/2*pn*t*t*en*rn*t2)]
            margin=mp.mpf('1e-75')*max(mp.mpf(1),*errors,*bounds)
            row={'case':name,'substeps':m,'order':order,'c':fmt(c),
                 'errors':list(map(fmt,errors)),'bounds':list(map(fmt,bounds)),
                 'tails':list(map(fmt,(t0,t1,t2))),
                 'comparison_margin':fmt(margin),
                 'raw_largest_positive_excess':fmt(max(mp.mpf(0),*(err-bound for err,bound in zip(errors,bounds)))),
                 'bound_comparison_pass':all(err<=bound+margin for err,bound in zip(errors,bounds))}
            if name=='sharp_scalar':
                sharp=[abs(errors[0]-t0),abs(errors[2]-t*t1),abs(errors[3]-t*t*t2/2)]
                row['sharp_equality_errors']=list(map(fmt,sharp))
                row['sharp_equalities_pass']=all(err<=margin for err in sharp)
            rows.append(row)
    return rows


def noncommuting_check():
    """One fixed two-stage problem; no additional parameter-grid sweep."""
    n,s,rate,h,order=2,1,mp.mpf(2),mp.mpf(2)/5,3
    data=[
        ([[-1,1],[0,0]],[[1],[0]],
         [[-mp.mpf(1)/3,mp.mpf(1)/3],[0,0]],[[mp.mpf(1)/7],[0]]),
        ([[0,0],[2,-2]],[[0],[1]],
         [[0,0],[mp.mpf(1)/5,-mp.mpf(1)/5]],[[0],[-mp.mpf(1)/11]]),
    ]
    initial=mp.matrix([[mp.mpf(2)/3,mp.mpf(1)/3,0]])
    dinitial=mp.matrix([[mp.mpf(1)/9,-mp.mpf(1)/9,0]])
    d=n+s
    generators=[]
    directions=[]
    qs=[]
    c=mp.mpf(1)
    rn=dn=en=mp.mpf(0)
    exact_product=mp.eye(2*d)
    x,dx=initial.copy(),dinitial.copy()
    for q,r,e,dr in data:
        q,r,e,dr=map(mp.matrix,(q,r,e,dr))
        qs.append(q)
        base=mp.eye(n)+q/rate
        c=max(c,max(sum(abs(base[i,j]) for j in range(n)) for i in range(n)))
        rn=max(rn,max(abs(v) for v in r))
        dn=max(dn,max(abs(v) for v in dr))
        en=max(en,max(sum(abs(e[i,j]) for j in range(n)) for i in range(n)))
        a,da=mp.zeros(d),mp.zeros(d)
        for i in range(n):
            for j in range(n):
                a[i,j],da[i,j]=q[i,j],e[i,j]
            a[i,n],da[i,n]=r[i,0],dr[i,0]
        generators.append(a)
        directions.append(da)
        doubled=mp.zeros(2*d)
        for i in range(d):
            for j in range(d):
                doubled[i,j]=doubled[d+i,d+j]=h*a[i,j]
                doubled[i,d+j]=h*da[i,j]
        exact_product=exact_product*mp.expm(doubled)
        transition=mp.eye(d)+a/rate
        dtransition=da/rate
        term,dterm=x.copy(),dx.copy()
        weight=mp.exp(-rate*h)
        total,dtotal=weight*term,weight*dterm
        for k in range(1,order+1):
            dterm,term=dterm*transition+term*dtransition,term*transition
            weight*=rate*h/k
            total,dtotal=total+weight*term,dtotal+weight*dterm
        x,dx=total,dtotal
    exact=initial*exact_product[:d,:d]
    dexact=dinitial*exact_product[:d,:d]+initial*exact_product[:d,d:]
    errors=[sum(abs(x[j]-exact[j]) for j in range(n)),
            sum(abs(dx[j]-dexact[j]) for j in range(n)),
            abs(x[n]-exact[n]),abs(dx[n]-dexact[n])]
    m,t=len(data),len(data)*h
    mu=c*rate*h
    cdf=lambda k: mp.mpf(0) if k<0 else mp.gammainc(k+1,mu,mp.inf)/mp.factorial(k)
    f0,f1,f2=cdf(order),cdf(order-1),cdf(order-2)
    t0=1-f0**m
    t1=1-f1*f0**(m-1)
    t2=1-(f2*f0**(m-1)/m+mp.mpf(m-1)/m*f1*f1*f0**(m-2))
    growth=mp.exp((c-1)*rate*t)
    pn,vn=sum(abs(v) for v in initial),sum(abs(v) for v in dinitial)
    bounds=[pn*growth*t0,growth*(vn*t0+pn*t*en*t1),
            pn*growth*t*rn*t1,growth*(t*(vn*rn+pn*dn)*t1+pn*t*t*en*rn*t2/2)]
    margin=mp.mpf('1e-75')*max(mp.mpf(1),*errors,*bounds)
    qcomm=qs[0]*qs[1]-qs[1]*qs[0]
    average=initial*mp.expm(h*(generators[0]+generators[1]))
    reversed_value=initial*mp.expm(h*generators[1])*mp.expm(h*generators[0])
    average_gap=max(abs(exact[j]-average[j]) for j in range(d))
    reverse_gap=max(abs(exact[j]-reversed_value[j]) for j in range(d))
    return {'name':'two_noncommuting_generators','substeps':m,'order':order,
            'generator_commutator':[[fmt(qcomm[i,j]) for j in range(n)] for i in range(n)],
            'errors':list(map(fmt,errors)),'bounds':list(map(fmt,bounds)),
            'comparison_margin':fmt(margin),
            'raw_largest_positive_excess':fmt(max(mp.mpf(0),*(err-bound for err,bound in zip(errors,bounds)))),
            'ordered_vs_averaged_exponential_linf':fmt(average_gap),
            'ordered_vs_reversed_exponential_linf':fmt(reverse_gap),
            'bound_comparison_pass':all(err<=bound+margin for err,bound in zip(errors,bounds)),
            'noncommuting_and_order_matters':any(qcomm) and average_gap>mp.mpf('1e-3') and reverse_gap>mp.mpf('1e-3')}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    mp.mp.dps=90
    started=time.perf_counter()
    rows=[row for problem in problems() for row in check_problem(problem)]
    switched=noncommuting_check()
    criteria={'all_96_bounds':len(rows)==96 and all(r['bound_comparison_pass'] for r in rows),
              'all_24_scalar_equalities':all(r.get('sharp_equalities_pass',True) for r in rows)
                    and sum(r['case']=='sharp_scalar' for r in rows)==24,
              'one_noncommuting_piecewise_case':switched['bound_comparison_pass']
                    and switched['noncommuting_and_order_matters']}
    source=Path(__file__).resolve()
    report={'schema':'hepta-global-substep-reward-tail-v1',
            'scope':'Fixed plans for raw augmented repeated polynomial: 96 identical-generator cases and one noncommuting piecewise case; no rounding enclosure.',
            'precision_decimal_digits':90,
            'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
            'execution':{'python':sys.version,'platform':platform.platform(),'mpmath':mp.__version__,
                         'elapsed_seconds':time.perf_counter()-started},
            'cases':97,'criteria':criteria,'passed':all(criteria.values()),
            'maximum_raw_positive_excess':fmt(max(mp.mpf(r['raw_largest_positive_excess']) for r in rows)),
            'rows':rows,'noncommuting_case':switched}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='rows'},indent=2))
    if not report['passed']:
        raise SystemExit(1)


if __name__=='__main__':
    main()
