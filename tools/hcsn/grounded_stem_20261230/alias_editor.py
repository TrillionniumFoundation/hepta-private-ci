"""A typed finite-equivalence editor driven by terminal reward, no task lexicon."""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
from itertools import combinations, permutations
import numpy as np

from .scale_replay import require

LIMIT = 256


def pair(i,j):
    return (i,j) if i<j else (j,i)


def countmask(js):
    return sum(1<<j for j in js)


def query_valid(q,left):
    require(1<=len(q)<len(left)<=6 and len(set(q))==len(q)
            and len(set(left))==len(left), "invalid slots")


def choices(q, labels, equal, excludes):
    """Feasible label sets. Each query and each presented list has distinct senses."""
    query_valid(q,labels)
    known = {i:j for i,x in enumerate(q) for j,y in enumerate(labels) if equal(x,y)}
    used = {j:i for i,j in known.items()}
    require(len(known)==len(used) and sum(equal(x,y) for x in q for y in labels)==len(known),
            "two query matches for one sense")
    def allowed(i,j):
        if i in known or j in used:
            return known.get(i) == j
        return not excludes(q[i],labels[j])
    masks = set()
    options = [[allowed(i,j) for j in range(len(labels))] for i in range(len(q))]
    for pi in permutations(range(len(labels)),len(q)):
        if all(options[i][j] for i,j in enumerate(pi)):
            masks.add(countmask(pi))
    require(bool(masks),"impossible task under editor assumptions")
    return sorted(masks)


def probe(n, masks):
    """Minimise worst branch size, then squared counts, then clicks, then index."""
    if len(masks)==1:
        return masks[0]
    def criterion(proposal):
        counts = Counter((proposal^truth).bit_count() for truth in masks)
        return max(counts.values()),sum(c*c for c in counts.values()),proposal.bit_count(),proposal
    return min(range(1<<n),key=criterion)


def distance(n,reward):
    if type(reward) not in (float,int) or not np.isfinite(reward):
        raise ValueError("bad reward")
    value = round((1-reward)*n/2)
    require(0<=value<=n and abs(reward-(1-2*value/n))<1.e-9,"reward is not a Hamming observation")
    return value


def update(masks, action, d):
    keep = [u for u in masks if (u^action).bit_count()==d]
    require(keep and (len(masks)==1 or len(keep)<len(masks)),"contradictory revelation")
    return keep


def cost(n,masks,true):
    """Exact counterfactual probes for the known Hamming law, never used to label."""
    require(true in masks, "new item contradicts frozen hypothesis")
    count = 0
    while True:
        proposal = probe(n,masks)
        count += 1
        masks = update(masks,proposal,(proposal^true).bit_count())
        if len(masks)==1:
            return count


def recovered(n,masks,receipts):
    require(bool(receipts),"empty feedback")
    for t,(action,reward) in enumerate(receipts):
        require(action==probe(n,masks),"incorrect proposal")
        masks = update(masks,action,distance(n,reward))
        require(len(masks)>1 or t==len(receipts)-1,"extra feedback")
    require(len(masks)==1,"underdetermined")
    return masks[0]


@dataclass(frozen=True)
class Sample:
    query: tuple
    labels: tuple
    selected: int

    def __post_init__(self):
        query_valid(self.query,self.labels)
        require(type(self.selected)==int and 0<=self.selected<1<<len(self.labels)
                and self.selected.bit_count()==len(self.query),"bad outcome")

    def positive(self):
        return tuple(x for i,x in enumerate(self.labels) if self.selected&(1<<i))


def compile_archive(archive, count, singleton=False):
    """All forced edges under the constraints are sound, but closure may be incomplete."""
    root = list(range(count))
    rounds = []
    while True:
        negative = set()
        require(all(0<=x<count for item in archive for x in (*item.query,*item.labels)), "word index")
        for item in archive:
            Q = [root[x] for x in item.query]
            L = [root[x] for x in item.labels]
            negative.update(pair(x,y) for a in (Q,L) for x,y in combinations(a,2))
            negative.update(pair(x,y) for x in Q for j,y in enumerate(L) if not (item.selected>>j)&1)
        require(not any(x==y for x,y in negative),"forbidden identity")
        edges = set()
        for item in archive:
            if singleton and len(item.query)>1:
                continue
            Q = tuple(root[x] for x in item.query)
            P = tuple(root[x] for x in item.positive())
            common = set(Q)&set(P)
            A = [x for x in Q if x not in common]
            B = [x for x in P if x not in common]
            feasible = [row for row in permutations(B) if
                        all(pair(x,y) not in negative for x,y in zip(A,row,strict=True))]
            require(bool(feasible), "no compatible assignment")
            for x,allowed in zip(A,zip(*feasible),strict=True):
                if len(set(allowed))==1:
                    edges.add(pair(x,allowed[0]))
        if not edges:
            break
        parent = list(range(count))
        for x,y in sorted(edges):
            while parent[x]!=x:
                x=parent[x]
            while parent[y]!=y:
                y=parent[y]
            parent[max(x,y)] = min(x,y)
        revised = root.copy()
        for i,v in enumerate(root):
            while parent[v]!=v:
                v=parent[v]
            revised[i]=v
        diff = sum(x!=y for x,y in zip(root,revised))
        require(diff>0, "non-decreasing representative")
        rounds.append((len(edges),diff))
        root = revised
    exclusions = np.zeros((LIMIT,LIMIT),dtype="i1")
    for i,j in negative:
        exclusions[i,j] = exclusions[j,i] = -1
    if count:
        exclusions[:count,:count] = exclusions[np.ix_(root,root)]
    for i,j in enumerate(root):
        require(root[j]==j and j<=i,"invalid root")
    return root,exclusions,rounds


def lexical_mask(q,labels,equal):
    return countmask(i for i,y in enumerate(labels) if any(equal(x,y) for x in q))


class Index:
    def __init__(self):
        self.ids = {}

    def encode(self,q,labels,learn):
        query_valid(q,labels)
        # During validation, unknown words are local temporary identifiers.
        table = self.ids if learn else dict(self.ids)
        def address(word):
            v = sha256(word.encode("utf8")).hexdigest()
            if v not in table:
                require(len(table)<LIMIT,"lexical capacity exceeded")
                table[v]=len(table)
            return table[v]
        return tuple(map(address,q)),tuple(map(address,labels))
