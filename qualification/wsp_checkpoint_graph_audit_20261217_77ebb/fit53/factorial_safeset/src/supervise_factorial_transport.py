"""Transport-only disk/time supervisor for one already frozen local scientific run.
Does not change model, protocol, seeds, selections, solver, or input bytes.
"""
from pathlib import Path
import datetime,hashlib,json,os,shutil,signal,subprocess,sys,time
ROOT=Path(__file__).resolve().parents[1]
SCIENCE=ROOT/"src/run_factorial_safeset.py"
PROTOCOL=ROOT/"FACTORIAL_SAFESET_PROTOCOL_FROZEN.json"
OUTPUT=ROOT/"factorial_safeset_v1"
RECEIPT=ROOT/"FACTORIAL_TRANSPORT_RECEIPT.json"
if RECEIPT.exists() or OUTPUT.exists():raise SystemExit("Refuse replay: receipt or scientific output already exists.")
p=json.loads(PROTOCOL.read_text());source=hashlib.sha256(SCIENCE.read_bytes()).hexdigest()
if source!=p["runner_sha256"]:raise SystemExit("Frozen scientific source mismatch.")
limits=dict(minimum_start_free_bytes=70*1024**2,minimum_remaining_free_bytes=20*1024**2,
            maximum_output_bytes=50*1024**2,wall_seconds=900)
record=dict(schema="factorial-transport-supervisor-v1",created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    source_sha256=source,protocol_sha256=hashlib.sha256(PROTOCOL.read_bytes()).hexdigest(),
    supervisor_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),limits=limits,
    start_free_bytes=shutil.disk_usage(ROOT).free,science_started=False,no_scientific_change=True)
def persist():
    # Every status preserves the same operation identity and uses one local receipt.
    temporary=RECEIPT.with_suffix(".tmp")
    temporary.write_text(json.dumps(record,sort_keys=True,indent=2)+"\n");temporary.replace(RECEIPT)
if record["start_free_bytes"]<limits["minimum_start_free_bytes"]:
    record["status"]="DISK_PREFLIGHT_FAILED";persist();raise SystemExit(75)
persist();start=time.monotonic()
child=subprocess.Popen([sys.executable,str(SCIENCE)],cwd=ROOT,start_new_session=True)
record.update(science_started=True,child_pid=child.pid,launch_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());persist()
max_output=0;min_free=record["start_free_bytes"];reason=None
while child.poll() is None:
    total=sum(p.stat().st_size for p in OUTPUT.rglob("*") if p.is_file()) if OUTPUT.exists() else 0
    free=shutil.disk_usage(ROOT).free;max_output=max(max_output,total);min_free=min(min_free,free)
    if total>limits["maximum_output_bytes"]:reason="OUTPUT_BYTE_BUDGET"
    elif free<limits["minimum_remaining_free_bytes"]:reason="REMAINING_DISK_BUDGET"
    elif time.monotonic()-start>limits["wall_seconds"]:reason="TRANSPORT_WALL_BUDGET"
    if reason:
        os.killpg(child.pid,signal.SIGTERM)
        try:child.wait(timeout=5)
        except subprocess.TimeoutExpired:os.killpg(child.pid,signal.SIGKILL);child.wait()
        break
    time.sleep(.5)
code=child.wait()
total=sum(p.stat().st_size for p in OUTPUT.rglob("*") if p.is_file()) if OUTPUT.exists() else 0
record.update(status="SUPERVISOR_ABORTED" if reason else "COMPLETED" if code==0 else "SCIENCE_EXIT_FAILED",
    abort_reason=reason,exit_code=code,wall_seconds=time.monotonic()-start,
    maximum_observed_output_bytes=max(max_output,total),minimum_observed_free_bytes=min_free,
    end_free_bytes=shutil.disk_usage(ROOT).free,all_partial_files_preserved=True,
    finished_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
persist();print(json.dumps(record))
raise SystemExit(code if code>=0 else 128-code)

