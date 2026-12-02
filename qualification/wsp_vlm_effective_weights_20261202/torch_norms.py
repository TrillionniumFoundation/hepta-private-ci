"""Diagnose historical VLM norm fields on one pinned CPU Torch runtime; no model."""
from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import sys
import tarfile
import time
import traceback

CPU0 = time.process_time()
WALL0 = time.monotonic()
import numpy as np
import torch

RESULT_SHA = "3db61fa856770db62c78541bf77e44fc126f6c86344ffb4e8bc6252a6fee221e"
INIT_SHA = "0387d8b811b289287479c8bfdf4e1dac3a71b246f938d82da1331cf2dc8bf001"
CPU_LIB_SHA = "ad0bcc0225bf260968e0464982b78c2f25358400769720ce63c209ffc9929313"
THREADS = [1, 2, 4, 8, 16]


def check():
    assert time.process_time() - CPU0 < 90
    assert time.monotonic() - WALL0 < 150


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024**2):
            h.update(chunk)
    return h.hexdigest()


def pin(path, expected):
    before = path.lstat()
    assert path.is_file() and not path.is_symlink() and before.st_nlink == 1
    raw = path.read_bytes()
    after = path.lstat()
    assert (before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) == (
        after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns)
    assert hashlib.sha256(raw).hexdigest() == expected
    return raw


def decoded(words):
    return (np.asarray(words, dtype="<u2").astype("<u4") << 16).view("<f4").copy()


