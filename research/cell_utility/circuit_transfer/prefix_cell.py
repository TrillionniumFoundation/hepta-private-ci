"""One outstanding decision, integer peer updates and a worst-case prefix reserve."""
from bisect import insort

BUDGET = 12016
N = 10
NONE = -1
MODES = {
    "learn": (BUDGET,True,True,tuple(range(N))),
    "frozen":(BUDGET,False,True,tuple(range(N))),
    "pair":  (BUDGET,True,True,(1,3)),
    "mean":  (BUDGET,True,False,tuple(range(N))),
    "stop":  (BUDGET,False,True,()),
    "open":  (None,True,True,tuple(range(N))),
    "small": (BUDGET//2,True,True,tuple(range(N))),
    "large": (2*BUDGET,True,True,tuple(range(N))),
}


def valid(ok,msg):
    if not ok:
        raise ValueError(msg)


def select(entry,peers,tail,updates,used,gain,limit,source):
    den = entry[0]
    if not den:
        return NONE
    row = entry[1+tail]
    choice = NONE
    a,b = 0,1
    for j in peers:
        if j==source or used[j]>=limit:
            continue
        num = row[j]*8+(den*gain[j] if updates else 0)
        d = 8+(used[j] if updates else 0)
        if num*b>a*d:
            choice,a,b = j,num,d
    return choice


class Cell:
    """Use a declared maximum of K failures. Each attempt consumes its full quota."""
    def __init__(self,prior,K,mode):
        valid(type(K) is int and 20<=K<=500 and K%20==0 and mode in MODES,"horizon")
        self.D,self.updates,self.tail,self.peers = MODES[mode]
        self.K = K
        self.prior = prior
        self.n = 0
        self.load = [0]*N
        self.gain = [0]*N
        self.padded = [0]*K
        self.total = 0
        self.potential = 0
        self.pending = NONE
        self.last_offer = NONE
        self.denials = 0

    def worst(self):
        # Replace one unused zero with -250. It either belongs to the bottom K/20,
        # or bumps out the last member of that tail.
        kth = self.padded[self.K//20-1]
        return self.potential-1008+20*(-250-min(0,kth))

    def request(self,i,b):
        valid(self.n<self.K and self.pending==NONE,"horizon or pending")
        valid(type(i) is int and 0<=i<N and type(b) is int and 0<=b<5,"source or bin")
        j = select(self.prior[5*i+b],self.peers,self.tail,self.updates,self.load,
                   self.gain,(self.n+4)//4,i)
        self.last_offer = j
        if j!=NONE and self.D is not None and self.worst() < -self.D:
            self.denials += 1
            j = NONE
        self.n += 1
        if j!=NONE:
            self.pending = j
            self.load[j] += 1
        return j

    def reply(self,j,passed,calls):
        valid(type(j) is int and j==self.pending and j!=NONE,"wrong peer")
        valid(type(passed) is int and passed in (0,1) and type(calls) is int
              and 1<=calls<=250,"invalid result")
        r = 200*passed-calls
        self.total += 4*r-8
        self.padded.remove(0)
        insort(self.padded,r)
        self.potential = self.total+20*sum(self.padded[:self.K//20])
        if self.updates:
            self.gain[j] += r-2-(5*max(-r-64,0) if self.tail else 0)
        self.pending = NONE
