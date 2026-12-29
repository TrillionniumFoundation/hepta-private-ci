"""Small checks without HAR, banking examples, hardware, weights or external requests."""
import ast
import json
from pathlib import Path
import numpy as np
import unittest
if __package__:
    from .fusion import PROTECTED,ROWS,SIZES,Q24,original,memory_reader
    from .check import itinerary
    from .hia import owner_output,recover
else:
    from fusion import PROTECTED,ROWS,SIZES,Q24,original,memory_reader
    from check import itinerary
    from hia import owner_output,recover

HERE = Path(__file__).resolve().parent


def records(name):
    rows = [json.loads(line) for line in (HERE/(name+'.jsonl')).read_text().splitlines()]
    return {r['size']:r for r in rows}


class Check(unittest.TestCase):
    def test_modes(self):
        self.assertEqual(len(PROTECTED),178)
        self.assertEqual(len(set(PROTECTED)),178)
        self.assertTrue((PROTECTED%16<8).all())
        for d in SIZES.values():
            matrix,counts = memory_reader(d)
            self.assertFalse(matrix[:,PROTECTED].any())
            self.assertEqual(np.count_nonzero(matrix),d-178)
            self.assertEqual(sum(counts)*2,d-178)
            self.assertTrue(np.allclose(abs(matrix).sum(axis=1),1/original.CONTRAST))

    def test_plans(self):
        for k in [0,1]:
            for ix,n in zip(itinerary(k),[3080,10299,10299,733]):
                self.assertTrue(np.array_equal(np.unique(ix),np.arange(n)))

    def test_word_packing(self):
        q29 = np.arange(-44,45,dtype=np.int64)*15401
        values = [x[None] for x in np.split(q29,[77,83])]
        for mask in range(16):
            flags = np.array([[bool(mask&(1<<i)) for i in range(4)]])
            ids = np.array([[0,1,2,6]])
            code = owner_output(values,ids,flags)
            scores,levels,visible = recover(code)
            self.assertTrue(np.array_equal(visible,flags))
            for i in range(3):
                self.assertTrue(np.array_equal(scores[i],values[i]*int(flags[0,i])))
            self.assertTrue(np.array_equal(levels,original.VALUES[ids]*int(flags[0,3])))
            code[0,1] = 32
            self.assertRaises(ValueError,recover,code)

    def test_rust_example(self):
        src = (HERE/'wire.rs').read_text()
        raw = src.split('const EXAMPLE: [i64;186] = ')[1].split(';')[0]
        scores,levels,available = recover(np.array([ast.literal_eval(raw)],dtype='<i8'))
        self.assertTrue(available.all())
        self.assertEqual([int(v.argmax())+1 for v in scores],[72,1,2])
        self.assertEqual(levels.tolist(),[[0.,0.,0.,1.]])
        self.assertIn('4 passed; 0 failed',(HERE/'RUST.log').read_text())

    def test_replay(self):
        data = records('replay')
        self.assertEqual(set(data),set(SIZES))
        self.assertEqual(len({r['subsets']['receipt'] for r in records('checks').values()}),1)
        for k,d in SIZES.items():
            r = data[k]
            for file in ('independence','latency','checks'):
                self.assertEqual(r['identity']['digest'],records(file)[k]['digest'])
            image = records('images')[k]
            self.assertEqual(image['identity'],r['identity']['digest'])
            self.assertEqual(image['payload'],8*d*d+24*d+178*8)
            self.assertEqual(r['naive']['wrong_addresses'],733)
            self.assertEqual(r['naive']['rejected_by_grid'],[733]*3)
            self.assertEqual(len(r['mixed']),2)
            for q in r['mixed']:
                self.assertEqual(q['n'],10299)
                self.assertEqual(q['score_count'],10299*89)
                self.assertEqual(q['wrong_addresses'],0)
                for key in ('rejected_by_grid','changed_code_words','changed_hia_scores'):
                    self.assertEqual(q[key],[0]*3)
                self.assertLess(np.max(q['peak_errors']),1.e-4)
            for key in ['contract','outside_envelope']:
                o = records('checks')[k]['checks'][key]
                self.assertEqual(o['n'],o['refused'])
                self.assertEqual(o['forwards'],0)
        for i in range(2):
            self.assertEqual(len({r['mixed'][i]['feature_receipt'] for r in data.values()}),1)


if __name__=='__main__':
    unittest.main()
