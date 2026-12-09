"""Submit-time synthetic input for the frozen public artifact transport experiment."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import sys
import tempfile
import time


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False, separators=(",", ":")).encode()


def save(path, data):
    with path.open("xb") as file:
        file.write(data)


def main():
    started = time.perf_counter()
    cpu = time.process_time()
    p = json.loads(base64.b64decode(LOCKED_PLAN))
    expected = json.loads(base64.b64decode(LOCKED_ROSTER))
    current_profile = {"implementation": platform.python_implementation(), "executable": sys.executable,
                       "sys_version": sys.version, "version_info": list(sys.version_info)}
    if current_profile != p["runtime"]:
        raise ValueError("UNKNOWN_RUNTIME_PROFILE")
    codec_source = base64.b64decode(LOCKED_CODEC)
    assert sha(codec_source) == p["prior_reference"]["offline_module_sha256"]
    work = Path.cwd()
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        source = Path(scratch) / "evidence_parts.py"
        save(source, codec_source)
        spec = importlib.util.spec_from_file_location("frozen_offline_codec", source)
        codec = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(codec)
        body = b"".join(hashlib.shake_256(("synthetic-fixture:" + str(i)).encode()).digest(codec.BLOCK)
                        for i in range(codec.SLOTS))[:p["predeclared_body_bytes"]]
        assert sha(body) == p["body_sha256"]
        manifest, manifest_pin, chunks = codec.encode(body)
        assert manifest_pin == p["manifest_sha256"]
        summary = {"schema": "hepta.evidence.transport.deterministic-summary.v1", "body_sha256": sha(body),
                   "body_bytes": len(body), "manifest_sha256": manifest_pin, "data_slots": codec.SLOTS,
                   "parity_slots": 1, "empty_slots": sum(not chunks[n] for n in codec.NAMES),
                   "declared_artifacts": p["total_declared_outputs"], "model_calls": 0, "rng_draws": 0}
        files = {**chunks, "evidence-manifest.json": manifest, "transport-summary.json": canonical(summary)}
        assert set(files) == set(expected) == set(p["files"])
        for name in p["files"]:
            content = files[name]
            assert len(content) <= p["max_single_file"]
            assert expected[name] == {"bytes": len(content), "sha256": sha(content)}
            save(work / name, content)
    print(json.dumps({"source_sha256": sha(Path(__file__).read_bytes()), "files": len(files),
                      "total_file_bytes": sum(map(len, files.values())), "profile": current_profile,
                      "wall_s": time.perf_counter() - started, "process_cpu_s": time.process_time() - cpu,
                      "model_calls": 0, "rng_draws": 0}))


if __name__ == "__main__":
    main()
