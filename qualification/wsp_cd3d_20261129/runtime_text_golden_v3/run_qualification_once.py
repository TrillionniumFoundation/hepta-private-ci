"""Exactly one V3 checker source/format qualification; no native model phase."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
ROOT = Path(__file__).resolve().parent
PINS = {"check_text_golden_v3.py":[29603,"39b333861c66a7f0eb96677a5306e6681f92322fa4d53dca984bf87b37eba05f"],"GOLDEN_CHECKER_V3_PROTOCOL.json":[6679,"5bd3b6eb1e4f6408a63bbc68e9d73a1556cc86c17fd6984390886ac723fca1d1"]}
INTERPRETER_SHA = "52e0a13e60a981d8c4b6478be2ba5176f69da07948a056bf49cf6f077e30cb41"
BASELINE = "/home/qian-qi/.local/state/hepta-wsp-avtext-cd3d-20261128/workspace/research_repro/hepta_full_encoder_forward_v1/results/BASELINE_TRACE.npz"
CANDIDATE = "/home/qian-qi/.local/state/hepta-wsp-avtext-cd3d-20261128/workspace/research_repro/hepta_full_encoder_forward_v1/results/predictive_zero_reparameterization_OUTPUT.npz"
def file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1048576), b""):
            h.update(block)
    return h.hexdigest()
def publish(name, raw):
    with open(ROOT / name, "xb") as stream:
        stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    fd = os.open(ROOT, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
def limits():
    resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
def main():
    exe = os.readlink("/proc/self/exe")
    if exe != "/usr/bin/python3.14" or file_sha("/proc/self/exe") != INTERPRETER_SHA:
        raise RuntimeError("actual interpreter differs")
    prep = json.loads((ROOT / "PREPARATION_RECEIPT_V3.json").read_text())
    for name, (size, sha) in PINS.items():
        raw = (ROOT / name).read_bytes()
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != sha:
            raise RuntimeError("complete source differs: " + name)
    if file_sha(ROOT / "run_qualification_once.py") != prep["files"]["run_qualification_once.py"]["sha256"]:
        raise RuntimeError("source-qualified runner differs")
    output = ROOT / "GOLDEN_CHECKER_QUALIFICATION_RESULT_V3.json"
    argv = [exe, "-I", "-B", str(ROOT / "check_text_golden_v3.py"),
            "--qualify-goldens", "--baseline-npz", BASELINE, "--candidate-npz", CANDIDATE,
            "--output", str(output)]
    claim = {"schema":"hepta.avtext.golden-v3-qualification-claim.v1", "argv":argv,
             "source_pins":PINS, "invocations":1, "retries":0, "actual_native_phases":0,
             "new_model_forwards":0, "training_steps":0, "checkpoint_mutations":0}
    publish("RUN_ONCE_CLAIM_V3.json", (json.dumps(claim,sort_keys=True)+"\n").encode())
    started = time.monotonic()
    deadline = started + 15
    process, timed_out, failure = None, False, None
    out, err = b"", b""
    try:
        process = subprocess.Popen(argv,cwd=ROOT,stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                   start_new_session=True,preexec_fn=limits)
        try:
            out,err = process.communicate(timeout=max(0,deadline-time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid,signal.SIGKILL)
            out,err = process.communicate(timeout=5)
    except Exception as exc:
        failure = repr(exc)
        if process is not None and process.poll() is None:
            try: os.killpg(process.pid,signal.SIGKILL)
            except ProcessLookupError: pass
            out,err = process.communicate(timeout=5)
    elapsed = time.monotonic()-started
    reaped = process is not None and process.poll() is not None
    code = None if process is None else process.returncode
    if len(out)>65536 or len(err)>65536:
        raise RuntimeError("complete log cap exceeded")
    publish("QUALIFICATION_STDOUT_V3.log",out)
    publish("QUALIFICATION_STDERR_V3.log",err)
    check_raw,check = None,None
    if output.exists():
        check_raw=output.read_bytes()
        if len(check_raw)>131072: raise RuntimeError("checker result cap")
        check=json.loads(check_raw)
    passed=(reaped and code==0 and not timed_out and failure is None and elapsed<=15
            and check is not None
            and check.get("schema")=="hepta.avtext.independent-text-golden-check.v3"
            and check.get("status")=="PASS_NEW_V3_CONTROLS_AND_PINNED_GOLDEN_FORMAT"
            and check.get("passed") is True and check.get("control_count")==19
            and len(check.get("controls",[]))==19
            and all(row.get("passed") is True for row in check["controls"])
            and check.get("decoded_actual_phase_count")==0
            and check.get("decoded_golden_f32_values")==76032
            and check.get("decoded_golden_i64_values")==864
            and check.get("new_model_forwards")==0)
    result={"schema":"hepta.avtext.golden-v3-qualification-process.v1",
            "status":"PASS_NEW_CHECKER_SOURCE_AND_REAL_GOLDEN_FORMAT_ONLY" if passed else "FAIL_CHECKER_QUALIFICATION",
            "passed":passed,"command":argv,"source_pins":PINS,
            "actual_interpreter":{"path":exe,"sha256":INTERPRETER_SHA,"version":sys.version},
            "child_pid":None if process is None else process.pid,"child_reaped":reaped,
            "exit_code":code,"timed_out":timed_out,"launch_error":failure,
            "external_wall_seconds":elapsed,
            "limits":{"wall_seconds":15,"cpu_seconds":10,"address_space_bytes":134217728,"cleanup_seconds":5},
            "stdout_bytes":len(out),"stderr_bytes":len(err),
            "stdout_sha256":hashlib.sha256(out).hexdigest(),"stderr_sha256":hashlib.sha256(err).hexdigest(),
            "checker_result_bytes":None if check_raw is None else len(check_raw),
            "checker_result_sha256":None if check_raw is None else hashlib.sha256(check_raw).hexdigest(),
            "new_control_checks":19,"old_source_control_reruns":0,"actual_native_phases":0,
            "new_model_forwards":0,"training_steps":0,"checkpoint_mutations":0,
            "actual_native_numeric_parity_qualified":False}
    publish("GOLDEN_CHECKER_PROCESS_V3.json",(json.dumps(result,sort_keys=True,indent=2)+"\n").encode())
    print(json.dumps(result,sort_keys=True))
    raise SystemExit(0 if passed else 1)
if __name__=="__main__": main()
