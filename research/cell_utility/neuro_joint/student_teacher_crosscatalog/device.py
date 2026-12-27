"""One-byte orders and responses, with no training dependency at the consumer."""
from hashlib import sha256
from itertools import combinations,permutations
from math import gcd

from ..student_teacher_crosspool import packet

CAP = 12
ROWS = 799
WORDS = (0,1,2,3)
ORDERS = tuple(permutations(WORDS))
PAIRS = tuple(combinations(WORDS,2))
POW = (0,)+tuple(3**j for j in range(13))
MAP = tuple(tuple(PAIRS.index(tuple(sorted((p[i],p[j])))) for i,j in PAIRS)
            for p in ORDERS)
SIZE = 4+805+500
STOP = 24


def require(ok):
    if not ok:
        raise ValueError("invalid catalog message or model")


def encode_fields(values,bits):
    # Big-endian. Pad only the lowest positions.
    v = 0
    for x in values:
        require(type(x) is int and 0<=x<1<<bits)
        v = v<<bits | x
    count = len(values)*bits
    return (v<<(-count%8)).to_bytes((count+7)//8,"big")


def read_fields(raw,n,bits):
    require(len(raw)==(n*bits+7)//8)
    word = int.from_bytes(raw,"big")
    pad = (-n*bits)%8
    require(word%(1<<pad)==0)
    return [(word>>(pad+bits*(n-i-1)))% (1<<bits) for i in range(n)]


def load(raw,pinned):
    # The pinned value identifies a preapproved table, not a signature.
    require(type(raw) is bytes and len(raw)==SIZE)
    require(raw[:3]==b"HC1" and 0<=raw[3]<=32)
    require(sha256(raw).hexdigest()==pinned)
    index = read_fields(raw[4:809],230*7,4)
    actions = read_fields(raw[809:],ROWS,5)
    require(max(actions)<=STOP)
    by_signal = {}
    for pos in range(0,len(index),7):
        born,*exps = index[pos:pos+7]
        require(born<=CAP and max(exps)<len(POW) and 1 in exps)
        row = tuple(POW[i] for i in exps)
        require(row not in by_signal)
        by_signal[row] = born
    keys = list(by_signal)
    require(keys==sorted(keys) and by_signal[(1,)*6]==0)
    table = {(n,row):None for n in range(CAP) for row,born in by_signal.items() if n>=born}
    require(len(table)==ROWS)
    table.update(zip(table,actions,strict=True))
    return raw[3] or None,table


def likelihood(snapshot):
    result = []
    for pair in PAIRS:
        weight = 1
        for i,x in enumerate(snapshot):
            relative = x if i in pair else -x
            if relative==-packet.PROOF:
                weight = 0
                break
            if 0<relative<packet.PROOF:
                weight *= 3**relative
        result.append(weight)
    d = gcd(*result)
    require(d>0)
    return tuple(w//d for w in result)


def canonical(row):
    pairs = sorted((min(row[i],row[5-i]),max(row[i],row[5-i])) for i in range(3))
    key = tuple(x for x,_ in pairs)+tuple(y for _,y in reversed(pairs))
    for p,indices in zip(ORDERS,MAP,strict=True):
        trial = tuple(row[i] for i in indices)
        if trial==key or trial[::-1]==key:
            return key,p
    raise ValueError("no compatible renaming")


def request(model,history,n):
    require(type(n) is int and 0<=n<=CAP and len(history)==4)
    require(sum(packet.cost(v) for v in history)<=n)
    key,mapping = canonical(likelihood(history))
    if n==CAP:
        return None
    code = model[n,key]
    if code==STOP:
        return None
    route = tuple(mapping[i] for i in ORDERS[code])
    return bytes([ORDERS.index(route)])


def choose(order,cues):
    require(type(order) is bytes and len(order)==1 and order[0]<24)
    priority = ORDERS[order[0]]
    rank = 4
    chosen = None
    looked = 0
    for i,token in enumerate(cues):
        require(type(token) is int and token in WORDS)
        looked += 1
        new = priority.index(token)
        if new<rank:
            rank,chosen = new,i
        if rank==0:
            break
    require(chosen is not None)
    return chosen,looked


def advance(state,report):
    i,x = packet.receive(report)
    after = list(state)
    after[i] = packet.step(after[i],x)
    require(likelihood(after))
    return tuple(after)


def current_prior(raw):
    # Fixed risk 1/2. Only relative word orientation survives.
    values = likelihood(packet.decode(raw,CAP,False))
    combined = tuple(x+y for x,y in zip(values,reversed(values),strict=True))
    common = gcd(*combined)
    return tuple(x//common for x in combined)


def decide(current,cue):
    require(cue in WORDS and len(current)==6 and sum(current)>0 and min(current)>=0)
    pos = sum(w for pair,w in zip(PAIRS,current,strict=True) if cue in pair)
    return packet.bucket(pos,sum(current)-pos)


def update(current,report):
    cue,x = packet.receive(report)
    vector = [0]*4
    vector[cue] = x
    after = tuple(u*v for u,v in zip(current,likelihood(vector),strict=True))
    scale = gcd(*after)
    require(scale>0)
    return tuple(x//scale for x in after)
