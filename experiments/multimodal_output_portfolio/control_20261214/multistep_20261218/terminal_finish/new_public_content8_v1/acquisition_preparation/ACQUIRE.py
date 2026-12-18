"""Acquire exactly eight frozen public images; no neural forward or model loading."""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

OLD = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1")
DEST = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-public8-cba1d351-20261218-v1")
VERSIONS = {"Pillow": "13.0.0", "einops": "0.8.2", "numpy": "2.4.6",
            "torch": "2.14.1+cpu", "torchvision": "0.29.2+cpu"}
PINNED = {
    "quality_contract.py": "6b9c18660259272c0e3827f477b4c436e47bb923248ffdb75cafd00edae1a785",
    "quality_components.py": "a85ca94710ac7809f709fbb79d19d3d39348fc35b3e2da503a8ca362f30f2f72",
}
start = time.monotonic()

def sha(data):
    return hashlib.sha256(data).hexdigest()

def git_blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()

def stop(signum, frame):
    raise TimeoutError("Frozen acquisition/validation deadline")

class RejectRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None

code = sys.orig_argv[sys.orig_argv.index("-c") + 1].encode()
manifest_raw = sys.stdin.buffer.read(65537)
if len(sys.argv) != 3 or len(manifest_raw) > 65536:
    raise ValueError("Exact source and manifest Git blobs required")
if git_blob(code) != sys.argv[1] or git_blob(manifest_raw) != sys.argv[2]:
    raise ValueError("Frozen invocation binding mismatch")
manifest = json.loads(manifest_raw)
if (manifest["schema"] != "muni-new-public-content8-candidate-v1"
        or len(manifest["images"]) != 8 or Path(sys.prefix).resolve() != (OLD / "venv").resolve()
        or platform.python_version() != "3.12.3"):
    raise ValueError("Exact task, image count and environment required")
versions = {name: importlib.metadata.version(name) for name in VERSIONS}
if versions != VERSIONS:
    raise ValueError("Original CPU preprocessing packages changed")
for name, expected in PINNED.items():
    if sha((OLD / "sources" / name).read_bytes()) != expected:
        raise ValueError("Frozen preprocessing source changed: " + name)
old_raw = Path(manifest["original_metadata_path"]).read_bytes()
if sha(old_raw) != manifest["original_metadata_sha256"]:
    raise ValueError("Original image metadata changed")
old_rows = json.loads(old_raw)
old_rgb = {r["decoded_rgb_sha256"] for r in old_rows}
old_preprocessed = {r["preprocessed_sha256"] for r in old_rows}
caps = manifest["caps"]
if caps != {"network_seconds": 120, "outer_seconds": 150, "per_image_bytes": 8388608,
            "total_image_bytes": 33554432, "max_pixels": 8000000}:
    raise ValueError("Frozen caps differ")
if any(r["name"] != Path(r["name"]).name for r in manifest["images"]):
    raise ValueError("Flat image filenames required")
if len({r["name"] for r in manifest["images"]}) != 8:
    raise ValueError("Unique names required")
cgroup_text = Path("/proc/self/cgroup").read_text()
cgroup_path = next(line.split(":", 2)[2] for line in cgroup_text.splitlines() if line.startswith("0::"))
cgroup_dir = Path("/sys/fs/cgroup") / cgroup_path.lstrip("/")
runtime = {"cgroup": cgroup_text, "memory_max_bytes": int((cgroup_dir / "memory.max").read_text()),
           "cpu_max": (cgroup_dir / "cpu.max").read_text().split(),
           "nice": os.getpriority(os.PRIO_PROCESS, 0),
           "isolated": sys.flags.isolated, "bytecode_writes_disabled": sys.dont_write_bytecode}
if (runtime["memory_max_bytes"] != 1073741824 or runtime["cpu_max"] != ["100000", "100000"]
        or runtime["nice"] != 15 or runtime["isolated"] != 1 or not runtime["bytecode_writes_disabled"]):
    raise ValueError("Exact bounded preprocessing execution profile required")
DEST.mkdir(exist_ok=False)
(DEST / "images").mkdir()
(DEST / "MANIFEST.frozen.json").write_bytes(manifest_raw)
(DEST / "ACQUIRE.executed.py").write_bytes(code)
report = {"schema": "muni-public8-acquisition-v1", "complete": False,
          "source_git_blob": sys.argv[1], "manifest_git_blob": sys.argv[2],
          "manifest_sha256": sha(manifest_raw), "destination": str(DEST), "runtime": runtime,
          "old_root_read_only": str(OLD), "package_versions": versions,
          "neural_forward_calls": 0, "model_weights_loaded": False,
          "credential_access": False, "license_acceptance": False,
          "automatic_retry": False, "request_count": 0, "downloaded_bytes": 0,
          "rows": [{"name": r["name"], "state": "not_started"} for r in manifest["images"]],
          "errors": []}

