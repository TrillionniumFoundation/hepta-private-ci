"""Exact integer checks for the old packet on the finite alphabet and a collision."""
from pathlib import Path
from fractions import Fraction as F
import sys,json
import numpy as np
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import phase_packets as c
import phase_core as p


def lift(a):
    den=0
    ratios=[]
    for x in a.ravel():
        n,d=float(x).as_integer_ratio()
        ratios.append((n,d))
        den=max(den,d)
    return np.array([n*(den//d) for n,d in ratios],dtype=object).reshape(a.shape),den


def certificate():
    # W and R are the actual binary64 values, not ideal cosine evaluations.
    W,wd=lift(c.W)
    R,rd=lift(c.INVERSE)
    scale=F.from_float(float(c.SCALE))
    n=28
    B=np.zeros((64,64),dtype=object)
    for i in range(n):
        for j in range(n):
            addr=(8*i//n)*8+8*j//n
            B[:,addr]+=W[i,:,j]*(63**(27-i)*64**i)
    B*=3*scale.numerator
    denom=wd*64**27*512*scale.denominator
    d=B.T@R-c.T8.T.astype(int).astype(object)*(denom*rd)
    residual=F(int(np.max(np.abs(d).sum(0))),denom*rd)
    op=F(int(np.max(np.abs(R).sum(0))),rd)
    wnorm=F(int(np.max(np.abs(W).sum(2))),wd)
    p.check(wnorm<=2,'dot norm')
    D=F(63,64)
    G=F(3,8)
    q=1<<24
    # g<=2^-38 is a conservative absolute error in the pre-round drive.
    g=F(1,1<<38)
    rho=(1-D**n)/(1-D)
    enc=((1+F(1,128))/q+g/64)*rho
    final=F(1,1<<33)
    worst=residual+op*scale*enc+final
    p.check(worst<F(1,32),'inverse not reliable')
    state_dev=G*(1-D**n)+enc
    p.check(F(7,16)-state_dev>F(1,4) and F(7,16)+state_dev<F(3,4),'routing capacity')
    return dict(affine_residual=float(residual),max_read_column=float(op),max_drive_l1=float(wnorm),
        logit_error=float(worst),exact_error=str(worst),half_alphabet=1/32,
        safe_state=[float(F(7,16)-state_dev),float(F(7,16)+state_dev)],
        rounded_bound=float(((1+F(1,128))/q)*rho*scale*np.abs(c.A).sum(0).max()))


def failures():
    i=np.arange(28)+.5
    f=np.cos(np.pi*i*8/28)
    x=np.stack([np.tile(.5+.4*f,28),np.tile(.5-.4*f,28)])
    lo=.5+.4*np.outer(np.cos(np.pi*i*7/28),np.cos(np.pi*i*7/28))
    x=np.vstack([x,lo.ravel()])
    states=c.Integer().encode(x,c.W)
    p.check(np.array_equal(states[0],states[1]),'analytic collision')
    packet=c.words(states)
    routed=c.routed(packet,x)
    recovered,route=c.split_route(routed)
    p.check(recovered==packet,'route header')
    mse=lambda y:np.mean((x-y)**2,axis=1).tolist()
    return dict(collision_equal=True,any_fixed_decoder_worst_pair_lower=float(np.mean((x[0]-x[1])**2)/4),
                original=mse(c.legacy(packet)),mean16=mse(c.outputs(packet)[1]),
                lift16=mse(c.outputs(packet)[2]),inverse8=mse(c.outputs(packet)[3]),
                routed=mse(c.decode_route(routed)),routes=route.tolist())


def main():return dict(bound=certificate(),failure=failures())


if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=1))
