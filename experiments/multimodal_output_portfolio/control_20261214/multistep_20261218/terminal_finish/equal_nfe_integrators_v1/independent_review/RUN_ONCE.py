"""Run the frozen independent artifact reader once, preserving outer receipts."""
import datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time
import traceback

ROOT = Path("/workspace/scratch/81f07e346b54/ndu_publish_81f0/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/equal_nfe_integrators_v1/independent_review")
BINDING = json.loads("{\"source_commit\":\"6ab34ced31815bb7d690766c48acd11530eb9abf\",\"files\":{\"README_ZH.md\":\"b2c056a33b08bb1c8607c64ee965dd369eb8ac7dea5df72733abca6eb5ee89b8\",\"audit_accounts.py\":\"e593da7b09fc810c5c806586790a4fe64e5149b93854e3a436173de47e5c166d\",\"audit_equal.py\":\"55071b717a066bc703cd4df1749e582104be7791ee4d75549d78aba006eedae2\",\"audit_io.py\":\"73cfbd9c46d5d5578147212f895250bee6a2dda6c9b1abfb9a6d083f7cc68280\",\"audit_metrics.py\":\"2255de6ffbf55594254952a23fc7969e9c0371b42ae83f14aed9f98f2d973aad\",\"audit_paths.py\":\"2a1d034e17970cab801d07a3471c393fab3261ebbefdf8920795818b1fc3ab5b\",\"audit_quality.py\":\"e6a9034d51c6571a57efbb7774f9b36e13cae6e1eb278466ffab47b7b66f334a\",\"PROTOCOL.json\":\"bb4d553bd89b8201d4482098971831b5d2dea8b8abd8e7ce51436903a627ca5c\"},\"readback\":[{\"name\":\"PROTOCOL.json\",\"git_blob\":\"6a5c898015fcf7f319b6697302c5f1387c4dd9ed\",\"actual\":\"6a5c898015fcf7f319b6697302c5f1387c4dd9ed\",\"exact\":true},{\"name\":\"README_ZH.md\",\"git_blob\":\"0561adf82f5c1fbffda92dbb5cc1bbd3749e3424\",\"actual\":\"0561adf82f5c1fbffda92dbb5cc1bbd3749e3424\",\"exact\":true},{\"name\":\"audit_accounts.py\",\"git_blob\":\"e55c6d95ee00cebc000350c999a29f79adb9a5fe\",\"actual\":\"e55c6d95ee00cebc000350c999a29f79adb9a5fe\",\"exact\":true},{\"name\":\"audit_equal.py\",\"git_blob\":\"bb93c2428ebc72c46eb4c6ff994b9f705dc898ec\",\"actual\":\"bb93c2428ebc72c46eb4c6ff994b9f705dc898ec\",\"exact\":true},{\"name\":\"audit_io.py\",\"git_blob\":\"9a5795c30d513e68d0b5ad13f7dac4faa25985e5\",\"actual\":\"9a5795c30d513e68d0b5ad13f7dac4faa25985e5\",\"exact\":true},{\"name\":\"audit_metrics.py\",\"git_blob\":\"5c24370effb9000c9d8864e8c4f2fbfbed7377f9\",\"actual\":\"5c24370effb9000c9d8864e8c4f2fbfbed7377f9\",\"exact\":true},{\"name\":\"audit_paths.py\",\"git_blob\":\"e6d7ba1485ece6a2f78574dc73d0ed9ea0d4bd1e\",\"actual\":\"e6d7ba1485ece6a2f78574dc73d0ed9ea0d4bd1e\",\"exact\":true},{\"name\":\"audit_quality.py\",\"git_blob\":\"8ebde7647f1edbf8d32f10160c8b1feb5c6104f5\",\"actual\":\"8ebde7647f1edbf8d32f10160c8b1feb5c6104f5\",\"exact\":true}],\"original_archive\":{\"commit\":\"acaccea1e63168cf3ba8e34062d1ed01dd9b5680\",\"git_blob\":\"bfe442b24ff9c9acc69a1e1ee9d12f6b697c3428\",\"sha256\":\"acd5fabdc69c119d8969a692636c8d0e8c3424294c5c9e90a1b6eb65a1564045\",\"bytes\":10244627}}")
execution = ROOT / "execution_v1"
execution.mkdir(exist_ok=False)
with (execution / "CLAIM.json").open("x") as stream:
    json.dump({"source_commit": BINDING["source_commit"], "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat()}, stream, indent=2)
    stream.write("\n")

def source_hashes():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in BINDING["files"]}

if source_hashes() != BINDING["files"]:
    raise RuntimeError("Local reader source differs from published immutable source")
materialized = json.loads((ROOT / "INPUT_MATERIALIZATION.json").read_text())
if (materialized["archive_sha256"] != BINDING["original_archive"]["sha256"]
        or materialized["archive_git_blob"] != BINDING["original_archive"]["git_blob"]):
    raise RuntimeError("Materialized input identity differs")
archive = ROOT.parent / "ORIGINAL_RESULTS.zip"
if hashlib.sha256(archive.read_bytes()).hexdigest() != BINDING["original_archive"]["sha256"]:
    raise RuntimeError("Original full archive changed")
old = Path("/workspace/scratch/81f07e346b54/natural36_audit/experiments/multimodal_output_portfolio/control/real_backbone/muni_natural_features")
actual = ROOT.parent / "original_extracted_v1"
args = [
    sys.executable, "-B", str(ROOT / "audit_equal.py"),
    "--results", str(actual / "results"),
    "--manifest-sha256", "a726dec0889765413e7927b07f44fbcdc842819c20d41324ffa5fb36a74b51e3",
    "--source-binding", str(actual / "SOURCE_BINDING.json"),
    "--source-binding-sha256", "28327b553675a42bcd89d474c799eaf0534b338966e1df538a2ae9a00285b3b2",
    "--original-root", str(old / "desktop_admission_v3/results/desktop_science_20261217_v1"),
    "--prefix-bundle", str(old / "shared_prefix_20261218/independent_v2/results/ORIGINAL_RESULTS.zip"),
    "--finish-outputs", "/workspace/scratch/81f07e346b54/actor_recovery/experiments/multimodal_output_portfolio/control_20261214/multistep_20261218/terminal_finish/results_v1/OUTPUTS.npz",
    "--source-commit", BINDING["source_commit"],
    "--output", str(ROOT / "results_v1"),
]
env = os.environ.copy()
for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    env[name] = "1"
env["PYTHONDONTWRITEBYTECODE"] = "1"
(execution / "SOURCE_VERIFICATION.json").write_text(json.dumps(BINDING, indent=2) + "\n")
record = {
    "source_commit": BINDING["source_commit"],
    "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    "command": args, "source_before_sha256": BINDING["files"],
    "wrapper_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    "outer_wall_seconds": 210, "per_process_cpu_seconds": 180,
    "per_process_address_space_bytes": 1073741824, "blas_threads": 1,
    "input_archive_sha256": BINDING["original_archive"]["sha256"],
    "model_execution_authorized": False,
}
(execution / "START.json").write_text(json.dumps(record, indent=2) + "\n")

def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (180, 180))
    resource.setrlimit(resource.RLIMIT_AS, (1073741824, 1073741824))

