"""Interleave parent checks. The first disagreement certifies the earlier prefix."""
from pathlib import Path
from itertools import permutations
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import track as t


def orient(active):
    out=[]
    for order in permutations(active):
        if any(i==j for i,j in zip(active,order)):continue
        p=list(t.ID)
        for i,j in zip(active,order):p[i]=j
        out.append(tuple(p))
    return out


def choose(active,options):
    def difficulty(cell):
        i,j=cell
        n=sum(p[i]==j for p in options)
        return abs(2*n-len(options)),i,j
    return min(((i,j) for i in active for j in active if i!=j),key=difficulty)


class Interleaved(t.Tracker):
    def _reliable(self,i,j):
        votes=[0,0]
        while max(votes)<=self.left:
            bit=yield (i,self.parent[j])
            votes[bit]+=1
        answer=int(votes[1]>self.left)
        self.left-=votes[1-answer]
        return answer

    def _commit(self,p):
        self._child=tuple(self.parent[j] for j in p)
        self._rows,self.edits=t.write_rows(self._rows,self._child)

    def _disagreement(self,index,negative):
        # One of the disagreeing answers is wrong. No previous equal pair can be wrong.
        self.left=1
        for i in range(index,t.N):
            ok=yield from self._reliable(i,i)
            if not ok:negative.append(i)
        if len(negative)>4:
            self.reason='outside_support'
            return
        options=orient(negative)
        while True:
            if not any(t.distance(p)<=2 for p in options):
                self.reason='outside_orientation'
                return
            if len(options)==1:
                self._commit(options[0])
                return
            i,j=choose(negative,options)
            bit=yield from self._reliable(i,j)
            options=[p for p in options if (p[i]==j)==bit]

    def _strategy(self):
        negative=[]
        for i in t.ID:
            u=yield (i,self.parent[i])
            v=yield (i,self.parent[i])
            if u!=v:
                yield from self._disagreement(i,negative)
                return
            if not u:negative.append(i)
        if len(negative)>5:
            self.reason='outside_prefix'
            return
        # When all pairs agree, reuse the original full certificate, including
        # the possibility that one entire pair was flipped.
        order=tuple(negative+[i for i in t.ID if i not in negative])
        B=t.bank(len(negative),0)
        state=B.start
        while True:
            method,value=B.decide(state)
            if method=='reject':self.reason=value;return
            if method=='accept':
                local=B.cases[value]
                p=list(t.ID)
                for i,j in enumerate(local):p[order[i]]=order[j]
                self._commit(p)
                return
            i,j=value
            bit=yield (order[i],self.parent[order[j]])
            mask=B.cells[i][j]
            state=t.split(state,mask if bit else ~mask)
