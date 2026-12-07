from pathlib import Path
import base64
import hashlib
import io
import json
import tarfile

repository = Path('/workspace/scratch/ca1a004c2239/cell-clock-closure')
entry = Path('qualification/hcsn_continuation_20261207/clock_sensitivity')
output = Path(__file__).parent
protocol = entry/'fresh_v2/PROTOCOL.json'
value = json.loads((repository/protocol).read_text())
names = sorted(set(value['source_sha256']) | {str(protocol), str(entry/'fresh_protocol/PROTOCOL.json')})
package = output/'source_bundle.tar.xz'
with tarfile.open(package, 'w:xz', preset=9) as archive:
    for name in names:
        body = (repository/name).read_bytes()
        if name in value['source_sha256']:
            assert hashlib.sha256(body).hexdigest() == value['source_sha256'][name]
        info = tarfile.TarInfo(name)
        info.size, info.mode, info.mtime = len(body), 0o644, 0
        archive.addfile(info, io.BytesIO(body))
digest = hashlib.sha256(package.read_bytes()).hexdigest()
blob = base64.b64encode(package.read_bytes()).decode()
template = '''import base64, hashlib, io, json, os, pathlib, platform, subprocess, sys, tarfile, tempfile, time, traceback
BLOB = {blob!r}
EXPECTED = {digest!r}
SEEDS = {seeds!r}
raw = base64.b64decode(BLOB)
assert hashlib.sha256(raw).hexdigest() == EXPECTED
root = pathlib.Path.cwd()
temporary = pathlib.Path(tempfile.mkdtemp(prefix="hepta-clock-v2-", dir="/tmp"))
work, training = temporary/"source", temporary/"training"
work.mkdir(); training.mkdir()
with tarfile.open(fileobj=io.BytesIO(raw), mode="r:xz") as archive:
    archive.extractall(work, filter="data")
env = os.environ.copy()
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[name] = "1"
entry = pathlib.Path("qualification/hcsn_continuation_20261207/clock_sensitivity")
result = {{"package_sha256": EXPECTED, "protocol_sha256": "0eb6bf046f51488da5fc015ddeb598fa080dce391335b178584ad29651e33720", "model_seeds": SEEDS, "python": platform.python_version(), "phase": "training_validation_v2", "confirmation_accessed": False, "shards": []}}
began = time.perf_counter()
try:
    for seed in SEEDS:
        output = training/("seed_"+str(seed))
        command = [sys.executable, str(entry/"train_v2.py"), "train", "--model-seed", str(seed), "--protocol", str(entry/"fresh_v2/PROTOCOL.json"), "--output", str(output)]
        completed = subprocess.run(command, cwd=work, env=env, text=True, capture_output=True, timeout=750)
        record = {{"model_seed": seed, "command": command, "exit_code": completed.returncode, "stdout": completed.stdout, "stderr": completed.stderr}}
        if (output/"FIT.json").exists():
            fit = json.loads((output/"FIT.json").read_text())
            record.update(encoder_calls=fit["encoder_calls"], head_fits=fit["head_fits"], fit_seconds=fit["seconds"], fit_sha256=hashlib.sha256((output/"FIT.json").read_bytes()).hexdigest(), seal_sha256=hashlib.sha256((output/"SEAL.json").read_bytes()).hexdigest())
            record["selected"] = [{{"profile": v["profile"], "arm": v["arm"], "ordinary": v["grid"][v["ordinary_index"]], "stable": v["grid"][v["stable_index"]]}} for v in fit["selection"]]
            record["backend"] = json.loads((output/"START.json").read_text())["backend"]
        result["shards"].append(record)
        print(json.dumps({{k:v for k,v in record.items() if k not in ("selected", "backend")}}, allow_nan=False), flush=True)
        if completed.returncode:
            break
except Exception as error:
    result.update(error=repr(error), traceback=traceback.format_exc())
finally:
    result["seconds"] = time.perf_counter()-began
    result["all_shards_succeeded"] = len(result["shards"]) == len(SEEDS) and all(v["exit_code"] == 0 for v in result["shards"])
    with tarfile.open(root/"evidence.tar.gz", "w:gz") as archive:
        for folder in sorted(training.glob("seed_*")):
            archive.add(folder, arcname=folder.name)
    result["evidence_sha256"] = hashlib.sha256((root/"evidence.tar.gz").read_bytes()).hexdigest()
    result["evidence_bytes"] = (root/"evidence.tar.gz").stat().st_size
    (root/"result.json").write_text(json.dumps(result, indent=2, allow_nan=False)+"\\n")
print(json.dumps({{k:v for k,v in result.items() if k != "shards"}}, allow_nan=False))
'''
requests = []
for label, seeds in zip('abc', ((860201,860203),(860209,860213),(860221,860239))):
    source = output/f'clock_v2_train_{label}.py'
    source.write_text(template.format(blob=blob, digest=digest, seeds=seeds))
    assert source.stat().st_size < 180*1024
    requests.append(dict(request_id=f'hepta-cells-ca1a-clock-v2-train-{label}', seeds=seeds,
        source=source.name, source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        source_bytes=source.stat().st_size, provider='kaggle', accelerator='cpu', timeout=1800,
        artifacts=['result.json','evidence.tar.gz']))
(output/'REQUESTS.json').write_text(json.dumps(dict(package_sha256=digest,
    package_bytes=package.stat().st_size, protocol_sha256=hashlib.sha256((repository/protocol).read_bytes()).hexdigest(),
    requests=requests), indent=2)+'\n')
print((output/'REQUESTS.json').read_text())
