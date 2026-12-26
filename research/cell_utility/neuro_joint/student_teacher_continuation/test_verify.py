from unittest import TestCase

from . import verify as v


class TerminalCredit(TestCase):
    def test_endpoint(self):
        for jump in (-3,-1,0,1):
            row=[0]*(2*v.R+1)
            row[jump+v.R]=v.S
            for width in (1,28,29,30):
                value=v.G//4
                deltas=v.apply_credit([row,row],width,[value]*2,q=0)
                t=(width-1)//(-jump)+1 if jump<0 else 100
                for n,pair in enumerate(deltas):
                    reward=min(n,t)*v.G+int(t<=n-32)*value
                    self.assertLessEqual(pair[0],reward)
                    self.assertGreaterEqual(pair[1],reward)
                result=v.endpoints(deltas,[value]*2)
                self.assertEqual(result["peak"],[x+v.G for x in deltas[60]])

    def test_one_board_credit(self):
        # A single drawdown state, reset with probability 1/2 and absorbed otherwise.
        row=[0]*(v.R*2+1)
        row[v.R]=row[v.R-1]=v.S//2
        result=v.apply_credit([row,row],1,[v.G]*2,q=0)
        for n,(low,high) in enumerate(result):
            ordinary=sum(v.Q(1,1<<i) for i in range(n))
            extra=1-v.Q(1,1<<max(n-32,0))
            score=(ordinary+extra)*v.G
            self.assertLessEqual(low,score)
            self.assertLessEqual(score,high)
