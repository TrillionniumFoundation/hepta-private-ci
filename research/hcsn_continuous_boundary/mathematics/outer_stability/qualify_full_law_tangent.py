"""Check the stationary-tangent coordinate formula by an alternate resolvent.

The independent susceptibility source is not modified. This script starts
the fixed-boundary regenerative process from an exponential active law,
then constructs the whole observation response from S=(j/v)(chi-pi).
"""
import hashlib
import json
from pathlib import Path
import sys

import mpmath as mp

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'upstream'))
from stationary import Contract
from susceptibility import response


def E(z,order=1):
    if z==0:return mp.mpf(1)/mp.factorial(order)
    return -mp.expm1(-z)/z if order==1 else (mp.expm1(-z)+z)/(z*z)


def values(b):
    v,D,r,q,a,tau=map(mp.mpf,['.5','.03125','.5','1','.2','.1'])
    g=a-b;k=2*r/(mp.sqrt(v*v+4*D*r)+v)
    delta=mp.exp(-r*tau);missing=-mp.expm1(-r*tau)
    H=mp.exp(-k*g);psi=2*H-H*H;amp=missing/(1-delta*psi)
    j=1/(tau+g/v);S=q/(r*k)*(2*k+mp.expm1(-2*k))
    intervention=q/r*(b+D*k/r)
    Va=intervention+q/(r*k)*(k*g+mp.expm1(-k*g))
    Ra=amp*psi
    return locals()


def stationary_pair(b):
    c=values(b)
    v,D,r,q,g,tau,k,j,S=(c[n] for n in ['v','D','r','q','g','tau','k','j','S'])
    def occupation(lam):return -mp.expm1(-lam*g)/(D*lam*lam+v*lam)
    Ay=g*g/(2*v)+D*g/v**2
    C=j/S*(q/(r*k)*(k*Ay+occupation(k)-g/v)
        +c['Va']*c['missing']/r-c['intervention']*tau)
    R=j*(c['amp']*(2*occupation(k)-occupation(2*k))+c['Ra']*c['missing']/r)
    return C,R


def alternate_response(s,b):
    c=values(b)
    v,D,r,q,g,tau,k,j,S=(c[n] for n in ['v','D','r','q','g','tau','k','j','S'])
    kz=2*s/(mp.sqrt(v*v+4*D*s)+v);d=1/(v+D*kz)
    Hs=mp.exp(-kz*g);delay=mp.exp(-s*tau);K=delay*Hs
    hit_chi=v*d;events_chi=hit_chi/(1-K)
    unit_chi=D*d*d
    linear_chi=D*D*(2*v+D*kz)*d**3/v
    unit_reset=g*d*E(kz*g)
    linear_reset=g*D*d*d+v*g*g*d*d*E(kz*g,2)
    def exponential(lam):
        chi=v*D/((v+D*lam)*(v+D*kz)*(v+D*(kz+lam)))
        reset=mp.exp(-lam*g)*g*E((kz-lam)*g)/(v+D*(kz+lam))
        return chi,reset
    ek,e2k=exponential(k),exponential(2*k)
    active_C_chi=q/(r*k*S)*(k*linear_chi+ek[0]-unit_chi)
    active_C_reset=q/(r*k*S)*(k*linear_reset+ek[1]-unit_reset)
    active_R_chi=c['amp']*(2*ek[0]-e2k[0])
    active_R_reset=c['amp']*(2*ek[1]-e2k[1])
    age_discount=c['delta']*tau*E((s-r)*tau)
    age_mass=tau*E(s*tau)
    age_C=(c['Va']*age_discount-c['intervention']*age_mass)/S
    age_R=c['Ra']*age_discount
    full_C_chi=active_C_chi+events_chi*(delay*active_C_reset+age_C)
    full_R_chi=active_R_chi+events_chi*(delay*active_R_reset+age_R)
    stationary=stationary_pair(b)
    derivative=[mp.diff(lambda x:stationary_pair(x)[i],b) for i in range(2)]
    C=derivative[0]+j/v*(s*full_C_chi-stationary[0])
    R=derivative[1]+j/v*(s*full_R_chi-stationary[1])
    event=j*s/v*events_chi
    return event,C,R


