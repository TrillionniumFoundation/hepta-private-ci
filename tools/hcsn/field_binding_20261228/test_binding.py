"""CPU-only regression checks. Run through unittest discovery in this directory."""
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest
import run
import reconcile
import audit
from source import canon, digest, read
import trial
import projection
import numpy as np


class OfflineBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.TemporaryDirectory()
        cls.root = Path(cls.home.name)
        cls.inputs = run.BASE.parent.parent.parent/'research'/'hcsn_field_binding_20261228'/'INPUT.json'
        cls.doc = json.loads(read(cls.inputs, trial.PIN))
        cls.rec = list(trial.execute(cls.root, cls.inputs, None, dict(kind='offline-unit-test')))

    @classmethod
    def tearDownClass(cls):
        cls.home.cleanup()

    def test_scope(self):
        self.assertEqual([r['size'] for r in self.rec], ['0.1B','0.5B','1B'])
        self.assertEqual(sum(r['mutable'] for r in self.rec), 22528)
        self.assertEqual(len({r['graph'] for r in self.rec}), 3)
        self.assertEqual(len({r['layout'] for r in self.rec}), 3)

    def test_wire_coverage(self):
        for summary in self.rec:
            folder = self.root/summary['size']
            for name, expected in [('stem', 438), ('edit', 342), ('event', 342)]:
                manifest = audit.check_manifest(folder, name)
                self.assertEqual((folder/(name+'.bin')).stat().st_size, expected)
                self.assertEqual(manifest['manifest'], summary['manifests'][name])
                if name == 'edit':
                    evidence = audit.check_handoff(folder, manifest)
                    self.assertEqual(evidence['forward']['exact_edited'], 733)
                    self.assertEqual(evidence['forward']['blank'], 32)
                    self.assertEqual(manifest['params'], summary['mutable'])
                    self.assertEqual([r['slot'] for r in evidence['workers']], [0, 1])
                else:
                    self.assertEqual(manifest['binding']['request'], '00'*32)
                    self.assertNotIn('handoff', manifest)

    def test_forged_fields(self):
        folder = self.root/'0.1B'
        record = audit.check_manifest(folder, 'edit')
        before = (folder/'handoff.bin').read_bytes()
        try:
            for offset in (0, 30, 31, 64, 500, 638):
                raw = bytearray(before)
                raw[offset] ^= 1
                (folder/'handoff.bin').write_bytes(raw)
                with self.assertRaises(ValueError):
                    audit.check_handoff(folder, dict(record, handoff=digest(raw)))
        finally:
            (folder/'handoff.bin').write_bytes(before)

    def test_missing_or_replaced_records(self):
        folder = self.root/'0.5B'
        record = audit.check_manifest(folder, 'edit')
        for name in ['workers', 'linear', 'solve', 'forward', 'control-graph', 'control-layout']:
            path = folder/(name+'.json')
            before = path.read_bytes()
            try:
                for raw in (b'', canon({'success':True})):
                    path.write_bytes(raw)
                    with self.assertRaises(ValueError):
                        audit.check_handoff(folder, record)
            finally:
                path.write_bytes(before)

    def test_solver_wrong_address_or_protected_lane(self):
        folder = self.root/'0.1B'
        basis = np.fromfile(folder/'basis-clock.f64le', '<f8', count=1024**2).reshape(1024, 1024)
        z = np.fromfile(folder/'first-delta.f32le', '<f4').reshape(4, 1024)
        values, rhs = projection.targets(self.doc['data'])
        np.testing.assert_array_equal(audit.independent_data(values), rhs)
        for changed in [z[::-1], z + basis[:, 0] * .01, -z]:
            with self.assertRaises(ValueError):
                projection.linear_check(basis, rhs, changed)

    def test_identity_pin(self):
        location = self.root/'bad.json'
        location.write_bytes(self.inputs.read_bytes() + b' ')
        with self.assertRaises(ValueError):
            list(trial.execute(self.root, location, None, {}))

    def test_transcript_substitution(self):
        rust = reconcile.read_rows(self.inputs.parent/'RUST.jsonl')
        cpu = reconcile.read_rows(self.inputs.parent/'PYTHON.jsonl')
        profiles = self.doc['models']
        for i, k, value in [(4, 'elements', 4096), (6, 'published', True),
                            (7, 'size', '0.1B'), (11, 'manifest', rust[4]['manifest']),
                            (12, 'candidate_rejections', 0)]:
            bad = deepcopy(rust)
            bad[i][k] = value
            with self.assertRaises(ValueError):
                reconcile.compare(bad, cpu, self.doc, profiles)


if __name__ == '__main__':
    unittest.main()

