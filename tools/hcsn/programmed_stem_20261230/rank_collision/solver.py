"""Count-space proofs. Every fitted subset or vector here is an ex-post oracle."""
from array import array
from bisect import bisect_left
from collections import deque
from fractions import Fraction
from itertools import product
from source import check


def ratio_order(items):
    return sorted((z for z in items if z.g),key=lambda z:(-Fraction(z.t,z.f),z.digit))


def lp(items,budget):
    # Fractional optimum, plus a dual certificate in exact rational arithmetic.
    remaining = budget
    total = 0
    price = Fraction(0)
    for z in ratio_order(items):
        if remaining<z.g*z.f:
            price = Fraction(z.t,z.f)
            total += remaining*price
            break
        total += z.g*z.t
        remaining -= z.g*z.f
    dual = price*budget+sum(z.g*max(0,z.t-price*z.f) for z in items)
    check(total==dual,'primal dual')
    return Fraction(total),price


def evaluate(rows,counts,robust=False):
    check(len(rows)==len(counts),'dimension')
    g = h = 0
    for z,q in zip(rows,counts):
        check(type(q) is int and 0<=q<=z.g,'count cap')
        g += q*z.t
        h += q*z.f+(z.fee if robust and q else 0)
    return g,h


class Frontier:
    """Exact capacity DP by residue-class sliding maxima. Requires positive f and t."""
    def __init__(self,rows,robust=False):
        check(all(z.t>0 and z.f>0 and 0<=z.g<=z.r for z in rows),'domain')
        self.rows = rows
        self.robust = robust
        self.limit = sum((z.errors if robust else z.f*z.g) for z in rows if z.g)
        self.total = sum(z.correct for z in rows)
        self.choices = []
        best = [0]*(self.limit+1)
        for z in rows:
            if not z.g:
                self.choices.append(None)
                continue
            fee = z.fee if robust else 0
            selected = array('I',[0])*(self.limit+1)
            update = best.copy()
            for offset in range(z.f):
                q = deque()
                for k,b in enumerate(range(offset,self.limit+1-fee,z.f)):
                    current = best[b]-k*z.t
                    while q and q[-1][1]<=current:
                        q.pop()
                    q.append((k,current))
                    if q[0][0]<k-z.g:
                        q.popleft()
                    candidate = q[0][1]+k*z.t
                    if candidate>update[b+fee]:
                        update[b+fee] = candidate
                        selected[b+fee] = k-q[0][0]
            best = update
            self.choices.append(selected)
        self.values = best
        check(best[0]==0 and best[-1]==self.total,'endpoints')
        check(all(a<=b for a,b in zip(best,best[1:])),'monotonicity')

    def at(self,budget):
        check(type(budget) is int and budget>=0,'integer budget')
        return self.values[min(self.limit,budget)]

    def threshold(self,target):
        check(type(target) is int and 0<=target<=self.total,'target')
        return bisect_left(self.values,target)

    def witness(self,budget):
        gain = self.at(budget)
        cost = self.threshold(gain)
        remaining = cost
        vector = []
        for z,chosen in zip(reversed(self.rows),reversed(self.choices)):
            n = chosen[remaining] if chosen is not None else 0
            remaining -= n*z.f+(z.fee if self.robust and n else 0)
            vector.append(n)
        vector.reverse()
        check(not remaining and evaluate(self.rows,vector,self.robust)==(gain,cost),'witness')
        return dict(gain=gain,spent=cost,x=vector)


def class_frontier(rows):
    # With only d and new membership visible, the decision is constant over the class.
    active = [z for z in rows if z.g]
    pairs = []
    for bits in product((0,1),repeat=len(active)):
        h = sum(bit*z.errors for z,bit in zip(active,bits))
        v = sum(bit*z.correct for z,bit in zip(active,bits))
        pairs.append((h,-v))
    record = []
    for h,negative in sorted(pairs):
        if not record or record[-1][1]<-negative:
            record.append([h,-negative])
    return record


def class_at(curve,budget):
    return max(v for h,v in curve if h<=budget)


def density_greedy(ordered,budget):
    left = budget
    value = 0
    chosen = {}
    for z in ordered:
        x = min(z.g,left//z.f)
        value += x*z.t
        left -= x*z.f
        if x:
            chosen[z.digit] = x
    return value,chosen


def compressed(frontier):
    # Periodic delta encoding by fractional-LP intervals, with explicit exceptions.
    from collections import Counter
    stream = frontier.values
    pos = 0
    chunks = []
    for z in ratio_order(frontier.rows):
        blocks = []
        for j in range(z.g):
            block = tuple(stream[k]-stream[k-1] for k in range(pos+1,pos+z.f+1))
            blocks.append(block)
            pos += z.f
        main = Counter(blocks).most_common(1)[0][0]
        overrides = [[z.f*j+i,x] for j,block in enumerate(blocks) for i,x in enumerate(block)
                     if x!=main[i]]
        chunks.append(dict(digit=z.digit,repeat=z.g,cycle=list(main),changes=overrides))
    check(pos==frontier.limit and not frontier.robust,'compression domain')
    return chunks


def expand(chunks):
    path = [0]
    for chunk in chunks:
        deltas = chunk['cycle']*chunk['repeat']
        for i,v in chunk['changes']:
            deltas[i] = v
        for delta in deltas:
            path.append(path[-1]+delta)
    return path
