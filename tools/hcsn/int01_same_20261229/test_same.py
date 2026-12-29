"""Negative controls for the cross-exit, same-reply case."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import check_same as c
from check_same import OUT,read,sha,streams,summarize

REPO=HERE.parents[2]


class IdenticalReplies(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pair=streams(REPO)
        cls.details=summarize(cls.pair)
        cls.obs=json.loads((OUT/'ONE.log').read_bytes().split(b'RESULT ')[1])['diagnostics']['observed']

    def test_full(self):
        self.assertEqual(c.verify(REPO),read(OUT/'RESULT.json'))

    def test_exact_interval(self):
        values=c.interval(self.pair)
        self.assertEqual((values['denominator'],values['remainder'],values['alternate_remainder']),
                         (31001,30372,371))
        self.assertEqual(values['maximum']-values['minimum'],1)
        source,stream=self.pair['alternate']
        wrong=source[:215]+bytes([source[215]^2])+source[216:]
        with self.assertRaisesRegex(ValueError,'paired remainders'):
            c.interval({**self.pair,'alternate':(wrong,stream)})

    def test_exact_payload(self):
        a,b=self.pair['original'],self.pair['alternate']
        self.assertEqual([i for i,(x,y) in enumerate(zip(a[0],b[0],strict=True)) if x!=y],[215])
        self.assertEqual(a[0][215]^b[0][215],1)
        self.assertEqual(a[1][-192:],b[1][-192:])
        self.assertEqual(sha(b'\0'+b[0]+b[1][-192:]),self.obs['vm'][-1]['alternate'])
        self.assertEqual(len(a[1]),550)

    def test_original_used_twice(self):
        with self.assertRaisesRegex(ValueError,'distinct sources'):
            summarize(dict(self.pair,alternate=self.pair['original']))

    def test_trailing_exit(self):
        src,stream=self.pair['alternate']
        with self.assertRaisesRegex(ValueError,'wire status'):
            summarize(dict(self.pair,alternate=(src,stream[:35]+bytes([22])+stream[36:])))

    def test_value_changed(self):
        src,stream=self.pair['alternate']
        with self.assertRaisesRegex(ValueError,'distinct sources'):
            summarize(dict(self.pair,alternate=(src,stream[:-1]+bytes([stream[-1]^1]))))

    def test_wrong_readback(self):
        obs=deepcopy(self.obs)
        obs['vm'][3]['alternate']=self.details['original']['file']
        with self.assertRaisesRegex(ValueError,'parent file'):
            c.reject(obs,self.details)

    def test_wrong_origin(self):
        obs=deepcopy(self.obs)
        obs['cold'][1]['evidence']['alternate']['wire']=self.details['original']['wire']
        with self.assertRaisesRegex(ValueError,'writer and supervisor'):
            c.reject(obs,self.details)

    def test_missing_rejection(self):
        obs=deepcopy(self.obs)
        obs['vm'][3]['denials']['request']-=1
        with self.assertRaisesRegex(ValueError,'request rejection'):
            c.reject(obs,self.details)

    def test_swapped_records(self):
        obs=deepcopy(self.obs)
        obs['cold'].reverse()
        with self.assertRaisesRegex(ValueError,'writer and supervisor'):
            c.reject(obs,self.details)


if __name__=='__main__':
    unittest.main()

