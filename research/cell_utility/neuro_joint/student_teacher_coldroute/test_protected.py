from unittest import TestCase
import numpy as np
from .protected import INDEX, QUOTA, SOURCES, panel, winners, summarize


class Oracle(TestCase):
    def test_none_tie_and_minimum(self):
        ids=np.array([0,1,3])
        values=np.array([17,17,90,-1])
        loss=np.array([2,2,0,1])
        self.assertEqual(winners(ids,values,loss),(0,None,3,0))
        loss[1]=0
        self.assertEqual(winners(ids,values,loss),(0,1,1,1))

    def test_price(self):
        fees=np.zeros((len(QUOTA),16),dtype=np.int64)
        fees[:,0]=4
        fees[:,1]=4*QUOTA
        fees[:,10]=12
        raw=np.zeros((*INDEX.shape,4),dtype=np.int32)
        raw[:,:,0]=4
        raw[:,:,2:]=1
        raw[:,0,0]=8
        raw[:,0,2:]=2
        raw[:,5,0]=12
        raw[:,5,2:]=3
        raw[:,4]=[15,1,5,4]
        def verify(i):
            return raw[divmod(i,12)].tolist()
        first=panel(fees,raw,("a",False,2,1,1),verify)
        self.assertEqual(first["basic"][0][3][1],4)
        self.assertEqual(first["bound"][1][3][1],4)
        self.assertEqual(first["bound"][2][3][1],0)
        full=panel(fees,raw,("b",True,7,1,1),verify)
        self.assertEqual(full["basic"][2][3][1],4)
        self.assertEqual(full["bound"][2][3][1],12)
        self.assertEqual(full["bound"][0][2][1],15)
        self.assertEqual(full["bound"][0][0],36)
        interval=summarize([[6,full]]*64,1,40,True)
        self.assertEqual(interval["bound"]["required"],40)
        self.assertTrue(interval["bound"]["upper_clears"])
        self.assertFalse(interval["basic"]["upper_clears"])
        self.assertEqual(interval["basic"]["against_protected"]["ties"],64)
