"""Closed-form integer projective dynamics for a prescribed grid of drives."""
from fractions import Fraction as F
from math import factorial
import json, math, sys
from pathlib import Path
Q=1<<24
P=1<<27
A=1<<30
T=F('1.1107207345395915')
N=6
D=F(6,5)
def need(ok):
    if not ok:raise ValueError("out of domain or arithmetic error")
def rnd(n,d):
    need(d>0)
    return (2*n+d)//(2*d)
def nearest(x):return rnd(x.numerator,x.denominator)
def plan():
    return [[nearest(A*(-1)**j*T**(2*j+b)/factorial(2*j+b)) for j in range(N+1)]for b in (0,1)]
def qratio(a,b,bits=24):
    # Exact fixed-point round-half-up quotient without widening to a 128-bit product.
    need(b>0 and abs(a)<=2*b and 2*b<2**63)
    value,r=divmod(a,b)
    for _ in range(bits):
        t,r=divmod(2*r,b)
        value=2*value+t
    return value+int(2*r>=b)
def horner(weights,d):
    v=weights[-1]
    for c in reversed(weights[:-1]):
        v=c+rnd(v*d,Q)
    return v
def advance(pair,d,weights):
    p,q=pair
    need(type(d)==type(p)==type(q)==int and -Q<=5*d<=6*Q and max(abs(p),abs(q))==P)
    c,s=[horner(row,d)for row in weights]
    h=rnd(d*s,Q)
    u=c*p+h*q
    v=c*q-s*p
    scale=max(abs(u),abs(v))
    need(scale>0 and 2*scale<2**63)
    p1,q1=qratio(u,scale,27),qratio(v,scale,27)
    den=p1*p1+q1*q1
    return (p1,q1),(qratio(2*p1*q1,den),qratio(-2*p1*p1,den))
def real(pair,d):
    r=float(T)
    if d>0:t=math.sqrt(d);c,s=math.cos(r*t),math.sin(r*t)/t
    elif d<0:t=math.sqrt(-d);c,s=math.cosh(r*t),math.sinh(r*t)/t
    else:c,s=1.,r
    p,q=pair;u,v=c*p+d*s*q,c*q-s*p
    n=u*u+v*v
    return (u/math.sqrt(n),v/math.sqrt(n)),(2*u*v/n,-2*u*u/n)
def bank():
    directions=((1,0),(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1))
    return [[16*x,16*y,b]for b in (32,64,96) for x,y in directions]
def network(seq,weights,integer=True,feedback=True):
    need(len(seq)==8 and all(type(v)==int and -Q<=v<=Q for xy in seq for v in xy))
    rows=bank()
    state=[(0,P) if integer else (0.,1.)]*24
    old=[(0,0)]*24
    trace=[]
    for x,y in seq:
        new=[];messages=[]
        for i,(u,v,b)in enumerate(rows):
            base=u*x+v*y+b*Q
            diff=old[i][0]-old[i-1][0] if feedback else 0
            if integer:
                d=rnd(base+diff,128)
                st,m=advance(state[i],d,weights)
            else:
                d=(base/Q+diff)/128
                st,m=real(state[i],d)
            new.append(st);messages.append(m)
        trace.append(messages)
        state,old=new,messages
    return trace
