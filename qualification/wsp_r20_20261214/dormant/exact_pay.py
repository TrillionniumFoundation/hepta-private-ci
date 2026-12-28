"""Integer replay for every distinct path. Input cash marks are exact stored binary64s."""
import math
import numpy as np

def totals(acts,pay):
    assert len(pay)==120
    den=20*max(float(x).as_integer_ratio()[1] for x in pay.flatten() if math.isfinite(x))
    def toint(x):
        a,b=float(x).as_integer_ratio()
        return a*(den//b)
    tab={}
    for k in range(len(pay)):
        for j in range(3):
            y,p=pay[k,j]
            for a in (-1,1):
                tab[k,j,a]=a*toint(y)-toint(p) if math.isfinite(y) and math.isfinite(p) else None
    def run(active,j,fee):
        block=[0]*30
        cash=0
        for k,a in reversed(active):
            r=tab[k,j,a]
            if r is None:return False
            r-=fee
            cash+=r
            # Each hour is a fresh four-level tree. Account for WAIT steps in the second loop.
            block[k//4]+=r*4096
        u=0
        for hour in range(30):
            carry=0
            for k in range(4*hour+3,4*hour-1,-1):
                a=current[k]
                r=(tab[k,j,a]-fee if a else 0)
                assert 15*carry%16==0
                carry=max(-4*den*4096,min(4*den*4096,r*4096+15*carry//16))
            u+=carry
        assert sum(block)==cash*4096
        return cash>0 and u>0
    out=[]
    for row in acts:
        current=row.tolist()
        selected=[(k,v) for k,v in enumerate(current) if v]
        out.append(sum(run(selected,j,f) for j in range(3) for f in (0,den//10,den//4,den//2)))
    return np.array(out)
