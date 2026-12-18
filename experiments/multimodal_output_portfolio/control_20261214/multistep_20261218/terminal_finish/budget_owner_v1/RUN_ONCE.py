"""Run the frozen shared-owner contracts once, retaining actual external receipts."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path("/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/budget_owner_v1")
BINDING = json.loads("{\"source_commit\":\"8806759cff956b29004f8f76fea5afb338e25a45\",\"files\":{\"DESIGN_ZH.md\":\"b90c3e1e2ac37b6ee901937d4d2a8755c7e193372a32f1371f1578e2fa8f36b5\",\"PROTOCOL.json\":\"ec9c113f0f3fd1071df97cb41f9cd9a90754e6a670754bd25f3a33af550da5ab\",\"contract_checks.py\":\"2de0ece68521361429701bf78f4bcfe2834761ca8fcba99eafbf09b5d2fb9591\",\"owner.py\":\"f29bcfb735ff40b9c516315ba1ee94e51b5cf7f5635927fa8a4aad41bdf70930\",\"verify.py\":\"ff36cf6df9318f160fcafb6782ec040466921aea9b31d878d832234872ee2936\"},\"readback\":[{\"name\":\"DESIGN_ZH.md\",\"git_blob\":\"f420ffd604ab9613a0950033b47f429a0c399e25\",\"sha256\":\"b90c3e1e2ac37b6ee901937d4d2a8755c7e193372a32f1371f1578e2fa8f36b5\",\"exact\":true},{\"name\":\"PROTOCOL.json\",\"git_blob\":\"75311819321a3d3e81f18f485a8dbd2f54cadab8\",\"sha256\":\"ec9c113f0f3fd1071df97cb41f9cd9a90754e6a670754bd25f3a33af550da5ab\",\"exact\":true},{\"name\":\"contract_checks.py\",\"git_blob\":\"c1dc6ace3e88f5d7cac8baefbe119227973303f9\",\"sha256\":\"2de0ece68521361429701bf78f4bcfe2834761ca8fcba99eafbf09b5d2fb9591\",\"exact\":true},{\"name\":\"owner.py\",\"git_blob\":\"d996e5914e52bc479d8919493af649fc98f085d6\",\"sha256\":\"f29bcfb735ff40b9c516315ba1ee94e51b5cf7f5635927fa8a4aad41bdf70930\",\"exact\":true},{\"name\":\"verify.py\",\"git_blob\":\"b3d9d6eed9a1bd89a52fdb6ca537e0a7185c44bd\",\"sha256\":\"ff36cf6df9318f160fcafb6782ec040466921aea9b31d878d832234872ee2936\",\"exact\":true}]}")
execution = ROOT / "execution_v1"
execution.mkdir(exist_ok=False)
def hashes():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in BINDING["files"]}
with (execution / "CLAIM.json").open("x") as stream:
    json.dump({"source_commit": BINDING["source_commit"], "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}, stream, indent=2)
    stream.write("\n")
if hashes() != BINDING["files"]:
    raise RuntimeError("Actual source differs from the published source")
(execution / "SOURCE_VERIFICATION.json").write_text(json.dumps(BINDING, indent=2) + "\n")
args = [sys.executable, "-B", str(ROOT / "verify.py"), "--published-commit", BINDING["source_commit"], "--output", str(ROOT / "results_v1")]
env = os.environ.copy()
env["PYTHONDONTWRITEBYTECODE"] = "1"
record = {"source_commit": BINDING["source_commit"], "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "command": args, "outer_wall_seconds": 30, "per_process_cpu_soft_seconds": 10, "per_process_cpu_hard_seconds": 12, "per_process_address_space_bytes": 536870912, "source_before_sha256": BINDING["files"]}
(execution / "START.json").write_text(json.dumps(record, indent=2) + "\n")
def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 12))
    resource.setrlimit(resource.RLIMIT_AS, (536870912, 536870912))
clock = time.perf_counter()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out = False
with (execution / "STDOUT.raw.txt").open("xb") as out, (execution / "STDERR.raw.txt").open("xb") as err:
    try:
        done = subprocess.run(args, cwd=ROOT, env=env, stdout=out, stderr=err, timeout=30, preexec_fn=limits)
        code = done.returncode
    except subprocess.TimeoutExpired:
        code, timed_out = 124, True
after = resource.getrusage(resource.RUSAGE_CHILDREN)
final = hashes()
record.update(completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(), wall_seconds=time.perf_counter() - clock, exit_code=code, timed_out=timed_out, child_user_cpu_seconds=after.ru_utime-before.ru_utime, child_system_cpu_seconds=after.ru_stime-before.ru_stime, child_peak_rss_kib=after.ru_maxrss, source_unchanged=final==BINDING["files"], source_after_sha256=final)
(execution / "END.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record))
print((execution / "STDOUT.raw.txt").read_text())
print((execution / "STDERR.raw.txt").read_text())
raise SystemExit(code if record["source_unchanged"] else 125)
