"""Plan both proposals using only fully settled earlier trials."""
from itertools import product
import os

from quarter_bare import mapped
from sense_prepare import check

LOCK = "ffeb216e94c6a37c61f2abcd96fd59da3de18735bfd4964438435c07dfd522bf"
B = 1<<46
BAD = (1<<64)-1
KEYS = tuple(product((0,1),repeat=3))


class Core:
    def __init__(self,path):
        self.fds = []
        try:
            ops = mapped(path,LOCK,"tandem",self.fds)
            self.margin = ops["tandem_margin"]
            self.initial = ops["tandem_initial"]
            self.final = ops["tandem_final"]
        except BaseException:
            self.close()
            raise

    def close(self):
        while self.fds:
            os.close(self.fds.pop())


def index(a,b,c):
    return (a<<2)+(b<<1)+c


def path(g):
    a,b,c,_,_,_,d,e = g
    return int(a>0),int(b>0),int(c>0),c,d,e


def use(u,proposal,d):
    return proposal if (proposal-u)*d>0 else u


class Table:
    def __init__(self,core):
        self.core = core
        self.sums = [[0]*4 for _ in range(8)]

    def observe(self,g):
        a,b,c,m,d,e = path(g)
        row = self.sums[index(a,b,c)]
        row[0] += m
        row[2+int(d>0)-int(d<0)] += e
        check(all(-B<=w<=B for w in row),"bounds")

    def first(self,a):
        current = 0
        margins = []
        for c in (0,1):
            row = self.sums[index(a,1,c)]
            current += row[0]
            v = self.core.margin(*(B+x for x in row))
            check(v!=BAD,"stage 1")
            margins.append(v)
        choose = self.core.initial(*margins)
        check(choose in (0,1),"first proposal")
        return choose,int(current>0)

    def last(self,a,b,c,u):
        _,down,_,up = self.sums[index(a,b,c)]
        q = self.core.final(u,B+down,B+up)
        check(q in (0,1),"second proposal")
        return q

    def freeze(self):
        starts = [self.first(a) for a in (0,1)]
        menu = dict(joint=tuple(s[0] for s in starts),greedy=tuple(s[1] for s in starts),
                    stable=(0,0),attempt=(1,1),sign=(0,1))
        final = [tuple(self.last(a,b,c,u) for a,b,c in KEYS) for u in (0,1)]
        return {name:tuple(proposal)+tuple(final[proposal[a]*b][index(a,b,c)] for a,b,c in KEYS)
                for name,proposal in menu.items()}

    def score(self,policy):
        total = 0
        for i,(a,b,_) in enumerate(KEYS):
            m,down,zero,up = self.sums[i]
            u = policy[a]*b
            q = policy[2+i]
            total += u*(m+zero)+max(u,q)*up+min(u,q)*down
        return total