def test_network(weights,proof):
    # Deterministic test vectors include rotations and mirrored sign streams.
    test=0;peak=0.;feedback_peak=0.;changed=0;coord=0
    corner=[(Q,Q),(-Q,Q),(-Q,-Q),(Q,-Q)]
    sequences=[[(0,0)]*8]+[[corner[(a+j*b)%4] for j in range(8)]for a in range(4)for b in range(4)]
    # Eight-bit input words, reflected on the second channel.
    for mask in range(256):
        sequences.append([(Q if mask>>k&1 else -Q, Q if mask>>(7-k)&1 else -Q)for k in range(8)])
    for seq in sequences:
        got=network(seq,weights)
        oracle=network(seq,weights,False)
        off=network(seq,weights,True,False)
        for j in range(8):
            for i in range(24):
                a,b=got[j][i]
                r,t=oracle[j][i]
                u,v=off[j][i]
                peak=max(peak,math.hypot(a-Q*r,b-Q*t))
                feedback_peak=max(feedback_peak,math.hypot(a-u,b-v))
                if j==0:need((a,b)==(u,v))
                else:changed+=(a,b)!=(u,v)
                coord+=1
        test+=1
    need(peak<=proof['closed8_ticks'] and changed>0)
    return dict(sequences=test,channel_steps=coord,empirical_peak_ticks=peak,
         after_first_different=changed,after_first_total=test*7*24,without_feedback_max_distance_ticks=feedback_peak)
