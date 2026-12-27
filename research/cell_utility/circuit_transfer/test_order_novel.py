from collections import deque
from itertools import combinations,product
import json
import os
from pathlib import Path
import unittest
import order_novel as q

ARGS = [os.environ.get(k) for k in ("ORDER_ARCHIVE","ORDER_TELE")]
R = json.loads(Path(__file__).with_name("order_novel.json").read_bytes())


def oracle(lines,y):
    # Explicit zero/one shortest paths on (target offset, demonstration, cursor).
    queue,dist = deque(),{}
    for j,p in enumerate(lines):
        if p[0]==y[0]:
            dist[0,j,0] = 0
            queue.append((0,j,0))
    while queue:
        x,j,k = queue.popleft()
        v = dist[x,j,k]
        if x+1==len(y) and k+1==len(lines[j]):
            return v
        if x+1<len(y) and k+1<len(lines[j]) and lines[j][k+1]==y[x+1]:
            node = (x+1,j,k+1)
            if node not in dist or dist[node]>v:
                dist[node] = v
                queue.appendleft(node)
        for a,p in enumerate(lines):
            for b,c in enumerate(p):
                node = (x,a,b)
                if c==y[x] and (node not in dist or dist[node]>v+1):
                    dist[node] = v+1
                    queue.append(node)
    return None


def row(y,t=0):
    return q.u.Record(t,"g",0,0,frozenset(["x"]),tuple(y),(0,)*len(y))


class Compose(unittest.TestCase):
    def test_small(self):
        universe = list(product("ab",repeat=2))+[tuple("aba"),tuple("bbb")]
        for k in range(7):
            for bank in combinations(universe,k):
                table = q.Support(bank)
                for n in (2,3,4):
                    for y in product("ab",repeat=n):
                        self.assertEqual(table.minimum(y),oracle(bank,y))
                        table.score(y)

    def test_disconnected(self):
        self.assertEqual(q.Support([tuple("ap"),tuple("qz")]).score(tuple("az")),
                         [1,0,1,0,0,1,0,0,0])
        self.assertEqual(q.Support([tuple(x) for x in ("ab","bc","cd")]).minimum(tuple("abcd")),2)
        self.assertEqual(q.Support([tuple("ababa")]).minimum(tuple("aba")),1)

    def test_neighbors(self):
        bank = [row("ab",n) for n in reversed(range(12))]
        self.assertEqual([r.number for r in q.rank(frozenset(["x"]),bank)],list(range(8)))
        self.assertEqual(q.rank(frozenset(),bank),[])
        self.assertEqual(q.predictor(bank)(1,frozenset(["y"])),(tuple("ab"),)*3)

    def test_tables(self):
        self.assertEqual(q.combine(R["folds"].values()),R["summary"])
        for item in list(R["folds"].values())+[R["summary"]]:
            for keys in (("known","unseen"),("first","repeat")):
                self.assertEqual(q.combine([{"all":item[k]} for k in keys])["all"],item["all"])
            for g,z in item.items():
                h = z["hits"]
                self.assertEqual(h[8],h[5]+h[11]-h[12])
                self.assertEqual(h[10],h[2]+h[13])
                for v in z["support"].values():
                    self.assertEqual(v[4],sum(v[6:])+v[3])
                    self.assertEqual(v[0],h[0])
        self.assertEqual(R["summary"]["unseen"]["hits"],[213,3,3,0,4,3,0,2,2,5,5,0,1,2])

    @unittest.skipUnless(all(ARGS),"original simulated trajectories")
    def test_archives(self):
        self.assertEqual(q.report(*map(Path,ARGS)),R)


if __name__=="__main__":
    unittest.main()
