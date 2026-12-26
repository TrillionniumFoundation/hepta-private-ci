"""Second-stage assignment on one fixed ordered link."""
from ..direct_flight.simulator import check


def active(t):
    return 1<=t<=143 and t%12!=0


def request(t,agenda,keys):
    check(active(t) and len(agenda)==32 and len(set(agenda))==32,"public ordering")
    check(keys and set(keys)<=set(agenda) and len(set(keys))==len(keys),"keys")
    positions = [agenda.index(k) for k in keys]
    if len(positions)==1:
        return bytes([t,positions[0]])
    body = sum(1<<p for p in positions)
    return bytes([t,32])+body.to_bytes(4,"little")


def asked(t,agenda,raw):
    check(len(raw) in (2,6) and raw[0]==t and active(t),"request")
    if len(raw)==2:
        check(raw[1]<32,"singleton")
        keys = [agenda[raw[1]]]
    else:
        check(raw[1]==32,"bitmap")
        word = int.from_bytes(raw[2:],"little")
        keys = [k for i,k in enumerate(agenda) if word>>i&1]
    check(raw==request(t,agenda,keys),"canonical request")
    return keys


def answer(t,owners):
    check(active(t) and 1<=len(owners)<=32 and all(0<=i<=7 for i in owners),"targets")
    payload = sum(i<<(3*j) for j,i in enumerate(owners))
    return bytes([t])+payload.to_bytes((3*len(owners)+7)//8,"little")


def lookup(t,agenda,packet,roster,wrong=False):
    keys = asked(t,agenda,packet)
    values = [(roster[k]+int(wrong))%8 for k in keys]
    # A rotated but current reply preserves the per-batch permutation.
    return answer(t,values)


class Window:
    def __init__(self):
        self.last = 0
        self.pending = None

    def start(self,t,agenda,keys):
        check(t>self.last and self.pending is None,"one pending round")
        packet = request(t,agenda,keys)
        self.pending = t,asked(t,agenda,packet)
        self.last = t
        return packet

    def finish(self,t,reply,late=False):
        check(self.pending is not None and self.pending[0]==t,"outstanding ticket")
        _,keys = self.pending
        self.pending = None
        if reply is None:
            return {},b""
        if late or not reply or reply[0]!=t:
            return {},b"\xff"
        payload = int.from_bytes(reply[1:],"little")
        raw = [(payload>>(3*j))&7 for j in range(len(keys))]
        check(answer(t,raw)==reply,"response padding")
        return dict(zip(keys,raw,strict=True)),bytes([t])


def size(n):
    check(1<=n<=32,"number of keys")
    return (2 if n==1 else 6)+1+(3*n+7)//8+1


def length(count):
    check(0<=count<=32,"corrections")
    return 0 if count==0 else 4 if count==1 else 1+2*(count>=4)+(25*count+7)//8


def bound(counts,mandatory,n):
    # Dynamic program relaxing which slots may be directed to each peer.
    check(len(counts)==len(mandatory)==7 and 1<=n<=32,"seven peers")
    possible = [0]
    for high,low in zip(counts,mandatory,strict=True):
        check(0<=low<=high<=n,"subcounts")
        nxt = [-1]*(min(n,len(possible)-1+min(4,high-low))+1)
        for j,p in enumerate(possible):
            for added in range(min(4,high-low,n-j)+1):
                nxt[j+added] = max(nxt[j+added],p+length(low+added))
        possible = nxt
    full = sum(map(length,counts))
    upper = max(possible)
    return full,upper,full-upper-size(n)
