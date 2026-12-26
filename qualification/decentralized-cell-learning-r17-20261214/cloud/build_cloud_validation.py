"""Build a deterministic offline Kaggle/Colab task from frozen circuit artifacts."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zlib


TEMPLATE = '''import base64, hashlib, json, os, pathlib, platform, resource, subprocess, sys, tempfile, time, zlib
started = time.perf_counter()
cpu = time.process_time()
child = resource.getrusage(resource.RUSAGE_CHILDREN)
out = pathlib.Path.cwd()
bundle = json.loads(zlib.decompress(base64.b64decode(PAYLOAD)))
observed = []
ok = True
with tempfile.TemporaryDirectory(prefix="hepta-r17-circuit-") as directory:
    root = pathlib.Path(directory)
    for name, record in bundle.items():
        path = pathlib.PurePosixPath(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("unsafe bundle path")
        raw = base64.b64decode(record["data"], validate=True)
        if hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError("bundle content mismatch")
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    manifest = json.loads((root / "MANIFEST.json").read_text())
    for name, record in manifest["files"].items():
        raw = (root / name).read_bytes()
        if len(raw) != record["bytes"] or hashlib.sha256(raw).hexdigest() != record["sha256"]:
            raise ValueError("frozen manifest mismatch: " + name)
    for script, artifact, expected in (("verify.py", "cloud_verified.json", "verification.json"),
                                        ("audit.py", "cloud_audited.json", "audit_results.json")):
        tick = time.perf_counter()
        process = subprocess.run([sys.executable, "-B", script, "--panel", "inputs/panel.json",
                                  "--output", str(out / artifact)], cwd=root, capture_output=True,
                                  text=True, timeout=540)
        path = out / artifact
        if not path.exists():
            path.write_text(json.dumps({"failed": True, "exit_code": process.returncode}))
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        matches = digest == manifest["files"][expected]["sha256"]
        observed.append(dict(script=script, exit_code=process.returncode,
                             wall_seconds=time.perf_counter()-tick, artifact=artifact,
                             sha256=digest, expected_sha256=manifest["files"][expected]["sha256"],
                             byte_identical=matches, stdout=process.stdout, stderr=process.stderr))
        ok = ok and process.returncode == 0 and matches
child_after = resource.getrusage(resource.RUSAGE_CHILDREN)
report = dict(schema="hepta.r17.cloud-circuit-validation.v1", passed=ok, stages=observed,
              python=sys.version, platform=platform.platform(), cpu_count=os.cpu_count(),
              requested_device="cpu", new_training_samples=0,
              wall_seconds=time.perf_counter()-started,
              self_cpu_seconds=time.process_time()-cpu,
              child_cpu_seconds=(child_after.ru_utime+child_after.ru_stime-child.ru_utime-child.ru_stime),
              observed_execution_file_sha256=(hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest()
                  if "__file__" in globals() and pathlib.Path(__file__).is_file() else None),
              manifest_sha256=bundle["MANIFEST.json"]["sha256"])
(out / "cloud_execution.json").write_text(json.dumps(report, indent=2, sort_keys=True)+"\\n")
print(json.dumps(report))
if not ok:
    raise SystemExit(1)
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--circuit", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.circuit / "MANIFEST.json").read_bytes())
    names = sorted(list(manifest["files"]) + ["MANIFEST.json", "inputs/panel.json"])
    bundle = {}
    for name in names:
        raw = (args.circuit / name).read_bytes()
        bundle[name] = dict(sha256=hashlib.sha256(raw).hexdigest(),
                            data=base64.b64encode(raw).decode())
    payload = base64.b64encode(zlib.compress(json.dumps(bundle, sort_keys=True).encode(), 9)).decode()
    task = "PAYLOAD = " + repr(payload) + "\n" + TEMPLATE
    compile(task, "r17_circuit_cloud_task.py", "exec")
    with args.output.open("x") as stream:
        stream.write(task)
    print(json.dumps(dict(source=str(args.output), bytes=len(task.encode()),
                          sha256=hashlib.sha256(task.encode()).hexdigest(), files=len(names))))


if __name__ == "__main__":
    main()
