from itertools import product
from fractions import Fraction as Q
from unittest import TestCase

from . import solve as f

np=f.np


class Histories(TestCase):
    def test_direct(self):
        allowed=np.array([[1,0,0,0,1],[1,1,0,0,1],[1,0,1,1,0],[1,1,1,0,1]],dtype=bool)
        possible,recover=f.indexes(allowed)
        score=np.array([[2,2,2,1,-3],[5,2,1,1,-17]])
        maximum,path=f.suffix(allowed,score,4)
        for n in (1,2,3,4):
            best=[Q(0)]*len(allowed)
            reaches={}
            for start in range(len(allowed)):
                totals=[-1000]*2
                for sequence in product(range(5),repeat=n):
                    value=Q(1)
                    actor=start
                    for index in sequence:
                        if not allowed[actor,index]:
                            break
                        value*=f.x.multiplier(244,f.x.ALPHABET[index])
                        actor=(actor+1+f.x.ALPHABET[index])%len(allowed)
                    else:
                        counts=tuple(sequence.count(i) for i in range(5))
                        reaches[counts]=reaches.get(counts,0)|(1<<actor)
                        best[actor]=max(best[actor],value)
                        for j in range(2):
                            totals[j]=max(totals[j],sum(score[j,i] for i in sequence))
                self.assertEqual(totals,maximum[n,:,start].tolist())
                for j in range(2):
                    observed=f.follow(path,start,j,n)
                    self.assertEqual(sum(score[j,i] for i in observed),totals[j])
            self.assertEqual([item[0] for item in f.max_prefix(allowed,n)],best)
            for counts,expected in reaches.items():
                self.assertEqual(possible(counts),expected)
                for actor in range(len(allowed)):
                    if expected>>actor&1:
                        start,tape=recover(counts,actor)
                        self.assertEqual(tuple(tape.count(i) for i in range(5)),counts)
                        self.assertEqual((start+sum(1+f.x.ALPHABET[i] for i in tape))%len(allowed),actor)
