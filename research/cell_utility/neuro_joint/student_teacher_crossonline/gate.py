"""Four-category Exp4 with implicit exploration. Arithmetic and all sampling cuts are integral."""
from math import isqrt

ARMS=8
Q=1<<16
F=1<<56
R=1<<64
BATCH=3
HORIZON=512
EPOCH=128
# Trial order: private, synchronized, private restart, synchronized restart.
RATES=(16,32,8,16)


def check(ok):
    if not ok:
        raise ValueError("bad feedback event")


def table():
    # Successive square roots of one half, rounded down on the F grid.
    values=[F]
    factor=F//2
    while len(values)<Q:
        factor=isqrt(factor*F)
        values=[v for x in values for v in (x,x*factor//F)]
    check(values[0]==F and all(v>=F//2 for v in values))
    return values


POWER=table()


def draw(bits,adjacency,uniform):
    check(0<=uniform<R and len(adjacency)==8 and 0<=bits<4)
    return bits,tuple(sum(1<<j for j,b in enumerate(adjacency) if a==b)
                      for a in adjacency),uniform


class Gate:
    def __init__(self,rate):
        check(rate in RATES)
        self.rate=rate
        self.costs=[[0]*ARMS for _ in range(4)]
        self.counts=[None]*4

    def reset(self):
        self.__init__(self.rate)

    def weights(self,c):
        if self.counts[c] is None:
            low=min(self.costs[c])
            idx=[val-low for val in self.costs[c]]
            weight=[POWER[x%Q]>>(x//Q) for x in idx]
            check(max(weight)==F)
            total=sum(weight)
            draws=[]
            cdf=last=0
            for v in weight:
                cdf+=v
                cut=R*cdf//total
                draws.append(cut-last)
                last=cut
            check(last==R)
            self.counts[c]=draws
        return self.counts[c]

    def predict(self,event):
        c,groups,coin=event
        for j,v in enumerate(self.weights(c)):
            if coin<v:
                return j,groups[j]
            coin-=v
        raise AssertionError("unassigned ticket")

    def adjust(self,events):
        # Always calculate all denominators before applying any feedback from this round.
        delta=[]
        for category,mask,hit in events:
            check(0<=category<4 and 0<mask<256 and hit in (0,1))
            if hit or mask==255:
                # A common loss translates every score by the same amount.
                continue
            votes=self.weights(category)
            p=sum(v for j,v in enumerate(votes) if (mask>>j)&1)
            check(p>0)
            denom=8*self.rate*p+R
            penalty=(8*Q*R+denom//2)//denom
            delta.append((category,mask,penalty))
        for c,mask,penalty in delta:
            self.counts[c]=None
            for i in range(8):
                if (mask>>i)&1:
                    self.costs[c][i]+=penalty


def report(c,mask,hit):
    check(0<=c<=3 and 0<mask<=255 and hit in (0,1))
    return mask+(c<<8)+(hit<<10)


def inspect(word):
    check(0<=word<2048 and word&255)
    return (word>>8)&3,word&255,word>>10
