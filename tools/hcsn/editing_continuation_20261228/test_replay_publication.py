"""Verify the historical source locator and the live receipt independently."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

import replay_publication as frozen


class PublicationContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repo = Path(frozen.__file__).resolve().parents[3]
        cls.raw = frozen.pack(cls.repo)
        cls.files = frozen.inspect(cls.raw,frozen.OBJECT)

    def test_both_reports_equal_originals(self):
        report = frozen.replay(self.raw,frozen.OBJECT)
        self.assertEqual((report["inner_checks"],report["remaining_checks"]),([54,56,54],25))
        self.assertEqual((report["original_archive_members"],report["native_archive_members"]),(61,208))
        self.assertTrue(report["same_fields"])
        self.assertEqual([report["new_training"],report["new_native_runs"]],[0,0])

    def test_mirror_is_exact_copy(self):
        self.assertEqual(frozen.mirror(self.repo),frozen.STATUS)
        self.assertEqual(self.files[frozen.FINISH],(self.repo/frozen.LIVE_RECEIPT).read_bytes())
        self.assertFalse((self.repo/frozen.FINISH).exists())

    def test_missing_or_different_receipt(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,"missing"):
                frozen.mirror(d)
            p = Path(d)/frozen.LIVE_RECEIPT
            p.parent.mkdir(parents=True)
            p.write_bytes(self.files[frozen.FINISH]+b"\n")
            with self.assertRaisesRegex(ValueError,"changed"):
                frozen.mirror(d)

    def test_wrong_archive_pinned(self):
        changed = self.raw[:-1]+bytes([self.raw[-1]^1])
        with self.assertRaisesRegex(ValueError,"external object"):
            frozen.inspect(changed,frozen.OBJECT)
        with self.assertRaisesRegex(ValueError,"external object"):
            frozen.inspect(changed,sha256(changed).hexdigest())

    def test_historical_consumer_and_member_must_stay_bound(self):
        for p in (frozen.BASE,frozen.NATIVE,frozen.FINISH,
                  frozen.SRC+"/verify_collection.py",frozen.BRIDGE+"/verify_native_collection.py",
                  "codex-rs/Cargo.toml"):
            with self.subTest(path=p):
                with self.assertRaisesRegex(ValueError,"file map"):
                    frozen.validate({**self.files,p:self.files[p]+b"\n"})

    def test_existing_object_cannot_be_replaced(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/(frozen.OBJECT+".zip")
            p.write_bytes(b"different")
            with self.assertRaisesRegex(ValueError,"external object"):
                frozen.save(self.repo,d,frozen.OBJECT)
            self.assertEqual(p.read_bytes(),b"different")


if __name__=="__main__":
    unittest.main()
