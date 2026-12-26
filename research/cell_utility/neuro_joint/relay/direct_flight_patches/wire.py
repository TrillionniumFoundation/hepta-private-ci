"""Transmit only deviations from the public two-quote default."""
from ..direct_flight.simulator import check


def decision(path,edits):
    return bool(path[-1]&1) != (path in edits)


def validate(table,clock):
    check(table==tuple(sorted(set(table))),"canonical")
    edited = set(table)
    for path in table:
        check(1<=len(path)<=4,"length")
        prior = 0
        for i,key in enumerate(path):
            t,m = divmod(key,6)
            check((prior<t<=143 and t%12) if clock else t==0,"time")
            check(bool(m//2)==bool(i and decision(path[:i],edited)),"previous status")
            prior = t


def transmit(table,clock,seq):
    check(1<=seq<=65535,"sequence")
    validate(table,clock)
    output = bytearray([96+clock])
    size = 1+clock
    for row in table:
        for i,key in enumerate(row):
            marker = (len(row)-1)<<(size*8-2) if not i else 0
            output.extend((marker+key).to_bytes(size,"big"))
    check(len(output)<=65535,"frame")
    return seq.to_bytes(2,"big")+len(output).to_bytes(2,"big")+bytes(output)


def receive(raw,clock,seq):
    check(1<=seq<=65535 and len(raw)>=5,"header")
    check(int.from_bytes(raw[:2],"big")==seq,"stale")
    check(int.from_bytes(raw[2:4],"big")==len(raw)-4 and raw[4]==96+clock,"profile")
    size = 1+clock
    i = 5
    paths = []
    while i<len(raw):
        head = int.from_bytes(raw[i:i+size],"big")
        more,first = divmod(head,1<<(size*8-2))
        i += size
        check(i+more*size<=len(raw),"short")
        row = [first]
        for _ in range(more):
            row.append(int.from_bytes(raw[i:i+size],"big"))
            i += size
        paths.append(tuple(row))
    table = tuple(paths)
    validate(table,clock)
    return table,raw[:2]


def install(table,clock,seq):
    raw = transmit(table,clock,seq)
    copy,ack = receive(raw,clock,seq)
    check(ack==seq.to_bytes(2,"big") and table==copy,"installation")
    price = 7+(1+clock)*sum(map(len,table))
    check(price==len(raw)+len(ack),"paid")
    return price
