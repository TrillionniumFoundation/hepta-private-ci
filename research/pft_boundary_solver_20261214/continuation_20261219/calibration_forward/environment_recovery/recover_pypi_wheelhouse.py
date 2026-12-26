"""Recover the observed CPU dependencies with verified official PyPI wheels."""

import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import urllib.parse
import urllib.request

from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import parse_wheel_filename


ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/pft-ce-ray-53fa14228509-20261219")
OUT = ROOT / "cpu_environment_recovery_v3"
VENV = ROOT / "forward_venv"
TORCH = ROOT / "wheel_recovery_v1/torch-2.13.0+cpu-cp312-cp312-manylinux_2_28_x86_64.whl"
TORCH_SHA = "4ca4a9394b0c771238a4f73590fdbbc4debad85ed0fa63d026ae1b085da7d6e2"
# These versions were actually selected by pip in the preserved failed v2 log.
VERSIONS = {
    "numpy": "2.3.5", "transformers": "4.57.3", "safetensors": "0.7.0",
    "tokenizers": "0.22.2", "huggingface-hub": "0.36.0", "sympy": "1.14.0",
    "setuptools": "78.1.0", "filelock": "4.7.0", "typing-extensions": "4.16.0",
    "networkx": "3.7", "jinja2": "3.1.6", "fsspec": "2026.9.0", "packaging": "26.4",
    "pyyaml": "6.0.5", "regex": "2026.12.19", "requests": "2.34.2", "tqdm": "4.70.2",
    "hf-xet": "1.8.2", "mpmath": "1.3.0", "MarkupSafe": "3.0.4",
    "charset-normalizer": "3.5.3", "idna": "3.22", "urllib3": "2.8.1", "certifi": "2026.11.20",
}
TAG_RANK = {tag: i for i, tag in enumerate(sys_tags())}
CHUNK = 1024 * 1024


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def metadata(item, deadline):
    name, version = item
    url = f"https://pypi.org/pypi/{urllib.parse.quote(name)}/{urllib.parse.quote(version)}/json"
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("Wheelhouse deadline before metadata")
    with urllib.request.urlopen(url, timeout=min(20, remaining)) as response:
        raw = response.read(2 * 1024**2 + 1)
    if len(raw) > 2 * 1024**2:
        raise ValueError("Metadata response exceeds bound")
    record = json.loads(raw)
    if record["info"]["version"] != version:
        raise ValueError("Official release metadata version differs")
    candidates = []
    for candidate in record["urls"]:
        if candidate["packagetype"] != "bdist_wheel" or candidate.get("yanked"):
            continue
        _, _, _, tags = parse_wheel_filename(candidate["filename"])
        ranks = [TAG_RANK[tag] for tag in tags if tag in TAG_RANK]
        if ranks:
            candidates.append((min(ranks), candidate["filename"], candidate))
    if not candidates:
        raise ValueError("No compatible official binary wheel for " + name)
    chosen = min(candidates)[2]
    parsed = urllib.parse.urlparse(chosen["url"])
    if parsed.scheme != "https" or parsed.hostname != "files.pythonhosted.org":
        raise ValueError("Unexpected official wheel download origin")
    if not 0 < chosen["size"] <= 64 * 1024**2:
        raise ValueError("Wheel size exceeds operational bound")
    return {"package": name, "version": version, "filename": chosen["filename"],
            "url": chosen["url"], "bytes": chosen["size"], "sha256": chosen["digests"]["sha256"],
            "metadata_url": url, "metadata_sha256": hashlib.sha256(raw).hexdigest()}


def transfer_chunk(wheel, index, deadline):
    start, stop = index * CHUNK, min((index + 1) * CHUNK, wheel["bytes"])
    target = OUT / "parts" / (wheel["filename"] + f".{index:04d}.part")
    error = None
    for attempt in range(3):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Wheelhouse transfer deadline")
        try:
            request = urllib.request.Request(wheel["url"], headers={"Range": f"bytes={start}-{stop-1}"})
            with urllib.request.urlopen(request, timeout=min(20, remaining)) as response:
                if response.status == 206:
                    expected = f"bytes {start}-{stop-1}/{wheel['bytes']}"
                    if response.headers.get("Content-Range") != expected:
                        raise ValueError("Content-Range differs")
                elif response.status != 200 or start != 0 or stop != wheel["bytes"]:
                    raise ValueError("Server did not honor the requested byte range")
                raw = response.read(stop - start + 1)
            if len(raw) != stop - start:
                raise ValueError("Range body length differs")
            with target.open("xb") as stream:
                stream.write(raw)
            return {"wheel": wheel["filename"], "chunk": index, "bytes": len(raw),
                    "sha256": hashlib.sha256(raw).hexdigest(), "attempts": attempt + 1}
        except Exception as exc:
            error = exc
    raise RuntimeError(f"Chunk failed for {wheel['filename']} {index}: {error}")


