"""Source identity, transport and numerical-capsule equality controls."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from cell_authority import authenticate, import_verified, inside, same_runtime, verify_input_objects


class AuthorityTests(unittest.TestCase):
    def test_every_source_is_hashed_before_import(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);p=root/"fixture.py";p.write_text("VALUE=1\n")
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            protocol=dict(local_sources={"_fixture":dict(path=p.name,sha256=digest)},
                original_sources={},research_dependencies={})
            found=authenticate(root,root,protocol)
            self.assertEqual(found["_fixture"],(p.resolve(),digest))
            p.write_text("VALUE=2\n")
            with self.assertRaises(ValueError):authenticate(root,root,protocol)

    def test_shadow_module_is_rejected_even_if_expected_file_hash_matches(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);p=root/"fixture.py";p.write_text("VALUE=1\n")
            expected=hashlib.sha256(p.read_bytes()).hexdigest()
            with patch.dict(sys.modules,{"cell_shadow_control":SimpleNamespace(__file__=str(root/"other.py"))}):
                with self.assertRaisesRegex(ValueError,"module/source identity"):
                    import_verified({"cell_shadow_control":(p.resolve(),expected)})

    def test_relative_paths_cannot_escape_authenticated_root(self):
        with tempfile.TemporaryDirectory() as root:
            for path in ("../outside","/absolute"):
                with self.assertRaises(ValueError):inside(root,path)
            os.symlink(Path(root).parent,Path(root)/"link")
            with self.assertRaises(ValueError):inside(root,"link/outside")

    def test_runtime_ignores_only_sticky_flag_text_not_modes_or_binary(self):
        a=dict(mxcsr_hex="0x1f80",mxcsr_mode_bits=0,numpy_extension_sha256="fixed")
        self.assertTrue(same_runtime(a,dict(a,mxcsr_hex="0x1fa0")))
        self.assertFalse(same_runtime(a,dict(a,mxcsr_mode_bits=0x40)))
        self.assertFalse(same_runtime(a,dict(a,numpy_extension_sha256="different")))

    def test_missing_or_tampered_complete_transport_blocks_execution(self):
        with tempfile.TemporaryDirectory() as root:
            root=Path(root);p=root/"whole.npz";p.write_bytes(b"public synthetic whole object")
            spec=dict(path=p.name,bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest())
            self.assertEqual(len(verify_input_objects(root,dict(objects=[spec]))),1)
            with self.assertRaises(ValueError):verify_input_objects(root,None)
            with self.assertRaises(ValueError):verify_input_objects(root,dict(objects=[spec,spec]))
            p.write_bytes(b"different")
            with self.assertRaises(ValueError):verify_input_objects(root,dict(objects=[spec]))


if __name__=="__main__":
    unittest.main()
