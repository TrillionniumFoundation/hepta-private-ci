"""Bound contamination of adaptive, fixed committees. Pure Python, no I/O.
A key is a distinct frozen source unit, not a call or an alias. A label is a
canonical class ID. In majority mode the comparison is a corrected majority
read on the very same committees, not a rerun of retrieval or enrollment.
"""
from collections import Counter
from copy import copy
from itertools import combinations
from math import comb
from hashlib import sha256
import json


def require(test, message):
    if not test:
        raise ValueError(message)


def natural(x):
    return type(x) is int and x>=0


def atom(x):
    return natural(x) or (type(x) is str and bool(x))


def label_ok(x):
    return atom(x) or (type(x) is tuple and x and all(atom(t) for t in x))


def _prefix(values,n):
    out=[0]
    for x in sorted(values,reverse=True)[:n]:
        out.append(out[-1]+x)
    return out+[out[-1]]*(n+1-len(out))


class _Bucket:
    """One disjoint label class. Each row uses distinct sources in this class."""
    def __init__(self,members,errors,size,threshold,exact_limit):
        self.members=tuple(members)
        self.pos={k:i for i,k in enumerate(members)}
        self.r=min(errors,len(members))
        self.size=size
        self.t=threshold
        self.exact=(size==1 or len(members)<=exact_limit)
        self.count=0
        self.bound=(0,)*(self.r+1)
        self.subset=(0,)*(self.r+1)
        if self.exact and size>1:
            self.exposures=[0]*(1<<len(members))
        else:
            self.degree=Counter()
            self.pairs=Counter()
            self.sets=Counter()
            self.overlap=0

    def proposed(self,keys,weight):
        out=copy(self)
        out.count+=weight
        if self.r < self.t:
            return out
        values=tuple(sorted(self.pos[k] for k in keys))
        mask=sum(1<<k for k in values)
        if self.exact and self.size>1:
            scores=[0]*(self.r+1)
            choice=[0]*(self.r+1)
            table=self.exposures.copy()
            for bits,x in enumerate(table):
                r=bits.bit_count()
                if r>self.r:
                    continue
                if (bits&mask).bit_count()>=self.t:
                    x+=weight
                    table[bits]=x
                if x>scores[r]:
                    scores[r],choice[r]=x,bits
            out.bound=tuple(scores)
            out.subset=tuple(choice)
            out.exposures=table
            return out
        out.degree=self.degree.copy()
        for k in values:
            out.degree[k]+=weight
        singles=_prefix(out.degree.values(),self.r)
        if self.size==1:
            order=sorted(out.degree,key=lambda k:(-out.degree[k],k))
            out.bound=tuple(singles)
            out.subset=tuple(sum(1<<k for k in order[:r]) for r in range(self.r+1))
            return out
        out.sets=self.sets.copy()
        out.sets[mask]+=weight
        out.pairs=self.pairs.copy()
        if mask not in self.sets:
            out.overlap=max(out.overlap,max(((mask&z).bit_count() for z in self.sets),default=0))
        if self.t>=2:
            for edge in combinations(values,2):
                out.pairs[edge]+=weight
        pairs=_prefix(out.pairs.values(),comb(self.r,2))
        multiplicities=_prefix(out.sets.values(),len(out.sets))
        scores,choice=[],[]
        for r in range(self.r+1):
            if r<self.t:
                scores.append(0)
                choice.append(0)
                continue
            if 2*self.t-out.overlap>r:
                # At most one distinct committee can be hit. Select its
                # heaviest multiplicity and exhibit a matching attack.
                block=max(out.sets,key=out.sets.get)
                z=block
                subset=0
                for _ in range(self.t):
                    subset|=z&-z
                    z &= z-1
                scores.append(out.sets[block])
                choice.append(subset)
                continue
            upper=min(out.count,singles[r]//self.t)
            if self.t>=2:
                upper=min(upper,pairs[comb(r,2)]//comb(self.t,2))
            elif max(out.degree.values())==out.count:
                scores.append(out.count)
                choice.append(1<<max(out.degree,key=out.degree.get))
                continue
            div=self.t*self.t-r*out.overlap
            if div>0:
                top=r*(self.t-out.overlap)//div
                upper=min(upper,multiplicities[min(top,len(out.sets))])
            if r==len(self.members):
                scores.append(out.count)
                choice.append((1<<r)-1)
            else:
                scores.append(upper)
                choice.append(None)
        out.bound,out.subset=tuple(scores),tuple(choice)
        return out


def _join(left,right):
    """Budget denotes at most r errors, including any unused amount."""
    n=len(left)
    return tuple(max(left[r-j]+right[j] for j in range(min(r+1,len(right))))
                 for r in range(n))


class Guard:
    """Persistent finite-roster exposure accounting. Nothing is sent externally.

    votes: source ID -> canonical class ID, frozen before use.
    aliases: duplicate ID -> canonical source ID, never another vote.
    errors: simultaneous error cap on the distinct source IDs.
    mode: 'majority' protects the fixed-committee majority after correction;
          'support' bounds rows lacking even one honest source witness;
          'unanimity' bounds changes if unanimous agreement itself is rerun.
    quorum: number of distinct top-ranked IDs in the committee, before labels.
    quorum_by_label: optional predeclared sizes by the first current vote.
        The corrected comparison always freezes the actual chosen committee.
    exact_limit: enumerate subsets only in small classes, else certify by counts.
    """
    def __init__(self,votes,budget,*,errors=10,mode='majority',quorum=3,
                 aliases=None,exact_limit=12,version=0,quorum_by_label=None):
        require(type(votes) is dict and votes and
                all(atom(k) and label_ok(y) for k,y in votes.items()),'canonical votes required')
        require(natural(budget) and natural(errors) and errors<=len(votes),'limits')
        require(natural(quorum) and 0<quorum<=len(votes),'invalid quorum')
        require(mode in ('majority','support','unanimity'),'unknown interpretation')
        require(natural(exact_limit) and exact_limit<=16,'enumeration threshold')
        require(atom(version),'frozen version required')
        self._votes=votes.copy()
        self._aliases={} if aliases is None else dict(aliases)
        require(all(atom(k) and k not in votes and atom(v) and v in votes
                    for k,v in self._aliases.items()),'invalid alias')
        self.budget=budget
        self.errors=errors
        self.quorum=quorum
        self.mode=mode
        self.version=version
        self._override={} if quorum_by_label is None else dict(quorum_by_label)
        require(all(label_ok(y) and natural(count) and 0<count<=len(votes)
                    for y,count in self._override.items()),'bad class quorum')
        self.threshold=self._minimum(quorum)
        groups={}
        for k,y in votes.items():
            groups.setdefault(y,[]).append(k)
        require(self._override.keys()<=groups.keys(),'unrecognised class')
        payload=json.dumps([list(self._votes.items()),list(self._aliases.items()),exact_limit,
                            list(self._override.items())],
                           ensure_ascii=True,separators=(',',':')).encode()
        self._frozen=sha256(payload).hexdigest()
        self._names=tuple(groups)
        self._loc={name:i for i,name in enumerate(self._names)}
        self._bucket=[]
        for y,keys in groups.items():
            s=self._override.get(y,quorum)
            self._bucket.append(_Bucket(keys,errors,s,self._minimum(s),exact_limit))
        span=1
        while span<len(groups):
            span*=2
        self._start=span
        self._tree=[(0,)*(errors+1)]*(2*span)
        self._events=[]
        self.accepted=0

    def _minimum(self,s):
        return {'support':s,'majority':(s+1)//2,'unanimity':1}[self.mode]

    @property
    def upper(self):
        return self._tree[1][self.errors]

    def _proposal(self,keys,weight):
        name=self._votes[keys[0]]
        if any(self._votes[k]!=name for k in keys):
            return None
        k=self._loc[name]
        proposed=self._bucket[k].proposed(keys,weight)
        node=self._start+k
        score=proposed.bound
        vector=score+(score[-1],)*(self.errors+1-len(score))
        edits=[(node,vector)]
        while node>1:
            vector=_join(vector,self._tree[node^1])
            node//=2
            edits.append((node,vector))
        return name,k,proposed,edits,vector[self.errors]

    def offer(self,ranked,*,copies=1,commit=True):
        """ranked is a sequence of (source ID, positive integer score),
        already sorted by nonincreasing score with a fixed order for ties.
        Consider exactly the first quorum distinct IDs. A refusal changes
        no state. copies reserves that many repetitions of this committee."""
        require(natural(copies) and copies and type(commit) is bool,'bad exposure count')
        keys=[]
        seen=set()
        previous=None
        size=self.quorum
        for k,s in ranked:
            require(atom(k) and natural(s) and s and (previous is None or previous>=s),
                    'bad order, key or score')
            previous=s
            k=self._aliases.get(k,k)
            require(k in self._votes,'unknown source')
            if not keys:
                size=self._override.get(self._votes[k],self.quorum)
            if k not in seen:
                seen.add(k)
                if len(keys)<size:
                    keys.append(k)
        name=None
        upper=self.upper
        reason='short'
        if len(keys)==size:
            trial=self._proposal(keys,copies)
            if trial is None:
                reason='disagree'
            else:
                name,index,proposed,edits,upper=trial
                reason='budget' if upper>self.budget else 'pass'
                if commit and reason=='pass':
                    self._bucket[index]=proposed
                    for i,vector in edits:
                        self._tree[i]=vector
                    self._events.append((tuple(keys),copies))
                    self.accepted+=copies
        ok=reason=='pass'
        return dict(accept=ok,reason=reason,label=name if ok else None,
                    selected=tuple(keys) if ok else (),proposed_upper=upper,
                    cumulative_upper=self.upper,committed=bool(ok and commit),
                    accepted=self.accepted)

    def export(self):
        """Minimal exposure journal, without query content or target labels.
        Recovery requires the same independently frozen vote table and caps."""
        return dict(source=self._frozen,version=self.version,errors=self.errors,mode=self.mode,
                    quorum=self.quorum,budget=self.budget,accepted=self.accepted,
                    upper=self.upper,events=[[list(k),v] for k,v in self._events])

    def restore(self,journal):
        """Only on a fresh instance. Replay the entire journal atomically."""
        require(not self._events,'cannot erase an active window')
        temp=copy(self)
        temp._events=[]
        temp._bucket=self._bucket.copy()
        temp._tree=self._tree.copy()
        for keys,w in journal['events']:
            require(temp.offer([(k,1) for k in keys],copies=w)['accept'],'invalid journal')
        require(journal==temp.export(),'stale or invalid history')
        self._events,self._bucket,self._tree=temp._events,temp._bucket,temp._tree
        self.accepted=temp.accepted
        return self

    def damage(self,bad):
        """Diagnostic only. Never expose this counterfactual to the selector."""
        s=set(bad)
        require(s<=self._votes.keys() and len(s)<=self.errors,'invalid attack set')
        return sum(w for keys,w in self._events if len(s.intersection(keys))>=self._minimum(len(keys)))

    def certificate(self):
        """Generate a matching worst-case attack where exact; otherwise return
        a conservative upper bound without asserting it is attainable."""
        report=[]
        dp=(0,)*(self.errors+1)
        for b in self._bucket:
            after=_join(dp,b.bound)
            report.append((b,dp,after))
            dp=after
        remaining=self.errors
        attack=[]
        exact=True
        for b,prior,after in reversed(report):
            choices=[i for i in range(min(remaining,b.r)+1)
                     if prior[remaining-i]+b.bound[i]==after[remaining]]
            picked=next((i for i in choices if b.subset[i] is not None),choices[0])
            bits=b.subset[picked]
            remaining-=picked
            if bits is None:
                exact=False
            else:
                attack.extend(k for j,k in enumerate(b.members) if bits>>j&1)
        require(dp[-1]==self.upper,'ledger inconsistency')
        if exact:
            require(self.damage(attack)==self.upper,'invalid witness')
        return dict(upper=self.upper,exact=exact,accepted=self.accepted,
                    matching_set=attack if exact else None)
