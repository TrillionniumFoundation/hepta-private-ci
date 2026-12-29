"""Rational upper envelopes for the Q29 integer steps on the fixed profile.

Targets are the exact renewal flow and its directional equations. The proof
connects these operations to each instruction by inspection, not a verified compiler.
"""
from fractions import Fraction as F
from hashlib import sha256
import json
from math import factorial
from pathlib import Path

Q = 1 << 29
U = F(1,Q)
R = U/2
D = F(3,16)
X = F(483,100)
K = F(3,4)
H = F(1,2)


def require(ok):
    if not ok:
        raise ArithmeticError('insufficient margin')


def exp_error(c,lower=F(0)):
    """For x in [0,c] already represented on the Q29 grid; t=x/32."""
    t = c/32+R
    coeff = [536870912,268435456,89478485,22369621,4473924,745654,106522,13315,1479,148,13]
    def error(i):
        return abs(F(coeff[i],Q)-F(1,factorial(i+1)))
    e = error(10)
    for j in range(9,-1,-1):
        e = e*t+R+error(j)
    # Final rounded product, input shift error, and Taylor remainder at t.
    e = e*t + 2*R+t**12/factorial(12)
    for j in range(5):
        require(e < F(1,10**6))
        factor = min(F(2), 2/(1+lower/32)**(2**j)+F(1,10**6))
        e = factor*e+R
    return e


def sigmoid_error():
    errors = []
    for i in range(24*8):
        a,b = F(i,8),F(i+1,8)
        low = (1-b/32)**32
        e = exp_error(b,a)
        errors.append(e/((1+low)*(1+low-e))+U+R/4)
    return max(errors)


