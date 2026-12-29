"""Independent arbitrary-precision integer specification of the five-word step."""
import importlib.util
from pathlib import Path

SPEC=importlib.util.spec_from_file_location('locked_phi_generator',Path(__file__).parent.parent/'native_phi_20261228/core.py')
PHI=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(PHI)
S,Q=1<<24,1<<30
MIN_DURATION=(S+19)//20
ROW_MAX=S*122//125
SYMBOL='hcsn_cell_step_q24'
WIDTHS=dict(db=255,da=255,equilibrium=1,hit_duration=1,g=69,steady=2,rb=329,ra=257)


def ceiling(n,d):
    return (n+d-1)//d


def product(a,b):
    return a[0]*b[0]//Q,ceiling(a[1]*b[1],Q)


def widen(bounds):
    return max(0,bounds[0]-32),min(Q,bounds[1]+32)


def oracle(call,put,hit,duration,packed):
    values=(call,put,hit,duration,packed)
    if any(type(x) is not int or not 0<=x<(1<<64) for x in values):
        raise ValueError('five unsigned integer words required')
    b,a=packed>>32,packed&((1<<32)-1)
    if any(x>S for x in (call,put,hit,b,a)) or not MIN_DURATION<=duration<=S:
        raise ValueError('native cell-step input domain')
    aw=(3*duration+2)//4
    bw=((S//2+hit)*duration+S//2)//S
    db,da=widen(PHI.EXP.oracle(aw)),widen(PHI.EXP.oracle(bw))
    difference=widen(PHI.oracle(aw,bw))
    den=S+2*hit
    eq=Q*S//den,ceiling(Q*S,den)
    hd=hit*duration//(S//64),ceiling(hit*duration,S//64)
    gd=product(hd,difference)
    g=3*gd[0]//16,ceiling(3*gd[1],16)
    eh=product(eq,(64*hit,64*hit))
    steady=((64*(3*call+9*put)+4*eh[0])//16,
            ceiling(64*(3*call+9*put)+4*eh[1],16))
    positive=product((Q-db[1],Q-db[0]),steady)
    negative=product(g,eq)
    rb=max(0,positive[0]-negative[1]),max(0,positive[1]-negative[0])
    ra=product((Q-da[1],Q-da[0]),eq)
    intervals=dict(db=db,g=g,rb=rb,da=da,ra=ra,equilibrium=eq,hit_duration=hd,steady=steady)
    if any(not 0<=lo<=hi<=Q or hi-lo>WIDTHS[name] for name,(lo,hi) in intervals.items()):
        raise ArithmeticError('declared interval contract failed')
    names=('db','g','rb','da','ra')
    words=tuple(intervals[name][0]//64 for name in names)
    dbw,gw,rbw,daw,raw=words
    if dbw+gw+rbw>S or daw+raw>S or dbw+gw>ROW_MAX or daw>ROW_MAX:
        raise ArithmeticError('native box or contraction guard failed')
    next_b=(dbw*b+gw*a+rbw*S+S//2)//S
    next_a=(daw*a+raw*S+S//2)//S
    deficits=[intervals[name][1]-64*w for name,w in zip(names,words)]
    epsilon_words=max(sum(deficits[:3]),sum(deficits[3:]))+32
    if epsilon_words>877 or not 0<=next_b<=S or not 0<=next_a<=S:
        raise ArithmeticError('state or uniform local-error bound failed')
    return dict(packed=(next_b<<32)|next_a,state=(next_b,next_a),coefficients=words,
        intervals=intervals,epsilon_words=epsilon_words,argument_words=(aw,bw))
