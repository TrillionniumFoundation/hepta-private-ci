"""Package published, unchanged qualification sources for a bounded Colab job.

This builder never imports either scientific runner or generates its inputs.
The numerical runner receives real Git commit/tree/blob objects, so its own
git-show source check remains effective inside the isolated cloud checkout.
"""

import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import zlib


ROOT = Path(__file__).resolve().parents[3]
PREFIX = "research/hcsn_boundary_only_20261219/"
COMMON = [PREFIX + "qvi_boundary_layer.py",
          "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/two_regime.py",
          "research/hcsn_audit_20261219/stationary_reset_qvi/two_regime_v1/stationary_reset_qvi.py"]
SPECS = {
    "numerics": {"directory": "qvi_numerics_v2", "names": ["enclosed_boundary.py", "qualification_oracle.py", "run_qualification.py", "QUALIFICATION_PROTOCOL.json"],
                 "extra": [], "seconds": 600, "summary": "raw/SUMMARY.json", "passed": "overall_passed"},
    "meanfield": {"directory": "qvi_meanfield_v1", "names": ["meanfield.py", "develop.py", "QUALIFICATION_PROTOCOL.json", "run_qualification.py"],
                  "extra": COMMON, "seconds": 2400, "summary": "summary.json", "passed": "passed"},
    "slope": {"directory": "qvi_numerics_v3", "names": ["boundary_and_slope.py", "run_qualification.py", "QUALIFICATION_PROTOCOL.json"],
              "extra": [PREFIX + "qvi_numerics_v2/" + name for name in
                        ("enclosed_boundary.py", "qualification_oracle.py", "run_qualification.py")],
              "seconds": 600, "summary": "raw/SUMMARY.json", "passed": "overall_passed"},
    "meanfield_replay": {"directory": "qvi_meanfield_v2", "names": ["meanfield.py", "nonlinear.py", "develop.py", "run_qualification.py", "QUALIFICATION_PROTOCOL.json"],
                         "extra": COMMON + [PREFIX + "qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json"],
                         "runner": "develop.py", "seconds": 2400,
                         "summary": "development_summary.json", "passed": "passed"},
    "meanfield_new": {"directory": "qvi_meanfield_v2", "names": ["meanfield.py", "nonlinear.py", "develop.py", "run_qualification.py", "QUALIFICATION_PROTOCOL.json"],
                      "extra": COMMON + [PREFIX + "qvi_meanfield_v1/QUALIFICATION_PROTOCOL.json"],
                      "seconds": 2400, "summary": "summary.json", "passed": "passed"},
}


BOOTSTRAP = r'''
import base64, hashlib, json, os, pathlib, platform, signal, subprocess, sys, tarfile, time, traceback, zlib

started = time.perf_counter()
payload = json.loads(zlib.decompress(base64.b64decode(PAYLOAD)))
kind, commit = payload["kind"], payload["source_commit"]
base = pathlib.Path.cwd()
checkout = base / "validation_checkout"
record = base / (kind + "_qualification_record")
checkout.mkdir(exist_ok=False)
record.mkdir(exist_ok=False)
child = None

def stop_child():
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=5)

def interrupted(signum, frame):
    stop_child()
    raise InterruptedError("Qualification controller received signal " + str(signum))

signal.signal(signal.SIGTERM, interrupted)
signal.signal(signal.SIGINT, interrupted)
receipt = {"schema": "hcsn.colab-qualification-controller.v2", "kind": kind,
           "source_commit": commit, "execution_route": "google_colab_via_hepta_runtime",
           "provider_receipt_required_separately": True, "timeout_seconds": payload["seconds"],
           "python": sys.version, "platform": platform.platform(), "cpu_count": os.cpu_count(),
           "science_exit_code": None, "scientific_pass": False}
try:
    files = {}
    for relative, encoded in payload["sources"].items():
        pieces = pathlib.PurePosixPath(relative)
        if pieces.is_absolute() or ".." in pieces.parts:
            raise ValueError("Invalid source path")
        data = base64.b64decode(encoded, validate=True)
        digest = hashlib.sha256(data).hexdigest()
        if digest != payload["files"][relative]:
            raise ValueError("Source digest mismatch")
        destination = checkout / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        files[relative] = digest
    capsule = base64.b64decode(payload["git_object_pack"], validate=True)
    if hashlib.sha256(capsule).hexdigest() != payload["git_pack_sha256"]:
        raise ValueError("Git object pack changed")
    (record / "source_objects.pack").write_bytes(capsule)
    subprocess.run(["git", "init", "-q", str(checkout)], check=True, capture_output=True)
    subprocess.run(["git", "index-pack", "--stdin"], cwd=checkout, input=capsule, check=True, capture_output=True)
    for relative in files:
        actual = subprocess.run(["git", "show", commit + ":" + relative], cwd=checkout, check=True, capture_output=True).stdout
        if actual != (checkout / relative).read_bytes():
            raise ValueError("Published Git source mismatch: " + relative)
    manifest = {"source_commit": commit, "files": files}
    manifest_path = record / "published_source_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    (record / "capsule_identity.json").write_text(json.dumps({"sha256": payload["git_pack_sha256"],
        "objects": payload["git_objects"], "scope": "Exact commit and required ancestor trees/source blobs; partial object capsule, not full repository history"}, indent=2) + "\n")
    runner = checkout / payload["runner"]
    output = record / "output"
    arguments = [sys.executable, str(runner), "--output", str(output)]
    if kind in ("numerics", "slope"):
        arguments += ["--published-commit", commit]
    elif kind != "meanfield_replay":
        arguments += ["--source-manifest", str(manifest_path)]
    environment = os.environ.copy()
    for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        environment[name] = "1"
    receipt["source_setup_seconds"] = time.perf_counter() - started
    before = time.perf_counter()
    with (record / "stdout.txt").open("xb") as stdout, (record / "stderr.txt").open("xb") as stderr:
        child = subprocess.Popen(arguments, cwd=checkout, stdout=stdout, stderr=stderr,
                                 env=environment, start_new_session=True)
        try:
            child.wait(timeout=payload["seconds"])
        except subprocess.TimeoutExpired:
            receipt["timed_out"] = True
            stop_child()
        receipt["science_exit_code"] = child.returncode
    receipt["science_subprocess_seconds"] = time.perf_counter() - before
    summary_path = output / payload["summary"]
    if summary_path.is_file():
        summary = json.loads(summary_path.read_text())
        receipt["scientific_pass"] = summary.get(payload["passed"]) is True and child.returncode == 0
        receipt["summary_sha256"] = hashlib.sha256(summary_path.read_bytes()).hexdigest()
    receipt["sources_unchanged"] = all(hashlib.sha256((checkout / p).read_bytes()).hexdigest() == h for p, h in files.items())
    receipt["scientific_pass"] = receipt["scientific_pass"] and receipt["sources_unchanged"]
except BaseException as error:
    stop_child()
    receipt["controller_error"] = {"type": type(error).__name__, "message": str(error)}
    (record / "controller_failure.txt").write_text(traceback.format_exc())
finally:
    receipt["wall_before_archive_seconds"] = time.perf_counter() - started
    (record / "controller_receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
    inventory = [{"path": str(p.relative_to(record)), "bytes": p.stat().st_size,
                  "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted(record.rglob("*")) if p.is_file()]
    (record / "FILES.json").write_text(json.dumps(inventory, indent=2) + "\n")
    archive = base / (kind + "_qualification_v2.tar.gz")
    with tarfile.open(archive, "w:gz") as stream:
        for path in sorted(record.rglob("*")):
            if path.is_file():
                stream.add(path, arcname=str(path.relative_to(record)), recursive=False)
    receipt["archive_bytes"] = archive.stat().st_size
    receipt["archive_sha256"] = hashlib.sha256(archive.read_bytes()).hexdigest()
    receipt["bootstrap_wall_seconds"] = time.perf_counter() - started
    (base / (kind + "_cloud_receipt_v2.json")).write_text(json.dumps(receipt, indent=2) + "\n")
    print(json.dumps(receipt), flush=True)
raise SystemExit(0 if receipt["scientific_pass"] else 1)
'''


