from itertools import product
import json
import unittest

from massive_local import EMPTY,USERS,ROOT,edges,feasible,pair,paths,policy,response,study,valid,values


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((ROOT/"massive_local.json").read_bytes())
        cls.dev = [{int(k):v for k,v in row.items()} for row in cls.record["policy"]["dev"]]

    def test_count_by_sender(self):
        possible = set()
        for users in product(USERS,repeat=4):
            g = list(EMPTY)
            for sender,j in enumerate(users):
                g[j] |= 1<<sender  # self means no exported contribution
            if max(m.bit_count() for m in g)<=3:
                possible.add(tuple(g))
        self.assertEqual(possible,set(feasible()))
        self.assertEqual(len(possible),240)
        for g in [(0,2,4,8),(9,10,4,8),(15,2,4,8),(1,2,4),(1,2,4,24),(True,2,4,8)]:
            self.assertFalse(valid(g))

    def test_response_against_direct_search(self):
        graphs = feasible()
        score = {g:values(g,self.dev) for g in graphs}
        for g in graphs:
            for i in USERS:
                opts = [h for h in graphs if all(g[j]==h[j] for j in USERS if i!=j)]
                best = min(opts,key=lambda t:(-score[t][i],t))
                winner = g if score[best][i]<=score[g][i] else best
                self.assertEqual(response(g,i,self.dev),winner)
        flat = [{m:0 for m in r} for r in self.dev]
        self.assertEqual(paths(flat)[1],[EMPTY])

    def test_all_histories(self):
        dev = self.dev
        dag,end = paths(dev)
        summary,graphs,counts,extra = policy(dev)
        for g,nexts in dag.items():
            for h in nexts:
                self.assertGreater(sum(values(h,dev)),sum(values(g,dev)))
        self.assertEqual(sum(counts.values()),24)
        self.assertEqual(len(end),12)
        self.assertTrue(all(edges(g)==4 for g in end))
        u = {g:values(g,dev) for g in graphs}
        for g,seq in extra.items():
            self.assertEqual(g,seq[0])
            self.assertEqual(seq[-1],pair(seq[-1],u))
            for a,b in zip(seq,seq[1:]):
                self.assertGreater(sum(u[b]),sum(u[a]))
                self.assertTrue(all(v>=w for v,w in zip(u[b],u[a],strict=True)))

    def test_saved(self):
        from massive_panel import body
        self.assertEqual(body(study())+b"\n",(ROOT/"massive_local.json").read_bytes())
        self.assertFalse(self.record["tests"]["v"]["local"]["passed"])
        self.assertTrue(self.record["tests"]["t"]["local"]["passed"])
        self.assertFalse(self.record["tests"]["t"]["local"]["nondamaging"])
