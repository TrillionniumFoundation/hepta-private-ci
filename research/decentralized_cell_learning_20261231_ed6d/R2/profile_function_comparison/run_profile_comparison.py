"""Bounded paired-profile mechanism study. No training or parameter mutation."""
import csv
import datetime
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import shutil
import signal
import subprocess
import sys
import time
import zipfile

ROOT = Path.cwd()
INPUTS = Path(os.environ["HEPTA_PRIVATE_INPUT_ROOT"])
SPLITS = [("fit",5999,256),("development",1495,1495),("official_test",3498,3498)]
ARTIFACT = ROOT / "profile_comparison_evidence.zip"
OUTCOME = {"schema":"hepta.profile-function-study.v1","started_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"success":False,"training_steps":0,"parameter_writes":0,"model_forwards_completed":0,"new_scientific_holdout":False,"platform":platform.platform(),"python":sys.version}
IDENTITIES = json.loads((INPUTS/"INPUT_IDENTITIES.json").read_text())

def identity(path):
    raw = path.read_bytes()
    return {"name":path.name,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def write(name, value):
    with (ROOT/name).open("x",encoding="utf-8") as f:
        json.dump(value,f,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)
        f.write("\n")

def input_check():
    observed=[]
    for declared in IDENTITIES:
        actual=identity(INPUTS/declared["name"])
        if actual != declared:
            raise RuntimeError("PINNED_INPUT_CHANGED: "+declared["name"])
        observed.append(actual)
    return observed

def limits():
    resource.setrlimit(resource.RLIMIT_AS,(2147483648,2147483648))
    resource.setrlimit(resource.RLIMIT_CPU,(110,120))
    resource.setrlimit(resource.RLIMIT_FSIZE,(4194304,4194304))
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def execute(name, argv, timeout=120):
    started=time.monotonic()
    before=resource.getrusage(resource.RUSAGE_CHILDREN)
    stdout_path=ROOT/(name+".stdout")
    stderr_path=ROOT/(name+".stderr")
    timed_out=False
    with stdout_path.open("xb") as stdout, stderr_path.open("xb") as stderr:
        child=subprocess.Popen(argv,stdout=stdout,stderr=stderr,start_new_session=True,preexec_fn=limits)
        try:
            code=child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out=True
            os.killpg(child.pid,signal.SIGKILL)
            code=child.wait(timeout=10)
    after=resource.getrusage(resource.RUSAGE_CHILDREN)
    receipt={"argv":argv,"exit_code":code,"timed_out":timed_out,
             "wall_seconds":time.monotonic()-started,
             "child_user_seconds":after.ru_utime-before.ru_utime,
             "child_system_seconds":after.ru_stime-before.ru_stime,
             "cumulative_child_peak_rss":after.ru_maxrss,
             "rss_unit":"bytes" if sys.platform=="darwin" else "KiB",
             "rss_scope":"RUSAGE_CHILDREN cumulative maximum, not isolated per-child measurement",
             "stdout":identity(stdout_path),"stderr":identity(stderr_path)}
    write(name+".receipt.json",receipt)
    if code != 0:
        raise RuntimeError("CHILD_FAILED: "+name)
    return stdout_path.read_text()

def compiler():
    path=shutil.which("rustc")
    if path is None:
        raise RuntimeError("NO_EXISTING_RUST_COMPILER")
    actual=Path(path).resolve()
    if actual.name.startswith("rustup"):
        rustup=shutil.which("rustup")
        if rustup is None:
            raise RuntimeError("NO_EXISTING_RUSTUP_RESOLVER")
        # 'which' only locates an installed toolchain; there is no install/update.
        path=execute("compiler_location",[rustup,"which","rustc"],timeout=15).strip()
        actual=Path(path).resolve()
        if not actual.is_file() or actual.name.startswith("rustup"):
            raise RuntimeError("NO_EXISTING_DIRECT_COMPILER")
    version=execute("compiler_version",[str(actual),"-vV"],timeout=15)
    write("COMPILER.json",{"path":str(actual),"version":version,"identity":identity(actual)})
    return str(actual)

def analyze(name, selected):
    path=ROOT/(name+".csv")
    with path.open(newline="") as f:
        rows=list(csv.DictReader(f))
    wanted=[int(x) for x in (INPUTS/(name+".ids")).read_text().splitlines()]
    if len(rows)!=selected or [int(row["sample"]) for row in rows]!=wanted:
        raise RuntimeError("PAIRED_ROW_IDENTITY_MISMATCH")
    class_counts=[[0,0,0,0] for _ in range(10)]
    max_feature=max_logit=feature_sum=0.0
    losses_a=[]; losses_r=[]; decisions=0
    for row in rows:
        label=int(row["label"])
        af=[float(row["af"+str(j)]) for j in range(8)]
        rf=[float(row["rf"+str(j)]) for j in range(8)]
        al=[float(row["al"+str(j)]) for j in range(10)]
        rl=[float(row["rl"+str(j)]) for j in range(10)]
        ac=float(row["absorbing_ce"]); rc=float(row["reflected_ce"])
        if not all(math.isfinite(x) for x in af+rf+al+rl+[ac,rc]):
            raise RuntimeError("NONFINITE_PAIRED_OUTPUT")
        ap=max(range(10),key=lambda i:(al[i],-i))
        rp=max(range(10),key=lambda i:(rl[i],-i))
        if ap!=int(row["absorbing_prediction"]) or rp!=int(row["reflected_prediction"]):
            raise RuntimeError("CSV_DECISION_INCONSISTENT")
        kind=0 if ap==label and rp==label else 1 if ap==label else 2 if rp==label else 3
        class_counts[label][kind]+=1
        decisions+=int(ap!=rp)
        max_feature=max(max_feature,max(abs(a-r) for a,r in zip(af,rf)))
        max_logit=max(max_logit,max(abs(a-r) for a,r in zip(al,rl)))
        feature_sum+=math.fsum((a-r)**2 for a,r in zip(af,rf))
        losses_a.append(ac); losses_r.append(rc)
    aggregate=[sum(row[j] for row in class_counts) for j in range(4)]
    return {"samples":selected,"both_correct":aggregate[0],
            "only_absorbing_correct":aggregate[1],"only_reflected_correct":aggregate[2],
            "neither_correct":aggregate[3],"class_counts":class_counts,
            "absorbing_correct":aggregate[0]+aggregate[1],
            "reflected_correct":aggregate[0]+aggregate[2],
            "decision_changes":decisions,"feature_difference_max":max_feature,
            "feature_difference_squared_sum":feature_sum,"logit_difference_max":max_logit,
            "absorbing_ce_mean":math.fsum(losses_a)/selected,
            "reflected_ce_mean":math.fsum(losses_r)/selected,"csv":identity(path)}

try:
    before=input_check()
    write("PRE_EXECUTION_INPUTS.json",{"time_utc":OUTCOME["started_utc"],"files":before,
                                     "driver":identity(Path(__file__))})
    rustc=compiler()
    binary=ROOT/"paired_profile_comparison"
    execute("compile",[rustc,"--edition=2021","-O","-C","debuginfo=0",
                       "-C","strip=symbols",str(INPUTS/"paired_profile_comparison.rs"),
                       "-o",str(binary)])
    OUTCOME["compiled_binary"]=identity(binary)
    OUTCOME["splits"]={}
    for name,count,selected in SPLITS:
        OUTCOME["currently_attempted_split"]=name
        stdout=execute(name,[str(binary),str(INPUTS/"initializer.f64le"),
                     str(INPUTS/"trained_raw.hcsnq"),str(INPUTS/(name+".bin")),
                     str(count),str(INPUTS/(name+".ids")),str(selected),str(ROOT/(name+".csv"))])
        native=json.loads(stdout)
        if native["samples"]!=selected or native["model_forwards"]!=2*selected:
            raise RuntimeError("NATIVE_COMPLETION_COUNT_MISMATCH")
        OUTCOME["model_forwards_completed"]+=2*selected
        OUTCOME["splits"][name]={"native":native,"paired":analyze(name,selected)}
        del OUTCOME["currently_attempted_split"]
    after=input_check()
    if before!=after:
        raise RuntimeError("PINNED_INPUT_CHANGED_AFTER_EXECUTION")
    write("POST_EXECUTION_INPUTS.json",{"files":after,"unchanged":True})
    OUTCOME["success"]=True
except Exception as error:
    OUTCOME["error_type"]=type(error).__name__
    OUTCOME["error"]=str(error)
    OUTCOME["partial_forward_count_may_exceed_completed_count"]=(
        "currently_attempted_split" in OUTCOME)
finally:
    OUTCOME["finished_utc"]=datetime.datetime.now(datetime.timezone.utc).isoformat()
    write("RUN_RESULT.json",OUTCOME)
    included=[]
    # Each output separately obeys the fixed 4 MiB file bound. This archive is
    # an output deliverable, never an input source or a resource-limit workaround.
    with zipfile.ZipFile(ARTIFACT,"x",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
        names=["PRE_EXECUTION_INPUTS.json","POST_EXECUTION_INPUTS.json","COMPILER.json","RUN_RESULT.json"]
        for operation in ["compiler_location","compiler_version","compile","fit","development","official_test"]:
            names.extend(operation+suffix for suffix in [".stdout",".stderr",".receipt.json"])
        names.extend(name+".csv" for name,_,_ in SPLITS)
        for name in sorted(names):
            path=ROOT/name
            if path.is_file():
                if path.stat().st_size>4194304:
                    raise RuntimeError("OUTPUT_FILE_LIMIT_EXCEEDED")
                archive.write(path,path.name)
                included.append(identity(path))
        archive.writestr("OUTPUT_MANIFEST.json",json.dumps(included,indent=2))
    print(json.dumps({"success":OUTCOME["success"],"completed_forwards":OUTCOME["model_forwards_completed"],
                      "artifact":identity(ARTIFACT)},sort_keys=True))
if not OUTCOME["success"]:
    raise SystemExit(2)
