"""Build a transparent source-only R15 payload without importing scientific code."""
import argparse
import ast
import hashlib
import json
from pathlib import Path
import time

PINNED = {
    "qualify_clock_shape.py": "127e28cbb0f3e33309d5bf108d197528c0f785ea0a85e7429af917827f7d1072",
    "clock_shape.py": "dbd2d987233b3b87a949e6f6e77e614ad4c17a25ad6f99b3c1a30f4f8eb53b98",
    "error_kernels.py": "9f26cb3e4ecf446ec659d0c9f395745f29f3733dc883d1c1cd7afa6591d4eed8",
}
NAMES = tuple(PINNED) + ("run_source_only.py",)
WORK_NAME = "hcsn_clock_shape_r15_37790bba_v1"

BOOTSTRAP = r'''# Transparent source-only payload. No network, package installation or external data.
import os
import resource
import signal
import time
BOOT_STARTED = time.monotonic()
signal.signal(signal.SIGALRM, signal.SIG_DFL)
signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
signal.setitimer(signal.ITIMER_REAL, 70)
resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
resource.setrlimit(resource.RLIMIT_CPU, (65, 68))
resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
import hashlib
import json
from pathlib import Path
import runpy
import sys
SOURCES = SOURCES_LITERAL
MANIFEST_TEXT = MANIFEST_LITERAL
MANIFEST_SHA = MANIFEST_SHA_LITERAL
if hashlib.sha256(MANIFEST_TEXT.encode()).hexdigest() != MANIFEST_SHA:
    raise ValueError("Source-only manifest identity")
manifest = json.loads(MANIFEST_TEXT)
if set(SOURCES) != set(manifest["sources"]):
    raise ValueError("Exact transparent source membership")
root = Path.cwd()
allowed = (Path("/content"), Path("/kaggle/working"),
           Path.home() / "work/hcsn-audit-3c210f35677b")
if root != root.resolve() or not any(root == p or p in root.parents for p in allowed):
    raise ValueError("Provider source-only work root is not in the frozen domain")
for bad in ("/tmp", "/dev/shm", "/run", "/proc", "/sys"):
    if root == Path(bad) or Path(bad) in root.parents:
        raise ValueError("Rejected temporary or pseudo work root")
matches = []
for line in Path("/proc/self/mountinfo").read_text().splitlines():
    before, after = line.split(" - ", 1)
    mount = Path(before.split()[4].replace("\\040", " ").replace("\\134", "\\"))
    if root == mount or mount in root.parents:
        matches.append((len(str(mount)), after.split()[0]))
if not matches or max(matches)[1] in ("tmpfs", "ramfs", "proc", "sysfs", "devtmpfs"):
    raise ValueError("Disk-backed source-only root required")
archive = root / "CLOCK_SHAPE_R15_RESULTS.zip"
if archive.exists() or archive.is_symlink():
    raise ValueError("Fixed output archive name is already occupied")
work = root / "hcsn_clock_shape_r15_37790bba_v1"
work.mkdir(exist_ok=False)
source = work / "source"
source.mkdir()
for name, text in sorted(SOURCES.items()):
    if "/" in name or name in (".", ".."):
        raise ValueError("Flat source member")
    raw = text.encode()
    expected = manifest["sources"][name]
    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError("Scientific/outer source identity: " + name)
    path = source / name
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    if path.read_bytes() != raw:
        raise IOError("Source readback")
with (source / "EXECUTION_MANIFEST.json").open("xb") as handle:
    handle.write(MANIFEST_TEXT.encode())
    handle.flush()
    os.fsync(handle.fileno())
sys.dont_write_bytecode = True
outer = source / "run_source_only.py"
sys.argv = [str(outer), "--work", str(work), "--manifest-sha256", MANIFEST_SHA,
            "--bootstrap-start", repr(BOOT_STARTED)]
runpy.run_path(str(outer), run_name="__main__")
'''

def build(root, output, expected_outer_sha):
    started = time.monotonic()
    sources = {}
    identities = {}
    for name in NAMES:
        path = root / name
        if path.is_symlink() or not path.is_file():
            raise ValueError("Regular source file")
        raw = path.read_bytes()
        expected = PINNED.get(name, expected_outer_sha)
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError("Frozen source differs: " + name)
        text = raw.decode("utf-8")
        ast.parse(text)
        sources[name] = text
        identities[name] = {"bytes": len(raw), "sha256": expected}
    if sum(row["bytes"] for row in identities.values()) > 96 << 10:
        raise ValueError("Fixed source-only byte budget")
    manifest = {
        "schema": "hepta.hcsn.r15.source-only-manifest.v1",
        "scientific_source_commit": "37790bbac788bcc52818ddb2e709b445831faaac",
        "qualifier_sha256": PINNED["qualify_clock_shape.py"],
        "sources": identities,
        "source_encoding": "plain UTF-8 Python strings; no compression or binary inputs",
        "scientific_calls_during_build": 0,
        "roots": {"allowed": ["/content", "/kaggle/working", "Path.home()/work/hcsn-audit-3c210f35677b"],
                  "work_child": WORK_NAME, "source_child": "source",
                  "program_output": "outputs/hcsn-clock-shape-r15-20261231-v1"},
        "resources": {"science_seconds": 20, "program_seconds": 60,
                      "outer_alarm_seconds": 70, "provider_profile_wall_seconds": 600,
                      "parent_AS_bytes": 128 << 20, "worker_AS_bytes": 128 << 20,
                      "same_single_cpu": True, "outer_workers": 1,
                      "source_bytes_limit": 96 << 10, "archive_bytes_limit": 8 << 20},
        "logical_request": "hcsn-clock-shape-r15-20261231-v1",
        "artifact": "CLOCK_SHAPE_R15_RESULTS.zip",
    }
    manifest_text = json.dumps(manifest, sort_keys=True, indent=2) + "\n"
    manifest_sha = hashlib.sha256(manifest_text.encode()).hexdigest()
    payload = BOOTSTRAP.replace("SOURCES_LITERAL", repr(sources))
    payload = payload.replace("MANIFEST_LITERAL", repr(manifest_text))
    payload = payload.replace("MANIFEST_SHA_LITERAL", repr(manifest_sha))
    ast.parse(payload)
    if len(payload.encode()) > 128 << 10 or time.monotonic() - started > 10:
        raise ValueError("Fixed source payload construction budget")
    with output.open("x") as handle:
        handle.write(payload)
    if output.read_text() != payload:
        raise IOError("Payload readback")
    manifest_output = output.with_name(output.name + ".manifest.json")
    with manifest_output.open("x") as handle:
        handle.write(manifest_text)
    receipt = {"schema": "hepta.hcsn.r15.source-only-build.v1", "scientific_calls": 0,
               "payload_bytes": len(payload.encode()), "payload_sha256": hashlib.sha256(payload.encode()).hexdigest(),
               "manifest_bytes": len(manifest_text.encode()), "manifest_sha256": manifest_sha,
               "sources": identities, "elapsed_seconds": time.monotonic() - started}
    with output.with_name(output.name + ".receipt.json").open("x") as handle:
        json.dump(receipt, handle, sort_keys=True, indent=2)
        handle.write("\n")
    print(json.dumps(receipt, sort_keys=True))
    return receipt

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--outer-sha256", required=True)
    args = parser.parse_args()
    build(args.root, args.output, args.outer_sha256)
