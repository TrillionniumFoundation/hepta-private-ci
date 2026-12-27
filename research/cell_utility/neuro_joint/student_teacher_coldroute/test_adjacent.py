from unittest import TestCase
from .adjacent import serialize,read_model,nearby,execute,start,unit_stats,width
from .adjacent_score import loss
from .bridge import prepare


class Neighbor(TestCase):
    def test_duplicates(self):
        base=[(1,0,3,2,4),(0,1,3,2,4)]
        seen={tuple(range(5)),*base}
        seen.update(set(k[::-1] for k in seen))
        rows=list(nearby(base))
        self.assertTrue(rows)
        for i,j,seq in rows:
            self.assertNotIn(seq,seen)
            self.assertEqual(seq[j:j+2],base[i][j:j+2][::-1])
            self.assertEqual(sum(u!=v for u,v in zip(seq,base[i])),2)
            seen.update((seq,seq[::-1]))

    def test_width(self):
        for pair in ([-1,-1],[0,-1],[-1,5079],[501,1685]):
            masks=[1 if item>=0 else 0 for item in pair]
            raw=serialize(pair,"mms",masks)
            self.assertEqual(read_model(raw,"mms"),(pair,masks))
            if raw:
                self.assertEqual(len(raw)//2,8+sum(map(width,pair)))
                self.assertRaises(ArithmeticError,read_model,raw+"00","mms")

    def test_retained(self):
        row=[[(0,t,t+3*i,int(i==0)) for t in range(3) for _ in range(25)] for i in range(3)]
        stream=prepare(row)
        self.assertEqual(start(stream,"mms"),(0,1))
        self.assertEqual(start(stream,"mobile12"),(1,1))
        open_items,prices=execute(stream,0)
        cold,bill=execute(stream,0,0)
        self.assertEqual(prices,bill)
        self.assertEqual(loss(row,cold)[:4],(0,0,0,0))
        profit,harm,total,hits,first=loss(row,open_items)
        self.assertLess(profit,0)
        self.assertGreater(harm,0)
        self.assertEqual(total,-profit)
        self.assertEqual(hits,0)
        self.assertEqual(first["gross"],-25)
        self.assertEqual(first["position"],1)
        self.assertEqual(unit_stats(row[1],open_items[1][2]),(-75,3))
