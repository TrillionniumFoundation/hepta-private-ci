import socket
import unittest

from agentd_hia import decide,ONE
from seven_live import exchange
from seven_roles import neighbors


class NumericTests(unittest.TestCase):
    def test_evaluate(self):
        def verify(old,score,proposal,new):
            self.assertEqual((old,proposal),(0,1))
            return proposal if new>score else old
        for a,b in ((0,0),(0,ONE),(ONE,0),(ONE,ONE)):
            self.assertEqual(decide({"verify":verify},2,a,b),int(a<b))

    def test_wrong_vote(self):
        with self.assertRaises(ValueError):
            decide({"verify":lambda *args:1},2,ONE,ONE)

    def test_nonbinary_and_range(self):
        for args in ((2,0,ONE-1),(0,0,0),(3,-1,0),(1,0,ONE+1)):
            with self.assertRaises(ValueError):
                decide({},*args)

    def test_predictions_are_costs(self):
        def pick(first,x,second,y,mode):
            self.assertEqual((first,second,x,y,mode),(ONE-16,ONE-17,0,0,0))
            return int(first>second)
        for stage in (1,3):
            self.assertEqual(decide({"lineage_pick":pick},stage,16,17),1)

    def test_deterministic_ties(self):
        # The eighth, tied neighbor stays out. Count ties favor the smaller class.
        bank=[([0,3],c) for c in [2,2,2,1,1,1,3,2]]
        self.assertEqual(neighbors(bank,[0]),(1,3,0,0))


class OrderTests(unittest.TestCase):
    def conduct(self,data,n=4):
        host,server=socket.socketpair()
        with host,server:
            host.sendall(data)
            host.shutdown(socket.SHUT_WR)
            result=exchange(server,8,lambda i:[i,15,1,n])
            server.shutdown(socket.SHUT_WR)
            return result,host.recv(64)

    def test_ack(self):
        for n in (0,4):
            flag=int(n>0)
            result,data=self.conduct(bytes([1,8,2,8,flag]),n)
            self.assertEqual(result,[8,15,1,n])
            self.assertEqual(data,bytes([8,flag])*2)

    def test_refuse_invalid_confirmation(self):
        for item in ([1],[1,7],[1,8],[1,8,1,8,1],[1,8,2,8,0],[1,8,2,9,1],[1,8,2,8,1,0]):
            with self.subTest(item=item),self.assertRaises(ValueError):
                self.conduct(bytes(item))


if __name__=="__main__":
    unittest.main()