def git(*arguments, input_data=None):
    return subprocess.run(["git", *arguments], cwd=ROOT, input=input_data,
                          capture_output=True, check=True, timeout=30).stdout


def build(kind, commit, destination):
    specification = SPECS[kind]
    paths = [PREFIX + specification["directory"] + "/" + n for n in specification["names"]] + specification["extra"]
    sources, identities = {}, {}
    objects = {commit, git("rev-parse", commit + "^{tree}").decode().strip()}
    for path in paths:
        data = (ROOT / path).read_bytes()
        if git("show", commit + ":" + path) != data:
            raise RuntimeError("Source differs from published commit: " + path)
        sources[path] = base64.b64encode(data).decode()
        identities[path] = hashlib.sha256(data).hexdigest()
        components = path.split("/")
        for stop in range(1, len(components) + 1):
            objects.add(git("rev-parse", commit + ":" + "/".join(components[:stop])).decode().strip())
    packed = git("pack-objects", "--stdout", input_data=("\n".join(sorted(objects)) + "\n").encode())
    payload = {"kind": kind, "source_commit": commit, "sources": sources, "files": identities,
               "git_object_pack": base64.b64encode(packed).decode(), "git_pack_sha256": hashlib.sha256(packed).hexdigest(),
               "git_objects": sorted(objects), "runner": PREFIX + specification["directory"] + "/" + specification.get("runner", "run_qualification.py"),
               **{key: specification[key] for key in ("seconds", "summary", "passed")}}
    encoded = base64.b64encode(zlib.compress(json.dumps(payload).encode(), level=9)).decode()
    script = ("# Published source capsule; no qualification input generation on the builder.\nPAYLOAD = " + repr(encoded) + "\n" + BOOTSTRAP).encode()
    destination.mkdir(parents=True, exist_ok=False)
    (destination / (kind + "_colab_v2.py")).write_bytes(script)
    identity = {"kind": kind, "source_commit": commit, "files": identities,
                "git_pack_sha256": payload["git_pack_sha256"], "code_sha256": hashlib.sha256(script).hexdigest(),
                "code_bytes": len(script), "science_timeout_seconds": specification["seconds"],
                "qualifications_executed_by_builder": 0}
    (destination / "identity.json").write_text(json.dumps(identity, indent=2) + "\n")
    return identity


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--kind", choices=tuple(SPECS), required=True)
    parser.add_argument("--published-commit", required=True)
    parser.add_argument("--output", type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(build(arguments.kind, arguments.published_commit, arguments.output), indent=2))


if __name__ == "__main__":
    main()
