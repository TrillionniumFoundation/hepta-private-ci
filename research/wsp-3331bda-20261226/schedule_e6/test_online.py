from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unittest import TestCase, main
from copy import deepcopy
import online as rt
import run as r

STREAMS = (rt.stream,rt.compact)


class TestOnline(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sample = r.e.worlds.sample(35600022,40,'unit')
        cls.public = next(p for p in cls.sample if next(rt.original.stream(p))[1] is not None)

    def test_causal(self):
        for fn in STREAMS:
            for malformed in (None,{},'future',dict(observation_tick=1,observation=False),
                              dict(failure=True,observation=1), dict(failure=1),
                              dict(observation=2), dict(observation_tick=True,observation=1),
                              dict(observation=1,extra='history')):
                g = fn(self.public)
                _, due = next(g)
                self.assertIsNotNone(due)
                if type(malformed) is dict:
                    malformed = dict({'observation_tick':due},**malformed)
                with self.assertRaises(ValueError):
                    g.send(malformed)
            g = fn(self.public)
            _, due = next(g)
            with self.assertRaises(ValueError):
                g.send(dict(observation_tick=due+1,observation=1))

    def test_aliasing(self):
        p = self.public
        for fn in STREAMS:
            for y in (-1,0,1):
                copy = deepcopy(p)
                candidate, ref = fn(copy), fn(p)
                first = next(candidate)
                self.assertEqual(first,next(ref))
                copy['read_price'][:] = [9.]*6
                copy['read_delay'][:] = [2]*6
                copy['duration'].clear()
                copy['drive'].clear()
                copy['reliability'].clear()
                while first[1] is not None:
                    event = r.as_event(first[1],y)
                    first = candidate.send(event)
                    self.assertEqual(first,ref.send(event))

    def test_failure_repair(self):
        p = dict(self.public, read_delay=[1,1,2,1,2,1],
                 read_price=[.12,.01,.01,.12,.12,.01])
        base = ((3,1,2),4)
        changed = (rt.reorder(base[0],4,rt.tariff(p)),4)
        self.assertEqual(changed[0],(3,2,1))
        for y in (-1,0,1):
            events = [r.as_event(1,-1),r.as_event(4,y)]
            old = r.physical(p,[((2,),1),base,((4,),None)],events)
            new = r.physical(p,[((2,),1),changed,((4,),None)],events)
            self.assertEqual(r.previous.comparable(old[2]),r.previous.comparable(new[2]))
            self.assertAlmostEqual(float(old[1]-new[1]),.11)
            self.assertEqual(new[2]['budget'],1)
            self.assertEqual(new[2]['broken'],y==-1)
        self.assertEqual(rt.reorder((3,2),4,rt.tariff(p)),(3,2))

    def test_noninteger_delay(self):
        bad = dict(self.public,read_delay=[2.,1.]*3)
        for fn in STREAMS:
            with self.assertRaisesRegex(ValueError,'integer ticks'):
                next(fn(bad))

    def test_prices(self):
        p = dict(self.public,read_delay=[2,1]*3)
        turn = lambda p: rt.reorder((2,1),2,rt.tariff(p))
        for large in (.01,.01+2**-43,2.**960):
            self.assertEqual(turn(dict(p,read_price=[large,.01]*3)),(2,1))
        self.assertEqual(turn(dict(p,read_price=[.12,.01]*3)),(1,2))
        self.assertEqual(turn(dict(p,read_delay=[2]*6,read_price=[.12,.01]*3)),(2,1))
        self.assertEqual(rt.reorder((1,2),2,rt.tariff(dict(p,read_price=[.01,.12]*3))),(2,1))
        self.assertEqual(rt.reorder((1,),2,None),(1,))

    def test_equivalence(self):
        counts = r.Counter()
        for i,w in enumerate(self.sample):
            for p in (w,r.dense(i,w)):
                counts.update(r.audit(p)[3])
        self.assertGreater(counts['reordered_paths'],0)
        self.assertGreater(counts['early_paths'],0)
        self.assertGreater(counts['repair_steps'],0)


if __name__ == '__main__':
    main()
