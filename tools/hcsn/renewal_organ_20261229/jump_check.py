"""Adversarial checks of the archived output bounds."""
import sys,json
from pathlib import Path
from decimal import Decimal as D,localcontext
sys.path.insert(0,str(Path(__file__).resolve().parent))
from jump_enclose import F,eneg,lc,root,residual,check
def test():
    n=0
    with localcontext() as c:
        c.prec=180
        def dec(x):return D(x.numerator)/D(x.denominator)
        for i in range(2049):
            x=F(i,1024);d=dec(x)
            for (a,b),t in ((eneg(x),(-d).exp()),(lc(-x),((d.exp()+(-d).exp())/2).ln()),(root(x),d.sqrt())):
                check(dec(a)<=t<=dec(b),'transcendental sanity')
                n+=1
    m=dict(M=1,rho=1,lam=0,beta=0)
    def probe(x):return residual(m,0,((F(0),),F(0)),(F(-1,2),),F(1,2),x)
    check(probe(F(-1,3))==0,'zero')
    check(probe(F(-1,3)+F(1,10**68))>F('1e-70'),'corruption')
    for act in [lambda:lc(3),lambda:eneg(F(3)),lambda:probe(F(1,3))]:
        try:act()
        except ValueError:pass
        else:raise ValueError('range')
    return dict(cross_checks=n,wrong_root_detected=True,range_rejections=3)
if __name__=='__main__':print(json.dumps(test(),sort_keys=True))
