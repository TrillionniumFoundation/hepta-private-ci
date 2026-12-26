from collections import Counter
from fractions import Fraction as F
from unittest import TestCase
from . import certificate as c

p = c.p


class Hidden(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.worlds = p.build()

    def test_population(self):
        laws = p.audit()
        self.assertGreater(F(laws["both"]),F(laws["same"]))
        self.assertEqual(sum(self.worlds.values()),p.TOTAL)
        self.assertEqual(set(x.kind for x in self.worlds),set(p.KINDS))
        for x in self.worlds:
            self.assertEqual(sum(row[1] for row in x.observed),2)
            self.assertEqual(sum(row[2] for row in x.observed),2)
            self.assertTrue(0<x.truth<16)
            for i,row in enumerate(x.observed):
                if x.truth&(1<<i):
                    self.assertEqual(row[1],x.before)
                    if x.kind=="color":
                        self.assertEqual(row[-1],1)
                    if x.kind=="every":
                        self.assertEqual(row[4],1)

    def test_root_indistinguishability(self):
        for channel,(query,item) in p.CHANNELS.items():
            by_kind = {kind:set() for kind in p.KINDS}
            for world in self.worlds:
                key = world.project(channel)
                by_kind[world.kind].add(key[0])
                base = world.project("base")
                self.assertEqual(key[0][:-1],base[0][:-1])
                self.assertEqual(tuple(v[:6] for v in key[1:]),base[1:])
                self.assertEqual(len(key[1]),6+item)
            self.assertEqual(by_kind["blind"]==by_kind["color"],not query)
            if query:
                self.assertFalse(by_kind["blind"]&by_kind["color"])

    def test_blind_symmetry(self):
        support = {}
        for world,w in self.worlds.items():
            if world.kind=="blind":
                support.setdefault(world.project("both"),Counter())[world.truth] += w
        for values in support.values():
            self.assertEqual(len(values),2)
            self.assertEqual(len(set(values.values())),1)

    def test_known_identifier(self):
        for kind,cap,expected_hits,expected_reads in (("single",1,1,1),("pair",1,0,0),("pair",2,1,2)):
            rows = {x:w for x,w in self.worlds.items() if x.kind==kind}
            data = c.tree(self.worlds,"base",cap)
            _,actions = c.solve(data,"base")
            for x in rows:
                path = data[0][x]
                j = next(k for k in range(1,len(path)+1) if actions[path[:k]]!=c.READ)
                self.assertEqual(j-1,expected_reads)
                self.assertEqual(int(actions[path[:j]]==x.truth),expected_hits)

    def test_projection_is_the_actual_old_tokenizer(self):
        from types import SimpleNamespace as NS
        from itertools import product
        from collections import Counter
        templates = dict(color="Please cancel my order with the red Sweater.",
                         blind="Please cancel that order.",
                         every="Please cancel all my orders containing a Sweater.")
        for kind,text in templates.items():
            counts = Counter()
            for size in (1,2,3):
                for choices in product(range(12),repeat=size):
                    lines = [NS(name=("Sweater","Joggers","Shirt","Jacket")[v//3],
                                options=dict(color=("red","blue","tan")[v%3],size="L")) for v in choices]
                    known = NS(status="pending",order_id="#Wsynth-sample",items=lines)
                    row = p.g.host.project(known,text)
                    self.assertEqual(row.title,row.full)
                    self.assertFalse(row.mentioned)
                    joint = int(kind=="color" and any(item.name=="Sweater" and item.options["color"]=="red"
                                                    for item in lines))
                    counts[row.full,row.options,joint] += 12**(3-size)
            self.assertEqual(counts,p.independent(kind))
