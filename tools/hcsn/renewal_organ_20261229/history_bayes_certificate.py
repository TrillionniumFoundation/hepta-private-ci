"""Exact certificate for three readout recurrences and direct integer weights. No external dependencies."""
from fractions import Fraction as F
from pathlib import Path
import json

Q = 1 << 24
# Each row contains a,b,c,d for (action, observation) in lexicographic order.
EVENTS = [[0.6988614015888086,0.03556202315557443,0.030227719682238273,0.1928875953688851],[0.12332848263331916,0.14224809262229773,0.005334303473336166,0.7715503814755404],[0.6520050267084572,0.046587052539186526,0.39598994658308556,0.10682589492162693],[0.1150597105956101,0.1863482101567461,0.0698805788087798,0.42730357968650773]]
# (fractional weight bits, round both joints before normalizing, A, B, C)
CONFIG = {
    'native24': (24, True, F(25,8), F(17,10), F(407,8)),
    'late24': (24, False, F(5,8), F(1), F(43,2)),
    'late30': (30, False, F(1,2), F(1,2), F(14))
}


def require(predicate, message):
    if not predicate:
        raise ValueError(message)


def nearest(x):
    return (x + F(1, 2)) // 1


def write_weights(bits):
    return [[nearest(F(w)*(1 << bits)) for w in row] for row in EVENTS]


WEIGHTS = {name: write_weights(conf[0]) for name,conf in CONFIG.items()}


def update(p, action, observation, version='late30'):
    require(type(p) is int and 0 <= p <= Q, 'prior')
    require(type(action) is int and action in (0,1), 'action')
    require(type(observation) is int and observation in (0,1), 'observation')
    a,b,c,d = WEIGHTS[version][2*action+observation]
    r = (Q-p)*a+p*c
    s = (Q-p)*b+p*d
    if CONFIG[version][1]:
        r = (r+Q//2)//Q
        s = (s+Q//2)//Q
    den = r+s
    out = 0
    rem = s
    for _ in range(3):
        digit,rem = divmod(rem*256,den)
        out = out*256 + digit
    return out + int(2*rem>=den)


def poly_min(polynomial):
    c,d,e = polynomial(F(0)), polynomial(F(1)), polynomial(F(1,2))
    a = 2*c + 2*d - 4*e
    b = d-c-a
    if a>0 and -2*a<b<0:
        return c-b*b/(4*a)
    return min(c,d)


def certify(name):
    bits, early, A, B, C = CONFIG[name]
    K = A+(B-A+C)**2/(4*C)
    require(C > abs(A-B) and min(A,B) >= F(1,2), 'initial and vertex')
    lip = C + abs(A-B)
    eps = F(3,10000000)
    minima = []
    for i, row in enumerate(EVENTS):
        a,b,c,d = map(F,row)
        det = a*d-b*c
        require(min(a,b,c,d,det)>0, 'positivity')
        U,V,X,Y = WEIGHTS[name][i]
        S = 1 << bits
        require(0 < min(U,V,X,Y) and max(U+V,X+Y) < S, 'mass range')
        require(Q*S*256 < (1 << 63), 'int64')
        # Weight errors in units of the Q24 state step.
        da,db,dc,dd = [Q*(F(n,S)-F(x)) for n,x in zip((U,V,X,Y),row)]
        require(max(map(abs,(da,db,dc,dd))) <= F(1,2), 'weight error')
        m = min(a+b,c+d)
        delta = abs(c+d-a-b)*K/(Q*m)
        require(m>F(2,Q) and delta<1, 'lower masses')
        ratio = 1/(1-F(2,Q)/m)
        require((1/(m-F(2,Q))+F(1,2))/Q <= eps, 'coarse local error')
        for sign in (1,-1):
            def gap(q):
                u = (1-q)*a+q*c
                v = (1-q)*b+q*d
                s = u+v
                er = (1-q)*da+q*dc
                es = (1-q)*db+q*dd
                interference = sign*(u*es-v*er)
                if early:
                    interference += s/2
                target = A*u*s+B*v*s+C*u*v
                propagation = det*(A*(1-q)+B*q+C*q*(1-q))/(1-delta)
                return target - propagation - (lip*eps+F(1,2))*s*s - ratio*interference
            minima.append(poly_min(gap))
    require(min(minima)>0,'induction')
    return dict(peak_ticks=str(K), probability_bound=float(K/Q),
                worst_quadratic_slack=float(min(minima)), positive_checks=len(minima))


def run():
    data=json.loads(Path(__file__).with_name('history_bayes.json').read_text())
    require(data['matrices']==EVENTS,'coefficient identity')
    output={}
    for name,(bits,early,*_) in CONFIG.items():
        rec=data['validation'][name]
        require(rec['W']==WEIGHTS[name],'materialized weights')
        result=certify(name)
        require(max(rec['local'],rec['global']) <= result['probability_bound'],'stored sample')
        count=0
        for h,(a,b,c,d) in enumerate(WEIGHTS[name]):
            for p in list(range(0,Q,4096))+[1,7,Q-1,Q]:
                x,y=(Q-p)*a+p*c,(Q-p)*b+p*d
                if early:
                    x,y=(x+Q//2)//Q,(y+Q//2)//Q
                require(update(p,h//2,h%2,name)==nearest(F(y*Q,x+y)), 'split quotient')
                count+=1
        result['integer_checks']=count
        output[name]=result
    return output


if __name__=='__main__':
    print(json.dumps(run(),sort_keys=True))
