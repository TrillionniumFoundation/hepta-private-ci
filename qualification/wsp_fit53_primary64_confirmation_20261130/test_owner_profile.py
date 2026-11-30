"""Only the new explicit file/archive caps; no repeated old owner suite."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import owned_process as O


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


class ProfileControls(unittest.TestCase):
    def run_case(self, size):
        temporary = tempfile.TemporaryDirectory(prefix="hepta-fresh64-profile-")
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        source = root / "source"; source.mkdir()
        shutil.copyfile(Path(O.__file__), source / "owned_process.py")
        body = '''import json,resource,sys
from pathlib import Path
protocol,sha,inputs,output=sys.argv[1:]
assert sys.dont_write_bytecode
assert resource.getrlimit(resource.RLIMIT_FSIZE)==(128<<20,128<<20)
out=Path(output);out.mkdir()
with (out/'MANUFACTURED_SPARSE.bin').open('xb') as f:f.truncate(__BYTES__)
(out/'RESULT.json').write_text(json.dumps({'status':'COMPLETE','bytes':__BYTES__,'model_calls':0}))
'''.replace("__BYTES__", str(size))
        (source / "run.py").write_text(body)
        protocol = {"status": "FROZEN_FOR_ONE_LOCAL_STUDY", "source_files": {},
                    "limits": dict(child_wall_seconds=15, cleanup_wall_seconds=3,
                                   whole_cpu_seconds=30, whole_wall_seconds=30)}
        for name in ("owned_process.py", "run.py"):
            raw = (source / name).read_bytes()
            protocol["source_files"][name] = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
        proto_raw = encode(protocol); (source / "PROTOCOL.json").write_bytes(proto_raw)
        request = dict(schema="hepta-single-python-owned-request-v1", source_root=str(source),
                       protocol_sha256=hashlib.sha256(proto_raw).hexdigest(), inputs=str(root / "unused"),
                       output=str(root / "owner"))
        raw = encode(request); (root / "REQUEST.json").write_bytes(raw)
        p = subprocess.run([sys.executable, "-B", str(source / "owned_process.py"),
                            str(root / "REQUEST.json"), hashlib.sha256(raw).hexdigest()],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=35, check=False)
        final = json.loads((root / "owner/OWNED_FINAL.json").read_bytes())
        stderr = (root / "owner/STDERR.log").read_text()
        print(json.dumps(dict(control="new_primary64_file_profile", requested_sparse_bytes=size,
                              returncode=p.returncode, original_final=final, worker_stderr=stderr), sort_keys=True))
        self.assertTrue(final["process"]["child_reaped"])
        self.assertTrue(final["process"]["all_children_absent_echild"])
        self.assertTrue(final["process"]["cleanup_certain"])
        return p, final, stderr

    def test_new_cap_above_original32_and_total_refusal(self):
        process, result, stderr = self.run_case(65 << 20)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(result["terminal"], "SUCCEEDED")
        self.assertEqual(result["archive"]["members"], 3)
        with tempfile.TemporaryDirectory() as d:
            for i, size in enumerate([128 << 20] * 4 + [1]):
                with (Path(d) / str(i)).open("xb") as f: f.truncate(size)
            with self.assertRaisesRegex(ValueError, "bounded owned output closure"):
                O.inventory(d)

    def test_original_os_refuses_above_new_single_file_cap(self):
        process, result, stderr = self.run_case((128 << 20) + 1)
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(result["terminal"], "FAILED")
        self.assertFalse(result["scientific_complete"])
        self.assertIn("OSError: [Errno 27] File too large", stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
