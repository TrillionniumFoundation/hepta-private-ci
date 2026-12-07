"""Package one already frozen head per original-protocol confirmation shard."""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import tarfile


TEMPLATE = '''import base64, hashlib, io, json, os, pathlib, platform, subprocess, sys, tarfile, tempfile, time, traceback
BLOB = {blob!r}
EXPECTED = {digest!r}
SEED = {seed!r}
GLOBAL_SEAL_SHA256 = {seal_digest!r}
raw = base64.b85decode(BLOB)
assert hashlib.sha256(raw).hexdigest() == EXPECTED
root = pathlib.Path.cwd()
temporary = pathlib.Path(tempfile.mkdtemp(prefix="hepta-clock-v2-confirm-", dir="/tmp"))
work = temporary/"source"
work.mkdir()
with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as archive:
    archive.extractall(work, filter="data")
entry = pathlib.Path("qualification/hcsn_continuation_20261207/clock_sensitivity")
global_seal = work/"frozen_heads/GLOBAL_SEAL.json"
assert hashlib.sha256(global_seal.read_bytes()).hexdigest() == GLOBAL_SEAL_SHA256
env = os.environ.copy()
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[name] = "1"
output = temporary/("seed_"+str(SEED))
command = [sys.executable, str(entry/"evaluate_v2.py"), "evaluate", "--model-seed", str(SEED), "--protocol", str(entry/"fresh_v2/PROTOCOL.json"), "--global-seal", str(global_seal), "--output", str(output)]
result = {{"package_sha256": EXPECTED, "protocol_sha256": "0eb6bf046f51488da5fc015ddeb598fa080dce391335b178584ad29651e33720", "global_seal_sha256": GLOBAL_SEAL_SHA256, "model_seed": SEED, "python": platform.python_version(), "phase": "confirmation_v2", "fit_performed": False, "selection_performed": False, "command": command}}
began = time.perf_counter()
try:
    completed = subprocess.run(command, cwd=work, env=env, text=True, capture_output=True, timeout=1700)
    result.update(exit_code=completed.returncode, stdout=completed.stdout, stderr=completed.stderr)
    if (output/"EVALUATION.json").exists():
        value = json.loads((output/"EVALUATION.json").read_text())
        result.update({{name:value[name] for name in ("encoder_calls", "head_rows", "paired_encoder_calls", "total_encoder_calls", "fit_performed", "selection_performed", "seconds")}})
        result["evaluation_sha256"] = hashlib.sha256((output/"EVALUATION.json").read_bytes()).hexdigest()
        result["manifest_sha256"] = hashlib.sha256((output/"MANIFEST.json").read_bytes()).hexdigest()
        result["backend"] = json.loads((output/"START.json").read_text())["backend"]
except Exception as error:
    result.update(error=repr(error), traceback=traceback.format_exc())
finally:
    result["wrapper_seconds"] = time.perf_counter()-began
    result["experiment_succeeded"] = result.get("exit_code") == 0 and result.get("total_encoder_calls") == 714 and result.get("head_rows") == 1512 and not result["fit_performed"] and not result["selection_performed"]
    with tarfile.open(root/"evidence.tar.gz", "w:gz") as archive:
        if output.exists():
            archive.add(output, arcname=output.name)
    result["evidence_sha256"] = hashlib.sha256((root/"evidence.tar.gz").read_bytes()).hexdigest()
    result["evidence_bytes"] = (root/"evidence.tar.gz").stat().st_size
    (root/"result.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\\n")
print(json.dumps(result, allow_nan=False), flush=True)
'''


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(source_package, heads, output):
    source = source_package.read_bytes()
    assert sha(source) == "2e74c454671fe5302d594130a9234debcc060df283c40268635ec5456d23c44d"
    seal_raw = (heads/"GLOBAL_SEAL.json").read_bytes()
    seal = json.loads(seal_raw)
    assert seal["protocol_sha256"] == "0eb6bf046f51488da5fc015ddeb598fa080dce391335b178584ad29651e33720"
    seeds = (860201, 860203, 860209, 860213, 860221, 860239)
    assert set(seal["fit_seals"]) == set(map(str, seeds))
    assert set(seal["head_sha256"]) == set(map(str, seeds))
    assert seal["candidate_selection_complete"] and not seal["export_performed_selection"]
    output.mkdir(parents=True, exist_ok=False)
    inputs = {}
    with tarfile.open(fileobj=io.BytesIO(source), mode="r:xz") as archive:
        for member in archive.getmembers():
            assert member.isfile() and not Path(member.name).is_absolute() and ".." not in Path(member.name).parts
            inputs[member.name] = archive.extractfile(member).read()
    records = []
    for seed in seeds:
        raw = (heads/f"heads_{seed}.npz").read_bytes()
        assert sha(raw) == seal["head_sha256"][str(seed)]
        payload = {**inputs, "frozen_heads/GLOBAL_SEAL.json": seal_raw, f"frozen_heads/heads_{seed}.npz": raw}
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode="w:xz", preset=9) as archive:
            for name, body in sorted(payload.items()):
                info = tarfile.TarInfo(name)
                info.size, info.mode, info.mtime = len(body), 0o644, 0
                archive.addfile(info, io.BytesIO(body))
        packed = stream.getvalue()
        source = TEMPLATE.format(blob=base64.b85encode(packed).decode(), digest=sha(packed), seed=seed, seal_digest=sha(seal_raw)).encode()
        compile(source, f"clock_v2_confirm_{seed}.py", "exec")
        (output/f"confirmation_{seed}.tar.xz").write_bytes(packed)
        path = output/f"clock_v2_confirm_{seed}.py"
        path.write_bytes(source)
        records.append({"request_id":f"hepta-cells-ca1a-clock-v2-confirm-{seed}", "seed":seed,
                        "source":str(path), "source_sha256":sha(source), "source_bytes":len(source),
                        "package_sha256":sha(packed), "package_bytes":len(packed),
                        "head_sha256":sha(raw), "timeout":1800, "provider":"kaggle", "account":"qiqian",
                        "accelerator":"cpu", "artifacts":["result.json", "evidence.tar.gz"]})
    manifest = {"global_seal_sha256":sha(seal_raw), "source_package_sha256":"2e74c454671fe5302d594130a9234debcc060df283c40268635ec5456d23c44d",
                "wrapper_builder_sha256":sha(Path(__file__).read_bytes()), "requests":records,
                "confirmation_generated_during_packaging":False}
    (output/"REQUESTS.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-package", type=Path, required=True)
    parser.add_argument("--heads", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.source_package, args.heads, args.output)
