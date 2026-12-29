from fractions import Fraction as Q
from itertools import combinations,product
import unittest

from collapse import reverse,steady,summarize

A=[(1,2),(2,3),(3,0),(0,1)]


class Check(unittest.TestCase):
    def test_all_four(self):
        count=0
        choices=[list(combinations([i for i in range(4) if i!=j],2)) for j in range(4)]
        for edges in product(*choices):
            same=all(sum(j in v for v in edges)==2 for j in range(4))
            q=steady(edges)
            count+=int(same)
            self.assertEqual(same,q==[Q(1,4)]*4)
            self.assertEqual(same,summarize(q)["tv"]=="0")
            self.assertLessEqual(Q(summarize(q)["effective"]),4)
        self.assertEqual(count,9)

    def test_schedule(self):
        big=[((i+2)%8,(i+4)%8) for i in range(8)]
        for rounds in (0,1,2,3,12):
            for variant in (A,[(2,3),(0,3),(0,1),(0,1)]):
                graphs=[variant,big]
                coeff=reverse(graphs,rounds)
                live=[Q(1)]*4
                raw={(-1,0):Q(1)}
                for layer,g in enumerate(graphs):
                    if layer:
                        live=[u for u in live for _ in range(2)]
                    for i in range(len(g)):
                        raw[layer,i]=Q(i-layer,7+i)
                    history=[live.copy()]
                    for s in range(rounds):
                        for k in range(len(g)):
                            i=(s+k)%len(g)
                            t=len(history)-1
                            live[i]=raw[layer,i]/2+sum(
                                history[max(0,t-(t+3*i+5*j)%4)][j]/4 for j in g[i])
                            history.append(live.copy())
                self.assertEqual(sum(live)/len(live),sum(v*raw[k] for k,v in coeff.items()))

    def test_invalid(self):
        for g in ([],[(0,0)],[(1,1),(1,0)],[(1,2),(0,2),(0,True)],[(1,2),(0,3),(0,1)]):
            with self.assertRaises(ValueError):
                steady(g)
        for graphs,n in (([],1),([A],False),([A,A],1),([A],-1)):
            with self.assertRaises(ValueError):
                reverse(graphs,n)


if __name__=="__main__":
    unittest.main()
