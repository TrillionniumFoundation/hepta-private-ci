"""Public fixtures for complete profile binding and missing-work accounting."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import cell_profile as p


class ProfileTests(unittest.TestCase):
    def test_bool_authority_or_incomplete_profile_never_qualifies(self):
        for value in (None,True,dict(kind="rog_owned_cpu",authoritative=True)):
            with self.assertRaises(ValueError):p.verify(value,"unused",{},lambda a,b:a==b)

    def test_full_bytes_sources_boot_and_numeric_capsule_are_all_required(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);boot=root/"boot";boot.write_text("synthetic-boot\n")
            profile=dict(schema="hepta-fixed-b-owned-profile-v1",kind="rog_owned_cpu",
                probe_source_sha256="a"*64,launcher_source_sha256="b"*64,
                observed_capability_sha256="c"*64,entry_source_sha256="d"*64,
                limits=p.LIMITS,boot_id="synthetic-boot",
                capabilities={k:True for k in ("fork","pidfd_open","pidfd_send_signal","sigchld_default")},
                numeric_capsule=dict(binary="synthetic",mode=0))
            raw=json.dumps(profile).encode();path=root/"PROFILE.json";path.write_bytes(raw)
            expected=dict(profile,profile_sha256=hashlib.sha256(raw).hexdigest(),profile_bytes=len(raw))
            with patch.object(p,"BOOT_ID",boot):
                self.assertEqual(p.verify(expected,path,profile["numeric_capsule"],lambda a,b:a==b)["kind"],"rog_owned_cpu")
                with self.assertRaises(ValueError):p.verify(expected,path,dict(binary="other",mode=0),lambda a,b:a==b)
                boot.write_text("different")
                with self.assertRaises(ValueError):p.verify(expected,path,profile["numeric_capsule"],lambda a,b:a==b)

    def test_nonzero_hidden_work_is_reported_even_on_failed_job(self):
        item=p.work_observation(dict(hidden_forward_calls=1),{},dict(parents=[]),"FAILED_OR_UNKNOWN")
        self.assertEqual(item["expected_hidden_forwards"],0)
        self.assertEqual(item["recorded_hidden_forward_calls"],1)
        self.assertFalse(item["exact_complete_job_count_claimed"])

    def test_missing_or_interrupted_child_is_not_reported_as_completed_zero(self):
        ledger=dict(parents=[dict(fit=11,attempt_started=True),dict(fit=23,attempt_started=False)])
        item=p.work_observation(dict(hidden_forward_calls=0),{},ledger,"FAILED_OR_UNKNOWN")
        self.assertEqual(item["missing_source_counters"],["parent_11"])
        self.assertEqual(item["incomplete_parent_phases"],["11"])
        self.assertFalse(item["exact_complete_job_count_claimed"])


if __name__=="__main__":unittest.main()
