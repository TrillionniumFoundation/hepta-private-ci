"""Negative and physical checks. Set OWNER_PFT_RUST etc. for separate local source roots."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import unittest

from bundle import ROOT
from consume import REPORT, lookup, materialize, proposal, reference, tally
from field import SIZES, digest, layouts, parent, read, solve
from envelope import replay
from offline import PHYSICAL

BASE = ROOT.parents[2]
RUST = Path(os.environ.get('OWNER_PFT_RUST', BASE/'codex-rs'))
REPO = Path(os.environ.get('OWNER_PFT_REPO', BASE))
MODELS = os.environ.get('OWNER_PFT_MODELS')
SUPPLEMENT = os.environ.get('OWNER_PFT_SUPPLEMENT')


class PftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        cls.expected = materialize(cls.root, RUST, REPO)
        cls.profiles = json.loads(read(REPORT/'PHYSICAL.json', PHYSICAL))['profiles']
        cls.base = cls.profiles[0]['base']
        cls.loc = cls.root/'0.1B.s3'

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_q24_envelope(self):
        records = replay()
        self.assertEqual(len(records),30)
        self.assertTrue(all(x['output_bound_exclusive'] < .00032 for x in records))
        self.assertEqual({x['odd_weights'] for x in records}, {496,1032,1340})

    def test_bounds(self):
        for p in self.profiles:
            w,b = layouts(p)
            d = SIZES[p['size']]
            self.assertEqual(digest(parent(d)), p['prior'])
            self.assertLess(w['offset']+d*4, b['offset'])
            self.assertLess(b['offset']+4, p['elements']*4)
            self.assertEqual(p['protected_bytes'], (p['elements']-d-1)*4)
            for s in range(5):
                data, row = solve(parent(d), s)
                self.assertEqual(self.expected[p['size'],s]['patch'],digest(data))

    def test_reject_prefix_and_generation(self):
        for values in [[], [1]*3, [1]*5, [2,0,0,1], [True,1,1,0], [1.,1,1,0]]:
            with self.assertRaises(ValueError):
                reference('0.1B', self.base, 1, values)
        for generation in [False, True, 0, 2, 3]:
            with self.assertRaises(ValueError):
                reference('0.1B', self.base, generation, [0,1,1,1])
        with self.assertRaises(ValueError):
            reference('0.5B', self.base, 1, [0,1,1,1])

    def test_same_inputs_different_future(self):
        for suffix in [[],[1]*12,[0]*12,[1,0]*6]:
            data = [0,1,1,1]+suffix
            _,job = lookup(self.loc,'0.1B',self.base,1,data[:4])
            self.assertEqual(job,self.expected['0.1B',3])
        with self.assertRaises(ValueError):
            lookup(self.loc,'0.1B',self.base,1,[0,0,1,1])

    def test_tampering(self):
        for item in self.loc.iterdir():
            if item.name == 'edit.json':
                continue  # Never authoritative.
            prev = item.read_bytes()
            try:
                item.write_bytes(prev[:-1]+bytes([prev[-1]^1]))
                with self.assertRaises(ValueError, msg=item.name):
                    lookup(self.loc,'0.1B',self.base,1,[0,1,1,1])
            finally:
                item.write_bytes(prev)

    def test_sibling_handoff(self):
        for item in ('edit.bin','handoff.bin','p1.f32','control-dataset.json'):
            path = self.loc/item
            prev = path.read_bytes()
            try:
                path.write_bytes((self.root/'0.1B.s2'/item).read_bytes())
                with self.assertRaises(ValueError):
                    lookup(self.loc,'0.1B',self.base,1,[1,1,1,0])
            finally:
                path.write_bytes(prev)

    def test_physical_archives(self):
        panel = tally(self.root, REPO)
        self.assertEqual(panel['prefix_counts'], {4:9,1:1,3:1})
        self.assertEqual(panel['missing'], 1)
        self.assertEqual(panel['eligible'], 11)

    @unittest.skipUnless(MODELS and SUPPLEMENT, 'provide OWNER_PFT_MODELS and OWNER_PFT_SUPPLEMENT')
    def test_read_only_proposal(self):
        h = REPO/'tools/hcsn/standalone_20261228/hcsn.py'
        read(h,'796132ef38a80d634d50743b3d11c065025ecd4fb1a9247b48b599885147098c')
        module = importlib.util.spec_from_file_location('frozen_model',h)
        stem = importlib.util.module_from_spec(module)
        module.loader.exec_module(stem)
        for spec in self.profiles:
            size = spec['size']
            m = stem.Model(MODELS,SUPPLEMENT,size,'first')
            w = m.tensor('heads.PRED.weight').tobytes()
            b = m.tensor('heads.PRED.bias').tobytes()
            stop = SIZES[size]*4
            for s in range(5):
                opts = (self.root/f'{size}.s{s}',size,spec['base'],1,[1]*s+[0]*(4-s))
                (ww,bb),row = proposal(*opts,w,b)
                self.assertEqual(w[stop:],ww[stop:])
                self.assertEqual(b[4:],bb[4:])
                self.assertEqual(digest(ww[:stop]+bb[:4]),row['patch'])
                for bad in [(w[:-1]+bytes([w[-1]^1]), b), (w, b[:-1]+bytes([b[-1]^1]))]:
                    with self.assertRaises(ValueError):
                        proposal(*opts,*bad)


if __name__ == '__main__':
    unittest.main()
