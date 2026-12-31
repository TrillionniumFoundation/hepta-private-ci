"""Bundled public-artifact preparation followed by an offline frozen replay.

BUNDLE is inserted above this source by build_colab_task.py. No private data,
credentials, editor calls, training, model export, or external messages.
"""
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import signal
import subprocess
import sys
import time
import traceback
import urllib.request


TASK_STARTED = time.perf_counter()
ROOT = Path.cwd().resolve()
ASSETS = ROOT / "wsp_pilot_assets"
PREP = ROOT / "preparation_result.json"
RESULT = ROOT / "pilot_result.json"
SUMMARY = ROOT / "run_summary.json"
PREP_LIMIT = 110
SCIENCE_LIMIT = 480
PINNED_FALLBACK = ["transformers==4.55.4", "tokenizers==0.21.4",
                   "huggingface-hub==0.34.4", "safetensors==0.6.2"]


def save(path, value):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    os.replace(temp, path)


def elapsed():
    return time.perf_counter() - TASK_STARTED


def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


report = {"schema": "hepta.wsp.public_colab_preparation.v1", "status": "started",
          "experiment": "published_delta_replay_not_editor_search",
          "downloads": [], "dependency_wheels": [], "events": [],
          "python": sys.version, "platform": platform.platform(),
          "preparation_wall_cap_seconds": PREP_LIMIT,
          "science_subprocess_wall_cap_seconds": SCIENCE_LIMIT,
          "adapter_wall_cap_seconds": 600,
          "network_scope": "fixed public artifacts and optional fixed dependency wheels, before offline science",
          "editor_api_calls": 0, "backward_steps": 0}


def event(event_name, **fields):
    item = {"event": event_name, "elapsed_seconds": elapsed(), **fields}
    report["events"].append(item)
    save(PREP, report)
    print(json.dumps(item, ensure_ascii=False), flush=True)


def prep_time_left():
    remaining = PREP_LIMIT - elapsed()
    if remaining <= 0:
        raise TimeoutError("Public preparation budget exhausted before offline science")
    return remaining


