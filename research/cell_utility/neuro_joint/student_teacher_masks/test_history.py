from unittest import TestCase
from . import history as h


class Evidence(TestCase):
    def test_bits(self):
        examples=[(3,False,False,0),(4,False,False,0),(1,True,False,0),(7,True,True,0),
                  (1,True,False,8),(2,True,True,9),(7,True,True,17),(7,True,True,32)]
        for i,args in enumerate(examples):
            self.assertEqual(h.key(*args),i)

    def test_all(self):
        def x(q):
            return [q*h.G//100]*2
        data=h.classes(x(20),x(60),x(40),x(10),x(35),list(map(x,(2,15,26,30))))
        self.assertEqual(data,list(map(x,(20,20,10,5,2,13,11,4))))

    def test_boundaries(self):
        for paid in (2,4,7,9):
            opens=[[0,0]]*paid+[[h.G,h.G]]
            for duration in range(1,33):
                dead=lambda p,n:[h.G*int(n<duration)]*2
                for cut in h.CUTS:
                    expected=paid+1+duration<=cut
                    self.assertEqual(h.final_use(opens,cut,dead),[h.G*int(expected)]*2)

    def test_ineligible(self):
        data=h.classes(*([[0,0],[h.G,h.G],[0,0],[h.G,h.G],[0,0]]+[[[0,0]]*4]))
        self.assertEqual(sum(x[1] for x in data),0)
