from random import Random
from unittest import TestCase

from . import train as t


class Panel(TestCase):
    def test_config(self):
        seed = "dev"
        p = t.panel
        standard = p.cohort(seed,p.STANDARD,0)
        many = p.cohort(seed,p.VARIED,0)
        self.assertEqual(sorted(slot for slot,rate,size in standard),list(range(48)))
        self.assertEqual(sorted(slot for slot,rate,size in many),list(range(48)))
        self.assertEqual(sum(rate<32 for slot,rate,size in many),24)
        self.assertTrue(all(size and 0<=rate<=256 for slot,rate,size in many))
        self.assertNotEqual(many,p.cohort(seed,p.VARIED,1))
        self.assertEqual(many,p.cohort(seed,p.VARIED,0))

    def test_cues(self):
        for p,kind in ((0,"blind"),(256,"color")):
            for size in range(4):
                data = Random("demo")
                for _ in range(32):
                    world = t.panel.draw(data,p,size)
                    self.assertEqual(world.kind,kind)
                    self.assertEqual(sum(r[1]==world.before for r in world.observed),2)
                    anchor = world.observed[world.truth.bit_length()-1]
                    self.assertEqual(anchor[1],world.before)
                    self.assertEqual(anchor[4:],(int(p>0),)*3)