def main():
    os.umask(0o077)
    root = Path(sys.argv[1]).resolve()
    source = Path(__file__).resolve()
    source_hash = digest(source)
    out = root / "torch_norm_reduction_v1"
    out.mkdir(mode=0o700, exist_ok=False)
    rows, inputs, error = [], {}, None
    status = "INCOMPLETE"
    try:
        assert torch.__version__ == "2.11.0+cpu" and np.__version__ == "2.1.3"
        assert torch.version.cuda is None
        init_path = Path(torch.__file__)
        cpu_path = init_path.parent / "lib/libtorch_cpu.so"
        assert digest(init_path) == INIT_SHA and digest(cpu_path) == CPU_LIB_SHA
        runtime = {"torch": torch.__version__, "numpy": np.__version__, "python": sys.version,
                   "cpu_capability": torch.backends.cpu.get_cpu_capability(),
                   "init_sha256": INIT_SHA, "libtorch_cpu_sha256": CPU_LIB_SHA,
                   "historical_environment_identity_claimed": False}
        raw = pin(root / "effective_words_v1/RESULT.json", RESULT_SHA)
        original = json.loads(raw); inputs[str(root / "effective_words_v1/RESULT.json")] = RESULT_SHA
        assert original["status"] == "ALL_RELEASED_EFFECTIVE_WEIGHT_HASHES_COUNTS_AND_EXACT_NORMS_AUDITED"
        inventory_path = root / "bundle_inventory_continue_v1/RESULT.json"
        inventory_sha = "d7fe43e2ac7ab1ee2616b19b33c89b6a71c6a2f4e2dcc3da18724549e7a0e9d7"
        inventory = json.loads(pin(inventory_path, inventory_sha)); inputs[str(inventory_path)] = inventory_sha
        bundles = []
        for item in inventory["chunks"]:
            bundles.extend(json.loads(pin(Path(item["path"]), item["sha256"])))
            inputs[item["path"]] = item["sha256"]
        last_path = root / "last_bundle_retrieval_v1/RESULT.json"
        last_sha = "f6c1f7c4d12b06aa91c807fa29c35aa0617f266037305a6f1365dac1ec94e737"
        last = json.loads(pin(last_path, last_sha)); inputs[str(last_path)] = last_sha
        mapping = {b["path"]: last if b["path"] == last["path"] else b for b in bundles}
        bases = {}
        for name, item in original["base_tensors"].items():
            data = pin(Path(item["path"]), item["sha256"]); inputs[item["path"]] = item["sha256"]
            words = np.frombuffer(data, dtype="<u2").reshape(item["shape"])
            bases[name] = torch.from_numpy(decoded(words))
        assert len(bases) == 5
        for bundle in original["bundles"]:
            if not bundle["tensors"]:
                continue
            check()
            path = Path(mapping[bundle["bundle"]]["local_path"])
            pin(path, bundle["sha256"]); inputs[str(path)] = bundle["sha256"]
            with tarfile.open(path, "r:gz") as archive:
                for item in bundle["tensors"]:
                    name = item["name"]
                    raw = archive.extractfile("submission/tensors/" + name + ".safetensors").read()
                    assert hashlib.sha256(raw).hexdigest() == item["published_file_sha256"]
                    header_size = struct.unpack("<Q", raw[:8])[0]
                    array = np.frombuffer(raw[8+header_size:], dtype="<f4").reshape(item["shape"]).copy()
                    # Use Torch's actual BF16 conversion, independently of the earlier RNE code.
                    cast = torch.from_numpy(array).to(torch.bfloat16)
                    assert hashlib.sha256(cast.view(torch.int16).numpy().tobytes()).hexdigest() == item["effective_bf16_sha256"]
                    baseline = bases[name]
                    delta = cast.float() - baseline
                    exact = item["exact_norm"]["relative_frobenius_approx"]
                    by_threads = []
                    for threads in THREADS:
                        torch.set_num_threads(threads)
                        observed = float(delta.norm() / baseline.norm().clamp_min(1e-12))
                        fp64 = float(delta.norm(dtype=torch.float64) / baseline.norm(dtype=torch.float64).clamp_min(1e-12))
                        assert math.isclose(fp64, exact, rel_tol=5e-13, abs_tol=0)
                        rounded = round(observed, 6)
                        by_threads.append({"threads":threads,"torch_f32_relative_norm":observed,
                            "rounded6":rounded,"historical_rounded6":item["declared_relative_frobenius_rounded6"],
                            "historical_rounded6_match":rounded==item["declared_relative_frobenius_rounded6"],
                            "f32_relative_error_vs_exact":observed/exact-1,"torch_f64_relative_norm":fp64})
                    rows.append({"bundle":bundle["bundle"],"tensor":name,
                                 "effective_bf16_hash_matches_original":True,"measurements":by_threads})
                    check()
        assert len(rows) == 15
        for path, expected in inputs.items():
            assert digest(Path(path)) == expected
        assert digest(source) == source_hash and digest(init_path) == INIT_SHA and digest(cpu_path) == CPU_LIB_SHA
        check()
        status = "PINNED_CPU_TORCH_NORM_DIAGNOSTICS_COMPLETE"
    except BaseException as exc:
        error = {"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}
    result = {"schema":"hepta.vlm.cpu-torch-norm-reduction.v1","status":status,"error":error,
        "runtime":locals().get("runtime"),"source_sha256":source_hash,"original_result_sha256":RESULT_SHA,
        "threads":THREADS,"rows":rows,
        "matches_by_threads":{str(t):sum(x["measurements"][i]["historical_rounded6_match"] for x in rows) for i,t in enumerate(THREADS)},
        "model_loads":0,"model_forwards":0,"optimizer_steps":0,"input_changes":False if error is None else "not_established",
        "quality_claimed":False,"historical_runtime_identity_claimed":False,
        "cpu_seconds":time.process_time()-CPU0,"wall_seconds":time.monotonic()-WALL0}
    raw = (json.dumps(result,indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    with (out/"RESULT.json").open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    print(json.dumps({"path":str(out/"RESULT.json"),"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
                      "status":status,"matches":result["matches_by_threads"],"error":error,
                      "cpu_seconds":result["cpu_seconds"],"wall_seconds":result["wall_seconds"]}))
    return 0 if error is None else 1


if __name__ == "__main__":
    sys.exit(main())
