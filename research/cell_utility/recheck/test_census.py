import json
from pathlib import Path
from unittest import TestCase

from .census import summarize,entries


class BranchCensus(TestCase):
    def test_shared_subtrees(self):
        a,b,c,d=[bytes([i])*20 for i in range(4)]
        heads={'main':'a'*40,'dup':'a'*40,'other':'b'*40}
        roots={'main':a,'dup':a,'other':b}
        trees={a:b'40000 p\0'+c+b'40000 q\0'+c,b:b'100755 r\0'+d+b'160000 s\0'+a,
               c:b'100644 x\0'+d+b'120000 l\0'+d}
        r=summarize(heads,roots,trees,['p/x','r','p/missing'])
        self.assertEqual((r['trees'],r['commits'],r['roots'],r['distinct_blob_ids']),(3,2,2,1))
        self.assertEqual(r['leaves'],dict(regular=4,symlink=4,executable=1,gitlink=1))
        self.assertEqual(r['scope']['r']['same_as_main'],0)
        self.assertEqual(r['scope']['p/x']['same_as_main'],2)
        self.assertEqual(r['scope']['p/missing']['present'],0)
        with self.assertRaises(ValueError):
            list(entries(b'100644 x\0short'))

    def test_record(self):
        here=Path(__file__).parent
        a=json.loads((here/'hepta_trees.json').read_bytes())
        b=json.loads((here.parent/'inventory.json').read_bytes())['hepta-private-ci']
        for field in ('commit','tree'):
            self.assertEqual(a['main'][field],b[field])
        self.assertEqual(sum(a['main']['leaves'].values()),b['paths'])
        self.assertLessEqual(a['roots'],a['commits'])
        self.assertLessEqual(a['commits'],a['snapshot']['count'])
        for k,v in a['scope'].items():
            self.assertLessEqual(v['same_as_main'],v['top_frequency'])
            self.assertLessEqual(v['top_frequency']+v['distinct']-1,v['present'])
            self.assertLessEqual(v['present'],a['snapshot']['count'])
