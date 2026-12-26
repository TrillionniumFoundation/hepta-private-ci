"""Trusted scheduler to broker. Endpoint orders do not include later outcomes."""
from math import factorial
from ..direct_flight.simulator import check
from ..direct_flight_delay.route import SEEDS,assignment


def rank(sequence):
    pool = list(range(8))
    check(len(sequence)==8 and set(sequence)==set(pool),"all endpoints")
    word = 0
    for k in sequence:
        word = word*len(pool)+pool.index(k)
        pool.remove(k)
    return word


def restore(word):
    check(0<=word<factorial(8),"code range")
    pool = list(range(8))
    order = []
    for width in range(7,-1,-1):
        i,word = divmod(word,factorial(width))
        order.append(pool.pop(i))
    return tuple(order)


def announce(day,permutations):
    check(day in range(12) and len(permutations)==48,"day")
    return bytes([day])+b"".join(rank(seq).to_bytes(2,"big") for seq in permutations)


def recover(day,packet):
    check(day in range(12) and len(packet)==97,"header")
    if packet[0]!=day:
        return None,b"\xff"
    rows = [restore(int.from_bytes(packet[j:j+2],"big")) for j in range(1,97,2)]
    return rows,bytes([day])


def accepted(day,ack):
    return ack==bytes([day])


def indexed(seed):
    check(seed in SEEDS,"pre-agreed orders")
    code = bytes([SEEDS.index(seed)])
    orders = assignment(SEEDS[code[0]])[0]
    ack = code[:]
    check(code==ack,"session")
    return orders,[len(code)+len(ack),2]


def acquire(seed):
    orders,fee = indexed(seed)
    delivered = []
    normal = [0,0]
    expired = [0,0]
    for d,v in enumerate(orders):
        packet = announce(d,v)
        rows,ack = recover(d,packet)
        check(accepted(d,ack) and v==rows,"exact schedule")
        delivered.append(rows)
        normal[0] += len(packet)+len(ack)
        normal[1] += 2
        old = announce((d-1)%12,v)
        missing,ack = recover(d,old)
        check(missing is None and not accepted(d,ack),"fallback broadcast")
        expired[0] += len(old)+len(ack)
        expired[1] += 2
    bits = (factorial(8)**576-1).bit_length()
    return delivered,dict(index=fee,daily=normal,expired=expired,bits=bits)


def targets(tasks,orders,roster):
    positions = []
    for seq,order in zip(tasks,orders,strict=True):
        sinks = {}
        for j,row in enumerate(order):
            for buyer,n in enumerate(row):
                q = seq[8*j+n]
                k = 3*roster[q.origin,q.dest]+q.profile
                check(k not in sinks,"one buyer")
                sinks[k] = buyer
        check(len(sinks)==384,"all slots")
        positions.append(sinks)
    return positions
