"""A sparse, mergeable suffix estimator. The state is integer counts only."""
from hashlib import sha256
from struct import pack
from time import perf_counter_ns

from chapter_replication import check

ORDERS = (1,4,8)


class Bank:
    def __init__(self):
        self.data = [{} for _ in range(9)]
        self.total = 0

    def train(self,stream):
        start = perf_counter_ns()
        for row in stream:
            for sequence in row:
                s = bytes(sequence)
                check(len(s)==65,"window")
                for i in range(1,len(s)):
                    token = s[i]
                    for k in range(min(i,8)+1):
                        context = s[i-k:i]
                        cell = self.data[k].get(context)
                        if cell is None:
                            cell = self.data[k][context] = {}
                        cell[token] = cell.get(token,0)+1
                self.total += 64
        return perf_counter_ns()-start

    def merge(self,other):
        check(self is not other,"self-merge")
        for left,right in zip(self.data,other.data,strict=True):
            for key,x in right.items():
                y = left.setdefault(key,{})
                for symbol,count in x.items():
                    y[symbol] = y.get(symbol,0)+count
        self.total += other.total

    def inventory(self):
        h = sha256()
        lengths = []
        for k,layer in enumerate(self.data):
            observed = records = 0
            for x,cell in sorted(layer.items()):
                check(len(x)==k and cell,"key")
                h.update(pack("<BH",k,len(cell))+x)
                for symbol,c in sorted(cell.items()):
                    check(type(c) is int and c>0,"count")
                    h.update(pack("<BQ",symbol,c))
                    observed += c
                    records += 1
            check(observed==self.total//64*(65-max(k,1)),"coverage")
            lengths.append(dict(order=k,contexts=len(layer),edges=records,updates=observed))
        return dict(total=self.total,sha=h.hexdigest(),layers=lengths)

    def scores(self,sequence):
        """Yield the three normalized probabilities of each observed target."""
        x = bytes(sequence)
        prior = self.data[0][b""]
        check(sum(prior.values())==self.total,"root")
        for i,c in enumerate(x[1:],1):
            p = (prior.get(c,0)+.5)/(self.total+128.)
            result = []
            for k in range(1,9):
                observed = self.data[k].get(x[i-k:i]) if k<=i else None
                if observed:
                    n = sum(observed.values())
                    distinct = len(observed)
                    p = (observed.get(c,0)+distinct*p)/(n+distinct)
                if k in ORDERS:
                    result.append(p)
            yield result