def download(url, target, max_bytes, expected_bytes=None, expected_sha=None, git_sha=None):
    start = time.perf_counter()
    item = {"url": url, "name": str(target.relative_to(ASSETS)), "status": "started", "bytes": 0}
    report["downloads"].append(item)
    save(PREP, report)
    target.parent.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256()
    request = urllib.request.Request(url, headers={"User-Agent": "Hepta-WSP-public-replay/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=min(45, prep_time_left())) as response, target.open("xb") as out:
            while True:
                prep_time_left()
                block = response.read(1048576)
                if not block:
                    break
                item["bytes"] += len(block)
                if item["bytes"] > max_bytes:
                    raise ValueError("Public artifact exceeds the frozen byte ceiling")
                out.write(block)
                h.update(block)
        item["sha256"] = h.hexdigest()
        if expected_bytes is not None and item["bytes"] != expected_bytes:
            raise ValueError("Public artifact byte count mismatch")
        if expected_sha is not None and item["sha256"] != expected_sha:
            raise ValueError("Public artifact SHA-256 mismatch")
        if git_sha:
            g = hashlib.sha1(b"blob " + str(item["bytes"]).encode() + b"\0" + target.read_bytes()).hexdigest()
            item["git_blob_sha1"] = g
            if g != git_sha:
                raise ValueError("Official delta Git blob mismatch")
        item["status"] = "verified"
    except Exception as error:
        item["status"] = "failed"
        item["error_type"] = type(error).__name__
        raise
    finally:
        item["wall_seconds"] = time.perf_counter() - start
        save(PREP, report)
    event("artifact_downloaded", name=item["name"], bytes=item["bytes"], wall_seconds=item["wall_seconds"])


PROBE = r'''
import importlib.metadata,json,sys
import torch,numpy,safetensors
from packaging.version import Version
from transformers import AutoModelForCausalLM,AutoTokenizer
from transformers.models.qwen2.modeling_qwen2 import Qwen2ForCausalLM
names=['torch','transformers','numpy','safetensors','tokenizers','huggingface-hub']
versions={n:importlib.metadata.version(n) for n in names}
assert Version(versions['torch'])>=Version('2.2')
assert Version(versions['transformers'])>=Version('4.55')
assert Version(versions['numpy'])<Version('3')
assert torch.cuda.is_available(),'T4 requested but CUDA unavailable'
free,total=torch.cuda.mem_get_info()
assert free>=6442450944,'Less than frozen 6 GiB free GPU memory'
print(json.dumps({'versions':versions,'python':sys.version,'cuda':torch.version.cuda,
 'gpu_name':torch.cuda.get_device_name(),'gpu_free_bytes':free,'gpu_total_bytes':total}))
'''


def run_probe(env):
    result = subprocess.run([sys.executable, "-c", PROBE], env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=min(35, prep_time_left()))
    entry = {"returncode": result.returncode, "stdout": result.stdout[-16384:],
             "stderr": result.stderr[-16384:]}
    report.setdefault("environment_probes", []).append(entry)
    save(PREP, report)
    if result.returncode == 0:
        return json.loads(result.stdout.strip().splitlines()[-1])
    return None


def main():
    if ASSETS.exists() or RESULT.exists() or SUMMARY.exists():
        raise FileExistsError("Task output is not fresh; never overwrite or implicitly rerun")
    ASSETS.mkdir(mode=0o700)
    save(RESULT, {"status": "not_started", "experiment": report["experiment"]})
    save(SUMMARY, {"status": "started", "experiment": report["experiment"]})
    event("task_started", bundle_files=len(BUNDLE))
    for name, content in BUNDLE.items():
        path = ASSETS / name
        if path.is_absolute() and not path.is_relative_to(ASSETS):
            raise ValueError("Invalid bundled path")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    protocol = json.loads((ASSETS / "REPLAY_PROTOCOL.json").read_text())
    report["protocol_sha256"] = sha256(ASSETS / "REPLAY_PROTOCOL.json")
    report["bundle_files"] = [{"name": n, "bytes": len(t.encode()),
                               "sha256": hashlib.sha256(t.encode()).hexdigest()} for n, t in BUNDLE.items()]
    env = dict(os.environ)
    env.update({"USE_TF": "0", "USE_FLAX": "0", "TOKENIZERS_PARALLELISM": "false",
                "OMP_NUM_THREADS": "2", "MKL_NUM_THREADS": "2", "OPENBLAS_NUM_THREADS": "2",
                "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1"})
    environment = run_probe(env)
    if environment is None:
        if importlib.util.find_spec("torch") is None:
            raise RuntimeError("Preinstalled Torch missing; GPU framework download is outside budget")
        event("dependency_fallback_started", requirements=PINNED_FALLBACK)
        wheels = ASSETS / "wheels"
        wheels.mkdir()
        result = subprocess.run([sys.executable, "-m", "pip", "download", "--disable-pip-version-check",
            "--no-cache-dir", "--no-deps", "--only-binary=:all:", "--dest", str(wheels), *PINNED_FALLBACK],
            env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=min(45, prep_time_left()))
        report["pip_download"] = {"returncode": result.returncode, "stdout": result.stdout[-16384:], "stderr": result.stderr[-16384:]}
        for path in sorted(wheels.iterdir()):
            report["dependency_wheels"].append({"name": path.name, "bytes": path.stat().st_size, "sha256": sha256(path)})
        save(PREP, report)
        if result.returncode:
            raise RuntimeError("Fixed dependency wheel acquisition failed")
        deps = ASSETS / "deps"
        result = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
            "--no-cache-dir", "--no-index", "--no-deps", "--target", str(deps),
            *[str(p) for p in sorted(wheels.glob("*.whl"))]], env=env, text=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=min(30, prep_time_left()))
        report["pip_install"] = {"returncode": result.returncode, "stdout": result.stdout[-16384:], "stderr": result.stderr[-16384:]}
        save(PREP, report)
        if result.returncode:
            raise RuntimeError("Fixed dependency install failed")
        env["PYTHONPATH"] = str(deps)
        environment = run_probe(env)
        if environment is None:
            raise RuntimeError("Environment failed after the one fixed dependency fallback")
    report["environment_frozen_before_science"] = environment
    event("environment_qualified", **environment)
    model_dir = ASSETS / "model"
    model_dir.mkdir()
    model_root = "https://huggingface.co/" + protocol["model_id"] + "/resolve/" + protocol["model_revision"] + "/"
    for name in ["config.json", "tokenizer_config.json", "generation_config.json", "tokenizer.json", "merges.txt", "vocab.json", "LICENSE"]:
        download(model_root + name, model_dir / name, 20 << 20)
    delta_url = "https://raw.githubusercontent.com/y3nk0/weight-space-programming-study/" + protocol["source_commit"] + "/" + protocol["delta_path"]
    download(delta_url, ASSETS / "upstream" / protocol["delta_path"], protocol["delta_bytes"],
             expected_bytes=protocol["delta_bytes"], git_sha=protocol["delta_git_blob_sha1"])
    download(model_root + protocol["model_file"], model_dir / protocol["model_file"], protocol["model_file_bytes"],
             expected_bytes=protocol["model_file_bytes"], expected_sha=protocol["model_file_sha256"])
    prep_time_left()
    report["status"] = "completed"
    report["preparation_wall_seconds"] = elapsed()
    report["model_artifact_download_bytes"] = sum(d["bytes"] for d in report["downloads"])
    report["dependency_wheel_download_bytes"] = sum(d["bytes"] for d in report["dependency_wheels"])
    save(PREP, report)
    RESULT.unlink()  # owned not_started placeholder; scientific runner requires a fresh output.
    env.update({"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1"})
    command = [sys.executable, str(ASSETS / "minimal_replay.py"), "--execute", "--device", "cuda:0",
               "--model-dir", str(model_dir), "--output", str(RESULT)]
    event("offline_science_started")
    science_started = time.perf_counter()
    child = subprocess.Popen(command, env=env, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    timed_out = False
    try:
        out, err = child.communicate(timeout=SCIENCE_LIMIT)
    except subprocess.TimeoutExpired:
        timed_out = True
        child.send_signal(signal.SIGINT)
        try:
            out, err = child.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            child.kill()
            out, err = child.communicate()
    report["science_process"] = {"returncode": child.returncode, "timed_out": timed_out,
                                  "wall_seconds": time.perf_counter() - science_started,
                                  "stdout": out[-65536:], "stderr": err[-65536:]}
    print(out, end="", flush=True)
    if err:
        print(err, end="", file=sys.stderr, flush=True)
    if not RESULT.exists():
        save(RESULT, {"status": "failed_before_scientific_report", "returncode": child.returncode, "timed_out": timed_out})
    scientific = json.loads(RESULT.read_text())
    summary = {"schema": "hepta.wsp.public_colab_summary.v1", "experiment": report["experiment"],
               "status": "completed" if child.returncode == 0 and scientific.get("status") == "completed" else "failed",
               "task_wall_seconds": elapsed(), "preparation_wall_seconds": report["preparation_wall_seconds"],
               "science_process": {k: v for k, v in report["science_process"].items() if k not in ["stdout", "stderr"]},
               "model_artifact_download_bytes": report["model_artifact_download_bytes"],
               "dependency_wheel_download_bytes": report["dependency_wheel_download_bytes"],
               "editor_api_calls": 0, "backward_steps": 0,
               "published_score_checks": scientific.get("published_score_checks"),
               "restore_generations_equal": scientific.get("restore_generations_equal"),
               "conditions": {n: {k: c[k] for k in ["accuracy", "strict_normalized_first_line_accuracy", "wall_seconds", "forward_calls"]}
                              for n, c in scientific.get("conditions", {}).items()}}
    save(SUMMARY, summary)
    event("task_finished", summary=summary)
    return 0 if summary["status"] == "completed" else 1


if __name__ == "__main__":
    result_code = 1
    try:
        result_code = main()
    except Exception as error:
        report["status"] = "failed"
        report["error"] = {"type": type(error).__name__, "message": str(error), "traceback": traceback.format_exc()}
        save(SUMMARY, {"status": "failed", "experiment": report["experiment"],
                       "task_wall_seconds": elapsed(), "error": report["error"]})
        if not RESULT.exists():
            save(RESULT, {"status": "not_started", "error": report["error"]})
        traceback.print_exc()
    finally:
        report["task_wall_seconds"] = elapsed()
        save(PREP, report)
    raise SystemExit(result_code)