def certify():
    # P19 and its derivative relative to exact phi at the same Q29 argument.
    ep,es = F(0),F(0)
    for n in range(20,1,-1):
        ep,es = U+(K*ep+R)/n,U+(ep+K*es+R)/n
    phi = ep + F(8,10**23)
    phip = es + F(213,10**23)
    require(phi < F(4,10**9) and phip < F(6,10**9))
    for ideal,q in [(F(33,40),442918502),(F(1,20),26843546),(F(19,20),510027366),
                    (F(469,2474),101775448),(F(2944,11133),141969637),(F(640,3711),92588893),
                    (F(32375,22266),780615996),(F(1407,2474),305326343),
                    (F(9856,11133),475289653),(F(2560,3711),370355574)]:
        require(abs(ideal-q*U)<=R)
    z = exp_error(X)
    z2,z3,z4 = 2*z+R,3*z+2*R,4*z+3*R
    # Compare at the rounded distance first, then charge <= U shift to c,p,h.
    au = F(19,100)*z+F(265,1000)*(2*z+z2)+11*R
    p0 = au+F(217,100)*z2+R
    yz4 = X*z4+R
    tail = F(173,1000)*(yz4+z)+7*R
    call = p0+tail+F(3,2)*U
    put = (1+3*X)*z3+R+F(9,8)*U
    hit = (F(5,8)+X/2)*z2+2*R+K*U
    require(hit < F(1,1000000))
    # Sigmoid, additive clock constants, final product. A divisor truncates.
    sigmoid = sigmoid_error()
    time = F(19,20)*sigmoid+3*R
    steady = 2*hit+U
    target = (3*call+9*put+4*(steady+hit+R))/16+U
    db = K*time+R+exp_error(F(1))
    da = hit+F(3,2)*time+R+exp_error(F(2))
    v = hit+K*time+R
    blended = phi+F(65,100)*v
    cross = F(13,10)*(D*(hit+time+db)+3*R)+D*blended+R
    # Exact a*,b* and states are in [0,1]; rounded db,da are also in [0,1].
    eg = F(1,4)
    require(D*F(13,10)+cross < eg)
    b = db+target+cross+eg*steady+4*R
    a = da+steady+2*R
    require(max(b,a) < F(8,10**6))
    decay = 1/(1+F(1,40)+F(1,2*40**2))
    rho = decay+max(db+cross,da)
    require(rho < F(122,125))
    # Derivative envelopes. At the rounded distance the true slopes obey
    # 3/2, 9/8, 3/4. The directional inputs have magnitude at most 1/8.
    cd = (F(3,2)+F('1.46')*z+F('.57')*z3+F('.89')*z4+F('.69')*yz4+13*R)/8+R
    pd = (F(9,8)+9*(X*z3+R))/8+R
    hd = (K+(K+X)*z2+R)/8+R
    td = ((F(1,4)+R)/8+R)*F('.951')+R
    require(cd < F('.19') and pd < F('.15') and hd < F('.095') and td < F('.03'))
    Ad = 2*(hd+R)+U
    Bd = (3*cd+9*pd+4*(hd+Ad+2*R))/16+U
    dbd = K*td+2*R
    dad = hd+F('1.5')*td+3*R
    vd = hd+K*td+3*R
    gd = F('1.3')*(D*(hd+td+dbd)+6*R)+(D+3*R)*(F('.65')*vd+R)+2*R
    require(Ad < F('.2') and Bd < F('.2') and dbd < F('.023')
            and dad < F('.15') and gd < F('.055'))
    # Use digital coefficients for the homogeneous state, db+g and da <= .976.
    delta = F(3,125)
    t_b = 8-F('7.8')*delta + F('.023')+F('.055')+F('.4')*eg+6*R
    t_a = 8-F('7.8')*delta + F('.15')+3*R
    require(max(t_b,t_a)<8)
    # (1-exp(-k*t))/(1-exp(-t/2)) <= 2*k for k >= 1/2.
    # Separate the equilibrium error from the fixed per-step errors.
    b_envelope = (db+cross+eg*steady+4*R+db*target)/(1-decay)+F('1.5')*target
    a_envelope = (da+2*R+da*steady)/(1-decay)+3*steady
    # Let alpha=1-exp(-dt/2). Then dt/alpha <= 2+dt <= 3.
    a0 = 1-decay
    g_scaled = F('1.3')*(D*(3*(hit+db)+time/a0)+3*R/a0)+3*D*blended+R/a0
    da_scaled = 3*hit+(F('1.5')*time+R+exp_error(F(2)))/a0
    # g <= (1-db)/4 by integrating the nonnegative upper-right kernel.
    tight_b = ((db+4*R+db*target)/a0+g_scaled*(1+steady)
               +F('1.5')*(target+steady/4))
    tight_a = da_scaled*(1+steady)+2*R/a0+3*steady
    tight = min(max(b_envelope,a_envelope,R),max(tight_b,tight_a,R))
    require(tight<F(1,10000))
    def upper(x):
        # Numerical display rounded toward +infinity to 15 decimal places.
        return -((-x*10**15)//1)/10**15
    result = dict(P19_value=phi,P19_slope=phip,exp_24=exp_error(F(24)),exp_distance=z,
                  exp_2=exp_error(F(2)),sigmoid=sigmoid,call=call,put=put,hit=hit,
                  dt=time,steady=steady,target=target,db=db,da=da,g=cross,blend=blended,
                  local_b=b,local_a=a,homogeneous_row=rho,tangent_b_abs=t_b,tangent_a_abs=t_a,
                  unscaled_state_envelope=max(b,a)/(1-decay), arbitrary_length_state=tight,
                  arbitrary_length_mix=6*(tight+F('.625')*sigmoid+R))
    root = Path(__file__).resolve().parent
    return dict(schema='clock.q29.envelope.v1',proof='rational_arithmetic_given_stated_lemmas',
                sources={n:sha256((root/n).read_bytes()).hexdigest()
                         for n in ('bounds.py','q29_stream.hepta','q29_jet.hepta')},
                upper={k:upper(v) for k,v in result.items()})


if __name__=='__main__':
    print(json.dumps(certify(),indent=2,sort_keys=True))
