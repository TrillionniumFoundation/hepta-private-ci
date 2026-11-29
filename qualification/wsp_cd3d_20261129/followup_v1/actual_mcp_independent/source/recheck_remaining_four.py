#!/usr/bin/env python3
"""Three numeric rechecks of archived actual phases; no model code or controls."""
import base64, hashlib, json, os, resource, signal, stat, subprocess, sys, time
from pathlib import Path

JOBS = json.loads(base64.b64decode("W3sibmFtZSI6ImludmVyc2VfY3Jhc2hfY29tcGxldGUiLCJjYXNlX25hbWUiOiJpbnZlcnNlX2NyYXNoIiwiam91cm5hbF9pZCI6ImFmZjU3NDQ4NjlhY2U4NGRkMjAwZGFiZmUzYWI0ZmE3Y2ZhNzk1NjlhOTQ3N2M2ZWU3MTVhNjFhNDNhY2IxMDAiLCJwbGFuX3NoYTI1NiI6IjlmN2FjOGE3NDdiODNhZGVkODdiNTc3MjNjNGQ1ZDY5M2E1MmQzODdjZmU5Y2E3ZTU4MGRiMTc3YWYwMzgzMDMiLCJhdHRlbXB0X3NoYTI1NiI6IjczMDRmYzRkNjA0MGY3OTJjZTE3ZDEwODQ2YmM0MmU3MTYzYjlhMGQxOWYxMDI0Nzc0ZDhmMjc2Mjk2YWQ4ZDAiLCJleHBlY3RlZF9zY2FsYXJfY29tcGFyaXNvbnMiOjEyNjcyMCwiYXJndiI6WyIvdXNyL2Jpbi9weXRob24zLjE0IiwiLUkiLCItQiIsIi9ob21lL3FpYW4tcWkvd3NwLXJ1bnRpbWUtY2QzZC0yMDI2MTEyOC90ZXh0X2dvbGRlbl9jaGVja2VyX3YzX3F1YWxpZmljYXRpb24vY2hlY2tfdGV4dF9nb2xkZW5fdjMucHkiLCItLWJhc2VsaW5lLW5weiIsIi9ob21lL3FpYW4tcWkvLmxvY2FsL3N0YXRlL2hlcHRhLXdzcC1hdnRleHQtY2QzZC0yMDI2MTEyOC93b3Jrc3BhY2UvcmVzZWFyY2hfcmVwcm8vaGVwdGFfZnVsbF9lbmNvZGVyX2ZvcndhcmRfdjEvcmVzdWx0cy9CQVNFTElORV9UUkFDRS5ucHoiLCItLW91dHB1dCIsIlBMQUNFSE9MREVSIiwiLS1jYW5kaWRhdGUtbnB6IiwiL2hvbWUvcWlhbi1xaS8ubG9jYWwvc3RhdGUvaGVwdGEtd3NwLWF2dGV4dC1jZDNkLTIwMjYxMTI4L3dvcmtzcGFjZS9yZXNlYXJjaF9yZXByby9oZXB0YV9mdWxsX2VuY29kZXJfZm9yd2FyZF92MS9yZXN1bHRzL3ByZWRpY3RpdmVfemVyb19yZXBhcmFtZXRlcml6YXRpb25fT1VUUFVULm5weiIsIi0tcGFyZW50LXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS9hZmY1NzQ0ODY5YWNlODRkZDIwMGRhYmZlM2FiNGZhN2NmYTc5NTY5YTk0NzdjNmVlNzE1YTYxYTQzYWNiMTAwL2F2dGV4dC1wYXJlbnQtcmVzdWx0Lmpzb24iLCItLXBhcmVudC1zaGEyNTYiLCIxOGE5OWQ0MjAxOGJhZDdmY2NiMmVhOWI4MjBlMDJmOWZiMDg1NjY4MDk5MTk3MmZlNTdjNDhmMWIxNmQ1M2UxIiwiLS1jYW5kaWRhdGUtcGhhc2UiLCIvaG9tZS9xaWFuLXFpL3dzcC1ydW50aW1lLWNkM2QtMjAyNjExMjgvcnVudGltZV9hdnRleHRfcmVzdW1lX3Y0L2FjdHVhbF9leGVjdXRpb25fdjEvc3RhdGUvd2VpZ2h0LWNvaG9ydC1qb3VybmFsLXYxL2FmZjU3NDQ4NjlhY2U4NGRkMjAwZGFiZmUzYWI0ZmE3Y2ZhNzk1NjlhOTQ3N2M2ZWU3MTVhNjFhNDNhY2IxMDAvYXZ0ZXh0LWNhbmRpZGF0ZS1yZXN1bHQuanNvbiIsIi0tY2FuZGlkYXRlLXNoYTI1NiIsIjg2MGE0YzQ5M2IyMjM1Zjc1NDVmMDA5OGU0YWM2ZjEwNjM5NTFjZWE5MzQ5NTU5YjIzNjk2YjE5NWY0MThiMDMiLCItLXJlc3RvcmVkLXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS9hZmY1NzQ0ODY5YWNlODRkZDIwMGRhYmZlM2FiNGZhN2NmYTc5NTY5YTk0NzdjNmVlNzE1YTYxYTQzYWNiMTAwL2F2dGV4dC1yZXN0b3JlZC1yZXN1bHQuanNvbiIsIi0tcmVzdG9yZWQtc2hhMjU2IiwiNTFhNTI5MjNiOTliN2Y1MWFjODdjN2FhNzZhMjMzYjM5Zjc1ZTYxZDQzZmM5ZjM5M2E0OGJmNzc4OWVjMDY1OSJdfSx7Im5hbWUiOiJjYW5kaWRhdGVfY3Jhc2hfcGFyZW50IiwiY2FzZV9uYW1lIjoiY2FuZGlkYXRlX2NyYXNoIiwiam91cm5hbF9pZCI6ImUzNTM1ZGQ2NDhhMzAzYjVkYzQzYTc3NDk5Y2U3NDEyMmM2NWI1ZTQzZmQwYTViNmI0YzdmMzRlM2Q2OTQ4N2QiLCJwbGFuX3NoYTI1NiI6ImY1NmY0YWI5NDA0NTkxZThmZmEwNjk3ZmRjY2U3YzA3ZTVkM2VmMzI5MTEyZjE4ZjQ3ZGEwNzJlNWE3NTJlMDIiLCJhdHRlbXB0X3NoYTI1NiI6ImM4MzVkYTk3MmFhN2E3MDNiZmIxN2EyNWQyMGZlZjAxYmFjMDAyZTRhNjdjODc3MGQ1ZDQ2NWU1OGEwNzgwNGMiLCJwaGFzZV9zaGEyNTYiOiI4MDYxNDkwYzhkNzY0ODliZWIzMzJhMTkwYjNhN2E0NzM4MjNiY2IwZDAzZWI4YTcwMzBjNzg2NGRmYTE2NDVmIiwiZXhwZWN0ZWRfc2NhbGFyX2NvbXBhcmlzb25zIjo1MDY4OCwiYXJndiI6WyIvdXNyL2Jpbi9weXRob24zLjE0IiwiLUkiLCItQiIsIi9ob21lL3FpYW4tcWkvd3NwLXJ1bnRpbWUtY2QzZC0yMDI2MTEyOC90ZXh0X2dvbGRlbl9jaGVja2VyX3YzX3F1YWxpZmljYXRpb24vY2hlY2tfdGV4dF9nb2xkZW5fdjMucHkiLCItLWJhc2VsaW5lLW5weiIsIi9ob21lL3FpYW4tcWkvLmxvY2FsL3N0YXRlL2hlcHRhLXdzcC1hdnRleHQtY2QzZC0yMDI2MTEyOC93b3Jrc3BhY2UvcmVzZWFyY2hfcmVwcm8vaGVwdGFfZnVsbF9lbmNvZGVyX2ZvcndhcmRfdjEvcmVzdWx0cy9CQVNFTElORV9UUkFDRS5ucHoiLCItLW91dHB1dCIsIlBMQUNFSE9MREVSIiwiLS1zaW5nbGUtcGhhc2Utcm9sZSIsInBhcmVudCIsIi0tc2luZ2xlLXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS9lMzUzNWRkNjQ4YTMwM2I1ZGM0M2E3NzQ5OWNlNzQxMjJjNjViNWU0M2ZkMGE1YjZiNGM3ZjM0ZTNkNjk0ODdkL2F2dGV4dC1wYXJlbnQtcmVzdWx0Lmpzb24iLCItLXNpbmdsZS1waGFzZS1zaGEyNTYiLCI4MDYxNDkwYzhkNzY0ODliZWIzMzJhMTkwYjNhN2E0NzM4MjNiY2IwZDAzZWI4YTcwMzBjNzg2NGRmYTE2NDVmIiwiLS1leHBlY3RlZC1qb3VybmFsLWlkIiwiZTM1MzVkZDY0OGEzMDNiNWRjNDNhNzc0OTljZTc0MTIyYzY1YjVlNDNmZDBhNWI2YjRjN2YzNGUzZDY5NDg3ZCIsIi0tZXhwZWN0ZWQtcGxhbi1zaGEyNTYiLCJmNTZmNGFiOTQwNDU5MWU4ZmZhMDY5N2ZkY2NlN2MwN2U1ZDNlZjMyOTExMmYxOGY0N2RhMDcyZTVhNzUyZTAyIiwiLS1leHBlY3RlZC1hdHRlbXB0LXNoYTI1NiIsImM4MzVkYTk3MmFhN2E3MDNiZmIxN2EyNWQyMGZlZjAxYmFjMDAyZTRhNjdjODc3MGQ1ZDQ2NWU1OGEwNzgwNGMiLCItLWV4cGVjdGVkLWV2YWx1YXRvci1zb3VyY2Utc2hhMjU2IiwiMTBmYmM1YzhkYWRiNzU4Y2Y1ZjllZTI0MmZhNTNmZjExNjhkMjBlMWM4Y2U0Y2ZiMDBlNDNmYmQwMjQ3OTVkZSJdfSx7Im5hbWUiOiJjaGFuZ2VkX2V4ZWN1dGFibGVfcGFyZW50IiwiY2FzZV9uYW1lIjoiY2hhbmdlZF9leGVjdXRhYmxlIiwiam91cm5hbF9pZCI6ImM1MzcwNzA0YTZiYmYxNTNjNTY4ZDg2MzdkNWM2YzgwMDI0ZjY2ZGVhZGI5NTY2ZjM1MGJmNjRmODJjMDdiYzQiLCJwbGFuX3NoYTI1NiI6ImZlNGY5NDlmNjg0YTc1NTI4MmQ0YWJiZTI2ZWM5OGU4YjFiOTNkYzEzMmU0NDM1ZjhlMDVhOWQzYWM1YTM0N2QiLCJhdHRlbXB0X3NoYTI1NiI6ImNkZGVlOTU1MzM1NmFlMmI4ZTgwZDJiN2Y0ZmM2MTFiOWNiYWZiMzNmZjhkYmY3YTQxYjI4ZmZjMWU0YzQ5NDMiLCJwaGFzZV9zaGEyNTYiOiI1ZTAyOGM0YjNiYjI5YzQ0MGU1MzU3ODYxYzM2MzdiNTcyYzU2ZWMwMWYyYWQ3MmZlNDExNjkwNmQ5YWMwOWIwIiwiZXhwZWN0ZWRfc2NhbGFyX2NvbXBhcmlzb25zIjo1MDY4OCwiYXJndiI6WyIvdXNyL2Jpbi9weXRob24zLjE0IiwiLUkiLCItQiIsIi9ob21lL3FpYW4tcWkvd3NwLXJ1bnRpbWUtY2QzZC0yMDI2MTEyOC90ZXh0X2dvbGRlbl9jaGVja2VyX3YzX3F1YWxpZmljYXRpb24vY2hlY2tfdGV4dF9nb2xkZW5fdjMucHkiLCItLWJhc2VsaW5lLW5weiIsIi9ob21lL3FpYW4tcWkvLmxvY2FsL3N0YXRlL2hlcHRhLXdzcC1hdnRleHQtY2QzZC0yMDI2MTEyOC93b3Jrc3BhY2UvcmVzZWFyY2hfcmVwcm8vaGVwdGFfZnVsbF9lbmNvZGVyX2ZvcndhcmRfdjEvcmVzdWx0cy9CQVNFTElORV9UUkFDRS5ucHoiLCItLW91dHB1dCIsIlBMQUNFSE9MREVSIiwiLS1zaW5nbGUtcGhhc2Utcm9sZSIsInBhcmVudCIsIi0tc2luZ2xlLXBoYXNlIiwiL2hvbWUvcWlhbi1xaS93c3AtcnVudGltZS1jZDNkLTIwMjYxMTI4L3J1bnRpbWVfYXZ0ZXh0X3Jlc3VtZV92NC9hY3R1YWxfZXhlY3V0aW9uX3YxL3N0YXRlL3dlaWdodC1jb2hvcnQtam91cm5hbC12MS9jNTM3MDcwNGE2YmJmMTUzYzU2OGQ4NjM3ZDVjNmM4MDAyNGY2NmRlYWRiOTU2NmYzNTBiZjY0ZjgyYzA3YmM0L2F2dGV4dC1wYXJlbnQtcmVzdWx0Lmpzb24iLCItLXNpbmdsZS1waGFzZS1zaGEyNTYiLCI1ZTAyOGM0YjNiYjI5YzQ0MGU1MzU3ODYxYzM2MzdiNTcyYzU2ZWMwMWYyYWQ3MmZlNDExNjkwNmQ5YWMwOWIwIiwiLS1leHBlY3RlZC1qb3VybmFsLWlkIiwiYzUzNzA3MDRhNmJiZjE1M2M1NjhkODYzN2Q1YzZjODAwMjRmNjZkZWFkYjk1NjZmMzUwYmY2NGY4MmMwN2JjNCIsIi0tZXhwZWN0ZWQtcGxhbi1zaGEyNTYiLCJmZTRmOTQ5ZjY4NGE3NTUyODJkNGFiYmUyNmVjOThlOGIxYjkzZGMxMzJlNDQzNWY4ZTA1YTlkM2FjNWEzNDdkIiwiLS1leHBlY3RlZC1hdHRlbXB0LXNoYTI1NiIsImNkZGVlOTU1MzM1NmFlMmI4ZTgwZDJiN2Y0ZmM2MTFiOWNiYWZiMzNmZjhkYmY3YTQxYjI4ZmZjMWU0YzQ5NDMiLCItLWV4cGVjdGVkLWV2YWx1YXRvci1zb3VyY2Utc2hhMjU2IiwiMTBmYmM1YzhkYWRiNzU4Y2Y1ZjllZTI0MmZhNTNmZjExNjhkMjBlMWM4Y2U0Y2ZiMDBlNDNmYmQwMjQ3OTVkZSJdfV0="))
OUT = Path("/home/qian-qi/wsp-runtime-cd3d-20261128/runtime_avtext_resume_v4/actual_independent_remaining_golden_v1")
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
    prior_path=Path("/home/qian-qi/wsp-runtime-cd3d-20261128/runtime_avtext_resume_v4/actual_independent_golden_v1/RESULT.json")
    prior=json.loads(pinned(prior_path,"f19312134e2dd4203a31dda783237b4589098630ca494657efa97bae6a85841a",13997))
    require(prior["status"]=="PASS" and prior["phases_checked"]==5,"prior independent review")
    for job in JOBS:
        case=original["cases"][job["case_name"]]
        require(case["prepared"]["journal_id"]==job["journal_id"]
                and case["prepared"]["plan_sha256"]==job["plan_sha256"]
                and case["boundary"]["attempt_sha256"]==job["attempt_sha256"],
                "externally pinned original intent differs")
        argv=job["argv"]
        require(argv[:4]==["/usr/bin/python3.14","-I","-B",str(CHECKER)],"non-checker executable")
        require("--self-test" not in argv and "--qualify-goldens" not in argv,"controls forbidden")
        require(argv.count("--output")==1,"ambiguous output")
        census=next(x for x in original["original_phase_census"] if x["journal_id"]==job["journal_id"])
        roles=("parent","candidate","restored") if job["name"]=="inverse_crash_complete" else ("parent",)
        for role in roles:
            phase=next(x for x in census["phases"] if x["role"]==role)
            flag="--"+role+"-sha256" if len(roles)==3 else "--single-phase-sha256"
            require(phase["durable_complete_result"] and phase["charged"]
                    and phase["result_sha256"]==argv[argv.index(flag)+1],"phase is not pinned complete")
    OUT.mkdir(mode=0o700,exist_ok=False)
    create("INTENT.json",jb({"schema":"hepta.avtext.actual-independent-golden-intent.v1",
        "idempotency_key":"wsp-actual-remaining-phase-golden-independent-20261129-v1",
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
        require(len(result["comparisons"])==(10 if job["name"]=="inverse_crash_complete" else 4),
                "vector comparison census differs")
        if job["name"]=="inverse_crash_complete":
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
        "phase_instances_checked_this_increment":5,"new_distinct_phases_checked":4,
        "repeated_restored_phase_only_to_form_same_intent_triple":1,
        "all_distinct_durable_phases_checked_in_union":9,
        "all_distinct_phase_output_scalars_in_union":228096,
        "prior_independent_result_sha256":"f19312134e2dd4203a31dda783237b4589098630ca494657efa97bae6a85841a",
        "total_scalar_comparisons_both_rechecks_including_required_repeat":456192,
        "distinct_reference_scalar_comparisons_in_union":405504,
        "scalar_comparisons_with_original_and_reference":228096,
        "new_model_forwards":0,"controls_rerun":0,
        "new_optimizer_steps":0,"automatic_retry":False,
        "wall_seconds":time.monotonic()-began,
        "original_actual_counts":original["counts"],
        "original_complete_phase_results":original["durable_complete_forward_results"],
        "original_nonrefundable_phase_charges":original["nonrefundable_phase_charges"],
        "original_exact_total_forward_count_not_claimed":not original["actual_total_forward_calls_claimed_exact"],
        "scope":"Increment covers inverse-crash same-intent triple and the two remaining parent phases. In union with prior review, all nine durable complete phases are checked; one restored phase is decoded again solely for a valid same-intent triple. No new model calls or nonexistent changed-executable restored output.",
        "quality_gain_claimed":False,"global_ndu_optimality_claimed":False}
    item=create("RESULT.json",jb(result))
    print(json.dumps({"result":item,"status":"PASS","new_model_forwards":0,
          "scalar_comparisons":228096,"wall_seconds":result["wall_seconds"]},sort_keys=True),flush=True)

if __name__=="__main__":
    main()
