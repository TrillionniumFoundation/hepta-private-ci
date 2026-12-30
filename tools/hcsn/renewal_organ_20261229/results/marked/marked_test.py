"""Rational certificates and counterexamples. Decimal strings are display only."""
from pathlib import Path
import sys,json,math,itertools
from decimal import Decimal as D,localcontext,ROUND_FLOOR,ROUND_CEILING
from hashlib import sha256
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from marked_order import F,check,compile_row,certify,corners,moments,test_value
def raw(S):return json.dumps(S,sort_keys=True,indent=1,default=str)
def show(s,direction=None):
    z=F(s)
    with localcontext() as c:
        c.prec=22
        if direction is not None:c.rounding=direction
        return str(D(z.numerator)/D(z.denominator))
def sqrt_bounds(s,digits=72):
    s=F(s)
    n=10**digits
    lo=math.isqrt((s.numerator*n*n)//s.denominator)
    a,b=F(lo,n),F(lo+1,n)
    check(a*a<=s<b*b,'root enclosure')
    return a,b
def value(row,v,j,h,r,rho):
    # lambda=0 only. j reserved for fixed row 0.
    check(j==0,'row 0')
    b,G,_=moments(row,v)
    lo,hi=sqrt_bounds(1+G-h*b*b)
    return tuple((v[0]+h*(b+r-row[1]*(t-1)))/(1+h*rho) for t in [hi,lo])
def uniform():
    tie=(1,F(5,7),1,[(1,F(3,4),F(9,8))])
    fail=(1,F(143,200),1,tie[-1])
    heavy=(1,1,1,[(F(4,5),1,3)])
    jump=certify(*tie)
    extra=certify(*fail)
    infinite=certify(*heavy)
    check(jump['all_steps'] and not extra['all_steps'] and infinite['all_steps'],'mark region')
    x=(2,F(23,50),1,[(F(1,2),0,0),(F(1,2),2,4)])
    row=compile_row(*x)
    bound=certify(*x)
    face=[F(0),F(-2),F(-1)]
    lower=[F(-1,1000),F(-2),F(-1)]
    step=F(999,1000)
    diff=test_value(row,face,0,step)
    a,b=[value(row,v,0,step,0,2) for v in [lower,face]]
    check(a[0]>b[1] and diff<0<corners(row) and bound['flow'] and not bound['all_steps'],'interior counter')
    return dict(tie=jump,above=extra,geometric=infinite,interior=bound,corner_min=corners(row),
                face_step=step,endpoint_residual=diff,lower_input_output=list(map(show,a)),upper_input_output=list(map(show,b)),
                violation_lower=show(a[0]-b[1],ROUND_FLOOR))
def critical():
    row=compile_row(1,F(1,2),1,[(1,F(3,4),F(9,16))])
    h=F(1,100000)
    v=(-1,-1)
    good=value(row,v,0,h,0,F(7,8))
    bad=value(row,v,0,h,0,F(7,8)-F(1,10000))
    check(bad[1]<-1<=good[0],'box threshold')
    # Sup-norm expansion for another closed box with beta*M>1.
    x=(1,2,1,[(F(1,100),F(1,100),F(1,10000))])
    model=compile_row(*x)
    v=(-1,0);w=(F(-99,100),F(-1,100))
    h=F(1,2);rho=F(1,1000)
    p=value(model,v,0,h,0,rho);r=value(model,w,0,h,0,rho)
    ratio=(r[0]-p[1])*100
    check(ratio>1,'expansion')
    for y in itertools.product((-1,0),repeat=2):
        b,G,_=moments(model,y)
        # Y lower bound before the inverse for every h in [0,1].
        check(1+y[0]+min(0,b-model[1]*G/2+rho)>=0,'convex box')
    return dict(critical_rho='7/8',at=show(good[0],ROUND_FLOOR),below=show(bad[1],ROUND_CEILING),box_violation_lower=show(-1-bad[1],ROUND_FLOOR),
                expansion_ratio_lower=show(ratio,ROUND_FLOOR),expansion_order=certify(*x))
def cross():
    v=[F(-1,2),F(0),F(-1)]
    h=F(1,2)
    outcomes={}
    for name,fees,r in [('aligned',[1,0],F(-1,10)),('opposed',[0,1],F(0))]:
        row=compile_row(1,F(1,2),1,[(F(1,2),z,z*z) for z in fees])
        b,G,_=moments(row,v)
        components=[(1-h,v[0]),(h/2,v[1]-fees[0]),(h/2,v[2]-fees[1])]
        mean=sum(p*t for p,t in components)
        var=sum(p*(t-mean)**2 for p,t in components)
        check(mean==v[0]+h*b and var==h*(G-h*b*b),'direct law')
        a,z=value(row,v,0,h,r,F(1))
        outcomes[name]=dict(b=b,G=G,variance=var,value=show(a),running=r)
    check(F(outcomes['aligned']['value'])>F(outcomes['opposed']['value']),'direction display')
    left=value(compile_row(1,F(1,2),1,[(F(1,2),1,1),(F(1,2),0,0)]),v,0,h,F(-1,10),1)
    right=value(compile_row(1,F(1,2),1,[(F(1,2),0,0),(F(1,2),1,1)]),v,0,h,F(0),1)
    check(left[0]>right[1],'strict joint ordering')
    return dict(vals=outcomes,joint_gain_lower=show(left[0]-right[1],ROUND_FLOOR),without_cross_gain=F(-1,30))
def first_order():
    # Symmetric states, rho=1, beta=1/2, cost=3/4, deterministic unit event, no running cost.
    e=sum(F((-1)**k,math.factorial(k)) for k in range(58))
    plus=e+F(1,math.factorial(58))
    exact=(F(-7,8)+F(5,8)*e,F(-7,8)+F(5,8)*plus)
    out=[]
    for N in [1,2,4,8,16,32,64,128,256,512,1024,2048]:
        h=F(1,N)
        a=(1+h)**(-N)
        l,u=sqrt_bounds(1+F(9,16)*(1-h))
        approx=tuple(F(-1,4)*a-(1-a)*(F(3,4)+F(1,2)*(x-1)) for x in [u,l])
        lo,hi=approx[0]-exact[1],approx[1]-exact[0]
        check(0<lo<hi and hi-lo<F(1,10**69) and hi<h,'analytic bound')
        out.append(dict(N=N,err=show(lo),scaled=show(N*lo),width_below='1e-69'))
    return dict(reference=show(exact[0]),samples=out,scaled_limit=show(F(9,80)+F(1,5)*e))
def fixture():
    blob=(ROOT/'marked_clock.json').read_bytes()
    check(sha256(blob).hexdigest()=='a32ba31a0df98c441d4cebd421c93cc00faf469db47412a0f6683edd6374cbc7','clock identity')
    xs=json.loads(blob)['action_service_wall_ns']
    z=[]
    check(len(xs)==192 and all(a in (0,1) and t>0 for a,t in xs),'paid')
    for k in (0,1):
        fees=[F(t,10**7) for a,t in xs if a==k]
        z.append((F(len(fees),len(xs)),sum(fees)/len(fees),sum(t*t for t in fees)/len(fees)))
    return xs,z
def observed():
    xs,z=fixture()
    row=compile_row(1,1,1,z)
    checks=0
    for v0,v1,v2 in itertools.product(range(-2,1),repeat=3):
        v=[F(x,2) for x in (v0,v1,v2)]
        b,G,_=moments(row,v)
        values=[v[1+a]-F(t,10**7) for a,t in xs]
        m=sum(values)/len(xs)
        u=sum(t*t for t in values)/len(xs)
        for h in [F(1,100),F(1,2),F(9,10),F(1)]:
            E=h*m+(1-h)*v[0]
            V=h*u+(1-h)*v[0]**2-E*E
            check(E==v[0]+h*b and V/h==G-h*b*b,'full clock moments')
            checks+=1
    lo,hi=F(0),F(1)
    check(not certify(1,1,hi,z)['all_steps'],'not all steps')
    for _ in range(72):
        mid=(lo+hi)/2
        if certify(1,1,mid,z)['all_steps']:lo=mid
        else:hi=mid
    check(certify(1,1,lo,z)['all_steps'] and not certify(1,1,hi,z)['all_steps'],'bracket')
    return dict(measured=192,branches=z,conditional_dispersion=row[-1],checks=checks,cut=[lo,hi],
                bracket_width=hi-lo,display=[show(lo,ROUND_FLOOR),show(hi,ROUND_CEILING)],unit_step=certify(1,1,1,z),
                half_step=certify(1,1,F(1,2),z))
def main():return dict(profile=uniform(),critical=critical(),ordering=cross(),analytic=first_order(),clock=observed())
if __name__=='__main__':print(raw(main()))
