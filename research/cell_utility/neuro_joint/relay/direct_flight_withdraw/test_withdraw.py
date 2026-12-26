from unittest import TestCase
from types import SimpleNamespace
from ..direct_flight_hint.history import index
from ..direct_flight_links.graph import History
from ..direct_flight_half.test_half import B,EDGES
from ..direct_flight_witness.price import Cell
from .protocol import status,Reroute,Counterfactual,SILENT,DECLARED,delta,transaction,INF


def case(stopped,mode,root_leg=False):
    run = Counterfactual("rolling2",EDGES,stopped,mode)
    private = Cell({(0,1):0})
    if root_leg:
        private.add([B])
    data = [SimpleNamespace(own={},full={},parts=[],index=index([])) for _ in range(8)]
    data[1].parts = [(0,0,3,300,35,100)]
    data[2].index = index([B])
    data[4].index = index([B])
    masks = [0]*8
    for t in range(1,4):
        orders = [(29+64,0,120,INF,True)] if t==3 else []
        run.step(t,orders,data,private,masks,masks,False)
    return run


class TestWithdrawal(TestCase):
    def test_observer(self):
        self.assertEqual(delta([[5,2],[6,8]],[[5,4],[7,1]],1),[1,1,1,1,1,1])
        self.assertEqual(delta([[5,2],[6,8]],[[6,8]],1),[1,1,0,0,0,0])
        self.assertEqual(transaction(7,0,120,95,6),(54,15))
        self.assertEqual(transaction(0,0,120,95,2),(18,5))

    def test_identical_mask(self):
        def tried(second,stopped):
            run = Counterfactual("gate",EDGES,stopped)
            data = [SimpleNamespace(full={}) for _ in range(8)]
            data[1].full[0] = 95
            if second:
                data[2].full[0] = 95
            for t in (1,2):
                orders = [(37,0,120,INF,True)] if t==2 else []
                run.step(t,orders,data,None,[0]*8,[0]*8,False)
            return run.root.sales
        self.assertEqual(tried(False,None),tried(True,None))
        self.assertEqual(tried(True,1),[[37,4]])
        self.assertFalse(tried(False,1))

    def test_rerouting(self):
        self.assertEqual(case(None,SILENT).root.sales,[[93,6]])
        no = case(2,SILENT)
        yes = case(2,DECLARED)
        self.assertFalse(no.root.sales)
        self.assertEqual(no.wasted,1)
        self.assertEqual(yes.root.sales,[[93,18]])
        self.assertEqual(yes.wasted,0)
        self.assertEqual(yes.setup,14)
        self.assertFalse(case(1,DECLARED).root.sales)

    def test_root(self):
        self.assertEqual(case(None,SILENT,True).root.sales,[[93,3]])
        self.assertEqual(case(0,SILENT,True).root.sales,[[93,6]])

    def test_status(self):
        for i in range(8):
            hidden,cost = status(i)
            self.assertEqual(hidden,{i} if i else set())
            self.assertEqual(cost,14)
            for key in ("rolling2","learn2"):
                a,b = History(key),Reroute(key,hidden)
                for day in range(12):
                    for j in range(8):
                        base = a.recipients(j,j)
                        use = b.recipients(j,j)
                        self.assertEqual(len(use),2)
                        self.assertFalse(set(use)&hidden)
                        if not i:
                            self.assertEqual(base,use)
                    a.close()
                    b.close()
                if not i:
                    self.assertEqual(a.summary(),b.summary())
