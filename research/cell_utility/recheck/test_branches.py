import json
from pathlib import Path
from unittest import TestCase
from .branches import changes,heads


class Branches(TestCase):
    def test_filter(self):
        a = 'a'*40+'\trefs/heads/main\n'
        b = 'b'*40+'\trefs/heads/new/x\n'
        x = heads(a+'ref: refs/heads/main\tHEAD\n')
        y = heads(a+b)
        self.assertEqual(x,{'main':'a'*40})
        self.assertEqual(changes(x,y)['delta'],{'new/x':[None,'b'*40]})
        self.assertEqual(changes(y,x)['delta'],{'new/x':['b'*40,None]})
        self.assertEqual(changes(heads(b+a),y)['after'],changes(y,x)['before'])
        for bad in (b,a+a,a+b.replace('b'*40,'truncated')):
            with self.assertRaises(ValueError):
                heads(bad)

    def test_totals(self):
        snapshot = json.loads(Path(__file__).with_name('heads_1802.json').read_bytes())
        for k,n,m,d in [('hepta-private-ci',5901,5905,12),('Trillionnium-Chain',239,241,5)]:
            v = snapshot[k]
            self.assertEqual((v['before']['count'],v['after']['count'],len(v['delta'])),(n,m,d))
            self.assertEqual(sum(row[0] is None for row in v['delta'].values()),m-n)
            for a,b in v['delta'].values():
                self.assertIsNotNone(b)
                self.assertNotEqual(a,b)
