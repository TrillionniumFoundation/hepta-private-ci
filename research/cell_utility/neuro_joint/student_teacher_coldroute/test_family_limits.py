from itertools import product
from unittest import TestCase
import numpy as np
from .family_limits import collapse,identifiers,choose,N,COUNT,IDS,Q,TOTAL


class Gates(TestCase):
    def test_maximum(self):
        rng=np.random.default_rng(50091)
        for _ in range(35):
            gain=rng.integers(-7,14,size=(4,5,6))
            bad=(gain<0)|(rng.integers(0,5,size=gain.shape)==0)
            code=rng.integers(0,4,size=(4,6))
            active=np.array([False,True,True,True,True,True])
            gain[:,:,0]=0
            bad[:,:,0]=False
            optimum=collapse(gain,bad,code,active)
            for j in range(4):
                for k in range(5):
                    candidates=[]
                    for bits in product((0,1),repeat=4):
                        used=np.take(bits,code[j]).astype(bool)&active
                        if not np.any(bad[j,k]&used):
                            candidates.append(int(gain[j,k,used].sum()))
                    self.assertEqual(max(candidates),int(optimum[j,k]))

    def test_costs(self):
        packet=bytes([0,0,1,0,0])
        groups=[([],None,None),([[packet*k for k in range(13)] for _ in range(3)],None,None)]
        records=list(identifiers(groups))
        for q,(a,b,c) in enumerate(Q.tolist()):
            self.assertEqual(records[1][1][q,1],a+b+c)
            self.assertEqual(records[2][1][q,1],(a+1)*(b+1)*(c+1)-1)
            self.assertEqual(records[2][2][q],((a+1)*(b+1)*(c+1)+7)//8)
        gross=np.ones((N,12),dtype=np.int64)
        fees=np.zeros((N,16),dtype=np.int64)
        fees[:,1]=TOTAL*7
        fees[:,10:]=8
        gross[:,6]=3
        for col in (2,7):
            for width in (4,12):
                for t in range(1,4):
                    value=choose(gross,fees,(None,False,col,5,356),t,width,records[2][2])
                    expected=((int(IDS[q,k]),int(gross[q,k]*356-(fees[q,1] if col==2 else 8+
                                         records[2][2][q])*5)) for q in range(N) if COUNT[q]==t
                              for k in range(width))
                    self.assertEqual(value,max(expected,key=lambda r:r[1]))
