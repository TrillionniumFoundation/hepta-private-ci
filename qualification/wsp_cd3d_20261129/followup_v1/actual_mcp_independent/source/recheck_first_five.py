#!/usr/bin/env python3
"""Three numeric rechecks of archived actual phases; no model code or controls."""
import base64, hashlib, json, os, resource, signal, stat, subprocess, sys, time
from pathlib import Path

JOBS = json.loads(base64.b64decode("W3sibmFtZSI6ImNvbXBsZXRlIiwib3JpZ2luYWxfcHJvY2Vzc19wYXRoIjoiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL2V2aWRlbmNlL2NvbXBsZXRlLWdvbGRlbi1wcm9jZXNzLmpzb24iLCJvcmlnaW5hbF9wcm9jZXNzX2J5dGVzIjoxOTQxLCJvcmlnaW5hbF9wcm9jZXNzX3NoYTI1NiI6IjFmNzE5NTgyNmJiZTNkZWNiYjRmMjAzMDdmNWMyYjAyODMzNzdmMjExODEyNWMyYjViNDIyYzBjN2ZjOWNjMmQiLCJhcmd2IjpbIi91c3IvYmluL3B5dGhvbjMuMTQiLCItSSIsIi1CIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3RleHRfZ29sZGVuX2NoZWNrZXJfdjNfcXVhbGlmaWNhdGlvbi9jaGVja190ZXh0X2dvbGRlbl92My5weSIsIi0tYmFzZWxpbmUtbnB6IiwiL2hvbWUvcWlhbi1xaS8ubG9jYWwvc3RhdGUvaGVwdGEtd3NwLWF2dGV4dC1jZDNkLTIwMjYxMTI4L3dvcmtzcGFjZS9yZXNlYXJjaF9yZXByby9oZXB0YV9mdWxsX2VuY29kZXJfZm9yd2FyZF92MS9yZXN1bHRzL0JBU0VMSU5FX1RSQUNFLm5weiIsIi0tb3V0cHV0IiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL2V2aWRlbmNlL2NvbXBsZXRlLWdvbGRlbi5qc29uIiwiLS1jYW5kaWRhdGUtbnB6IiwiL2hvbWUvcWlhbi1xaS8ubG9jYWwvc3RhdGUvaGVwdGEtd3NwLWF2dGV4dC1jZDNkLTIwMjYxMTI4L3dvcmtzcGFjZS9yZXNlYXJjaF9yZXByby9oZXB0YV9mdWxsX2VuY29kZXJfZm9yd2FyZF92MS9yZXN1bHRzL3ByZWRpY3RpdmVfemVyb19yZXBhcmFtZXRlcml6YXRpb25fT1VUUFVULm5weiIsIi0tcGFyZW50LXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS84OGJkMWI5YjY5YTlmNTM2NDJlYjUwNDFiNTcxZTA1NWQ5MzZiMDNiNjEyN2JhNDc5ZTllNmMwNDczZWE4NjJlL2F2dGV4dC1wYXJlbnQtcmVzdWx0Lmpzb24iLCItLXBhcmVudC1zaGEyNTYiLCI4NjQ4MWQwODZiNjdhZGU1OTgzZDk3OTAyMmFiMTI3YjM3MTIzY2ZkYzgyM2UzYTBhYTQyYjg0MTNhZGQ3MTY2IiwiLS1jYW5kaWRhdGUtcGhhc2UiLCIvaG9tZS9xaWFuLXFpL3dzcC1ydW50aW1lLWNkM2QtMjAyNjExMjgvcnVudGltZV9hdnRleHRfcmVzdW1lX3Y0L2FjdHVhbF9leGVjdXRpb25fdjEvc3RhdGUvd2VpZ2h0LWNvaG9ydC1qb3VybmFsLXYxLzg4YmQxYjliNjlhOWY1MzY0MmViNTA0MWI1NzFlMDU1ZDkzNmIwM2I2MTI3YmE0NzllOWU2YzA0NzNlYTg2MmUvYXZ0ZXh0LWNhbmRpZGF0ZS1yZXN1bHQuanNvbiIsIi0tY2FuZGlkYXRlLXNoYTI1NiIsIjg5MzUxNzVjMmVjNGRmNmExMTg2Zjg2ZTJiZWUwNGIyNjE5OWQ4ZDY1MzczNGRjZGQ0NmM5MjA0NGNmNjc5YmQiLCItLXJlc3RvcmVkLXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS84OGJkMWI5YjY5YTlmNTM2NDJlYjUwNDFiNTcxZTA1NWQ5MzZiMDNiNjEyN2JhNDc5ZTllNmMwNDczZWE4NjJlL2F2dGV4dC1yZXN0b3JlZC1yZXN1bHQuanNvbiIsIi0tcmVzdG9yZWQtc2hhMjU2IiwiZDQwMzY3MWQwNTM5YjQ1YTZhZDJmNTM5ODc5OGY4MGMxYjY3NzFmZTA2YTJiMjA1MmYxNWNkNzJjNzFmZWJlZSJdLCJleHBlY3RlZF9zY2FsYXJfY29tcGFyaXNvbnMiOjEyNjcyMH0seyJuYW1lIjoiY2FuZGlkYXRlX2NyYXNoIiwib3JpZ2luYWxfcHJvY2Vzc19wYXRoIjoiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL2V2aWRlbmNlL2NhbmRpZGF0ZV9jcmFzaC1nb2xkZW4tcHJvY2Vzcy5qc29uIiwib3JpZ2luYWxfcHJvY2Vzc19ieXRlcyI6MTU1OCwib3JpZ2luYWxfcHJvY2Vzc19zaGEyNTYiOiI0ZGFhMzBmNTBkNzM1NDZmNWMzZjAwYzYyYjcyNmEzMmQxMTVmOTE2MWI5ZjJlNGQwNzc0YjA5ODVlYzUwM2Y2IiwiYXJndiI6WyIvdXNyL2Jpbi9weXRob24zLjE0IiwiLUkiLCItQiIsIi9ob21lL3FpYW4tcWkvd3NwLXJ1bnRpbWUtY2QzZC0yMDI2MTEyOC90ZXh0X2dvbGRlbl9jaGVja2VyX3YzX3F1YWxpZmljYXRpb24vY2hlY2tfdGV4dF9nb2xkZW5fdjMucHkiLCItLWJhc2VsaW5lLW5weiIsIi9ob21lL3FpYW4tcWkvLmxvY2FsL3N0YXRlL2hlcHRhLXdzcC1hdnRleHQtY2QzZC0yMDI2MTEyOC93b3Jrc3BhY2UvcmVzZWFyY2hfcmVwcm8vaGVwdGFfZnVsbF9lbmNvZGVyX2ZvcndhcmRfdjEvcmVzdWx0cy9CQVNFTElORV9UUkFDRS5ucHoiLCItLW91dHB1dCIsIi9ob21lL3FpYW4tcWkvd3NwLXJ1bnRpbWUtY2QzZC0yMDI2MTEyOC9ydW50aW1lX2F2dGV4dF9yZXN1bWVfdjQvYWN0dWFsX2V4ZWN1dGlvbl92MS9ldmlkZW5jZS9jYW5kaWRhdGVfY3Jhc2gtZ29sZGVuLmpzb24iLCItLXNpbmdsZS1waGFzZS1yb2xlIiwicmVzdG9yZWQiLCItLXNpbmdsZS1waGFzZSIsIi9ob21lL3FpYW4tcWkvd3NwLXJ1bnRpbWUtY2QzZC0yMDI2MTEyOC9ydW50aW1lX2F2dGV4dF9yZXN1bWVfdjQvYWN0dWFsX2V4ZWN1dGlvbl92MS9zdGF0ZS93ZWlnaHQtY29ob3J0LWpvdXJuYWwtdjEvZTM1MzVkZDY0OGEzMDNiNWRjNDNhNzc0OTljZTc0MTIyYzY1YjVlNDNmZDBhNWI2YjRjN2YzNGUzZDY5NDg3ZC9hdnRleHQtcmVzdG9yZWQtcmVzdWx0Lmpzb24iLCItLXNpbmdsZS1waGFzZS1zaGEyNTYiLCJiOTAwODZjOWU0Y2Y4ZjAxOTE0MDUzNGJhNTcwZDg0MjdlNGUyNTYzMzY5NzQ0MTZkNTk0NTJiNDY2YzFjZjkzIiwiLS1leHBlY3RlZC1qb3VybmFsLWlkIiwiZTM1MzVkZDY0OGEzMDNiNWRjNDNhNzc0OTljZTc0MTIyYzY1YjVlNDNmZDBhNWI2YjRjN2YzNGUzZDY5NDg3ZCIsIi0tZXhwZWN0ZWQtcGxhbi1zaGEyNTYiLCJmNTZmNGFiOTQwNDU5MWU4ZmZhMDY5N2ZkY2NlN2MwN2U1ZDNlZjMyOTExMmYxOGY0N2RhMDcyZTVhNzUyZTAyIiwiLS1leHBlY3RlZC1hdHRlbXB0LXNoYTI1NiIsImM4MzVkYTk3MmFhN2E3MDNiZmIxN2EyNWQyMGZlZjAxYmFjMDAyZTRhNjdjODc3MGQ1ZDQ2NWU1OGEwNzgwNGMiLCItLWV4cGVjdGVkLWV2YWx1YXRvci1zb3VyY2Utc2hhMjU2IiwiMTBmYmM1YzhkYWRiNzU4Y2Y1ZjllZTI0MmZhNTNmZjExNjhkMjBlMWM4Y2U0Y2ZiMDBlNDNmYmQwMjQ3OTVkZSJdLCJleHBlY3RlZF9zY2FsYXJfY29tcGFyaXNvbnMiOjUwNjg4fSx7Im5hbWUiOiJpbnZlcnNlX2NyYXNoIiwib3JpZ2luYWxfcHJvY2Vzc19wYXRoIjoiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL2V2aWRlbmNlL2ludmVyc2VfY3Jhc2gtZ29sZGVuLXByb2Nlc3MuanNvbiIsIm9yaWdpbmFsX3Byb2Nlc3NfYnl0ZXMiOjE1NTYsIm9yaWdpbmFsX3Byb2Nlc3Nfc2hhMjU2IjoiZThhM2JhNjViMmQ5NGM0NzNkZWIxNDhkODJmMTY2NWFkMDVhMTFkNmVlYWNjYTUzOTkyZDFhZThlYTA2ODA4ZSIsImFyZ3YiOlsiL3Vzci9iaW4vcHl0aG9uMy4xNCIsIi1JIiwiLUIiLCIvaG9tZS9xaWFuLXFpL3dzcC1ydW50aW1lLWNkM2QtMjAyNjExMjgvdGV4dF9nb2xkZW5fY2hlY2tlcl92M19xdWFsaWZpY2F0aW9uL2NoZWNrX3RleHRfZ29sZGVuX3YzLnB5IiwiLS1iYXNlbGluZS1ucHoiLCIvaG9tZS9xaWFuLXFpLy5sb2NhbC9zdGF0ZS9oZXB0YS13c3AtYXZ0ZXh0LWNkM2QtMjAyNjExMjgvd29ya3NwYWNlL3Jlc2VhcmNoX3JlcHJvL2hlcHRhX2Z1bGxfZW5jb2Rlcl9mb3J3YXJkX3YxL3Jlc3VsdHMvQkFTRUxJTkVfVFJBQ0UubnB6IiwiLS1vdXRwdXQiLCIvaG9tZS9xaWFuLXFpL3dzcC1ydW50aW1lLWNkM2QtMjAyNjExMjgvcnVudGltZV9hdnRleHRfcmVzdW1lX3Y0L2FjdHVhbF9leGVjdXRpb25fdjEvZXZpZGVuY2UvaW52ZXJzZV9jcmFzaC1nb2xkZW4uanNvbiIsIi0tc2luZ2xlLXBoYXNlLXJvbGUiLCJyZXN0b3JlZCIsIi0tc2luZ2xlLXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS9hZmY1NzQ0ODY5YWNlODRkZDIwMGRhYmZlM2FiNGZhN2NmYTc5NTY5YTk0NzdjNmVlNzE1YTYxYTQzYWNiMTAwL2F2dGV4dC1yZXN0b3JlZC1yZXN1bHQuanNvbiIsIi0tc2luZ2xlLXBoYXNlLXNoYTI1NiIsIjUxYTUyOTIzYjk5YjdmNTFhYzg3YzdhYTc2YTIzM2IzOWY3NWU2MWQ0M2ZjOWYzOTNhNDhiZjc3ODllYzA2NTkiLCItLWV4cGVjdGVkLWpvdXJuYWwtaWQiLCJhZmY1NzQ0ODY5YWNlODRkZDIwMGRhYmZlM2FiNGZhN2NmYTc5NTY5YTk0NzdjNmVlNzE1YTYxYTQzYWNiMTAwIiwiLS1leHBlY3RlZC1wbGFuLXNoYTI1NiIsIjlmN2FjOGE3NDdiODNhZGVkODdiNTc3MjNjNGQ1ZDY5M2E1MmQzODdjZmU5Y2E3ZTU4MGRiMTc3YWYwMzgzMDMiLCItLWV4cGVjdGVkLWF0dGVtcHQtc2hhMjU2IiwiNzMwNGZjNGQ2MDQwZjc5MmNlMTdkMTA4NDZiYzQyZTcxNjNiOWEwZDE5ZjEwMjQ3NzRkOGYyNzYyOTZhZDhkMCIsIi0tZXhwZWN0ZWQtZXZhbHVhdG9yLXNvdXJjZS1zaGEyNTYiLCIxMGZiYzVjOGRhZGI3NThjZjVmOWVlMjQyZmE1M2ZmMTE2OGQyMGUxYzhjZTRjZmIwMGU0M2ZiZDAyNDc5NWRlIl0sImV4cGVjdGVkX3NjYWxhcl9jb21wYXJpc29ucyI6NTA2ODh9XQ=="))
OUT = Path("/home/qian-qi/wsp-runtime-cd3d-20261128/runtime_avtext_resume_v4/actual_independent_golden_v1")
ACTUAL = Path("/home/qian-qi/wsp-runtime-cd3d-20261128/runtime_avtext_resume_v4/actual_execution_v1/evidence/RESULT.json")
ACTUAL_SHA = "97136496777764d0ac118fd4422ee3d721a9f9e16c85e8b198cc0c3731b8b964"
CHECKER = Path("/home/qian-qi/wsp-runtime-cd3d-20261128/text_golden_checker_v3_qualification/check_text_golden_v3.py")
CHECKER_SHA = "39b333861c66a7f0eb96677a5306e6681f92322fa4d53dca984bf87b37eba05f"
PYTHON_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
SCHEMA = "hepta.avtext.independent-text-golden-check.v3"

