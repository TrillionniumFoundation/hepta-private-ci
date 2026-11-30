"""Interval-enclosed Bessel expansion at moderate whitened radius products."""
import json
import math
from pathlib import Path
import mpmath as mp
import numpy as np

from bridge_tail import log_hit_enclosure


def bessel_log_bounds(left,right,rho,target=1e-9):
    """Log(hit) enclosure for the fixed binary64 inputs; call serially."""
    iv=mp.iv
    saved=iv.dps
    try:
        iv.dps=75
        if (len(left)!=2 or len(right)!=2 or not -1<rho<1
            or not all(math.isfinite(x) and x>0 for x in (*left,*right))):
            raise ValueError("Positive endpoints and a nonsingular correlation are required")
        c=iv.mpf(float(rho))
        a,b=([iv.mpf(float(x)) for x in pair] for pair in (left,right))
        root=iv.sqrt(1-c*c)
        alpha=iv.atan2(root,-c)
        h=iv.pi/alpha
        def polar(x):
            w=(x[0]-c*x[1])/root
            return iv.sqrt(w**2+x[1]**2),iv.atan2(x[1],w)
        r,t=polar(a);s,u=polar(b)
        z=r*s
        if z.b>40:
            raise ValueError("Moderate-z interval spectrum requires z <= 40")
        pref=4*h*iv.exp(-z*iv.cos(t-u))
        qfloor=max(iv.exp(-2*x*y).a for x,y in zip(a,b))
        desired=qfloor*iv.mpf(target)/20
        tiny=desired/(10000*pref.b)
        total=iv.mpf(0)
        for n in range(1,513):
            nu=n*h
            term=(z/2)**nu/iv.gamma(nu+1)
            bessel=term
            for j in range(128):
                ratio=z**2/(4*(j+1)*(j+1+nu))
                term=term*ratio
                if ratio.b < 1:
                    rem=(term/(1-ratio)).b
                    if rem<tiny.a:
                        bessel+=iv.mpf([0,rem])
                        break
                bessel+=term
            else:
                raise ArithmeticError("Radial truncation unresolved")
            total+=bessel*iv.sin(nu*t)*iv.sin(nu*u)
            next_order=(n+1)*h
            ratio=(z/(2*(next_order+1)))**h
            if ratio.b>=1:
                continue
            envelope=((z/2)**next_order/iv.gamma(next_order+1)
                      *iv.exp(z*z/(4*(next_order+1))))
            tail=(pref*envelope/(1-ratio)).b
            if tail<desired.a:
                hit=1-pref*total+iv.mpf([-tail,tail])
                if hit.a<=0:
                    raise ArithmeticError("Positivity unresolved in interval arithmetic")
                lo=np.nextafter(float(iv.log(hit).a),-np.inf)
                hi=np.nextafter(float(iv.log(hit).b),np.inf)
                return dict(low_log=float(lo),high_log=float(hi),
                            resolved=bool(hi-lo<=target),modes=n)
        raise ArithmeticError("Angular truncation unresolved")
    finally:
        iv.dps=saved


def main():
    prior=json.loads(Path(__file__).with_name('stress.json').read_text())
    rows=[]
    for case in prior['limit_cases']+prior['tail_cases']:
        a,b,p=case['left'],case['right'],case['rho']
        image=log_hit_enclosure(a,b,p)
        try:
            spectral=bessel_log_bounds(a,b,p)
            narrow=[max(image['low_log'],spectral['low_log']),
                    min(image['high_log'],spectral['high_log'])]
            assert narrow[0]<=narrow[1]
            assert narrow[0]-2e-10<=case['log_hit']<=narrow[1]+2e-10
            spec_status=spectral
        except ValueError as exc:
            narrow=[image['low_log'],image['high_log']]
            spec_status=dict(status=str(exc))
        rows.append(dict(left=a,right=b,rho=p,image_resolved=image['resolved'],
                         spectral=spec_status,combined_interval=narrow,
                         combined_resolved=narrow[1]-narrow[0]<=1e-9))
    print(json.dumps(rows,indent=2))


if __name__=='__main__':
    main()
