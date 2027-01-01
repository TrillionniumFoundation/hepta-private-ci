"""Focused host invariants. No native actors are constructed."""
from fractions import Fraction
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

from . import build, raw, records
from ..lattice_stopping_20261231 import weights


class Mechanics(unittest.TestCase):
    def test_stored_values_and_immutable_inputs(self):
        for n,d in ((1,64),(27,2564),(1,37),(67108864,4294967295),(63245986,4023585287)):
            head=weights.authored_head(n,d)
            original=head.dumps()
            data=raw.pack_input(head,3)
            self.assertEqual(len(data),624)
            self.assertEqual(head.dumps(),original)
            for i,e in enumerate((0,83,160,195,160,83,0,0,0)):
                expected=Fraction(1) if i>=7 else Fraction(27,28)-Fraction(n,d)*Fraction(e,35)
                observed=Fraction(struct.unpack_from("<Q",data,48+64*i+40)[0],
                                  struct.unpack_from("<Q",data,32)[0])
                self.assertEqual(observed,expected)

    def test_cost_domain_and_canonical_fraction(self):
        weights.authored_head(27,2564)
        for n,d in ((9,332),(1,100),(0,1),(1,0),(2,128),(True,64)):
            with self.assertRaises((ValueError,TypeError)):
                weights.authored_head(n,d)

    def test_host_requires_exact_state_operation_and_full_head(self):
        head=weights.authored_head()
        for state,op in ((True,0),(3,False),(-1,0),(9,0),(3,3),(3,0.0)):
            with self.assertRaises(ValueError):
                raw.pack_input(head,state,op)
        with self.assertRaises(ValueError):
            raw.pack_input(json.loads(head.dumps()),3)

    def test_generated_bytes_are_exact_and_complete(self):
        self.assertEqual(build.source().encode(),Path(raw.__file__).with_name("lattice_stopping.hepta").read_bytes())
        self.assertTrue(all(len(x)==64 for x in raw.runtime_sources().values()))
        self.assertIn("tools/hcsn/lattice_stopping_20261231/weights.py",raw.runtime_sources())

    def test_atomic_save_refuses_overwrite(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"record.json"
            records.save(p,dict(x=1))
            old=p.read_bytes()
            with self.assertRaises(FileExistsError):
                records.save(p,dict(x=2))
            self.assertEqual(p.read_bytes(),old)
            self.assertFalse(list(Path(root).glob("*.pending")))

    def test_failed_write_does_not_publish_partial_record(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"record.json"
            with patch.object(records.os,"fsync",side_effect=OSError("injected write-sync failure")):
                with self.assertRaises(OSError):
                    records.save(p,dict(x=1))
            self.assertFalse(p.exists())

    def test_cleanup_error_does_not_replace_primary_failure(self):
        with tempfile.TemporaryDirectory() as root:
            p=Path(root)/"record.json"
            with patch.object(records.os,"fsync",side_effect=RuntimeError("primary failure")):
                with patch.object(records.Path,"unlink",side_effect=OSError("cleanup failure")):
                    with self.assertRaisesRegex(RuntimeError,"primary failure"):
                        records.save(p,dict(x=1))

    def test_missing_or_malformed_completion_is_unresolved(self):
        with tempfile.TemporaryDirectory() as root:
            directory=Path(root)/"main"/"calls"
            directory.mkdir(parents=True)
            records.save(directory/"call-0001.intent.json",dict(ordinal=1,phase="main"))
            (directory/"call-0001.complete.json").write_bytes(b'{"unfinished":')
            counts,rows=records.phase_records(directory,[dict()],dict(),"test-double")
            self.assertEqual(counts["complete"],0)
            self.assertEqual(counts["unresolved"],[1])
            self.assertEqual(len(counts["invalid"]),1)
            self.assertEqual(rows,[])


if __name__=="__main__":
    unittest.main()

