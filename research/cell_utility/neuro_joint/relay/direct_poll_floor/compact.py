"""Small in-memory tables for a trusted local caller. No external input parser."""
from hashlib import sha256
from math import lcm,gcd
from ..direct_repeated.study import check


def event(op):
    kind,j,*tail = op
    check(0<=j<256,"ordinal")
    if kind in ("bridge","guard"):
        check(not tail,"no peer")
        return 6+int(kind=="guard"),j
    check(kind in ("assign","poll") and len(tail)==1 and tail[0] in range(3),"peer")
    return tail[0]+3*int(kind=="poll"),j


def encode(start):
    table = bytearray()
    def emit(node):
        offset = len(table)
        kind,j = event(node.op)
        children = sorted(node.children.items()) if node.decision==-1 else []
        check(len(children)<8 and node.decision in (-1,0,1),"branch")
        table.extend([kind+8*(node.decision+1)+32*len(children),j])
        patches = []
        for obs,child in children:
            check(len(obs)<256,"response length")
            table.extend([len(obs)])
            table.extend(obs)
            patches.append((len(table),child))
            table.extend(b"\0\0")
        for i,child in patches:
            table[i:i+2] = emit(child).to_bytes(2,"big")
        return offset
    check(emit(start)==0 and len(table)<65536,"size")
    return bytes(table)


def step(table,off,op):
    if off is None:
        return 0
    tag = table[off]
    if event(op)!=(tag%8,table[off+1]):
        return 0
    return (tag//8)%4-1


def advance(table,off,answer):
    if answer is None or off is None:
        return None
    degree = table[off]//32
    pos = off+2
    for i in range(degree):
        end = pos+1+table[pos]
        if table[pos+1:end]==answer:
            return int.from_bytes(table[end:end+2],"big")
        pos = end+2
    return None


def evaluate(table,trace,price):
    idx = calls = reads = 0
    for op,options,obs in trace:
        calls += 1
        decision = step(table,idx,op)
        if decision>=0:
            g,b,r,j = options[decision]
            return g-price*(b+r),calls,reads
        idx = advance(table,idx,obs)
        reads += 1
        check(idx is not None,"known response")
    raise ValueError("unterminated")


def bundle(witness):
    scale = lcm(*(c.denominator for c,a,t in witness))
    weights = [int(c*scale) for c,a,t in witness]
    common = gcd(*weights)
    weights = [w//common for w in weights]
    width = (max(weights).bit_length()+7)//8
    payload = bytearray([len(witness),width])
    for w,(c,a,table) in zip(weights,witness,strict=True):
        payload.extend(w.to_bytes(width,"big"))
        payload.extend(len(table).to_bytes(2,"big"))
        payload.extend(table)
    return bytes(payload),weights


def select(payload,ticket):
    width = payload[1]
    pos = 2
    check(ticket>=0,"ticket")
    for k in range(payload[0]):
        w = int.from_bytes(payload[pos:pos+width],"big")
        pos += width
        n = int.from_bytes(payload[pos:pos+2],"big")
        pos += 2
        if ticket<w:
            return payload[pos:pos+n]
        ticket -= w
        pos += n
    raise ValueError("draw outside support")


def deployment(witness):
    payload,weights = bundle(witness)
    before = 0
    for w,(c,a,table) in zip(weights,witness,strict=True):
        check(select(payload,before)==select(payload,before+w-1)==table,"table lookup")
        before += w
    return dict(size=len(payload),weights=weights,bytes=[len(t) for c,a,t in witness],
                digest=sha256(payload).hexdigest())