def require(test, message):
    if not test:
        raise ValueError(message)

def h(data):
    return hashlib.sha256(data).hexdigest()

def jb(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()

def pinned(path, expected_sha, expected_bytes):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    with os.fdopen(fd,"rb") as f:
        a=os.fstat(f.fileno())
        require(stat.S_ISREG(a.st_mode) and a.st_size==expected_bytes, "input length/type")
        raw=f.read(expected_bytes+1)
        b=os.fstat(f.fileno())
    ident=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    require(ident(a)==ident(b) and len(raw)==expected_bytes and h(raw)==expected_sha,
            "pinned input changed")
    return raw

def create(name, raw):
    path=OUT/name
    with path.open("xb") as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    fd=os.open(OUT,os.O_RDONLY|os.O_DIRECTORY)
    os.fsync(fd);os.close(fd)
    return {"name":name,"bytes":len(raw),"sha256":h(raw)}

def limits():
    resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(5,5))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def main():
    began=time.monotonic()
    resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(10,10))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    require(sys.version.split()[0]=="3.14.4", "Python version")
    pinned(Path(sys.executable).resolve(),PYTHON_SHA,7477160)
    pinned(CHECKER,CHECKER_SHA,29603)
    original=json.loads(pinned(ACTUAL,ACTUAL_SHA,136799))
    require(original["status"]=="PASS" and original["failure"] is None
            and original["cleanup_errors"]==[], "actual driver did not pass")
    for job in JOBS:
        source=json.loads(pinned(Path(job["original_process_path"]),
                                job["original_process_sha256"],job["original_process_bytes"]))
        require(source["argv"]==job["argv"] and source["exit_code"]==0, "original argv provenance")
        argv=job["argv"]
        require(argv[:4]==["/usr/bin/python3.14","-I","-B",str(CHECKER)], "non-checker executable")
        require("--self-test" not in argv and "--qualify-goldens" not in argv, "controls forbidden")
        require(argv.count("--output")==1, "ambiguous output")
    OUT.mkdir(mode=0o700,exist_ok=False)
    create("INTENT.json",jb({"schema":"hepta.avtext.actual-independent-golden-intent.v1",
        "idempotency_key":"wsp-actual-phase-golden-independent-20261129-v1",
        "actual_result_sha256":ACTUAL_SHA,"checker_sha256":CHECKER_SHA,
        "jobs":JOBS,"max_checker_children":3,"per_child_wall_seconds":5,
        "per_child_cpu_seconds":5,"per_child_as_bytes":128*1024**2,
        "total_active_wall_seconds":20,"automatic_retry":False,
        "new_model_forwards":0,"pure_controls_rerun":0}))
    create("ORIGINAL_PHASE_CENSUS.json",jb({"actual_result_sha256":ACTUAL_SHA,
        "original_phase_census":original["original_phase_census"],
        "case_keys":{key:list(value) for key,value in original["cases"].items()}}))
    records=[]
    for job in JOBS:
        require(time.monotonic()-began<15, "overall launch reserve exhausted")
        argv=list(job["argv"])
        result_path=OUT/(job["name"]+"-golden.json")
        require(not result_path.exists(), "output already exists")
        argv[argv.index("--output")+1]=str(result_path)
        create(job["name"]+"-CALL_INTENT.json",jb({"argv":argv,"new_model_forwards":0}))
        started=time.monotonic()
        child=None
        killed=False
        stdout=b""
        stderr=b""
        try:
            child=subprocess.Popen(argv,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,close_fds=True,start_new_session=True,preexec_fn=limits)
            try:
                stdout,stderr=child.communicate(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid,signal.SIGKILL);killed=True
                stdout,stderr=child.communicate(timeout=5)
        finally:
            if child is not None and child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL);killed=True
                stdout,stderr=child.communicate(timeout=5)
        require(child is not None, "checker child absent")
        record={"name":job["name"],"argv":argv,"pid":child.pid,"reaped":child.returncode is not None,
                "exit_code":child.returncode,"killed":killed,"wall_seconds":time.monotonic()-started,
                "stdout":create(job["name"]+"-stdout.txt",stdout),
                "stderr":create(job["name"]+"-stderr.txt",stderr),
                "new_model_forwards":0,"controls_rerun":0}
        require(child.returncode==0 and not killed and record["reaped"],"numeric checker failed")
        raw=result_path.read_bytes()
        result=json.loads(raw)
        require(result["schema"]==SCHEMA and result["passed"] is True, "numeric parity not PASS")
        require(result["scalar_comparisons"]==job["expected_scalar_comparisons"], "coverage differs")
        require(len(result["comparisons"])==(10 if job["name"]=="complete" else 4),
                "vector comparison census differs")
        if job["name"]=="complete":
            require(result["restored_output_bit_identical"] is True,"restored output bits differ")
        record.update(result={"name":result_path.name,"bytes":len(raw),"sha256":h(raw)},
                      status=result["status"],scalar_comparisons=result["scalar_comparisons"],
                      comparisons=result["comparisons"])
        create(job["name"]+"-PROCESS.json",jb(record))
        records.append(record)
    require(sum(x["scalar_comparisons"] for x in records)==228096,"full comparison census")
    require(time.monotonic()-began<=20,"total active wall bound")
    result={"schema":"hepta.avtext.actual-independent-golden-recheck.v1","status":"PASS",
        "actual_result_sha256":ACTUAL_SHA,"checker_sha256":CHECKER_SHA,"records":records,
        "phases_checked":5,"distinct_phase_output_scalars":126720,
        "scalar_comparisons_with_original_and_reference":228096,
        "new_model_forwards":0,"controls_rerun":0,
        "new_optimizer_steps":0,"automatic_retry":False,
        "wall_seconds":time.monotonic()-began,
        "original_actual_counts":original["counts"],
        "original_complete_phase_results":original["durable_complete_forward_results"],
        "original_nonrefundable_phase_charges":original["nonrefundable_phase_charges"],
        "original_exact_total_forward_count_not_claimed":not original["actual_total_forward_calls_claimed_exact"],
        "scope":"Complete triple and two original-active restored phases; fixed TEXT numeric parity only. Changed executable case had no completed new restored output.",
        "quality_gain_claimed":False,"global_ndu_optimality_claimed":False}
    item=create("RESULT.json",jb(result))
    print(json.dumps({"result":item,"status":"PASS","new_model_forwards":0,
          "scalar_comparisons":228096,"wall_seconds":result["wall_seconds"]},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
