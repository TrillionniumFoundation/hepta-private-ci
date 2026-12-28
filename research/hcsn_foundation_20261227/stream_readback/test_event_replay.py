"""Small direct-stem tests. No network or external checkpoint."""
from dataclasses import replace
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from event_replay import compare, replay
from frame_inference import Pins, consume, project
from tools.hcsn.direct_stem_20261227 import program
from tools.hcsn.direct_stem_20261227.qualification_reference import frozen_inputs_v1
from tools.hcsn.foundation_20261227.artifacts import read_manifest


class ShortReads(BytesIO):
    def readinto(self, dest):
        return super().readinto(dest[:113])


class Functional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        folder = Path(cls.temp.name)
        original = folder/'original'
        program.build('smoke', original)
        m = read_manifest(original)
        manifest = (original/'manifest.json').read_bytes()
        digest = sha256(manifest).digest()
        chunks = [(original/c['file']).read_bytes() for t in m['tensors'] for c in t['chunks']]
        cls.data = b''.join(chunks)
        cls.pins = Pins(digest.hex(), sha256(project(m, digest)).hexdigest(),
                        sha256(b''.join(c[128:] for c in chunks)).hexdigest(), len(cls.data))
        cls.x = frozen_inputs_v1(32)
        cls.only = folder/'manifest_only'
        cls.only.mkdir()
        (cls.only/'manifest.json').write_bytes(manifest)

    def test_fragments_and_all_splits(self):
        base, obs = consume(ShortReads(self.data), self.only, self.pins, self.x)
        self.assertEqual(obs[3:6], [len(self.data), 37212, 0])
        for i in range(1, 6):
            a, _ = consume(BytesIO(self.data), self.only, self.pins, self.x[:, :i])
            b, _ = consume(BytesIO(self.data), self.only, self.pins, self.x[:, i:], state=a['state'])
            resumed = {k: b[k] if k == 'state' else np.concatenate((v, b[k]), axis=1)
                       for k, v in a.items()}
            self.assertLess(compare(resumed, base), 2e-4)

    def test_complete_extent(self):
        for data in (b'', self.data[:-1], self.data+b'0'):
            with self.assertRaises(ValueError):
                consume(BytesIO(data), self.only, self.pins, self.x)

    def test_pin_reconciliation(self):
        for attr in ('manifest', 'index', 'flat', 'physical_bytes'):
            pins = replace(self.pins, **{attr: 1 if attr == 'physical_bytes' else '0'*64})
            with self.assertRaises(ValueError):
                consume(BytesIO(self.data), self.only, pins, self.x)

    def test_staged_output_and_rollback(self):
        with TemporaryDirectory() as work:
            mirror = Path(work)/'copy'
            result, _ = consume(ShortReads(self.data), self.only, self.pins, self.x, mirror=mirror)
            _, r = replay(mirror, self.pins.manifest, self.x, result, Path(work)/'candidate')
            self.assertTrue(r['rollback_exact'] and r['other_groups_exact'])
            self.assertEqual(r['groups'], 9)
            self.assertFalse(r['production_admission'] or r['utility_measured'])


if __name__ == '__main__':
    unittest.main()
