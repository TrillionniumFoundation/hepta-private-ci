"""One owned public-model worker; all network reads precede local-only inference."""
import time
WORKER_STARTED = time.monotonic()
WORKER_CPU_STARTED = time.process_time()
WORKER_PHASE = "source_admission"
import hashlib
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import sys


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def write(path, obj):
    raw = (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def load(name, path):
    if name in sys.modules:
        raise ValueError("WORKER_FOREIGN_MODULE")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def main():
    global WORKER_PHASE
    root_arg, envelope_sha256, output_arg = sys.argv[1:]
    root, output = Path(root_arg), Path(output_arg)
    if root != Path(__file__).resolve().parent or root != Path("/tmp/hepta_public_icl_observed_v2/source"):
        raise ValueError("WORKER_SOURCE_ROOT")
    if output != Path("/kaggle/working") or output.is_symlink():
        raise ValueError("WORKER_OUTPUT_ROOT")
    raw = (root / "WORKER_PROTOCOL.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != envelope_sha256:
        raise ValueError("WORKER_ENVELOPE_IDENTITY")
    envelope = json.loads(raw)
    if (envelope.get("schema") != "hepta-public-icl-worker-envelope-v1"
            or envelope.get("status") != "FROZEN_FOR_ONE_PUBLIC_WORKER"
            or envelope.get("request_id") != "wsp-icl-capital-observed-v2-20261201"):
        raise ValueError("WORKER_ENVELOPE_SCOPE")
    for name, expected in envelope["files"].items():
        p = Path(name)
        if p.is_absolute() or ".." in p.parts or (root / p).is_symlink():
            raise ValueError("WORKER_SOURCE_NAME")
        if pin((root / p).read_bytes()) != expected:
            raise ValueError("WORKER_SOURCE_IDENTITY")
    protocol_path = root / "SCIENTIFIC_PROTOCOL.json"
    protocol_raw = protocol_path.read_bytes()
    if pin(protocol_raw) != envelope["scientific_protocol"]:
        raise ValueError("WORKER_SCIENTIFIC_PROTOCOL")
    protocol = json.loads(protocol_raw)
    if protocol.get("status") != "FROZEN_FOR_ONE_PUBLIC_CAPITAL_REPLAY":
        raise ValueError("WORKER_SCIENCE_DRAFT")
    runner = load("hepta_public_capital_runner", root / "source/run.py")
    WORKER_PHASE = "pre_download_runtime"
    versions, missing = {}, []
    for name in ("torch", "transformers", "tokenizers", "safetensors", "huggingface_hub"):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            missing.append(name)
    runtime = {"python": platform.python_version(), "packages": versions,
               "missing_packages": missing,
               "machine": platform.machine(), "byteorder": sys.byteorder,
               "no_model_or_tokenizer_load_at_this_stage": True,
               "public_downloads_at_this_stage": 0}
    write(output / "PRE_DOWNLOAD_RUNTIME.json", runtime)
    if missing:
        raise ValueError("WORKER_REQUIRED_PACKAGES_MISSING")
    expected = protocol["runtime"]
    if (platform.python_implementation() != "CPython" or runtime["machine"] != "x86_64"
            or runtime["byteorder"] != "little"
            or set(expected["package_release_ranges"]) != set(versions)):
        raise ValueError("WORKER_RUNTIME_FAMILY")
    runner.admitted_version(runtime["python"], *expected["python_release_range"])
    for name, version in versions.items():
        runner.admitted_version(version, *expected["package_release_ranges"][name])
    compatibility = load("hepta_capital_worker_runtime_compat", root / "source/runtime_compat.py")
    compatibility.admit_runtime(runtime, protocol["runtime"])
    WORKER_PHASE = "pre_download_implementation_files"
    sources = compatibility.preinstalled_sources()
    write(output / "PRE_DOWNLOAD_IMPLEMENTATION_FILES.json", sources)
    compatibility.admit_sources(sources["files"])
    WORKER_PHASE = "public_asset_download"
    cache = Path("/tmp/hepta_public_icl_observed_v2/cache")
    if shutil.disk_usage(cache.parent).free < 4 << 30:
        raise ValueError("WORKER_FOUR_GIB_CACHE_CAPACITY")
    assets = load("hepta_public_capital_asset_reader", root / "public_assets.py")
    hf = protocol["inputs"]["hf_assets"]
    cache = assets.obtain(root / hf["path"], hf["sha256"], cache,
                          output / "download_receipts", WORKER_STARTED)
    sys.argv = [str(root / "source/run.py"),
                "--output", str(output / "evidence"),
                "--model-dir", str(cache),
                "--protocol", str(protocol_path),
                "--protocol-sha256", envelope["scientific_protocol"]["sha256"],
                "--owner-start-monotonic", repr(WORKER_STARTED)]
    WORKER_PHASE = "scientific_runner"
    return runner.main()


if __name__ == "__main__":
    code = 1
    failure = None
    try:
        os.umask(0o077)
        code = main()
    except BaseException as exc:
        failure = {"type": type(exc).__name__,
                   "message_sha256": hashlib.sha256(str(exc).encode()).hexdigest()}
    finally:
        receipt = {
            "schema": "hepta-public-icl-worker-return-v1", "exit_code": code,
            "failure": failure, "phase_at_return": WORKER_PHASE,
            "self_cpu_seconds_before_return_receipt": time.process_time() - WORKER_CPU_STARTED,
            "wall_seconds_before_return_receipt": time.monotonic() - WORKER_STARTED,
            "whole_waited_cost_available_only_from_parent": True,
            "model_output_must_be_read_separately": True,
            "receipt_write_and_exit_tail_not_included": True,
        }
        try:
            write(Path("/kaggle/working/WORKER_RETURN.json"), receipt)
            print(json.dumps(receipt, sort_keys=True), flush=True)
        except BaseException as exc:
            print(json.dumps({"worker_return_publication_failed": type(exc).__name__,
                              "original_exit_code": code}), flush=True)
            code = 1
    raise SystemExit(code)

