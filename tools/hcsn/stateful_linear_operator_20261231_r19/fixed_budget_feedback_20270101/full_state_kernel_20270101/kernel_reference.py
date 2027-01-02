"""Independent count-labelled hybrid kernels; no candidate physical imports."""
from fractions import Fraction
import itertools
import math

import mpmath as mp
import numpy as np

NUMERIC_STATS={'positive_cdf_mp_fallbacks':0}


def q(value):
    return Fraction(value)


def first_cdf(beta, D, x, t):
    if t <= 0:
        return 0.0
    scale=math.sqrt(4*D*t)
    value=.5*math.erfc((x-beta*t)/scale)+.5*math.exp(beta*x/D)*math.erfc((x+beta*t)/scale)
    if value>0:return np.longdouble(value)
    NUMERIC_STATS['positive_cdf_mp_fallbacks']+=1
    with mp.workdps(75):
        b,d,v,u=map(mp.mpf,(beta,D,x,t));scale=mp.sqrt(4*d*u)
        positive=(mp.erfc((v-b*u)/scale)+mp.exp(b*v/d)*mp.erfc((v+b*u)/scale))/2
        value=np.longdouble(mp.nstr(positive,50))
    if not value>0:raise ArithmeticError('positive independent CDF outside longdouble range')
    return value


def hit_density(beta,D,x,t):
    if t <= 0:
        return 0.0
    exponent=math.log(x)-.5*math.log(4*math.pi*D)-1.5*math.log(t)-(x-beta*t)**2/(4*D*t)
    value=np.exp(np.longdouble(exponent))
    if not value>0:raise ArithmeticError('positive independent hit density outside longdouble range')
    return value


def active_layer(beta,D,x,a,h,elapsed,n,y):
    t=elapsed-n*h
    if t <= 0:
        return 0.0
    if n==0:
        first,second=abs(y-x),y+x
        drift=beta*(x-y)/(2*D)
    else:
        distance=x+(n-1)*a
        first,second=distance+abs(y-a),distance+y+a
        drift=beta*(distance+a-y)/(2*D)
    exponent=drift-beta*beta*t/(4*D)-first*first/(4*D*t)
    value=np.exp(np.longdouble(exponent))/np.sqrt(np.longdouble(4*math.pi*D*t))*-np.expm1(np.longdouble(-(second*second-first*first)/(4*D*t)))
    if not value>0:raise ArithmeticError('positive independent active density outside longdouble range')
    return value


def root_reference(problem,dual):
    with mp.workdps(75):
        exact=lambda v: mp.mpf(q(v).numerator)/q(v).denominator
        def cdf(b,D,x,t):
            if t<=0:return mp.mpf(0)
            scale=mp.sqrt(4*D*t)
            return (mp.erfc((x-b*t)/scale)+mp.exp(b*x/D)*mp.erfc((x+b*t)/scale))/2
        laws=[];bounds=[]
        for cell in problem['cells']:
            b,D,a,h=[exact(cell[k]) for k in ('beta','diffusion','reset','refractory')]
            active=cell['kind']=='active'; x=exact(cell['coordinate']) if active else a
            delay=mp.mpf(0) if active else h-exact(cell['coordinate'])
            available=max(mp.mpf(0),exact(problem['duration'])-delay)
            K=0 if not available else int(mp.floor(available/h))+1
            tail=[mp.mpf(1)]+[cdf(b,D,x+(k-1)*a,available-(k-1)*h) for k in range(1,K+1)]+[mp.mpf(0)]
            laws.append([tail[k]-tail[k+1] for k in range(K+1)]);bounds.append(K)
        lam=exact(problem['temperature']);n0=[c['count'] for c in problem['cells']]
        entries=[];costs=[]
        for counts in itertools.product(*(range(k+1) for k in bounds)):
            cost=sum(exact(c)*k for c,k in zip(problem['hit_costs'],counts))
            for i,j,c in problem['pair_costs']:
                cost+=exact(c)*(n0[i]*counts[j]+n0[j]*counts[i]+counts[i]*counts[j])
            bad=problem['resource_initial']+sum(w*k for w,k in zip(problem['resource_weights'],counts))>problem['resource_budget']
            total=cost+exact(dual)*bad; p=mp.fprod(row[k] for row,k in zip(laws,counts))
            entries.append((p*mp.exp(-total/lam),bad));costs.append(total)
        H=mp.fsum(x for x,b in entries);risk=mp.fsum(x for x,b in entries if b)/H
        V=exact(problem['terminal_cost'])-lam*mp.log(H)
        return dict(H=float(H),risk=float(risk),value=float(V-exact(dual)*risk),penalized=float(V),
                    H_mp=mp.nstr(H,60),risk_mp=mp.nstr(risk,60),value_mp=mp.nstr(V-exact(dual)*risk,60),
                    likelihood_upper=float(mp.exp(-min(costs)/lam)/H),root_bounds=bounds,
                    passive_counts=[[float(v) for v in row] for row in laws])


