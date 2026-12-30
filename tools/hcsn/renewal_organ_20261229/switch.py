"""Small-gain conditions for changing HIA feedback rows. Offline verification."""
import argparse
from fractions import Fraction
from itertools import product
import json
from hia_q38 import CarryNative,CarryAssembly,S,Q


def rows(mode,gain):
    if mode not in (0,1) or type(gain)!=int or not 0<=gain<=S:
        raise ValueError('out of domain')
    block=[[0,0,0,0,0] for _ in range(20)]
    block[mode]=[1-mode,0,gain,0,0]
    return block


def bound(matrix,w):
    if len(w)!=20 or not all(x>0 for x in w):
        raise ValueError('positive metric required')
    return max(Fraction(a*w[i]+b*w[j],S*w[t]) for t,(i,j,a,b,c) in enumerate(matrix))


def simulate(engine,sequence,gain,feedback=False):
    state=(0,Q)+(0,)*18
    carry=(0,)*20
    m=[]
    for t,mode in enumerate(sequence):
        if feedback:
            mode = int(state[0]>state[1])
        state,carry=engine.step(state+(0,)*12,rows(mode,gain),carry)
        m.append(max(state)/Q)
    return m,carry


def main(native):
    engine=CarryNative() if native else CarryAssembly()
    a,b=rows(0,S),rows(1,S)
    weights_a=(2,1)+(1,)*18
    weights_b=(1,2)+(1,)*18
    if bound(a,weights_a)!=Fraction(1,2) or bound(b,weights_b)!=Fraction(1,2):
        raise ArithmeticError('mode proof')
    words=tuple([0,1]*32)
    held=[simulate(engine,(i,)*64,S)[0][-1] for i in (0,1)]
    switched,_=simulate(engine,words,S)
    if held!=[0.,0.] or min(switched)!=1.:
        raise ArithmeticError('switching counterexample failed')
    # Uniform weighted sup norm target, exact projection for the free single coefficient.
    gain=7*S//8
    beta=Fraction(7,8)
    w=(1,)*20
    if max(bound(rows(i,gain),w) for i in (0,1))!=beta:
        raise ArithmeticError('common gain')
    errors=[]
    for seq in product((0,1),repeat=8):
        values,_=simulate(engine,seq,gain)
        for i,value in enumerate(values,1):
            cap=beta**i+(1-beta**i)/(Q*(1-beta))
            if Fraction(value)>cap:
                raise ArithmeticError('bound')
            errors.append(value-float(beta**i))
    repaired,_=simulate(engine,words,gain)
    # Even identical contraction factors per branch do not protect two histories
    # which select different functions on opposite sides of a threshold.
    def choose(x):
        out=[[0,0,0,0,0]]*20
        if x>=Q//2:
            out[0]=[0,0,0,0,S]
        y,_=engine.step((x,)+(0,)*31,out,(0,)*20)
        return y[0]
    jump=choose(Q//2)-choose(Q//2-1)
    if jump!=Q:
        raise ArithmeticError('state-dependent policy counterexample')
    return dict(backend=engine.backend,calls=engine.calls,fixed_64=held,alternating_64=switched[-1],
        adapted_64=repaired[-1],real_prediction_64=float(beta**64),
        uniform_truncation_bound=float(1/(Q*(1-beta))),schedules=256,
        largest_excess_over_geometric_envelope=max(errors),state_dependent_jump_q24=jump,
        interpretation="Changing models with individual spectral radii zero can preserve a full unit. "
        "Common gain still requires a shared schedule or a globally Lipschitz policy.")


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--native', action='store_true')
    print(json.dumps(main(p.parse_args().native),indent=2))
