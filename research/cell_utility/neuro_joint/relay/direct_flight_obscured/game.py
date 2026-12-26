"""Certify finite-game bounds and replay all paid decisions separately."""
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import prod
from ..direct_flight.simulator import check
from .tree import alternatives,concealed,revealed,best
from .matrix import play,dot


def width(k):
    check(0<=k<=6,"candidate cap")
    return ((3**k-1)//2+7)//8


def pack(k,clock,ordinal,bits):
    return bytes((k,int(clock),ordinal))+bits.to_bytes(width(k),"little")


def consume(raw,k,clock,ordinal):
    check(raw[:3]==bytes((k,int(clock),ordinal)) and len(raw)==3+width(k),"policy header")
    bits = int.from_bytes(raw[3:],"little")
    check(bits<1<<((3**k-1)//2),"unused bits")
    return bits,bytes([ordinal])


def confirm(ordinal,receipt):
    check(receipt==bytes([ordinal]),"support index")


@lru_cache(None)
def scenarios(k):
    """0 closed, 1 failed, 2 accepted. Summed integer weights per law."""
    laws = alternatives(k)
    entries = []
    for pattern in product(range(3),repeat=k):
        weights = tuple(prod((2,0 if p else 1,2 if p else 1)[z]
                             for p,z in zip(law,pattern,strict=True)) for law in laws)
        entries.append((pattern,weights))
    check(all(sum(col)==4**k for col in zip(*(w for _,w in entries),strict=True)),"law normalization")
    return entries


@lru_cache(None)
def replay(y,clock,bits):
    # Compute monetary net from actual accepted purchases. At each node
    # choose before consulting any potential singleton outcome.
    k = len(y)
    laws = alternatives(k)
    income = [0]*len(laws)
    count = [0]*len(laws)
    for pattern,weights in scenarios(k):
        pos = 0
        net = attempts = 0
        for payment,outcome in zip(y,pattern,strict=True):
            if not outcome:
                if clock:
                    pos = 3*pos+1
                continue
            if (bits>>pos)&1:
                attempts += 1
                net += (payment if outcome==2 else 0)-11
                symbol = outcome
            else:
                symbol = 0
            pos = 3*pos+1+symbol
        for j,w in enumerate(weights):
            income[j] += w*net
            count[j] += w*attempts
    gains = tuple(F(v,4**k) for v in income)
    purchases = tuple(F(v,4**k) for v in count)
    clairvoyant = tuple(F(sum(v-11 for v,z in zip(y,law,strict=True) if z),2) for law in laws)
    regret = tuple(x-y for x,y in zip(clairvoyant,gains,strict=True))
    return regret,gains,purchases


def mix(lines,p):
    return tuple(dot(col,p) for col in zip(*lines,strict=True))


def test_route(y,clock,weights,routes):
    by_route = [replay(y,clock,b) for b in routes]
    regrets,gains,asks = [mix(lines,weights) for lines in zip(*by_route,strict=True)]
    return dict(worst=max(regrets),against=regrets,net=gains,asks=asks)


@lru_cache(None)
def solve(y,clock):
    k = len(y)
    laws = alternatives(k)
    table = (revealed if clock else concealed)(y,laws)
    # Start with always declining. The best response to the restricted
    # dual prices either certifies the full game, or adds a new column.
    rows = [replay(y,clock,0)[0]]
    policies = [0]
    pivots = 0
    for _ in range(256):
        top,weights,nature,count = play(rows)
        pivots += count
        row,bits = best(table,nature,k,clock)
        lower = dot(row,nature)
        check(lower<=top,"separation")
        if top==lower:
            break
        check(row not in rows,"new separating row")
        rows.append(row)
        policies.append(bits)
    used = [i for i,p in enumerate(weights) if p]
    share = tuple(weights[i] for i in used)
    code = []
    for n,i in enumerate(used,1):
        frame = pack(k,clock,n,policies[i])
        route,echo = consume(frame,k,clock,n)
        confirm(n,echo)
        check(route==policies[i] and replay(y,clock,route)[0]==rows[i],"complete independent replay")
        code.append(frame.hex())
    witness,actions = best(table,nature,k,clock)
    check(replay(y,clock,actions)[0]==witness,"independent separation replay")
    operational = test_route(y,clock,share,[policies[i] for i in used])
    check(operational["worst"]==top and dot(witness,nature)==lower,"certificates")
    return dict(upper=top,lower=lower,columns=len(weights),pivots=pivots,
                policies=code,weights=share,prior=nature,witness=pack(k,clock,0,actions).hex(),
                reference=operational,cold=sum(len(x)//2+1 for x in code),
                stored=len(used),selector=0 if len(used)==1 else 2)


def transfer(solution,k,target):
    bits = []
    for i,hexvalue in enumerate(solution["policies"],1):
        q,receipt = consume(bytes.fromhex(hexvalue),k,False,i)
        confirm(i,receipt)
        bits.append(q)
    return test_route(target,False,solution["weights"],bits)
