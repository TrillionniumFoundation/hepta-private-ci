"""Positive-prefix route transport. Session clock, sender identity and setup are prior context."""
from ..direct_flight.simulator import check


def valid(route,clock):
    check(route==tuple(sorted(set(route))),"canonical")
    table = set(route)
    for path in route:
        check(1<=len(path)<=4,"history length")
        prev = 0
        for j,s in enumerate(path):
            t,b = divmod(s,6)
            if clock:
                check(prev<t<=143 and t%12,"chronology")
            else:
                check(t==0,"hidden time")
            check(bool(b//2)==(path[:j] in table),"prior inquiry")
            prev = t


def frame(route,clock,sequence):
    valid(route,clock)
    check(1<=sequence<=65535,"sequence")
    data = bytearray([64+clock])
    width = 1+clock
    for path in route:
        for i,key in enumerate(path):
            label = key+((len(path)-1)<<(8*width-2) if not i else 0)
            data.extend(label.to_bytes(width,"big"))
    check(len(data)<=65535,"length")
    return sequence.to_bytes(2,"big")+len(data).to_bytes(2,"big")+bytes(data)


def receive(raw,clock,sequence):
    check(1<=sequence<=65535 and len(raw)>=5,"header")
    check(int.from_bytes(raw[:2],"big")==sequence,"stale")
    check(int.from_bytes(raw[2:4],"big")==len(raw)-4 and raw[4]==64+clock,"profile")
    width = 1+clock
    rows = []
    rest = raw[5:]
    while rest:
        header = int.from_bytes(rest[:width],"big")
        n,key = divmod(header,1<<(8*width-2))
        used = (1+n)*width
        check(used<=len(rest),"history")
        rows.append((key,*(int.from_bytes(rest[i:i+width],"big") for i in range(width,used,width))))
        rest = rest[used:]
    route = tuple(rows)
    valid(route,clock)
    return route,raw[:2]


def confirm(sequence,raw):
    check(1<=sequence<=65535 and raw==sequence.to_bytes(2,"big"),"confirmation")


def announce(rank,n):
    check(1<=n<=4 and 0<=rank<n,"bank")
    return bytes([rank]) if n>1 else b""


def agreed(raw,echo,n):
    check(1<=n<=4 and raw==echo,"echo")
    if n==1:
        check(not raw,"deterministic")
        return 0
    check(len(raw)==1 and raw[0]<n,"selection")
    return raw[0]
