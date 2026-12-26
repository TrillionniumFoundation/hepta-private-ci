"""Enclose first derivatives of a late implicit read with rational generators."""
from fractions import Fraction as Q
from math import floor,ceil
from implicit import tube as t
from implicit.tube import SCALE, A, MU, NU


def radius(v, a=1, b=0):
    return Q(sum(abs(a*x+b*y) for x,y in v),SCALE)


def tick(cur, tangent, u, du, width):
    z=t.push(cur,u,width)
    m=(z[0]+cur[0])/2
    _,_,dc,dr=t.field(m)
    r=(radius(cur[2])+radius(z[2]))/2
    assert m-r>Q('-.6') and m+r<Q('.3')
    lc,lr=(0,Q('1.4')) if m+r<=Q('-.05') else (Q('.5'),10)
    delta=(A*lc+MU*lr)*r
    d=1+A*dc+MU*dr
    assert d>delta
    p,q,v=tangent
    j=(p+MU*q+A*du)/d
    norm=abs(j)+radius(v,1,MU)/d
    ej=norm*delta/(d-delta)
    ey=NU*lr*r*(norm+ej)
    a,b,c=t.linear(2/d-1,2*MU/d)
    f,g,k=t.linear(NU*dr/d,1-NU+NU*dr*MU/d)
    w=[((a*x+b*y)//c,(f*x+g*y)//k) for x,y in v]
    w.append((floor(2*ej*SCALE),floor(NU*dr*ej*SCALE)))
    p1,q1=2*j-p,(1-NU)*q+NU*dr*j
    w.extend([(len(w)+1,0),(0,len(w)+1+ceil(ey*SCALE))])
    return z,(Q(floor(p1*SCALE),SCALE),Q(floor(q1*SCALE),SCALE),w)


def propagate(center,width,steps):
    cur=(Q(0),t.R0,[])
    v=(Q(0),Q(0),[])
    for i in range(steps):
        cur,v=tick(cur,v,center if i==0 else 0,int(i==0),width if i==0 else 0)
    return cur[0],radius(cur[2]),v[0],radius(v[2])
import json
from pathlib import Path
import sys

CENTER=(Q(0),Q('-.5'))
ANCHOR=(Q(0),Q('.04235048770716011'))
SLOPE=(Q('-.362498667478041'),Q('.001970726794512018'))
EPS=Q('1e-13')  # aggregate perturbation of the received log quote
BIAS=Q('4e-11')
R=Q('4e-7')
GAIN=Q('8e-5')
OFFSET=Q('1.1e-10')
DEPTH=1024


def proof():
    t.certificate()
    t.smooth()
    bounds=[]
    for i,c in enumerate(CENTER):
        a,d=ANCHOR[i],SLOPE[i]
        b,g=ANCHOR[1-i],SLOPE[1-i]
        nominal,rema,_,_=propagate(c,Q(0),120)
        x,r,v,w=propagate(c,R,120)
        # w_other=ratio^4/(1+ratio^4), ratio=(x-a)/(x-b).
        h=abs(x-a)+r+EPS
        dist=abs(b-a)
        assert h<dist/2
        ratio=h/(dist-h)
        weight=ratio**4
        grad=4*ratio**3*dist/(dist-h)**2
        diff=Q('.5')+h/abs(d)+(dist+h)/abs(g)
        coeff=weight*(1/abs(d)+1/abs(g))+grad*diff
        jac=(abs(v-d)+w)/abs(d)+coeff*(abs(v)+w)
        assert jac<GAIN
        center_err=(abs(nominal-a)+rema+EPS)/abs(d)+weight*diff+BIAS
        assert center_err < OFFSET
        bounds.append(dict(center=float(c),anchor=str(a),tangent=str(d),
               max_log_radius=float(h),max_slope_deviation=float(w+abs(v-d)),
               max_gain_deviation=float(jac),max_bias_total=float(center_err)))
    # Conservative finite-depth radius; compare using integers, not binary powers.
    lo,hi=(1-GAIN)**DEPTH,(1+GAIN)**DEPTH
    final=hi*Q('2e-7')+OFFSET*(hi-1)/GAIN
    assert final<R and lo>Q('.921') and hi<Q('1.086')
    # For an arbitrary finite chain one may choose to attenuate the slope.
    # Dampen each local affine slope around its respective anchor, leaving the
    # interpolation-weight error bounded by the same estimates.
    damp=Q('.9996')
    # Recheck the exact damped bound including the off-anchor weight derivative.
    for i,c in enumerate(CENTER):
        a,d=ANCHOR[i],SLOPE[i]
        b,g=ANCHOR[1-i],SLOPE[1-i]
        x,r,v,w=propagate(c,R,120)
        h=abs(x-a)+r+EPS
        dist=abs(b-a)
        ratio=h/(dist-h)
        diff=Q('.5')+h/abs(d)+(dist+h)/abs(g)
        coeff=ratio**4*(1/abs(d)+1/abs(g))+4*ratio**3*dist*diff/(dist-h)**2
        assert damp*(abs(v)+w)/abs(d)+coeff*(abs(v)+w)<Q('.99968')
    assert Q('.99968')*R+OFFSET<R
    return dict(depth=DEPTH,delay=120,accepted_radius=float(R),initial_radius=2.e-7,
        log_quote_budget=float(EPS),bias_budget=float(BIAS),bands=bounds,
        gain_floor=float(lo),gain_ceiling=float(hi),end_radius=float(final),
        damp=float(damp),damped_derivative_bound=.99968)


if __name__=="__main__":
    assert __debug__
    report=proof()
    path=Path(__file__).with_suffix('.json')
    if "--write" in sys.argv:
        path.write_text(json.dumps(report,indent=2)+"\n")
    assert json.loads(path.read_text())==report
    print(report)