def physical_nodes(cell,split,remaining,order,upper):
    b,D,a,h=[float(cell[k]) for k in ('beta','diffusion','reset','refractory')]
    delay=Fraction(0) if cell['kind']=='active' else q(h)-q(cell['coordinate'])
    available=q(split)-delay
    if available<=0:
        kind='active' if available==0 else 'refractory'
        coordinate=a if available==0 else float(q(cell['coordinate'])+q(split))
        return [dict(kind=kind,coordinate=coordinate,added_count=0,weight=1.,layer='atom')],0.
    elapsed=float(available);x=float(cell['coordinate']) if cell['kind']=='active' else a
    K=available.numerator//available.denominator if h==1 else int(available//q(h))
    nodes=[];tail=0.;abscissae,weights=np.polynomial.legendre.leggauss(order)
    def integrate(lo,hi,kind,n,density,layer):
        for r,w in zip(abscissae,weights):
            coordinate=float((lo+hi)/2+(hi-lo)/2*r)
            weight=float((hi-lo)/2*w)*density(coordinate)
            nodes.append(dict(kind=kind,coordinate=coordinate,added_count=n,weight=weight,layer=layer))
    for n in range(K+1):
        t=float(available-n*q(h))
        if t<=0:continue
        density=lambda y,n=n:active_layer(b,D,x,a,h,elapsed,n,y)
        integrate(0.,a,'active',n,density,f'active_{n}_left')
        integrate(a,upper,'active',n,density,f'active_{n}_right')
        if n==0:
            tail+=.5*math.erfc((upper-x+b*t)/math.sqrt(4*D*t))
        else:
            d=x+(n-1)*a
            tail+=math.exp(b*d/D)*.5*math.erfc((upper+d-a+b*t)/math.sqrt(4*D*t))
    for n in range(1,K+2):
        high=min(q(h),available-(n-1)*q(h))
        if high<=0:continue
        cuts={0.,float(high)}
        for k in range(1,8):
            cut=k*q(h)-q(remaining)
            if 0<cut<high:cuts.add(float(cut))
        cuts=sorted(cuts);d=x+(n-1)*a
        def density(z,n=n,d=d):return hit_density(b,D,d,float(available-(n-1)*q(h)-q(z)))
        for lo,hi in zip(cuts,cuts[1:]):integrate(lo,hi,'refractory',n,density,f'age_{n}')
    return nodes,tail


def future_probabilities(cell,nodes,remaining):
    b,D,a,h=[float(cell[k]) for k in ('beta','diffusion','reset','refractory')]
    K=int(q(remaining)//q(h))+1 if remaining else 0
    rows=[]
    for node in nodes:
        active=node['kind']=='active';x=node['coordinate'] if active else a
        available=q(remaining) if active else q(remaining)-q(h)+q(node['coordinate'])
        tails=[1.]+[first_cdf(b,D,x+(k-1)*a,float(available-(k-1)*q(h))) for k in range(1,K+1)]+[0.]
        rows.append([tails[k]-tails[k+1] for k in range(K+1)])
    result=np.asarray(rows,dtype=np.longdouble)
    if not np.all(np.isfinite(result)) or np.any(result<0):raise ArithmeticError('invalid independent future probabilities')
    return result


def continuation(problem,dual,left,right,remaining):
    p0=future_probabilities(problem['cells'][0],left,remaining)
    p1=future_probabilities(problem['cells'][1],right,remaining)
    n0=np.asarray([n['added_count'] for n in left],dtype=float)[:,None]
    n1=np.asarray([n['added_count'] for n in right],dtype=float)[None,:]
    roots=[c['count'] for c in problem['cells']]; fees=problem['hit_costs'];J=problem['pair_costs'][0][2]
    def potential(x,y):return fees[0]*x+fees[1]*y+J*(roots[0]*y+roots[1]*x+x*y)
    paid=potential(n0,n1); H=np.zeros(paid.shape,dtype=np.longdouble);badmass=np.zeros(paid.shape,dtype=np.longdouble)
    for k in range(p0.shape[1]):
        for l in range(p1.shape[1]):
            cost=potential(n0+k,n1+l)-paid
            bad=problem['resource_initial']+problem['resource_weights'][0]*(n0+k)+problem['resource_weights'][1]*(n1+l)>problem['resource_budget']
            mass=p0[:,k,None]*p1[None,:,l]*np.exp(-(cost+dual*bad)/problem['temperature'])
            H+=mass;badmass+=mass*bad
    risk=badmass/H; logH=np.log(H)
    original=problem['terminal_cost']-problem['temperature']*logH-dual*risk
    return dict(H=H,logH=logH,risk=risk,original=original,paid=paid)
