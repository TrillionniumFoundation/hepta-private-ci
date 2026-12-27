from itertools import permutations,product
import unittest
from .desk_packets import pack,unpack
from .desk_online import action,update,traffic,ranking


class Receipts(unittest.TestCase):
    def test_transport(self):
        a = {(0,2),(59,9)}
        packet = pack(2,3,4,a)
        self.assertEqual(unpack(packet,2,3,4),a)
        for b in [packet[:15],packet[:-1],packet+b"a",packet[:-1]+b"\xff",packet[:18]+packet[16:18]]:
            with self.assertRaises(ValueError):
                unpack(b,2,3,4)
        with self.assertRaises(ValueError):
            unpack(packet,3,3,4)
        u = (0,1)
        self.assertEqual(traffic([{u},{u},set()],{u}),(3,54))

    def test_rank(self):
        self.assertEqual(ranking((2,1,1,0,0),"five"),(1,0,2,3,4))
        self.assertEqual(ranking((2,1,1,0,0),"one_vote"),(2,1,0,3,4))

    def test_mistakes(self):
        for order,t in product(permutations(range(5)),range(5)):
            state = [0]*60
            for j in range(5):
                guess = action(order,state[0],0)
                update(state,{(0,guess+5*(guess==t))})
                if guess==t:
                    break
            self.assertEqual(action(order,state[0],0),t)
            self.assertLessEqual(j,4)

    def test_ambiguity(self):
        known = [0]*60
        update(known,{(2,5)})
        self.assertEqual(action((0,1,2,3,4),known[2],0),0)
        # If a second context needs action 1 for the same key, the prior is wrong.
        with self.assertRaises(ValueError):
            update(known,{(2,0)})
        with self.assertRaises(ValueError):
            action((0,1,2,3,4),known[2],1)
