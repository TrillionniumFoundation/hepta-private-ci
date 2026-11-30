"""Three real public process controls for the new fixed Laya owner profile."""
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import sys
import tempfile
import unittest
import zipfile


OWNER = Path(__file__).with_name("owned_process.py")
LAYA_PROFILE = "laya-cpu-two-cores-v1"
PUBLIC_CHILD = r'''
import json, os, resource, sys, time
from pathlib import Path
protocol, protocol_sha, inputs, destination = sys.argv[1:]
root = Path(destination)
root.mkdir()
observed = {
    "status": "COMPLETE_HISTORICAL_CPU_DIAGNOSTIC",
    "original_checkpoint_reads": 0, "model_forwards": 0,
    "cpu": list(resource.getrlimit(resource.RLIMIT_CPU)),
    "address_space": list(resource.getrlimit(resource.RLIMIT_AS)),
    "file_size": list(resource.getrlimit(resource.RLIMIT_FSIZE)),
    "affinity": sorted(os.sched_getaffinity(0)),
    "pools": {k: os.environ.get(k) for k in (
        "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS",
        "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")},
}
with (root / "RESULT.private.json").open("x") as stream:
    json.dump(observed, stream, sort_keys=True)
    stream.flush()
    os.fsync(stream.fileno())
print("PUBLIC_SCIENCE_PREFIX_" + MODE, flush=True)
if MODE == "normal":
    # Exercise an actual artifact larger than the legacy 32 MiB contract.
    with (root / "public_zeros.bin").open("xb") as stream:
        block = bytes(1 << 20)
        for _ in range(33):
            stream.write(block)
        stream.flush()
        os.fsync(stream.fileno())
elif MODE == "timeout":
    time.sleep(2)
elif MODE == "orphan":
    pid = os.fork()
    if pid == 0:
        time.sleep(.08)
        print("PUBLIC_ORPHAN_FINISHED", flush=True)
        os._exit(0)
else:
    raise ValueError("unknown public control")
'''


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def write_json(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()
    path.write_bytes(raw)
    return pin(raw)


class Controls(unittest.TestCase):
    def run_control(self, mode):
        # Exact CPU identities are part of the profile. A smaller CI cpuset
        # must fail qualification; it must never silently remap this test.
        self.assertTrue({2, 3} <= os.sched_getaffinity(0),
                        "profile requires actual allowed CPU identities 2 and 3")
        root = Path(tempfile.mkdtemp(prefix="hepta-laya-owner-control-"))
        source = root / "source"
        source.mkdir()
        owner_raw = OWNER.read_bytes()
        (source / "owned_process.py").write_bytes(owner_raw)
        child_raw = ("MODE = " + repr(mode) + "\n" + PUBLIC_CHILD).encode()
        (source / "run.py").write_bytes(child_raw)
        protocol = {
            "status": "FROZEN_FOR_ONE_CPU_STUDY",
            "resource_profile": LAYA_PROFILE,
            "source_files": {
                "owned_process.py": pin(owner_raw), "run.py": pin(child_raw)},
            "limits": {
                "child_wall_seconds": .5 if mode == "timeout" else 5,
                "cleanup_wall_seconds": 1,
                "whole_cpu_seconds": 20,
                "whole_wall_seconds": 30},
        }
        protocol_pin = write_json(source / "PROTOCOL.json", protocol)
        inputs = root / "INPUTS.json"
        inputs.write_text("{}\n")
        output = root / "output"
        request = {
            "schema": "hepta-single-python-owned-request-v1",
            "source_root": str(source),
            "protocol_sha256": protocol_pin["sha256"],
            "inputs": str(inputs), "output": str(output),
        }
        request_pin = write_json(root / "REQUEST.json", request)
        command = [sys.executable, "-B", str(source / "owned_process.py"),
                   str(root / "REQUEST.json"), request_pin["sha256"]]
        child = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            stdout, stderr = child.communicate(timeout=20)
        except subprocess.TimeoutExpired as error:
            # This is a failed harness observation, not proof that the nested
            # science leader is gone. Keep only returned stream prefixes and
            # never inspect/remove the possibly changing output directory.
            for name, prefix in (("STDOUT", error.output), ("STDERR", error.stderr)):
                write_json(root / ("HARNESS_" + name + "_PREFIX.json"), {
                    "returned": prefix is not None,
                    "bytes": None if prefix is None else len(prefix),
                    "sha256": None if prefix is None else hashlib.sha256(prefix).hexdigest()})
                if prefix is not None:
                    (root / ("HARNESS_" + name + ".prefix")).write_bytes(prefix)
            fd = None
            try:
                fd = os.pidfd_open(child.pid, 0)
                signal.pidfd_send_signal(fd, signal.SIGKILL)
                child.communicate(timeout=3)
            except BaseException:
                pass
            finally:
                if fd is not None:
                    os.close(fd)
            self.fail("owner observation timed out; retained UNKNOWN at " + str(root))
        (root / "OWNER.stdout").write_bytes(stdout)
        (root / "OWNER.stderr").write_bytes(stderr)
        final = json.loads((output / "OWNED_FINAL.json").read_bytes())
        process = final["process"]
        # Only the actual owner acknowledgement makes the following traversal
        # safe in this cooperative public fixture.
        self.assertTrue(process["child_reaped"], str(root))
        self.assertTrue(process["all_children_absent_echild"], str(root))
        self.assertTrue(process["cleanup_certain"], str(root))
        self.assertTrue(process["scientific_cost_complete"], str(root))
        self.assertIsNone(final["wall_measurement_error"])
        self.assertIsNone(final["readback_error"])
        self.assertAlmostEqual(process["scientific_cpu_seconds"],
                               sum(x["cpu_seconds"] for x in process["waited"]), places=12)
        self.assertAlmostEqual(final["whole_cpu_seconds"],
                               final["owner_cpu_cumulative_seconds"] +
                               process["scientific_cpu_seconds"], places=12)
        self.assertGreater(final["whole_cpu_seconds"], 0)
        self.assertGreater(final["whole_wall_seconds"], 0)
        self.assertLessEqual(final["whole_cpu_seconds"], 20)
        self.assertLessEqual(final["whole_wall_seconds"], 30)
        self.assertEqual(final["resource_profile"], LAYA_PROFILE)
        self.assertEqual(final["archive_member_cap"], 256)
        self.assertFalse(final["automatic_retry"])
        actual = json.loads((output / "science" / "RESULT.private.json").read_bytes())
        self.assertEqual(actual["cpu"], [7000, 7005])
        self.assertEqual(actual["address_space"], [16 << 30, 16 << 30])
        self.assertEqual(actual["file_size"], [64 << 20, 64 << 20])
        self.assertEqual(actual["affinity"], [2, 3])
        self.assertEqual(actual["pools"], {
            "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "2",
            "MKL_NUM_THREADS": "2", "NUMEXPR_NUM_THREADS": "1"})
        raw = (output / "RESULTS.zip").read_bytes()
        self.assertEqual(pin(raw), {k: final["archive"][k] for k in ("bytes", "sha256")})
        self.assertLessEqual(len(raw), 64 << 20)
        with zipfile.ZipFile(output / "RESULTS.zip") as archive:
            self.assertIsNone(archive.testzip())
            members = json.loads(archive.read("ARTIFACT_MEMBERS.json"))
            self.assertEqual(set(archive.namelist()), set(members) | {"ARTIFACT_MEMBERS.json"})
            for name, expected in members.items():
                self.assertEqual(pin(archive.read(name)), expected)
        self.assertIn(("PUBLIC_SCIENCE_PREFIX_" + mode).encode(),
                      (output / "STDOUT.log").read_bytes())
        print(json.dumps({
            "control": mode, "owner_exit_code": child.returncode,
            "terminal": final["terminal"],
            "whole_cpu_seconds": final["whole_cpu_seconds"],
            "whole_wall_seconds": final["whole_wall_seconds"],
            "waited_rows": len(process["waited"]),
            "archive": final["archive"],
            "original_checkpoint_reads": 0, "model_forwards": 0}, sort_keys=True), flush=True)
        return root, output, final, child.returncode

    def test_normal_complete_cost_and_large_artifact(self):
        root, output, final, code = self.run_control("normal")
        self.assertEqual(code, 0)
        self.assertEqual(final["terminal"], "SUCCEEDED")
        self.assertFalse(final["process"]["unexpected_descendants"])
        self.assertFalse(final["process"]["timed_out"])
        self.assertEqual(len(final["process"]["waited"]), 1)
        self.assertEqual((output / "science" / "public_zeros.bin").stat().st_size, 33 << 20)
        shutil.rmtree(root)

    def test_timeout_preserves_prefix_and_cannot_accept_inner_complete(self):
        root, _, final, code = self.run_control("timeout")
        self.assertEqual(code, 1)
        self.assertEqual(final["terminal"], "FAILED")
        self.assertTrue(final["scientific_complete"])
        self.assertTrue(final["process"]["timed_out"])
        self.assertEqual(final["process"]["child_signal"], signal.SIGKILL)
        self.assertEqual(len(final["process"]["waited"]), 1)
        shutil.rmtree(root)

    def test_short_orphan_is_waited_charged_and_rejected(self):
        root, output, final, code = self.run_control("orphan")
        self.assertEqual(code, 1)
        self.assertEqual(final["terminal"], "FAILED")
        self.assertTrue(final["scientific_complete"])
        self.assertEqual(final["process"]["child_exit_code"], 0)
        self.assertTrue(final["process"]["unexpected_descendants"])
        self.assertEqual(len(final["process"]["waited"]), 2)
        self.assertEqual(sum(bool(x["leader"]) for x in final["process"]["waited"]), 1)
        self.assertIn(b"PUBLIC_ORPHAN_FINISHED", (output / "STDOUT.log").read_bytes())
        shutil.rmtree(root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
