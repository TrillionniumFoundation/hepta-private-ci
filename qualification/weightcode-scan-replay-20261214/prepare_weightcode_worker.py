"""Generate a small hash-bound worker; this generator does not run the science."""
from __future__ import annotations
import base64
import hashlib
import json
from pathlib import Path
import zlib


TEMPLATE = r'''"""Fixed WeightCode SCAN replay, private inputs under /tmp and only results in cwd."""
from __future__ import annotations
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
import datetime
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import shutil
import signal
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import time
import traceback
import urllib.request
import zipfile
import zlib

PAYLOAD_SHA256 = "@PAYLOAD_SHA256@"
PAYLOAD = "@PAYLOAD_BASE64@"


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n")


def unpack(output, root):
    raw = zlib.decompress(base64.b64decode(PAYLOAD, validate=True))
    if hashlib.sha256(raw).hexdigest() != PAYLOAD_SHA256:
        raise RuntimeError("EMBEDDED_PAYLOAD_HASH_MISMATCH")
    files = json.loads(raw)
    hashes = {}
    for name, content in files.items():
        if Path(name).name != name:
            raise RuntimeError("EMBEDDED_PATH_REFUSED")
        data = base64.b64decode(content, validate=True)
        (root / name).write_bytes(data)
        hashes[name] = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    receipt = {"schema": "weightcode-scan-submitted-source-v1", "created_at": now(),
               "wrapper_sha256": digest(Path(__file__)), "wrapper_bytes": Path(__file__).stat().st_size,
               "wrapper_hash_scope": "executed __file__ bytes, which may include a provider provenance wrapper",
               "payload_sha256": PAYLOAD_SHA256, "embedded_files": hashes,
               "input_data_and_environment_in_artifact_directory": False}
    write_json(output / "submitted_source.json", receipt)
    return json.loads((root / "SOURCE_BINDINGS.json").read_text())


def obtain(url, dest, expected, size, cache=None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    began = time.monotonic()
    cached = bool(cache and cache.is_file() and cache.stat().st_size == size and digest(cache) == expected)
    if cached:
        shutil.copyfile(cache, dest)
    else:
        request = urllib.request.Request(url, headers={"User-Agent": "hepta-weightcode-fixed-replay-v1"})
        partial = dest.with_name(dest.name + ".part")
        received = 0
        try:
            with urllib.request.urlopen(request, timeout=45) as response, partial.open("xb") as f:
                while True:
                    block = response.read(1 << 20)
                    if not block:
                        break
                    received += len(block)
                    if received > size:
                        raise RuntimeError("PUBLIC_DOWNLOAD_SIZE_EXCEEDED")
                    f.write(block)
            partial.replace(dest)
        finally:
            partial.unlink(missing_ok=True)
    if dest.stat().st_size != size or digest(dest) != expected:
        raise RuntimeError("PUBLIC_INPUT_HASH_OR_SIZE_MISMATCH:" + dest.name)
    return {"bytes": size, "sha256": expected, "cache_hit": cached,
            "seconds": time.monotonic() - began}


def extract_source(archive, dest, manifest, commit):
    entries = {x["path"]: x for x in manifest["files"]}
    seen = set()
    prefix = "WeightCode-" + commit + "/"
    total = 0
    with tarfile.open(archive, "r:gz") as tf:
        for item in tf:
            if item.isdir() and item.name.rstrip("/") == prefix.rstrip("/"):
                continue
            if not item.name.startswith(prefix):
                raise RuntimeError("UNEXPECTED_ARCHIVE_ROOT")
            relative = item.name[len(prefix):]
            if relative not in entries:
                continue
            if relative in seen or not item.isfile() or PurePosixPath(relative).is_absolute() or ".." in PurePosixPath(relative).parts:
                raise RuntimeError("UNSAFE_OR_DUPLICATE_ARCHIVE_MEMBER")
            expected = entries[relative]
            total += item.size
            if total > 64 * 2**20 or item.size != expected["bytes"]:
                raise RuntimeError("SOURCE_EXPANSION_REFUSED")
            data = tf.extractfile(item).read()
            if hashlib.sha256(data).hexdigest() != expected["sha256"]:
                raise RuntimeError("SOURCE_MEMBER_HASH_MISMATCH")
            path = dest / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            seen.add(relative)
    if seen != set(entries):
        raise RuntimeError("MISSING_PINNED_SOURCE_MEMBER")
    return {"files": len(seen), "bytes": total}


def finite_command(argv, timeout, env=None):
    p = subprocess.run(argv, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                       timeout=timeout, env=env)
    if p.returncode:
        raise RuntimeError("ENVIRONMENT_COMMAND_FAILED:" + str(p.returncode) + ":" + p.stderr[-1500:])
    return p.stdout


def make_environment(root, wheel):
    env_dir = root / "python-env"
    finite_command([sys.executable, "-m", "venv", "--without-pip", str(env_dir)], 30)
    executable = env_dir / "bin/python"
    site = finite_command([str(executable), "-I", "-c", "import sysconfig;print(sysconfig.get_path('purelib'))"], 10).strip()
    finite_command([sys.executable, "-m", "pip", "--isolated", "install", "--no-index", "--no-deps",
                    "--no-compile", "--no-cache-dir", "--disable-pip-version-check", "--target", site, str(wheel)], 60)
    version = finite_command([str(executable), "-I", "-c", "import numpy;print(numpy.__version__)"], 20).strip()
    if version != "2.5.4":
        raise RuntimeError("NUMPY_VERSION_MISMATCH")
    return executable


def assemble_evidence(output):
    paths = [p for p in output.rglob("*") if p.is_file()
             and p.name not in {"artifact_manifest.json", "science_artifacts.zip"}]
    with zipfile.ZipFile(output / "science_artifacts.zip", "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for path in sorted(paths):
            z.write(path, path.relative_to(output).as_posix())
    paths.append(output / "science_artifacts.zip")
    manifest = {"schema": "weightcode-scan-artifact-manifest-v1", "created_at": now(),
                "files": [{"path": p.relative_to(output).as_posix(), "bytes": p.stat().st_size,
                           "sha256": digest(p)} for p in sorted(paths)]}
    write_json(output / "artifact_manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--execution-label", default="hepta-kaggle-cpu")
    parser.add_argument("--budget-seconds", type=int, default=2300)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    if not 60 <= args.budget_seconds <= 2300:
        raise RuntimeError("INVALID_FINITE_BUDGET")
    publish = Path.cwd().resolve()
    published_names = ("reproduction_result.json", "submitted_source.json", "artifact_manifest.json",
                       "science_artifacts.zip", "failure.json", "execution.json")
    if any((publish / name).exists() for name in published_names):
        raise RuntimeError("EXISTING_TASK_OUTPUT_REFUSED")
    began = time.monotonic()
    root = Path(tempfile.mkdtemp(prefix="weightcode-fixed-replay-"))
    os.chmod(root, 0o700)
    output = root / "artifacts"
    output.mkdir()
    phase = "binding"
    try:
        bindings = unpack(output, root)
        phase = "environment_preflight"
        version = sys.version_info
        if platform.system() != "Linux" or platform.machine() not in {"x86_64", "AMD64"}:
            raise RuntimeError("REQUIRES_LINUX_X86_64")
        if version.major != 3 or version.minor not in {12, 13, 14} or sysconfig.get_config_var("Py_GIL_DISABLED"):
            raise RuntimeError("REQUIRES_STANDARD_CPYTHON_312_313_314")
        tag = "cp3" + str(version.minor) + "-cp3" + str(version.minor)
        wheel = bindings["numpy"]["wheels"][tag]
        source = bindings["official_source"]
        hf, scan = bindings["hf"], bindings["scan"]
        work = root / "replay"
        cache = args.cache.resolve() if args.cache else None
        downloads = [
            (source["url"], root / "source.tar.gz", source["sha256"], source["bytes"], "source.tar.gz"),
            (wheel["url"], root / Path(wheel["url"]).name, wheel["sha256"], wheel["bytes"], "wheels/" + Path(wheel["url"]).name),
            ("https://huggingface.co/datasets/" + hf["repo"] + "/resolve/" + hf["revision"] + "/SHA256SUMS",
             work / "downloads/hf/SHA256SUMS", hf["manifest_sha256"], hf["manifest_bytes"], "SHA256SUMS")]
        for item in hf["files"]:
            downloads.append(("https://huggingface.co/datasets/" + hf["repo"] + "/resolve/" + hf["revision"] + "/" + item["path"],
                              work / "downloads/hf" / item["path"], item["sha256"], item["bytes"], "hf/" + item["path"]))
        for item in scan["files"]:
            downloads.append(("https://raw.githubusercontent.com/" + scan["repo"] + "/" + scan["commit"] + "/" + item["path"],
                              root / "scan" / item["path"], item["sha256"], item["bytes"], "scan/" + item["path"]))
        phase = "public_input_downloads"
        def one(item):
            url, dest, sha, size, relative = item
            return {"path": relative, **obtain(url, dest, sha, size, cache / relative if cache else None)}
        with ThreadPoolExecutor(max_workers=4) as pool:
            records = list(pool.map(one, downloads))
        source_dir = root / "source"
        phase = "source_validation"
        extraction = extract_source(root / "source.tar.gz", source_dir,
                                    json.loads((root / "UPSTREAM_SOURCE_FILES.json").read_text()), source["commit"])
        # Verify the official prefix selection resolves to exactly the reviewed 12 files.
        sums = {}
        for line in (work / "downloads/hf/SHA256SUMS").read_text().splitlines():
            if line.strip():
                sha, _, name = line.partition("  ")
                sums[name.lstrip("*")] = sha
        prefixes = ["weights/instances/" + bindings["expected"]["instance"] + "/",
                    "records/sessions/" + bindings["expected"]["session"] + "/run.json",
                    "records/sessions/" + bindings["expected"]["session"] + "/session.json",
                    "records/sessions/" + bindings["expected"]["session"] + "/final/"]
        chosen = {name: sha for name, sha in sums.items() if any(name.startswith(p) for p in prefixes)}
        if chosen != {x["path"]: x["sha256"] for x in hf["files"]}:
            raise RuntimeError("OFFICIAL_PREFIX_SELECTION_CHANGED")
        phase = "isolated_numpy_install"
        executable = make_environment(root, root / Path(wheel["url"]).name)
        import_smoke = json.loads(finite_command([str(executable), "-I", "-c",
            "import sys,json;sys.path.insert(0,sys.argv[1]);import numpy;from weightcode.examples import scan;"
            "print(json.dumps({'numpy':numpy.__version__,'program_sha256':scan.PROGRAM_SHA256,'torch_imported':'torch' in sys.modules}))",
            str(source_dir)], 20))
        if import_smoke != {"numpy": "2.5.4", "program_sha256": bindings["expected"]["program_sha256"], "torch_imported": False}:
            raise RuntimeError("OFFICIAL_ENTRY_IMPORT_CONTRACT_MISMATCH")
        preparation = {"schema": "weightcode-scan-preparation-v1", "python": platform.python_version(),
                       "numpy": "2.5.4", "execution_label": args.execution_label, "downloads": records,
                       "official_entry_import_smoke": import_smoke,
                       "source_extraction": extraction, "elapsed_seconds": time.monotonic() - began,
                       "program_executed": False, "model_forward_executed": False}
        write_json(output / "preparation.json", preparation)
        if args.prepare_only:
            print(json.dumps({"preparation_completed": True, "program_executed": False,
                              "model_forward_executed": False, "seconds": preparation["elapsed_seconds"]}), flush=True)
            return
        phase = "scientific_replay"
        remaining = args.budget_seconds - (time.monotonic() - began) - 15
        if remaining < 60:
            raise RuntimeError("INSUFFICIENT_REMAINING_SCIENCE_BUDGET")
        env = dict(os.environ)
        for key in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"):
            env[key] = "4"
        env["HF_ENDPOINT"] = "https://huggingface.co"
        argv = [str(executable), "-I", "-u", str(root / "replay_entry.py"), "--source", str(source_dir),
                "--work", str(work), "--output", str(output), "--scan-dir", str(root / "scan"),
                "--bindings", str(root / "SOURCE_BINDINGS.json"), "--execution-label", args.execution_label,
                "--science-budget-seconds", str(remaining)]
        with (output / "science_stdout.log").open("wb") as stdout, (output / "science_stderr.log").open("wb") as stderr:
            p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                 env=env, cwd=root, start_new_session=True)
            try:
                code = p.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGTERM)
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait(timeout=5)
                raise RuntimeError("SCIENCE_PROCESS_BUDGET_EXHAUSTED") from None
        if code:
            raise RuntimeError("SCIENCE_PROCESS_EXITED:" + str(code))
        if not (output / "reproduction_result.json").is_file():
            raise RuntimeError("SCIENCE_RESULT_MISSING")
        write_json(output / "execution.json", {"schema": "weightcode-scan-execution-v1", "completed": True,
                   "execution_label": args.execution_label, "total_seconds": time.monotonic() - began,
                   "started_at": datetime.datetime.fromtimestamp(time.time() - (time.monotonic() - began), datetime.timezone.utc).isoformat(),
                   "completed_at": now(), "configured_budget_seconds": args.budget_seconds})
        print((output / "reproduction_result.json").read_text(), flush=True)
    except Exception as error:
        write_json(output / "failure.json", {"schema": "weightcode-scan-failure-v1", "phase": phase,
                   "type": type(error).__name__, "message": str(error).replace(str(root), "<private-work>"),
                   "observed_at": now(), "elapsed_seconds": time.monotonic() - began,
                   "primary_result_present": (output / "reproduction_result.json").is_file(),
                   "scientific_success_claimed": False})
        print(json.dumps({"failed_phase": phase, "type": type(error).__name__}), flush=True)
        raise
    finally:
        for name in ("PROTOCOL.md", "SOURCE_BINDINGS.json"):
            if (root / name).is_file():
                shutil.copyfile(root / name, output / name)
        assemble_evidence(output)
        for name in published_names:
            if (output / name).is_file():
                with (publish / name).open("xb") as dest, (output / name).open("rb") as src:
                    shutil.copyfileobj(src, dest)


if __name__ == "__main__":
    main()
'''