def rational_proof(weights):
    need(weights==plan())
    # A single positive envelope for both signs of the modified drive.
    def tail(k,x):
        first=2*N+2+k
        ratio=T*T*x/((first+1)*(first+2))
        need(0<ratio<1)
        return T**first*x**(N+1)/factorial(first)/(1-ratio)
    def envelope(k,x):
        return sum(T**(2*j+k)*x**j/factorial(2*j+k) for j in range(N+1))+tail(k,x)
    exact_C=envelope(0,F(1,5))
    exact_S=envelope(1,F(1,5))
    # For d>=0 use |cos|<=1, |sin(t)|<=|t|, already covered.
    fro2=2*exact_C**2+(1+D**2)*exact_S**2
    need(fro2<F(5,2)**2)
    err=[]
    accumulator=0
    for b,w in enumerate(weights):
        need(all(abs(x)<2**31 for x in w))
        e=tail(b,D)
        for j,c in enumerate(w):
            e+=D**j*abs(F(c,A)-(-1)**j*T**(2*j+b)/factorial(2*j+b))
        e+=sum(D**j for j in range(N))/(2*A)
        err.append(e)
        v=abs(w[-1])
        for c in reversed(w[:-1]):
            accumulator=max(accumulator,2*v*(6*Q//5)+Q)
            v=abs(c)+rnd(v*(6*Q//5),Q)
            need(v<2*A)
    e=max(err[0],err[1],D*err[1]+F(1,2*A))
    # Schur bound ||error matrix||_2 <= 2*e and ||exact inverse||_2 <= 5/2.
    linear=5*e
    need(0<linear<1)
    # Similarity by diag(1, 7/10), bounding the squared spectral norm by 3.
    beta=F(7,10)
    upper_neg=2+((F(1,5)/beta+beta)*exact_S)**2
    upper_pos=2+(max(beta,D/beta-beta)*T)**2
    need(max(upper_neg,upper_pos)<F(10,3))
    # For derivative envelopes sum through N, then a majorizing geometric tail.
    def deriv(b):
        first=N+1
        terms=[j*D**(j-1)*T**(2*j+b)/factorial(2*j+b)for j in range(1,first+1)]
        k=2*first+b
        rate=F(first+1,first)*D*T**2/((k+1)*(k+2))
        need(0<rate<1)
        return sum(terms[:-1])+terms[-1]/(1-rate)
    dc,ds=deriv(0),deriv(1)
    dh=envelope(1,D)+D*ds
    derivative2=2*dc**2+(beta*ds)**2+(dh/beta)**2
    need(derivative2<F(11,4)**2)
    # Ticks apply to each two-coordinate output. State uses scale P.
    need(F(707107,1000000)**2>F(1,2))
    rp=F(707107,1000000*P)
    rq=F(707107,1000000*Q)
    global_grid=2*(linear+rp)+rq
    grid_step=2*(F(7,4)*(2*e/beta)+rp/beta)
    rounded_step=grid_step+F(7,4)*F(11,4)/Q
    grid8=sum(3**i for i in range(8))*grid_step/beta+rq
    rounded8=sum(3**i for i in range(8))*rounded_step/beta+rq
    need(grid8<F(1,1000) and rounded8<F(2,1000))
    # The explicitly written bank stays on a smaller drive interval.
    dmin,dmax=F(-1,64),F(65,64)
    neg=2+((beta-dmin/beta)*envelope(1,-dmin))**2
    pos=2+(max(beta,dmax/beta-beta)*T)**2
    L=F(23,10)
    need(max(neg,pos)<L+1/L)
    response=2*F(7,4)*F(11,4)
    factor=L+response/(64*beta)
    base_step=rounded_step+response*rq/64
    feedback8=sum(factor**i for i in range(8))*base_step/beta+rq
    need(feedback8<F(1,1000))
    accumulator=max(accumulator,4*A*(6*Q//5)+Q,10*A*P,4*P*P)
    need(accumulator<2**63)
    return dict(coefficients=weights,Q=Q,P=P,A=A,token_time=str(T),
        frobenius_sq_upper=float(fro2),scaled_frobenius_sq_upper=float(max(upper_neg,upper_pos)),
        scaled_derivative_sq_upper=float(derivative2),linear_relative_upper=float(linear),
        message_l2_ticks=math.ceil(global_grid*Q),open_grid8_ticks=math.ceil(grid8*Q),
        open_rounded8_ticks=math.ceil(rounded8*Q),
        bank_inputs=bank(),feedback_per_channel=[1,-1],bank_denominator=128,
        closed_factor=float(factor),closed8_ticks=math.ceil(feedback8*Q),accumulator_limit=accumulator)
def verify():
    weights=plan()
    proof=rational_proof(weights)
    peak=0.;checked=0
    for i in range(129):
        d=-(Q//5)+(7*Q*i)//(5*128)
        d=min(d,6*Q//5)
        for j in range(-64,65):
            t=j*P//64
            for pair in ((P,t),(-P,t),(t,P),(t,-P)):
                state,msg=advance(pair,d,weights)
                _,out=real(pair,d/Q)
                need(max(map(abs,state))==P)
                delta=math.hypot(*(x-Q*y for x,y in zip(msg,out)))
                peak=max(peak,delta)
                checked+=1
                need(delta<=proof['message_l2_ticks'])
    # At zero drive and on axes, verify direct quotient semantics including negative ties.
    for a,b in [(1,2*Q),(-1,2*Q),(3,2*Q),(-3,2*Q),(0,1),(1,1),(-2,1)]:
        need(qratio(a,b)==rnd(a*Q,b))
    for d in (-int(Q/5),0,1,6*Q//5):
        for p in ((P,0),(0,P),(-P,0),(0,-P)):
            state,msg=advance(p,d,weights)
            _,out=real(p,d/Q)
            need(math.hypot(*(x-Q*y for x,y in zip(msg,out)))<=proof['message_l2_ticks'])
    proof.update(grid_tests=checked,observed_peak_ticks=peak)
    proof.update(bank_test=test_network(weights,proof))
    return proof
if __name__=='__main__' and sys.argv[1:2]==['--infer']:
    need(len(sys.argv)==3)
    data=json.loads(Path(sys.argv[2]).read_bytes())
    need(data['bank_inputs']==bank() and data['bank_denominator']==128 and data['feedback_per_channel']==[1,-1])
    need([data[k]for k in ('Q','P','A')]==[Q,P,A])
    need(data['coefficients']==plan() and all(type(x) is int for row in data['coefficients'] for x in row))
    seq=json.load(sys.stdin)
    need(isinstance(seq,list) and len(seq)==8 and all(isinstance(a,list) and len(a)==2 for a in seq))
    print(json.dumps(network(seq,data['coefficients']),separators=(',',':')))
elif __name__=='__main__':
    out=verify()
    if len(sys.argv)>1:
        with Path(sys.argv[1]).open('x')as f:json.dump(out,f,separators=(',',':'));f.write('\n')
    print(json.dumps(out,separators=(',',':')))