"""Exact probabilities for a one-neighbor state-conditioned online policy."""
from fractions import Fraction as Q
from itertools import permutations

SCALE = 4096
DEN = 4*SCALE
MAX = DEN*64
V = range(4)
G = tuple(a for a in permutations(V) if all(i!=j for i,j in enumerate(a)))
J = range(len(G))
OTHER = tuple(tuple(j for j in V if j!=i) for i in V)
FAST,SLOW = 4096,65536


def check(value):
    if not value:
        raise ValueError("invalid assignment or score")


def prepare(values,total):
    check(type(values) in (tuple,list) and len(values)==9 and all(
          type(c) is int and 0<=c<=MAX for c in values) and
          type(total) is int and total in (FAST,SLOW))


def rational(values,total):
    """Sorted, arbitrary-precision reference."""
    prepare(values,total)
    a = [Q(c,total) for c in values]
    ordered = sorted(a,reverse=True)
    cut = max((sum(ordered[:j])-1)/j for j in range(1,10))
    return tuple(max(Q(),v-cut) for v in a)


def project(values,total):
    """Use exact integer support elimination without a sort."""
    prepare(values,total)
    use = list(J)
    for _ in J:
        size = len(use)
        top = sum(values[j] for j in use)
        scores = [max(0,size*c+total-top) for c in values]
        next_use = [j for j in J if scores[j]>0]
        if next_use==use:
            check(sum(scores)==size*total)
            return size,tuple(scores)
        check(set(next_use)<set(use) and next_use)
        use = next_use
    raise ValueError("support did not stabilize")


def sample(size,nums,total,ticket):
    check(type(ticket) is int and 0<=ticket<2520*total and len(nums)==9 and
          1<=size<=9 and size*total==sum(nums))
    count = 0
    for j,x in enumerate(nums):
        count += x
        if ticket*size<2520*count:
            return j
    raise ValueError("bad ticket")


def post(matrix):
    """Four states, three potential neighbors per state, one row per local sender."""
    check(len(matrix)==4)
    wire = 0
    for state,v in enumerate(matrix):
        check(len(v)==3 and all(type(x) is int and 0<=x<=SCALE for x in v))
        for col in range(2):
            wire |= (v[col+1]-v[0]+SCALE)<<(14*(2*state+col))
    return wire.to_bytes(14,"little")


def unpack(msg):
    check(type(msg) is bytes and len(msg)==14)
    integer = int.from_bytes(msg,"little")
    values = [((integer>>(14*j))&16383)-SCALE for j in range(8)]
    out = [[0,*values[2*j:2*j+2]] for j in V]
    check(all(max(v)-min(v)<=SCALE for v in out))
    return out


def utilities(rows,state):
    return tuple(sum(rows[i][state][OTHER[i].index(g[i])] for i in V) for g in G)


def observe(messages):
    check(len(messages)==4)
    rows = [unpack(msg) for msg in messages]
    result = []
    for state in V:
        u = utilities(rows,state)
        result.append(tuple(a-min(u) for a in u))
    return result


def available(k):
    return 1<<k


def hit(p,i,j):
    return p>>((available(i)|available(j))+1)&1


def feedback(four):
    check(len(four)==4 and all(ep and len(ep)<=65535 and all(
          type(v) is int and 0<=v<(1<<17) for v in ep) for ep in four))
    rows = []
    for i,ep in enumerate(four):
        vals = [[0,0,0] for _ in V]
        for v in ep:
            for k,j in enumerate(OTHER[i]):
                vals[v&3][k] += hit(v,i,j)
        rows.append([[n*SCALE//len(ep) for n in scores] for scores in vals])
    wire = tuple(post(r) for r in rows)
    shifted = observe(wire)
    for state in V:
        raw = utilities(rows,state)
        check(tuple(k-min(raw) for k in raw)==shifted[state])
    return wire,shifted


class Router:
    """Every graph for this task is fixed before commit receives any observations."""

    def __init__(self,length,wait=1):
        check(type(length) is int and length in (FAST,SLOW,0) and type(wait) is int and wait in (1,4))
        self.length = length
        self.delay = wait
        self.sums = [[0]*9 for _ in V]
        self.pending = [[0]*9 for _ in V]
        self.tick = 0
        self.sent = False

    def forecast(self):
        check(self.tick<64 and not self.sent)
        vectors = []
        for scores in self.sums:
            if self.length==0:
                best = max(scores)
                vectors.append(tuple(Q(int(x==best),scores.count(best)) for x in scores))
            else:
                n,values = project(scores,self.length)
                row = tuple(Q(v,n*self.length) for v in values)
                check(row==rational(scores,self.length))
                vectors.append(row)
        self.sent = True
        return tuple(vectors)

    def commit(self,step,wire):
        check(type(step) is int and self.sent and step==self.tick)
        shifts = observe(wire)
        for k in V:
            for j in J:
                self.pending[k][j] += shifts[k][j]
        self.sent = False
        self.tick += 1
        if self.tick%self.delay==0:
            for k in V:
                for j in J:
                    self.sums[k][j] += self.pending[k][j]
                    self.pending[k][j] = 0
