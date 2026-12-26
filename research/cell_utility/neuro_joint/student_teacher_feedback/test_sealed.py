from itertools import combinations
from unittest import TestCase

from . import train as t

c,z = t.c,t.c.z


class Grants(TestCase):
    def test_success_bit(self):
        for positions in combinations(range(4),2):
            for truth in positions:
                self.assertEqual(c.infer(positions,positions[0],int(truth==positions[0])),1<<truth)
        with self.assertRaises(ArithmeticError):
            c.infer((0,1,2),0,0)
        # Choosing order 0 fails for both of the distinct truths in each pair.
        for first,second in ((2,4),(2,3)):
            self.assertEqual(int(1==first),int(1==second))
            self.assertNotEqual(first,second)
        self.assertNotEqual(c.infer((0,1),0,0),1)  # false negative for truth 0

    def test_access_and_modes(self):
        self.assertEqual(len(set(c.FAMILY)),126)
        for name in t.s.CASES:
            for world in t.s.stream(t.DEV,name,0,8):
                reduced,complete = [c.probe(t.s.Device(world,mode),mode) for mode in (False,True)]
                self.assertEqual(reduced[1:3],complete[1:3])
                self.assertEqual(reduced[1],world.truth)
                self.assertLessEqual(reduced[3],complete[3])
                self.assertEqual(complete[3],10)
                # Replay each decision independently against the interaction API.
                for code in c.POLICIES:
                    api = t.s.Device(world,False)
                    state = api.start()
                    for _ in range(8):
                        action = c.choose(state,code)
                        if action>=0:
                            ok,label,bill = api.finish(action)
                            self.assertIsNone(label)
                            for tape,truth,_,_ in (reduced,complete):
                                self.assertEqual(c.replay(tape,truth,code),100*ok-bill)
                            break
                        state = state.advance(action,api.call(action))
                    else:
                        self.fail("overrun")

    def test_closed(self):
        world = next(t.s.stream(t.DEV,"original",0,1))
        api = t.s.Device(world,False)
        with self.assertRaises(ArithmeticError):
            api.call(z.item(0))
        self.assertEqual(api.finish(0),(0,None,0))
        with self.assertRaises(ArithmeticError):
            api.call(z.READ)
