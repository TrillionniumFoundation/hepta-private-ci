import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time
from datetime import datetime, timezone

ROOT = Path("/workspace/scratch/fadf42de35d0")
REPO = ROOT / "final-source"
ATTEMPT = ROOT / "final-attempt-v1"
INPUT_COMMIT = "84b0c94271a07d4cd2b1ee43d6e153dd451f6cfa"
INPUT_PREFIX = "qualification/digits-uci-input-freeze-20261130/"
PUBLICATION = "6b7d2311ebdb9ce29625a193d17c244f01ebac02"
SOURCE = "30d4f13e517ffad9e72efd46b8f63c6517e74250"
SELECTED = "e6dac557c9d1bdc892b512dfe972ba95a754ce2bd006f98ac6de3caffe91992f"

def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO)

def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")

assert git("rev-parse", "HEAD").decode().strip() == SOURCE
assert git("status", "--porcelain") == b""
assert not (ROOT / "final-publication" / ("FINAL_CONSUMED_" + SELECTED + ".json")).exists()
assert json.loads((ROOT / "ROOT_DEVELOPMENT_READBACK.json").read_text())["verifier_returncode"] == 0
ATTEMPT.mkdir(exist_ok=False)
inputs = ATTEMPT / "inputs"
inputs.mkdir()
script = git("show", INPUT_COMMIT + ":" + INPUT_PREFIX + "freeze_inputs.py")
expected = json.loads(git("show", INPUT_COMMIT + ":" + INPUT_PREFIX + "MANIFEST.json"))["files"]
assert hashlib.sha256(script).hexdigest() == expected["freeze_inputs.py"]["sha256"]
with (inputs / "freeze_inputs.py").open("xb") as stream:
    stream.write(script)
save(ATTEMPT / "ATTEMPT_START.json", dict(attempt_id="calibrated-final-e6dac557c9d1-20261201-fadf-v1",
     coordinator_commit="73eb55e8be7f625de3c001a90fec87930b9b26c5", source=SOURCE,
     publication_commit=PUBLICATION, selected_sha256=SELECTED,
     started_utc=datetime.now(timezone.utc).isoformat(), native_executions_started=0,
     inputs_reconstruction_started=False, authority="DENY_ALL", adoption=False, reward=False))
command = [sys.executable, "-B", str(inputs / "freeze_inputs.py")]
start = time.monotonic()
with (ATTEMPT / "input-reconstruction.log").open("xb") as log:
    result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
save(ATTEMPT / "INPUT_RECONSTRUCTION_COMMAND.json", dict(argv=command, returncode=result.returncode,
     wall_seconds=time.monotonic()-start, native_model_executions=0,
     log_sha256=hashlib.sha256((ATTEMPT / "input-reconstruction.log").read_bytes()).hexdigest()))
assert result.returncode == 0, "Original input reconstruction failed; preserve this attempt."
verified = {}
for name in ["freeze_inputs.py", "optdigits.tra", "optdigits.tes", "optdigits.names",
             "digits.csv.gz", "EXCLUSIONS.json", "UCI_FINAL_ROWS.json"]:
    raw = (inputs / name).read_bytes()
    observed = dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    assert observed == expected[name], name
    verified[name] = observed
assert verified["UCI_FINAL_ROWS.json"]["sha256"] == "a7229c5b6dc2a0fd6c4c872cd3577f3e5b893f44f5f1fe4336e6a9d692997dd3"
save(ATTEMPT / "INPUT_BYTES_VERIFIED.json", dict(input_commit=INPUT_COMMIT, files=verified,
     model_executions=0, predictions_computed=False))
assert git("status", "--porcelain") == b""
native = ROOT / "original-digits-kernel-router"
assert hashlib.sha256(native.read_bytes()).hexdigest() == "acc69d9d3eef03a0f8150ee3770c4cc0b6a9437ece4bded367d7a2747e455eaa"
command = [sys.executable, "-B", "qualification/dense-calibrated-router-20261201/evaluate_final.py",
           "--selection", str(ROOT / "final-publication/development"),
           "--router", str(native), "--final-pool", str(inputs / "UCI_FINAL_ROWS.json"),
           "--output", str(ATTEMPT / "final"), "--expected-source", SOURCE,
           "--publication-commit", PUBLICATION, "--selected-sha256", SELECTED]
save(ATTEMPT / "FINAL_COMMAND_INTENT.json", dict(argv=command, cwd=str(REPO),
     started_utc=datetime.now(timezone.utc).isoformat(), repeat_allowed=False))
before = resource.getrusage(resource.RUSAGE_CHILDREN)
start = time.monotonic()
with (ATTEMPT / "final-evaluation.log").open("xb") as log:
    result = subprocess.run(command, cwd=REPO, stdout=log, stderr=subprocess.STDOUT)
after = resource.getrusage(resource.RUSAGE_CHILDREN)
save(ATTEMPT / "FINAL_COMMAND_RESULT.json", dict(argv=command, returncode=result.returncode,
     wall_seconds=time.monotonic()-start, child_cpu_seconds=after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime,
     log_sha256=hashlib.sha256((ATTEMPT / "final-evaluation.log").read_bytes()).hexdigest(),
     source_clean=(git("status", "--porcelain") == b""), repeat_allowed=False))
print((ATTEMPT / "final-evaluation.log").read_text(), end="")
if (ATTEMPT / "final/RESULT.json").exists():
    parsed = json.loads((ATTEMPT / "final/RESULT.json").read_text())
    print(json.dumps({key:parsed[key] for key in ["experiment_completed", "primary_gate_passed", "primary",
        "candidate", "threshold_q24", "native_controls_passed", "final_pool_consumed",
        "adoption", "reward", "proof_of_useful_work_established"]}, indent=2))
sys.exit(result.returncode)

