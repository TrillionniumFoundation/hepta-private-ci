"""Compare a staged integration with a pinned, completed QR/GD campaign.

Run from codex-rs. Only a functional replication. All command and local identity
records stay in the new private evidence directory; publish only the summary.
"""
from collections import Counter
from hashlib import sha256
from pathlib import Path
from xml.etree import ElementTree as ET
import json
import os
import platform
import subprocess
import sys
import tarfile
import time


TREE = "847e41f767e7280d74b6c7dad52cafeb0e34af8e"
ARCHIVE = "ee2f917e547d165b393a56cf337e09fa866a3be157d93c5861a8adbf3f8efaf1"
CASES = "d1b602bf27dba0a6a217499831684ed7539f61df05745531568e661e7a60cf76"
EXE = "f11b13f1d917998e114aed3a094a1e19ff2b2b981a962d3fd2039a45355bf22f"
TRIAL = "memory_model::head_comparison::fixed_feature_head_comparison_trial_v1"
COMMAND = ["just","test","--offline","--locked","--lib","-p","codex-hepta-neuron",
           "--run-ignored","ignored-only","--retries","0","--no-capture","-E",f"test(={TRIAL})"]
STORE = Path("target/nextest/local/junit.xml")


def check(condition,reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def wire(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def write(path,data):
    with path.open("xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def sequence():
    for rep in range(6):
        for i in range(8):
            for arm in ("QG" if (rep+i)%2==0 else "GQ"):
                yield rep,f"C{i+1:02d}",arm


def normalized(report):
    v = dict(report)
    for key in ("method_to_outcome_wall_ns","invocation_to_report_ready_wall_ns","pid","test_executable"):
        v.pop(key)
    v["phases"] = [dict(x) for x in report["phases"]]
    for x in v["phases"]:
        if "wall_ns" in x:
            x.pop("wall_ns")
    return v


def check_trial(report,item):
    rep,case,arm = item
    check((report["repetition"],report["case_id"],report["arm"])==item and
          report["schema"]=="hepta.memory-head-fixed-feature-trial.v1" and
          report["cases_content_id"]==CASES and
          report["terminal"] in ("accepted_by_full_common_gate","refused") and
          report["accepted"] is (report["terminal"]=="accepted_by_full_common_gate"),
          f"trial identity {case} {arm} {rep}")


def originals(archive):
    check(digest(archive.read_bytes())==ARCHIVE,"archived campaign")
    result = []
    with tarfile.open(archive,mode="r:gz") as t:
        names = [m.name for m in t if m.name.startswith("raw/campaign-v1/trial-")
                 and m.name.endswith("/result.json")]
        check(len(set(names))==len(names)==96,"archive size")
        for ix,(name,item) in enumerate(zip(sorted(names),sequence(),strict=True),1):
            rep,case,arm = item
            check(name==f"raw/campaign-v1/trial-{ix:03d}-r{rep}-{case}-{arm}/result.json","order")
            v = json.loads(t.extractfile(name).read())
            check_trial(v,item)
            result.append(normalized(v))
    return result


def binding(path):
    info = path.stat()
    raw = path.read_bytes()
    check(info.st_size==len(raw) and info.st_mtime_ns==path.stat().st_mtime_ns,"changed")
    return raw,dict(dev=info.st_dev,ino=info.st_ino,sha=digest(raw),size=len(raw),
                    mtime_ns=info.st_mtime_ns,ctime_ns=info.st_ctime_ns)


def source_check(exe):
    check(digest(exe.read_bytes())==EXE,"executable")
    check(subprocess.check_output(["git","write-tree"],text=True).strip()==TREE,"staged source")
    subprocess.run(["git","diff","--quiet"],check=True)


def execute(directory,exe,item):
    rep,case,arm = item
    directory.mkdir()
    dest = directory/"result.json"
    env = dict(os.environ,HEPTA_HEAD_COMPARE_CASE=case,HEPTA_HEAD_COMPARE_ARM=arm,
               HEPTA_HEAD_COMPARE_REPETITION=str(rep),HEPTA_HEAD_COMPARE_OUTPUT=str(dest),
               NEXTEST_TEST_THREADS="1",OMP_NUM_THREADS="1",RAYON_NUM_THREADS="1")
    prior,old = binding(STORE)
    write(directory/"previous.xml",prior)
    start = time.time_ns()
    write(directory/"start.json",wire(dict(start=start,trial=item,command=COMMAND,before=old)))
    with (directory/"stdout").open("xb") as out,(directory/"stderr").open("xb") as err:
        proc = subprocess.run(COMMAND,env=env,stdout=out,stderr=err,check=False)
    after = time.time_ns()
    xml,now = binding(STORE)
    write(directory/"junit.xml",xml)
    write(directory/"end.json",wire(dict(end=after,returncode=proc.returncode,after=now)))
    check(proc.returncode==0 and old["sha"]!=now["sha"] and now["mtime_ns"]>=start,
          "process / report freshness")
    tests = ET.fromstring(xml).findall(".//testcase")
    check(len(tests)==1 and tests[0].get("name")==TRIAL and
          tests[0].get("classname")=="codex-hepta-neuron" and
          not any(tests[0].find(k) is not None for k in ("failure","error","skipped")),"JUnit")
    marker = b"HEPTA_HEAD_COMPARISON_PUBLICATION_V1 "
    messages = [json.loads(line[len(marker):]) for line in (directory/"stdout").read_bytes().splitlines()
                if line.startswith(marker)]
    raw = dest.read_bytes()
    check(len(messages)==1 and messages[0]["publication_complete"] is True and
          messages[0]["report_bytes"]==len(raw) and messages[0]["report_path"]==str(dest) and
          messages[0]["report_content_id"]==digest(raw),"publication")
    observed = json.loads(raw)
    check_trial(observed,item)
    check(Path(observed["test_executable"]).resolve()==exe and digest(exe.read_bytes())==EXE,
          "executable identity")
    return normalized(observed),dict(stdout=digest((directory/"stdout").read_bytes()),
                                    stderr=digest((directory/"stderr").read_bytes()),
                                    junit=now["sha"],report=digest(raw))


def run(archive,path,exe,conformance):
    ref = originals(archive)
    source_check(exe)
    previous = STORE.read_bytes()
    check(digest(previous)==digest(conformance.read_bytes()),"conformance JUnit")
    root = ET.fromstring(previous)
    tests = root.findall(".//testcase")
    check(len(tests)>=619 and
          not any(x.find("failure") is not None or x.find("error") is not None for x in tests)
          and not any(x.get("name")==TRIAL and x.find("skipped") is None for x in tests),
          "controls")
    path.mkdir()
    started = time.time_ns()
    runtime = dict(tree=TREE,source=digest(Path(__file__).read_bytes()),exe=EXE,archive=ARCHIVE,
                   n=96,cpu=os.cpu_count(),machine=platform.machine(),system=platform.system(),
                   python=platform.python_version(),load=os.getloadavg(),begin=started,
                   just=subprocess.check_output(["just","--version"],text=True).strip(),
                   nextest=subprocess.check_output(["cargo","nextest","--version"],text=True).splitlines()[0],
                   rustc=subprocess.check_output(["rustc","--version"],text=True).strip(),
                   conformance=digest(previous))
    write(path/"runtime.json",wire(runtime))
    observed = []
    receipts = []
    diffs = []
    for ix,item in enumerate(sequence(),1):
        v,h = execute(path/f"row{ix:03d}",exe,item)
        observed.append(v)
        receipts.append(h)
        previous_row = ref[ix-1]
        if wire(v)!=wire(previous_row):
            changed = [k for k in sorted(v.keys()|previous_row.keys())
                       if k not in v or k not in previous_row or wire(v[k])!=wire(previous_row[k])]
            diffs.append(dict(trial=ix,fields=changed))
        write(path/f"row{ix:03d}"/"checks.json",wire(h))
        if ix%16==0:
            print(ix,len(diffs),flush=True)
    source_check(exe)
    by_case = {}
    for case in sorted(set(x["case_id"] for x in observed)):
        by_case[case] = {}
        for arm in ("Q","G"):
            cohort = [v for v in observed if (v["case_id"],v["arm"])==(case,arm)]
            check(len(cohort)==6,"replicates")
            by_case[case][arm] = dict(accepted=sum(x["accepted"] for x in cohort),
                   outcome=dict(Counter(x.get("failure_stage","accepted") for x in cohort)),
                   updates=[(x["optimizer"] or {}).get("completed_updates") for x in cohort])
    report = dict(runtime=runtime,finish=time.time_ns(),differences=diffs,
                  raw_records=digest(wire(receipts)),normalized_original=digest(wire(ref)),
                  normalized_integrated=digest(wire(observed)),cases=by_case,
                  accepted=sum(x["accepted"] for x in observed),
                  distinct_commands=len({r["junit"] for r in receipts}),
                  training_time_claim=False,production_admission=False)
    write(path/"result_summary.json",wire(report))
    print(report["accepted"],report["normalized_integrated"])
    check(report["distinct_commands"]==96 and not diffs,"mismatched replication")


if __name__=="__main__":
    if sys.argv[1]=="reference":
        print(digest(wire(originals(Path(sys.argv[2])))))
    else:
        run(*(Path(p).resolve() for p in sys.argv[1:]))