def main():
    root = Path(__file__).resolve().parent
    names = ("replay_entry.py", "PROTOCOL.md", "SOURCE_BINDINGS.json", "UPSTREAM_SOURCE_FILES.json")
    files = {name: base64.b64encode((root / name).read_bytes()).decode() for name in names}
    raw = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    worker = TEMPLATE.replace("@PAYLOAD_SHA256@", hashlib.sha256(raw).hexdigest()).replace(
        "@PAYLOAD_BASE64@", base64.b64encode(zlib.compress(raw, 9)).decode()).encode()
    compile(worker, "weightcode_worker.py", "exec")
    if len(worker) > 262144:
        raise ValueError("Colab source limit exceeded")
    path = root / "weightcode_worker.py"
    path.write_bytes(worker)
    manifest = {"schema": "weightcode-scan-frozen-worker-v1", "worker": path.name,
                "worker_sha256": hashlib.sha256(worker).hexdigest(), "worker_bytes": len(worker),
                "payload_sha256": hashlib.sha256(raw).hexdigest(), "files": {
                    name: {"bytes": (root / name).stat().st_size,
                           "sha256": hashlib.sha256((root / name).read_bytes()).hexdigest()} for name in names},
                "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                "scientific_program_executed": False, "model_forward_executed": False}
    (root / "WORKER_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest))


if __name__ == "__main__":
    main()