def publish():
    report["elapsed_seconds"] = time.monotonic() - start
    (DEST / "ACQUISITION.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")

signal.signal(signal.SIGALRM, stop)
try:
    publish()
    opener = urllib.request.build_opener(RejectRedirect())
    signal.setitimer(signal.ITIMER_REAL, caps["network_seconds"])
    for item, row in zip(manifest["images"], report["rows"], strict=True):
        url = urllib.parse.urlsplit(item["url"])
        if (url.scheme != "https" or url.hostname != "gitlab.com" or url.username
                or url.password or url.query or url.fragment
                or not url.path.startswith("/scikit-image/data/-/raw/")):
            raise ValueError("Frozen public source URL required")
        row.update(state="requesting", url=item["url"], expected_sha256=item["sha256"])
        report["request_count"] += 1
        publish()
        request = urllib.request.Request(item["url"], headers={"User-Agent": "hepta-public-image-acquisition/1"})
        with opener.open(request, timeout=20) as response:
            if response.status != 200 or response.geturl() != item["url"]:
                raise ValueError("Unchanged public 200 response required")
            declared = response.headers.get("Content-Length")
            row["declared_bytes"] = int(declared) if declared and declared.isdigit() else None
            if row["declared_bytes"] is not None and row["declared_bytes"] >= caps["per_image_bytes"]:
                raise ValueError("Per-image cap reached")
            digest, received = hashlib.sha256(), 0
            path = DEST / "images" / item["name"]
            with path.open("xb") as stream:
                while True:
                    allowance = min(caps["per_image_bytes"] - received,
                                    caps["total_image_bytes"] - report["downloaded_bytes"])
                    if allowance <= 0:
                        raise ValueError("Frozen byte cap reached")
                    chunk = response.read(min(65536, allowance))
                    if not chunk:
                        break
                    stream.write(chunk)
                    digest.update(chunk)
                    received += len(chunk)
                    report["downloaded_bytes"] += len(chunk)
                    row["received_bytes"] = received
                    row["received_sha256_prefix"] = digest.hexdigest()
                stream.flush()
                os.fsync(stream.fileno())
            row.update(bytes=received, sha256=digest.hexdigest(), state="downloaded")
            if row["sha256"] != item["sha256"]:
                raise ValueError("Frozen image hash differs: " + item["name"])
            if row["declared_bytes"] is not None and row["declared_bytes"] != received:
                raise ValueError("HTTP content-length differs")
        row["state"] = "raw_sha_verified"
        publish()
    signal.setitimer(signal.ITIMER_REAL, 0)
    remaining = 140 - (time.monotonic() - start)
    if remaining <= 0:
        raise TimeoutError("Validation reserve exhausted")
    signal.setitimer(signal.ITIMER_REAL, remaining)
    import warnings
    from PIL import Image
    import torch
    sys.path.insert(0, str(OLD / "sources"))
    import quality_components as Q
    Image.MAX_IMAGE_PIXELS = caps["max_pixels"]
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    transform, transform_ast_sha = Q.official_preprocess(OLD / "sources/upstream")
    seen_rgb, seen_preprocessed = set(old_rgb), set(old_preprocessed)
    for item, row in zip(manifest["images"], report["rows"], strict=True):
        path = DEST / "images" / item["name"]
        with Image.open(path) as original:
            if original.format not in {"PNG", "JPEG"} or getattr(original, "n_frames", 1) != 1:
                raise ValueError("Single PNG/JPEG frame required")
            if [original.height, original.width] != item["expected_height_width"]:
                raise ValueError("Frozen image geometry differs")
            if original.width * original.height > caps["max_pixels"]:
                raise ValueError("Frozen pixel cap exceeded")
            rgb = original.convert("RGB")
            rgb_sha = sha(rgb.tobytes())
            tensor = transform(rgb)
        if tuple(tensor.shape) != (3, 224, 224) or tensor.dtype != torch.float32 or not torch.isfinite(tensor).all():
            raise ValueError("Original preprocessing contract differs")
        prep_sha = Q.tensor_sha(tensor)
        if rgb_sha in seen_rgb or prep_sha in seen_preprocessed:
            raise ValueError("Duplicate old/new RGB or official preprocessed content")
        seen_rgb.add(rgb_sha)
        seen_preprocessed.add(prep_sha)
        row.update(state="validated", decoded_rgb_sha256=rgb_sha,
                   preprocessed_sha256=prep_sha, preprocessed_shape=list(tensor.shape))
    report.update(complete=True, official_preprocess_ast_sha256=transform_ast_sha,
                  new_rgb_unique=8, new_preprocessed_unique=8, old_content_byte_collisions=0)
except Exception as exc:
    report["errors"].append({"type": type(exc).__name__, "message": str(exc)})
finally:
    signal.setitimer(signal.ITIMER_REAL, 0)
    publish()
    print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
sys.exit(0 if report["complete"] else 4)
