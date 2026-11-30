"""Four real short-process controls; no original model, input or scientific call."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

HERE = Path(__file__).resolve().parent
EVIDENCE = HERE / "CONTROL_OUTPUT"


class Processes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        EVIDENCE.mkdir(exist_ok=False)

    def run_case(self, name, body, wall=2):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source = root / "source"; source.mkdir()
            shutil.copyfile(HERE / "owned_process.py", source / "owned_process.py")
            program = ("import json,os,sys,time\nfrom pathlib import Path\n"
                "out=Path(sys.argv[4]);out.mkdir()\n"
                "(out/'PREFIX.bin').write_bytes(b'complete-known-prefix')\n" + body + "\n")
            (source / "run.py").write_text(program)
            pins = {n: dict(bytes=len((source / n).read_bytes()), sha256=hashlib.sha256((source / n).read_bytes()).hexdigest())
                for n in ("run.py", "owned_process.py")}
            p = dict(status="FROZEN_FOR_ONE_LOCAL_STUDY", source_files=pins,
                limits=dict(child_wall_seconds=wall, cleanup_wall_seconds=1, whole_cpu_seconds=10, whole_wall_seconds=10))
            raw = json.dumps(p, sort_keys=True).encode(); (source / "PROTOCOL.json").write_bytes(raw)
            request = dict(schema="hepta-single-python-owned-request-v1", source_root=str(source),
                protocol_sha256=hashlib.sha256(raw).hexdigest(), inputs="manufactured-control-only", output=str(root / "owned"))
            raw = json.dumps(request, sort_keys=True).encode(); request_path = root / "REQUEST.json"; request_path.write_bytes(raw)
            argv = [sys.executable, "-B", str(source / "owned_process.py"), str(request_path), hashlib.sha256(raw).hexdigest()]
            try:
                response = subprocess.run(argv, capture_output=True, timeout=15)
            except subprocess.TimeoutExpired as error:
                (EVIDENCE / (name + ".UNKNOWN.json")).write_text(json.dumps({"cleanup": "UNKNOWN", "outer_timeout": True}))
                raise AssertionError("control owner timeout; descendant cleanup is UNKNOWN") from error
            destination = EVIDENCE / name; destination.mkdir()
            for f in (root / "owned").iterdir():
                if f.is_file(): shutil.copyfile(f, destination / f.name)
            (destination / "OUTER_STDOUT.txt").write_bytes(response.stdout)
            (destination / "OUTER_STDERR.txt").write_bytes(response.stderr)
            final = json.loads((destination / "OWNED_FINAL.json").read_bytes())
            final["control_outer_exit"] = response.returncode
            print("REAL_SINGLE_PROCESS_CONTROL " + json.dumps({"name": name, "receipt": final}, sort_keys=True))
            self.assertTrue(final["process"]["child_reaped"])
            self.assertTrue(final["process"]["all_children_absent_echild"])
            self.assertTrue(final["process"]["scientific_cost_complete"])
            self.assertGreater(final["process"]["scientific_cpu_seconds"], 0)
            self.assertAlmostEqual(final["process"]["scientific_cpu_seconds"], sum(r["cpu_seconds"] for r in final["process"]["waited"]))
            with zipfile.ZipFile(destination / "RESULTS.zip") as z:
                self.assertEqual(z.read("PREFIX.bin"), b"complete-known-prefix")
            return final

    def test_success_complete_chain(self):
        r = self.run_case("success", "(out/'RESULT.json').write_text(json.dumps({'status':'COMPLETE'}))")
        self.assertEqual(r["terminal"], "SUCCEEDED"); self.assertEqual(r["control_outer_exit"], 0)
        self.assertFalse(r["process"]["unexpected_descendants"])

    def test_failed_exit_preserves_prefix(self):
        r = self.run_case("failed", "(out/'RESULT.json').write_text(json.dumps({'status':'FAILED'}))\nraise SystemExit(7)")
        self.assertEqual(r["process"]["child_exit_code"], 7)
        self.assertEqual(r["terminal"], "FAILED"); self.assertEqual(r["control_outer_exit"], 1)

    def test_timeout_reaps_exact_owned_leader(self):
        r = self.run_case("timeout", "while True: pass", wall=.1)
        self.assertTrue(r["process"]["timed_out"]); self.assertEqual(r["process"]["child_signal"], 9)
        self.assertEqual(r["terminal"], "FAILED"); self.assertTrue(r["process"]["cleanup_certain"])

    def test_live_orphan_is_not_echild_and_all_wait4_are_counted(self):
        r = self.run_case("orphan", "(out/'RESULT.json').write_text(json.dumps({'status':'COMPLETE'}))\n"
            "pid=os.fork()\nif pid==0:\n time.sleep(.2)\n sum(i*i for i in range(40000))\n os._exit(0)\nos._exit(0)")
        self.assertTrue(r["process"]["live_child_observed"])
        self.assertEqual(len(r["process"]["waited"]), 2)
        self.assertTrue(r["process"]["cleanup_certain"])
        self.assertEqual(r["terminal"], "FAILED")


class MetadataBounds(unittest.TestCase):
    def test_total_uncompressed_cap_precedes_hash_and_archive(self):
        import owned_process
        with tempfile.TemporaryDirectory() as t:
            for name in ("a", "b"):
                with (Path(t) / name).open("wb") as f: f.truncate(16 << 20)
            (Path(t) / "excess").write_bytes(b"x")
            with self.assertRaises(ValueError): owned_process.inventory(t)


if __name__ == "__main__": unittest.main()