def main():
    started = time.monotonic()
    previous = ROOT / "cpu_environment_recovery_v2/RESULT.json"
    previous_result = json.loads(previous.read_text())
    if previous_result["complete"] or previous_result["error"]["type"] != "TimeoutExpired":
        raise ValueError("Expected the preserved, terminal v2 pip timeout")
    before = sorted(p.name for p in (VENV / "lib/python3.12/site-packages").glob("*.dist-info"))
    if before != ["pip-25.1.1.dist-info"] or TORCH.is_symlink() or digest(TORCH) != TORCH_SHA:
        raise ValueError("The observed isolated environment or official Torch wheel changed")
    OUT.mkdir(exist_ok=False)
    (OUT / "parts").mkdir()
    (OUT / "wheelhouse").mkdir()
    result = {"schema": "pft.cpu-environment-recovery.v3", "complete": False,
              "previous_terminal_result_sha256": digest(previous), "packages_before": before,
              "pinned_versions": VERSIONS, "torch_sha256": TORCH_SHA,
              "max_concurrent_downloads": 8, "download_deadline_seconds": 360,
              "selection": "Compatible binary wheels from official release metadata; no source builds; final whole-wheel SHA required before offline installation."}
    write_new(OUT / "STARTED.json", result)
    try:
        deadline = time.monotonic() + 360
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            wheels = list(pool.map(lambda item: metadata(item, deadline), VERSIONS.items()))
        write_new(OUT / "WHEEL_MANIFEST.json", wheels)
        chunks = [(wheel, i) for wheel in wheels for i in range((wheel["bytes"] + CHUNK - 1) // CHUNK)]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futures = [pool.submit(transfer_chunk, wheel, i, deadline) for wheel, i in chunks]
            transfers = [future.result() for future in futures]
        write_new(OUT / "TRANSFER_RECEIPTS.json", transfers)
        for wheel in wheels:
            target = OUT / "wheelhouse" / wheel["filename"]
            with target.open("xb") as destination:
                for i in range((wheel["bytes"] + CHUNK - 1) // CHUNK):
                    destination.write((OUT / "parts" / (wheel["filename"] + f".{i:04d}.part")).read_bytes())
            actual = digest(target)
            if target.stat().st_size != wheel["bytes"] or actual != wheel["sha256"]:
                raise ValueError("Whole official wheel identity differs: " + wheel["filename"])
            wheel["actual_sha256"] = actual
        result["wheels"] = wheels
        result["verified_dependency_bytes"] = sum(wheel["bytes"] for wheel in wheels)
        result["download_wall_seconds"] = time.monotonic() - started
        command = [str(VENV / "bin/python"), "-m", "pip", "install", "--no-input", "--no-compile",
                   "--disable-pip-version-check", "--no-index", "--report", str(OUT / "PIP_REPORT.json"),
                   str(TORCH), *[str(OUT / "wheelhouse" / wheel["filename"]) for wheel in wheels]]
        result["install_command"] = command
        with (OUT / "PIP.stdout").open("xb") as stdout, (OUT / "PIP.stderr").open("xb") as stderr:
            installed = subprocess.run(command, stdout=stdout, stderr=stderr, timeout=180, check=False)
        result["pip_returncode"] = installed.returncode
        if installed.returncode:
            raise RuntimeError("Offline wheel installation failed")
        env = dict(os.environ, OMP_NUM_THREADS="4", MKL_NUM_THREADS="4", OPENBLAS_NUM_THREADS="4",
                   HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", PYTHONDONTWRITEBYTECODE="1")
        probe = "import json,importlib.metadata as m,torch,transformers,numpy,safetensors,tokenizers; from transformers import GPTNeoXForCausalLM; print(json.dumps({'torch':torch.__version__,'transformers':transformers.__version__,'numpy':numpy.__version__,'safetensors':safetensors.__version__,'tokenizers':tokenizers.__version__,'gpt_neox_imported':True,'cuda':torch.version.cuda,'hip':torch.version.hip,'torch_threads':torch.get_num_threads(),'distributions':sorted((d.metadata['Name'],d.version) for d in m.distributions())},sort_keys=True))"
        imported = subprocess.run([str(VENV / "bin/python"), "-B", "-c", probe], env=env,
                                  capture_output=True, text=True, timeout=120, check=False)
        result.update(probe_returncode=imported.returncode, probe_stderr=imported.stderr)
        if imported.returncode:
            result["probe_stdout"] = imported.stdout
            raise RuntimeError("Fresh model-runtime imports failed")
        result["runtime"] = json.loads(imported.stdout)
        if result["runtime"]["torch"] != "2.13.0+cpu" or result["runtime"]["transformers"] != "4.57.3":
            raise ValueError("Registered runtime differs")
        if result["runtime"]["cuda"] is not None or result["runtime"]["hip"] is not None:
            raise ValueError("Expected official CPU-only runtime")
        checked = subprocess.run([str(VENV / "bin/python"), "-m", "pip", "check"], capture_output=True,
                                 text=True, timeout=30, check=False)
        result["pip_check"] = {"returncode": checked.returncode, "stdout": checked.stdout, "stderr": checked.stderr}
        if checked.returncode:
            raise RuntimeError("Installed dependency check failed")
        result["pip_report_sha256"] = digest(OUT / "PIP_REPORT.json")
        result["complete"] = True
    except Exception as exc:
        result["error"] = {"type": type(exc).__name__, "message": str(exc)}
    result["wall_seconds"] = time.monotonic() - started
    write_new(OUT / "RESULT.json", result)
    if result["complete"]:
        write_new(ROOT / "CPU_ENVIRONMENT_QUALIFIED.json", result)
    print(json.dumps(result, sort_keys=True), flush=True)
    return 0 if result["complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
