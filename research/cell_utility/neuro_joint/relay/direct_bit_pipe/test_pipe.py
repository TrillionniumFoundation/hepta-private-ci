import socket,unittest
from fractions import Fraction as F
from ..direct_queue.test_queue import mock
from ..direct_queue.replay import calendar,ZERO
from ..direct_bit_cover.query import play
from .channel import packet,query,exact,MODES
from .dispatch import trial


class Pipe(unittest.TestCase):
    def test_truncated(self):
        a,b = socket.socketpair()
        try:
            a.sendall(b"z")
            a.shutdown(socket.SHUT_WR)
            with self.assertRaises(EOFError):
                exact(b,2)
        finally:
            a.close()
            b.close()

    def test_fields(self):
        data = {raw for i in range(3) for seq in range(152)
                for raw in (packet(seq,i,False),packet(seq,i,True),query(seq,i))}
        self.assertEqual(len(data),152*3*3)
        self.assertLess(max(v[0] for v in data),128)

    def test_poll_and_costs(self):
        data = mock([(0,0),(1,2),(4,8),(5,5)],(0,1,1,1))
        data["b"] = mock([(1,1),(1,3),(8,9),(9,10)],(1,1,0,0))["a"]
        dates = calendar(data,ZERO)
        prior = (F(1,5),F(3,4),F(1,3))
        for delay in (0,None):
            ref,_ = play(data,dates,prior,True,delay,2)
            for mode in MODES:
                outcome,clock = trial(mode,dates,data,prior,delay,2,True)
                self.assertEqual(outcome["bytes"]["out_assign"],16)
                self.assertEqual(outcome["control"],33 if mode=="counter" else 87)
                if not mode.startswith("counter"):
                    self.assertEqual(outcome["actions"],ref["actions"])
                if mode in ("known","ready"):
                    self.assertEqual(outcome["questions"],ref["purchases"])
                if delay is None and mode=="stop":
                    self.assertEqual(outcome["lost_attempts"],4)
                    self.assertEqual(outcome["application"],16)
                self.assertGreater(clock["wall"]["total_ns"],0)


if __name__=="__main__":
    unittest.main()
