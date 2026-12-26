from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations,product
from math import comb
from ..direct_flight.simulator import check
from ..direct_flight_obscured.matrix import dot
from .integer import Matrix
from ..direct_flight_obscured.tree import alternatives
from ..direct_flight_renew.policy import RULES,metric
from .tree import setup,project,make,response,symbols


def size(p,paid):
    b = symbols(paid)
    return (b**p-1)//(b-1)


def packet(p,paid,ordinal,code):
    n = size(p,paid)
    check(0<=code<1<<n and 0<=ordinal<256,"table index")
    return bytes([p,paid,ordinal])+code.to_bytes((n+7)//8,"little")


def decode(p,paid,ordinal,raw):
    code = int.from_bytes(raw[3:],"little")
    check(packet(p,paid,ordinal,code)==raw,"table frame")
    return code,bytes([ordinal])


@lru_cache(None)
def patterns(p,k):
    # Independent replay expands every possible placement of candidates,
    # then each ternary gate/outcome pattern for those candidates.
    laws = alternatives(p)
    out = []
    for subset in combinations(range(p),k):
        for result in product((0,1,2),repeat=k):
            counts = [1]*len(laws)
            path = [0]*p
            for j,r in zip(subset,result,strict=True):
                path[j] = r
                for i,law in enumerate(laws):
                    counts[i] *= (2,0 if law[j] else 1,2 if law[j] else 1)[r]
            out.append((path,counts))
    check(all(sum(v)==comb(p,k)*4**k for v in zip(*(x for _,x in out),strict=True)),"mass")
    return out


@lru_cache(None)
def replay(profile,paid,code):
    n,m,k,total = profile
    p,unit = setup(profile,paid)
    laws = alternatives(p)
    income = [0]*len(laws)
    attempts = [0]*len(laws)
    for path,weights in patterns(p,k):
        j = value = asks = 0
        for z in path:
            if not z:
                if paid:
                    j = 4*j+4
                continue
            if code>>j&1:
                asks += 1
                value += (total if z==2 else 0)-11*k
                action = z
            else:
                action = 0
            j = symbols(paid)*j+1+action
        for i,w in enumerate(weights):
            income[i] += value*w
            attempts[i] += asks*w*max(1,k)
    gains = tuple(v/unit for v in project(income,n,p))
    asks = tuple(v/unit for v in project(attempts,n,p))
    # Expected persistent eligible slots times the mean saving.
    benchmark = tuple(F(sum(bits)*(total-11*k),2*n) for bits in alternatives(n))
    return tuple(v-x for v,x in zip(benchmark,gains,strict=True)),gains,asks


def mix(profile,paid,policies,weights):
    rows = [replay(profile,paid,b) for b in policies]
    return [tuple(dot(col,weights) for col in zip(*values,strict=True))
            for values in zip(*rows,strict=True)]


def installed(source,paid,result):
    p,_ = setup(source,paid)
    bits = []
    for j,frame in enumerate(result["support"],1):
        code,echo = decode(p,paid,j,bytes.fromhex(frame))
        check(echo==bytes([j]),"echo")
        bits.append(code)
    return bits


@lru_cache(None)
def solve(profile,paid):
    p,_ = setup(profile,paid)
    tree = make(profile,paid)
    matrix = [replay(profile,paid,0)[0]]
    policies = [0]
    n = profile[0]
    plan = Matrix(len(matrix[0]),2*n*comb(n,p)*setup(profile,paid)[1])
    for _ in range(256):
        high,mass,dual = plan.offer(matrix[-1])
        regret,witness = response(profile,paid,tree,dual)
        low = dot(regret,dual)
        check(low<=high,"interval")
        if low==high:
            break
        check(regret not in matrix,"progress")
        policies.append(witness)
        matrix.append(regret)
    use = [j for j,z in enumerate(mass) if z]
    frames = [packet(p,paid,i,policies[j]).hex() for i,j in enumerate(use,1)]
    weights = tuple(mass[i] for i in use)
    result = dict(support=frames,weights=weights,lower=low,upper=high,prior=dual,
                  oracle=packet(p,paid,0,witness).hex(),columns=len(mass),pivots=plan.turns)
    check(replay(profile,paid,witness)[0]==regret,"oracle replay")
    active = installed(profile,paid,result)
    for i,bits in zip(use,active,strict=True):
        check(replay(profile,paid,bits)[0]==matrix[i],"support replay")
    regrets,gains,asks = mix(profile,paid,active,weights)
    check(max(regrets)==high,"upper witness")
    return dict(result,regrets=regrets,increment=gains,attempts=asks)


@lru_cache(None)
def baseline(profile):
    n,m,k,total = profile
    y = (F(total,k),)*k if k else ()
    values = {}
    for rule in RULES:
        raw = []
        for bits in alternatives(k):
            first = bool(bits and bits[0])
            cut = bits.count(first)
            raw.append(metric(y,rule,cut,first)[0][3])
        values[str(rule)] = max(project(raw,n,k))
    return values
