"""Run the frozen saved-output utility analysis once and preserve actual receipts."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time

ROOT = Path("/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/equal_nfe_integrators_v1/utility_catalogue_v1")
BINDING = json.loads("{\"source_commit\":\"5d5b19a03194377b287c86237f0760f9987163bf\",\"files\":{\"DERIVATION_ZH.md\":\"fbaa168b16d819fe27750bb537edff5ed38e016f48a4a07063e624821218c616\",\"PROTOCOL.json\":\"7c79ec8bb52062a9f8c6629b6fa8a1f8481b0bd3386ddf9c2164ea2bbec44f21\",\"catalogue.py\":\"2084c6c2d7f9185730d1d5e3803c1fcfd5780276f0f8c861f53703fb768d48bb\"},\"readback\":[{\"name\":\"DERIVATION_ZH.md\",\"git_blob\":\"e8dfa441849ec10ddc2a399331771530af324a63\",\"sha256\":\"fbaa168b16d819fe27750bb537edff5ed38e016f48a4a07063e624821218c616\",\"exact\":true},{\"name\":\"PROTOCOL.json\",\"git_blob\":\"459dfeba29a55a72415727097802549d6c4ebada\",\"sha256\":\"7c79ec8bb52062a9f8c6629b6fa8a1f8481b0bd3386ddf9c2164ea2bbec44f21\",\"exact\":true},{\"name\":\"catalogue.py\",\"git_blob\":\"824677c600a243f1bc69146a30436952a4b92f76\",\"sha256\":\"2084c6c2d7f9185730d1d5e3803c1fcfd5780276f0f8c861f53703fb768d48bb\",\"exact\":true}]}")
if sys.version_info[:3] != (3, 12, 16):
    raise RuntimeError("Exact registered Python required")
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
args = [sys.executable, "-B", str(ROOT / "catalogue.py"), "--source-commit", BINDING["source_commit"], "--input", str(ROOT.parent / "independent_review/results_v1/RESULT.json"), "--output", str(ROOT / "results_v1")]
env = os.environ.copy()
env["PYTHONDONTWRITEBYTECODE"] = "1"
record = {"source_commit": BINDING["source_commit"], "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "command": args, "outer_wall_seconds": 180, "per_process_cpu_soft_seconds": 120, "per_process_cpu_hard_seconds": 120, "per_process_address_space_bytes": 1073741824, "source_before_sha256": BINDING["files"]}
(execution / "START.json").write_text(json.dumps(record, indent=2) + "\n")
def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))
clock = time.perf_counter()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out = False
with (execution / "STDOUT.raw.txt").open("xb") as out, (execution / "STDERR.raw.txt").open("xb") as err:
    try:
        done = subprocess.run(args, cwd=ROOT, env=env, stdout=out, stderr=err, timeout=180, preexec_fn=limits)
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

