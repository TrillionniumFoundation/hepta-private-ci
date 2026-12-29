"""Prepare an isolated ordinary Git checkout and invoke unmodified just fmt once.
SOURCE_ONLY until Root explicitly dispatches the exact request.
"""
import hashlib
import json
import os
from pathlib import Path
import selectors
import shutil
import stat
import subprocess
import sys
import time

CFG = json.load(sys.stdin)
START = time.monotonic()
ROOT = Path(CFG["root"])
CHECKOUT = Path(CFG["checkout"])
STATE = {"schema":"ndu.r346.normal-fmt.verified-route-receipt.v1","source_only":False,
         "commands":[],"first_error":None,"cleanup_errors":[],
         "fmt_attempts":0,"fmt_completed":False,
         "science_model_reference_test_entries":0}
READY = False
LOG_BYTES = 0

def fail(error, where):
    row = {"where":where,"type":type(error).__name__,"message":str(error)}
    if STATE["first_error"] is None:
        STATE["first_error"] = row
    else:
        STATE["cleanup_errors"].append(row)

def write(path, data):
    with path.open("xb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

def json_bytes(value):
    return (json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2,
                       allow_nan=False)+"\n").encode()

def command(name, argv, cwd, deadline):
    global LOG_BYTES
    row = {"name":name,"argv":argv,"cwd":str(cwd),"started":False,
           "returncode":None,"stdout_bytes":0,"stderr_bytes":0}
    STATE["commands"].append(row)
    if time.monotonic()-START >= deadline:
        raise TimeoutError("command admission deadline: "+name)
    handles = {}
    proc = None
    selector = None
    primary = None
    output = {"stdout":bytearray(),"stderr":bytearray()}
    try:
        for stream in output:
            handles[stream] = (ROOT/"logs"/(name+"."+stream)).open("xb")
        proc = subprocess.Popen(argv,cwd=str(cwd),env=os.environ.copy(),
                                stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        row["started"] = True
        row["pid"] = proc.pid
        selector = selectors.DefaultSelector()
        for stream in output:
            pipe = getattr(proc,stream)
            os.set_blocking(pipe.fileno(),False)
            selector.register(pipe,selectors.EVENT_READ,stream)
        while selector.get_map():
            if time.monotonic()-START >= deadline:
                raise TimeoutError("command deadline: "+name)
            for key,_ in selector.select(0.1):
                data = os.read(key.fileobj.fileno(),65536)
                if not data:
                    selector.unregister(key.fileobj)
                    continue
                stream = key.data
                if LOG_BYTES+len(data) > CFG["logs_cap"]:
                    raise RuntimeError("combined process log cap")
                handles[stream].write(data)
                handles[stream].flush()
                LOG_BYTES += len(data)
                row[stream+"_bytes"] += len(data)
                output[stream].extend(data)
        row["returncode"] = proc.wait(timeout=max(0.01,deadline-(time.monotonic()-START)))
        for handle in handles.values():
            handle.flush()
            os.fsync(handle.fileno())
        if row["returncode"] != 0:
            raise RuntimeError("normal command failed: "+name+" rc="+str(row["returncode"]))
    except BaseException as error:
        primary = error
        row["error"] = {"type":type(error).__name__,"message":str(error)}
    finally:
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                try:
                    proc.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=2)
                row["returncode"] = proc.returncode
                row["terminated_after_failure"] = True
            except BaseException as error:
                STATE["cleanup_errors"].append({"where":name+":terminate",
                    "type":type(error).__name__,"message":str(error)})
        for label,handle in list(handles.items()) + [
            ("stdout_pipe",None if proc is None else proc.stdout),
            ("stderr_pipe",None if proc is None else proc.stderr),
            ("selector",selector)]:
            if handle is not None:
                try:
                    handle.close()
                except BaseException as error:
                    STATE["cleanup_errors"].append({"where":name+":"+label,
                        "type":type(error).__name__,"message":str(error)})
                    if primary is None:
                        primary = error
    if primary is not None:
        raise primary
    return {k:bytes(v) for k,v in output.items()}

def git(name, args, deadline=240):
    return command(name,[STATE["executables"]["git"],*args],CHECKOUT,deadline)["stdout"]

def policy_identity():
    rows = []
    for expected in CFG["policies"]:
        path = CHECKOUT/expected["path"]
        st = path.lstat()
        if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise RuntimeError("policy is not a single regular file")
        raw = path.read_bytes()
        blob = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        actual = {"path":expected["path"],"bytes":len(raw),
                  "sha256":hashlib.sha256(raw).hexdigest(),"git_blob":blob}
        if actual != expected:
            raise RuntimeError("fixed original policy bytes mismatch: "+expected["path"])
        rows.append(actual)
    return rows