clock = time.perf_counter()
before = resource.getrusage(resource.RUSAGE_CHILDREN)
timed_out, fatal = False, None
with (execution / "STDOUT.raw.txt").open("xb") as out, (execution / "STDERR.raw.txt").open("xb") as err:
    try:
        completed = subprocess.run(args, cwd=ROOT, env=env, stdout=out, stderr=err, timeout=210, preexec_fn=limits)
        code = completed.returncode
    except subprocess.TimeoutExpired:
        code, timed_out = 124, True
    except BaseException:
        code, fatal = 125, traceback.format_exc()
after = resource.getrusage(resource.RUSAGE_CHILDREN)
final_hashes = source_hashes()
record.update(
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    exit_code=code, timed_out=timed_out, outer_fatal=fatal,
    wall_seconds=time.perf_counter() - clock,
    child_user_cpu_seconds=after.ru_utime-before.ru_utime,
    child_system_cpu_seconds=after.ru_stime-before.ru_stime,
    child_peak_rss_kib=after.ru_maxrss,
    source_unchanged=final_hashes==BINDING["files"],
    source_after_sha256=final_hashes,
)
(execution / "END.json").write_text(json.dumps(record, indent=2) + "\n")
print(json.dumps(record))
print((execution / "STDOUT.raw.txt").read_text())
print((execution / "STDERR.raw.txt").read_text())
raise SystemExit(code if record["source_unchanged"] else 126)