def renewal_density(t,g):
    v,D,tau=map(mp.mpf,['.5','.03125','.1'])
    total=mp.mpf(0)
    for n in range(1,int(mp.floor(t/tau))+1):
        elapsed=t-n*tau
        if elapsed<=0:continue
        distance=n*g
        total+=distance/mp.sqrt(4*mp.pi*D*elapsed**3)*mp.exp(-(distance-v*elapsed)**2/(4*D*elapsed))
    return total


def main():
    mp.mp.dps=110
    contract=Contract(**{name:mp.mpf(value) for name,value in dict(drift='-.5',sigma='.25',
        discount='.5',reward='1',reset='.2',delay='.1',boundary_low='-.45',
        boundary_high='-.05',call_reference_length='2').items()})
    responses=[];identities=[];renewals=[]
    points=[('1e-8','0'),('.1','0'),('.5','0'),('-.05','0'),('-.05','.1'),
            ('-.05','1'),('0','10'),('100','100')]
    for center in ['-.3486002745','-.0762199425']:
        b=mp.mpf(center);c=values(b)
        v,D,g,tau,j=(c[n] for n in ['v','D','g','tau','j'])
        for re,im in points:
            s=mp.mpc(re,im);actual=alternate_response(s,b);reference=response(s,b,contract)
            errors=[abs(a-r) for a,r in zip(actual,reference)]
            assert max(errors)<mp.mpf('1e-85'),(center,s,errors)
            responses.append(dict(boundary=center,s=str(s),alternate=[str(x) for x in actual],
                reference=[str(x) for x in reference],absolute_errors=[str(x) for x in errors]))
        def G(y,gap=g):
            return (-mp.expm1(-v*y/D)/v if y<=gap else
                    mp.expm1(v*gap/D)*mp.exp(-v*y/D)/v)
        def S_active(y):return j/D*mp.exp(-v*y/D)-j*j/v*G(y)
        mass=mp.quad(S_active,[0,g,mp.inf])-j*j/v*tau
        assert abs(mass)<mp.mpf('1e-100')
        samples=[]
        for factor in ['.1','.5','1.5','2']:
            y=mp.mpf(factor)*g
            rho_y=mp.diff(lambda x:j*G(x),y)
            rho_b=mp.diff(lambda x:values(x)['j']*G(y,values(x)['g']),b)
            error=abs(rho_y-rho_b-S_active(y))
            assert error<mp.mpf('1e-100')
            samples.append(dict(position=str(y),identity_error=str(error)))
        weight=v/(2*D);Pnorm=j*((mp.exp(weight*g)-1)/2+tau)
        S_norm=mp.quad(lambda y:abs(S_active(y))*mp.exp(weight*y),[0,g,mp.inf])+j*j/v*tau
        bound=j/v*(2+Pnorm)
        assert S_norm<=bound
        identities.append(dict(boundary=center,total_S_mass=str(mass),samples=samples,
            invariant_weighted_norm=str(Pnorm),S_weighted_norm_numerical=str(S_norm),
            S_weighted_norm_upper_bound=str(bound)))
        for t in ['.2','1','2','5','10','20']:
            tt=mp.mpf(t);u=renewal_density(tt,g);error=abs(u-j)
            renewals.append(dict(boundary=center,time=t,renewal_density=str(u),stationary_rate=str(j),
                error=str(error),beta1_scaled_error=str(mp.exp(tt)*error),
                meaning='Finite exact inverse-Gaussian renewal sum, evaluated at high precision; point checks do not replace the contour bound.'))
    result=dict(schema='hcsn.full-law-tangent-alternate-resolvent.v1',success=True,
        scope='Independent full-law response via S=(j/v)(chi-pi), starting the fixed-boundary resolvent from an exponential active law; principal resolvent continued analytically for negative real part. Includes zero-mass tangent and renewal-density checks. Numerical checks complement the proof.',
        response_checks=responses,tangent_checks=identities,renewal_density_checks=renewals,
        source_sha256={name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest()
            for name in ['qualify_full_law_tangent.py','upstream/susceptibility.py','upstream/stationary.py']})
    (ROOT/'FULL_LAW_TANGENT_QUALIFICATION.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(success=True,response_components=3*len(responses),tangent_branches=len(identities),
        renewal_points=len(renewals))))


if __name__=='__main__':main()