try:
    if ROOT.exists():
        raise FileExistsError("unique formatting root already exists")
    if shutil.disk_usage(ROOT.parent).free < CFG["minimum_free_bytes"]:
        raise RuntimeError("less than 1 GiB free for bounded incremental formatting logs and objects")
    ROOT.mkdir(mode=0o700)
    (ROOT/"logs").mkdir(mode=0o700)
    READY = True
    write(ROOT/"INPUT.json",json_bytes(CFG))
    STATE["root"] = str(ROOT)
    STATE["base"] = CFG["base"]
    STATE["head"] = CFG["head"]
    STATE["executables"] = {name:shutil.which(name) for name in ("git","just","python3","sh")}
    if any(value is None for value in STATE["executables"].values()):
        raise RuntimeError("missing normal git/just/python3/sh executable; no installation attempted")
    if not CHECKOUT.is_dir():
        raise FileNotFoundError("previously verified full checkout required")
    just_raw = Path(STATE["executables"]["just"]).read_bytes()
    if hashlib.sha256(just_raw).hexdigest() != CFG["just_sha256"]:
        raise RuntimeError("official just binary identity mismatch")
    STATE["just_sha256"] = CFG["just_sha256"]
    if git("01-preexisting-clean",["status","--porcelain=v1","-z"]):
        raise RuntimeError("preexisting checkout is dirty")
    git("03-fetch",["fetch","--no-tags","origin",CFG["head"]])
    git("04-checkout",["checkout","--detach","--no-progress",CFG["head"]])
    if git("05-head",["rev-parse","HEAD"]).decode().strip() != CFG["head"]:
        raise RuntimeError("HEAD mismatch")
    if git("06-head-tree",["rev-parse","HEAD^{tree}"]).decode().strip() != CFG["head_tree"]:
        raise RuntimeError("HEAD tree mismatch")
    if git("07-base-tree",["rev-parse",CFG["base"]+"^{tree}"]).decode().strip() != CFG["base_tree"]:
        raise RuntimeError("base tree mismatch")
    git("08-ancestry",["merge-base","--is-ancestor",CFG["base"],"HEAD"])
    if git("09-status-before",["status","--porcelain=v1","-z"]):
        raise RuntimeError("checkout is not clean before normal formatting")
    actual_names = git("10-complete-diff",["diff","--name-only","--diff-filter=ACDMRT",
                                         "--no-renames","-z",CFG["base"],"--"])
    names = sorted(x.decode("utf-8") for x in actual_names.split(b"\0") if x)
    if names != CFG["expected_changed_paths"]:
        raise RuntimeError("complete fixed diff differs from independently read Git tree inventory")
    STATE["changed_files"] = len(names)
    STATE["policy_before"] = policy_identity()
    STATE["fmt_attempts"] += 1
    fmt = command("11-normal-just-fmt",
        [STATE["executables"]["just"],"fmt","--base",CFG["base"]],
        CHECKOUT/"codex-rs",270)
    STATE["fmt_completed"] = True
    STATE["fmt_stdout_sha256"] = hashlib.sha256(fmt["stdout"]).hexdigest()
    STATE["fmt_stdout_bytes"] = len(fmt["stdout"])
    STATE["normal_noop_message_observed"] = (
        b"No changed files need formatting. Use --all for a full repository check." in fmt["stdout"])
    STATE["policy_after"] = policy_identity()
    status = git("12-status-after",["status","--porcelain=v1","-z"],280)
    git("13-diff-after",["diff","--no-ext-diff","--binary","HEAD","--"],280)
    STATE["checkout_clean_after"] = not status
    if status:
        raise RuntimeError("unexpected normal formatter changes retained in isolated checkout")
    if not STATE["normal_noop_message_observed"]:
        raise RuntimeError("normal output differs from fixed source-only scope prediction")
except BaseException as error:
    fail(error,"owner")
finally:
    STATE["elapsed_seconds"] = time.monotonic()-START
    STATE["process_log_bytes"] = LOG_BYTES
    STATE["research_python_files_formatted"] = False
    STATE["complete"] = (STATE["first_error"] is None and not STATE["cleanup_errors"]
                         and STATE["fmt_attempts"] == 1 and STATE["fmt_completed"])
    if READY:
        try:
            write(ROOT/"RESULT.json",json_bytes(STATE))
        except BaseException as error:
            fail(error,"result_write")
            STATE["complete"] = False
    print(json.dumps(STATE,sort_keys=True,ensure_ascii=False,allow_nan=False),flush=True)
raise SystemExit(0 if STATE["complete"] else 1)
