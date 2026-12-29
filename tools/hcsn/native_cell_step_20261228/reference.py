"""Independent factorial-sum rational and 80-digit real ODE-map references."""
from fractions import Fraction as F
import math
import mpmath as mp
from numeric import S


def rational_functions(x):
    y=x/64
    def polynomial(n,offset):
        return sum(((-y)**k/math.factorial(k+offset) for k in range(n+1)),F(0))
    el,eu=polynomial(21,0),polynomial(20,0)
    pl,pu=polynomial(21,1),polynomial(20,1)
    for _ in range(6):
        pl,pu=pl*(1+el)/2,pu*(1+eu)/2
        el,eu=el*el,eu*eu
    return (el,eu),(pl,pu)


def rational_coefficients(control):
    c,p,h,t=(F(x,S) for x in control)
    a,b=F(3,4)*t,(F(1,2)+h)*t
    eq=1/(1+2*h);steady=(3*c+9*p+4*eq*h)/16
    db,da=rational_functions(a)[0],rational_functions(b)[0]
    el,eu=rational_functions(min(a,b))[0]
    pl,pu=rational_functions(abs(a-b))[1]
    g=F(3,16)*h*t*el*pl,F(3,16)*h*t*eu*pu
    rb=(1-db[1])*steady-g[1]*eq,(1-db[0])*steady-g[0]*eq
    ra=(1-da[1])*eq,(1-da[0])*eq
    return dict(db=db,g=g,rb=rb,da=da,ra=ra)


def real_coefficients(control):
    c,p,h,t=(mp.mpf(x)/S for x in control)
    beta,lam=mp.mpf('.75'),mp.mpf('.5')+h
    eq=1/(1+2*h);steady=(3*c+9*p+4*eq*h)/16
    db,da=mp.exp(-beta*t),mp.exp(-lam*t)
    integral=t*db if beta==lam else (db-da)/(lam-beta)
    g=mp.mpf('0.1875')*h*integral
    return dict(db=db,g=g,rb=(1-db)*steady-g*eq,da=da,ra=(1-da)*eq)


def advance(state,coefficients):
    b,a=state;q=coefficients
    return q['db']*b+q['g']*a+q['rb'],q['da']*a+q['ra']
