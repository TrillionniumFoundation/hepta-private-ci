"""Numerical budget and optimizer contracts, without new scientific worlds."""
from fractions import Fraction as F
import io
import tempfile
from pathlib import Path
import unittest
import numpy as np
from belief_intervals import Interval
from experiment_base import q_bounds
from fit_heads import inward_box,solve
from archive_evidence import Shards


class Contracts(unittest.TestCase):
    def test_exact_final_word_box(self):
        parent = np.asarray([.1,-.1,1.1,1001.,-.3333333333333333])
        for sign in (-1,1):
            new = inward_box(parent,np.full(len(parent),sign/16))
            self.assertTrue(all(abs(F(x)-F(y))<=F(1,16) for x,y in zip(new,parent)))

    def test_lp_known_box_optimum(self):
        phi = np.zeros(49); phi[0]=1
        rows = [dict(phi=phi,interval=Interval(F(1,2),F(3,4)),requested_probability=.6)]
        arms,fit,a,b = solve(rows,np.zeros(49))
        self.assertAlmostEqual(arms['lp49']['beta'][0],1/16,places=14)
        self.assertTrue(np.all(arms['lp49']['beta'][1:]==0))
        self.assertLessEqual(arms['lp49']['objective'],arms['adam49']['objective']+1e-12)
        self.assertEqual(fit['adam']['steps'],8192)

    def test_outward_numeric_probability_interval(self):
        bank = np.zeros(9); bank[7]=.48
        lo,hi = q_bounds(bank)
        self.assertTrue(type(lo) is float and type(hi) is float)
        self.assertLessEqual(F(lo),F(bank[7])-F(1,10**10))
        self.assertGreaterEqual(F(hi),F(bank[7])+F(1,10**10))
        stream = io.BytesIO(); np.savez_compressed(stream,bounds=np.asarray([(lo,hi)])); stream.seek(0)
        with np.load(stream,allow_pickle=False) as data:
            self.assertEqual(data['bounds'].dtype,np.dtype('float64'))

    def test_archive_shard_limit_and_reassembly(self):
        raw = b'Z'*(4*1024*1024+17)
        with tempfile.TemporaryDirectory() as folder:
            writer = Shards(folder); writer.write(raw); receipt = writer.finish()
            self.assertEqual(len(receipt['shards']),28)
            self.assertEqual(receipt['used_shards'],3)
            self.assertTrue(all(r['bytes']<=2*1024*1024 for r in receipt['shards']))
            self.assertEqual(b''.join((Path(folder)/r['name']).read_bytes() for r in receipt['shards']),raw)


if __name__=='__main__':
    unittest.main()
