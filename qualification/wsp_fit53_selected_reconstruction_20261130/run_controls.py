"""New controls, or metadata-only recovery of their exact already-run stdout."""
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

root=Path(__file__).resolve().parent
protocol=json.loads((root/"PROTOCOL.json").read_bytes())
for name,pin in protocol["source_files"].items():
    raw=(root/name).read_bytes()
    if dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())!=pin:
        raise ValueError("operational source admission")
    compile(raw,name,"exec")
for name in ("test_rebuild.py","run_controls.py"):
    compile((root/name).read_bytes(),name,"exec")

def observations(raw):
    result=[]
    for line in raw.decode().splitlines():
        # unittest verbose progress precedes print() JSON on the same line.
        start=line.find('{"control":')
        if start>=0:
            result.append(json.loads(line[start:]))
    expected={"target_budget_prefix","complete173_and_writer","head_mismatch_no_compression"}
    if len(result)!=3 or {x["control"] for x in result}!=expected:
        raise ValueError("all three unique original control observations")
    return result

if len(sys.argv)==2 and sys.argv[1]=="--verify-existing":
    old=json.loads((root/"evidence/R1_CONTROL_RECEIPT.json").read_bytes())
    raw=(root/"evidence/R1_TEST.log").read_bytes()
    if (dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())!=old["test_log"]
            or old["exit_code"]!=0 or old["tests_expected"]!=3
            or old["test_source_sha256"]!=hashlib.sha256((root/"test_rebuild.py").read_bytes()).hexdigest()
            or old["source_files"]!=protocol["source_files"]
            or b"\nRan 3 tests in 0.540s\n\nOK\n" not in raw):
        raise ValueError("complete original source/result/stdout binding")
    recovered=observations(raw)
    receipt=dict(schema="hepta-selected-rebuild-log-recovery-v1",
        verified_original_stdout=old["test_log"],source_files=old["source_files"],
        original_test_exit_code=old["exit_code"],original_test_seconds=0.540,
        original_job_conclusion="failure",original_wrapper_record_count=old["completed_control_records"],
        recovered_records=recovered,new_numerical_calls=0,new_test_subprocesses=0,
        current_parser_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        original_source_commit="854ec20701d9ce5c51472bbc51f4b095bceac043",
        original_run_id=46480919344,original_job_id=142067672924,
        current_self_cpu=resource.getrusage(resource.RUSAGE_SELF).ru_utime+
                         resource.getrusage(resource.RUSAGE_SELF).ru_stime)
    print("RECOVERY_RECEIPT "+json.dumps(receipt,sort_keys=True))
    raise SystemExit(0)

if len(sys.argv)!=1:
    raise ValueError("fixed control mode")
before=resource.getrusage(resource.RUSAGE_CHILDREN)
begun=time.monotonic()
run=subprocess.run([sys.executable,"-B","-u",str(root/"test_rebuild.py"),"-v"],
    cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False)
after=resource.getrusage(resource.RUSAGE_CHILDREN)
(root/"CONTROL_TEST.log").write_bytes(run.stdout)
recovered=observations(run.stdout) if run.returncode==0 else []
receipt=dict(schema="hepta-selected-rebuild-interface-controls-v1",exit_code=run.returncode,
    tests_expected=3,completed_control_records=len(recovered),observations=recovered,
    actual_private_inputs=0,actual_models=0,provider_calls=0,original_science_calls=0,
    manufactured_work_is_real_and_reported=True,source_files=protocol["source_files"],
    test_source_sha256=hashlib.sha256((root/"test_rebuild.py").read_bytes()).hexdigest(),
    test_log=dict(bytes=len(run.stdout),sha256=hashlib.sha256(run.stdout).hexdigest()),
    waited_user_cpu=after.ru_utime-before.ru_utime,waited_system_cpu=after.ru_stime-before.ru_stime,
    wall_seconds=time.monotonic()-begun)
(root/"CONTROL_RECEIPT.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
print(run.stdout.decode(),end="")
print("CONTROL_RECEIPT "+json.dumps(receipt,sort_keys=True))
raise SystemExit(0 if run.returncode==0 and len(recovered)==3 else 1)
