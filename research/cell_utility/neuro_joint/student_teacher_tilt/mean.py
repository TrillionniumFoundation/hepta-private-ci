"""Panel means in rational score units. Integer decisions, descriptive floating-point output."""
from fractions import Fraction as Q
from math import exp,fsum,lcm,log,prod
import json

from . import certificate as c

x,np,e,g,m,check,HERE = c.x,c.np,c.e,c.g,c.m,c.check,c.HERE
GRID = 10**9


def load():
    certified = json.loads((HERE/"constants.json").read_bytes())
    check(certified["files"]==c.identity())
    limits = certified["limits"]
    return Q(limits["B"]),Q(limits["M"]),certified["rest"]


def test(values,unit,B,M):
    check(len(values)>=2 and unit>0 and B>0 and M>=0)
    n = len(values)
    size = lcm(unit,B.denominator,M.denominator,GRID)
    nominal = int((B+M)*size)
    numerators = [int(B*size)+v*(size//unit) for v in values]
    check(all(type(v)==int and v>=0 for v in numerators))
    numerator = prod(numerators)
    passed = numerator>20*nominal**n
    step = size//GRID
    # Search a bracket for floor(GRID*(geomean-B-M)) including negative values.
    left = (-nominal)//step
    right = max(numerators)//step+1
    while right-left>1:
        midpoint = (left+right)//2
        if nominal+step*midpoint<=0 or 20*(nominal+step*midpoint)**n<=numerator:
            left = midpoint
        else:
            right = midpoint
    check(20*max(nominal+step*left,0)**n<=numerator<20*(nominal+step*right)**n)
    lower = Q(left,GRID)
    check(passed==(lower>0) or lower==0)
    raw = fsum(log(v/nominal) for v in numerators) if numerator else None
    value = exp(raw) if raw is not None and raw<700 else None
    return dict(B=str(B),M=str(M),panels=n,level="1/20",passed=passed,lower=str(lower),
                display_log_e=raw,display_e=value,display_p_upper=exp(-max(0,raw)) if numerator else 1,
                scale=size,product_bits=numerator.bit_length(),zero=numerators.count(0),
                minimum=str(Q(min(values),unit)),maximum=str(Q(max(values),unit)),
                average_y=str(Q(sum(values),n*unit)))


def analyze(people,rows):
    B,M,rest = load()
    n = len(people)
    check(people.shape==(n,m.P) and rows.shape==(n,m.P,c.r.WIDTH))
    check(people.min()>=0 and people.max()<96)
    for left,right in g.t.t.INTERVALS:
        group = (left<=people)&(people<right)
        check((group.sum(axis=1)==16).all())
        check((np.where(group,people,-1).max(axis=1)==np.where(group,people,96).min(axis=1)).all())
    values = rows.astype(np.int64)
    t,s = values[:,:,0],values[:,:,1]
    check(c.r.u.METHODS[:2]==(c.r.u.PEER,c.r.u.SOLO))
    check(all(((v==0)|((v>=m.N-rest)&(v<m.N))).all() for v in (t,s)))
    gains = e.gain_table()[people]
    peer,peer_details = e.evaluate(gains,t)
    local,local_details = e.evaluate(gains,s)
    delta = peer-local
    included = np.where(gains>0,delta,0)
    result = test(included.sum(axis=1).tolist(),m.P*e.UNIT,B,M)
    result.update(average_x=e.average(delta),average_omitted=e.average(delta-included),
                  peer=peer_details["within"],local=local_details["within"])
    check(Q(result["average_x"])==Q(result["average_y"])+Q(result["average_omitted"]))
    return result
