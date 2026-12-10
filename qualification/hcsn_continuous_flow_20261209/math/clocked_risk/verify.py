"""Check portable records and independently test the half-line shifted family."""
from pathlib import Path
from hashlib import sha256
import json,mpmath as mp
here=Path(__file__).resolve().parent


def halfline():
    mp.mp.dps=60
    a=mp.mpf('.21')
    alpha=mp.mpf('1.5')
    D=mp.mpf(1)/32
    mu=-mp.mpf(1)/64
    r=D*alpha**2-mu*alpha
    eta=mp.exp(-r*mp.mpf('.1'))
    peak=mp.mpf(0)
    cases=0
    for m in [1,3,5,7,9]:
        def q(j,x):return mp.fsum(x**i/mp.factorial(i) for i in range(j+1))
        def value(x,b):
            return mp.exp(-alpha*x)*(q(m,alpha*x)-(alpha*b)**m/mp.factorial(m))
        def fee(b):return value(b,b)-eta*value(a,b)
        def source(x):
            return mp.exp(-alpha*x)*(r*q(m-1,alpha*x)+D*alpha**2*(alpha*x)**(m-1)/mp.factorial(m-1))
        for t in ['-.5','-.08','0','.09','.19']:
            b=mp.mpf(t)
            target=-alpha*(alpha*b)**(m-1)/mp.factorial(m-1)*(mp.exp(-alpha*b)-eta*mp.exp(-alpha*a))
            peak=max(peak,abs(mp.diff(fee,b)-target),abs(mp.diff(lambda x:value(x,b),b)))
            for dist in ['.01','.11','.4','1.2']:
                x=b+mp.mpf(dist)
                y=b-mp.mpf(dist)
                V=lambda v:value(v,b)
                res=r*V(x)-mu*mp.diff(V,x)-D*mp.diff(V,x,2)-source(x)
                peak=max(peak,abs(res))
                if not (V(x)<V(b) and source(y)>=r*V(b) and fee(b)>0):
                    raise ArithmeticError((m,t,dist))
                cases+=1
    if peak>mp.mpf('1e-50'):raise ArithmeticError(peak)
    return dict(cases=cases,peak=float(peak))


def run():
    count=0
    for key in ['','AMPLITUDE_','FEE_','FEE_V2_']:
        pin=here/(key+'MANIFEST.json')
        for f,h in json.loads(pin.read_text())['sources'].items():
            if sha256((here.parent/f).read_bytes()).hexdigest()!=h:raise ValueError(f)
            count+=1
        if key=='FEE_':
            failed=json.loads((here/'FEE_FAILURE.json').read_text())
            if failed['passed'] or not failed['failure'].startswith('RecursionError'):
                raise ValueError('missing failed attempt')
            continue
        result=json.loads((here/(key+'RESULT.json')).read_text())
        if not result['passed'] or result['manifest']!=sha256(pin.read_bytes()).hexdigest():
            raise ValueError(pin.name)
    return dict(verified_sources=count,original_failure='FEE_FAILURE.json',
                successful_runs=['qualify','amplitude','fee_v2'],shifted_halfline=halfline())


if __name__=='__main__':print(json.dumps(run(),indent=2))

