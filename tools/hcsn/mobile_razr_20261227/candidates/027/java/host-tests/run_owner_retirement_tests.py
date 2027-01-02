#!/usr/bin/env python3
"""Actual HOST owner-loop/class-amendment tests; no Android, App slot or native cleanup qualification."""
import argparse
import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import stat
import subprocess
import time
import zipfile

PINS = {
  "source/org/trillionnium/hepta/local/GeneralAppHtpOwnerLoop.java": {
    "bytes": 7826,
    "sha256": "2c7a60b4245dd8647bfebdfc9d2363371dd916f71266d763e3cc1cfcb10d415a"
  },
  "tools/PatchHtpOwnerLoop.java": {
    "bytes": 13803,
    "sha256": "694f71ffe507f74e93dfa0351eb94497e3767260192508cf7751ac768a4d6da4"
  },
  "host-tests/source/org/trillionnium/hepta/local/OwnerRetirementHostTests.java": {
    "bytes": 9689,
    "sha256": "cc5a7d1ebc1824d50e63c421fc1a09cd8ee526e2db25ca6b2878978661e8bb4c"
  },
  "host-tests/fixtures/owner_loop_patch/GeneralAppSession.java": {
    "bytes": 786,
    "sha256": "85b1d1f0f89d498b529d47b3e219bb3f2512066a283a640635473b33056b4cfb"
  },
  "host-tests/fixtures/owner_loop_patch/LocalModelEngine.java": {
    "bytes": 220,
    "sha256": "178d640e75df15058efa42b401c4f6437e9c27f27bc05df06659e00508094e89"
  },
  "host-tests/fixtures/owner_loop_patch/OwnerLoopPatchHostProbe.java": {
    "bytes": 1392,
    "sha256": "2e3bc6cd002fcbc34fbcbbb00713e7fc91c051573ef087cf8ce4b17b9753a581"
  }
}
PARENT = {"bytes":232698,"sha256":"b5a53def220bf041dc600169787bb28b9635bed9f1d6bc521c3c6f813445412f"}
PUBLISHED = {"bytes":232697,"sha256":"3b808282b10a5b0750a2413bb452808671dc8a4519616b78d11b39823289ef37"}
EXPORTS = ["--add-exports","java.base/jdk.internal.org.objectweb.asm=ALL-UNNAMED",
           "--add-exports","java.base/jdk.internal.org.objectweb.asm.tree=ALL-UNNAMED"]
ENTRY = "org/trillionnium/hepta/local/GeneralAppSession.class"
OLD = """    private void startWorker(Operation operation,String name){
        try{new Thread(operation,name).start();}
        catch(RuntimeException|Error failure){operation.stop();operation.beforeWorkerFailure();finish(operation,"所选应用任务工作线程未能开始。");throw failure;}
    }
"""

def need(ok,why):
    if not ok:
        raise RuntimeError(why)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def identity(raw):
    return {"bytes":len(raw),"sha256":sha(raw)}

def read_pin(path,pin):
    path=Path(path)
    need(stat.S_ISREG(path.lstat().st_mode),"ordinary source required")
    raw=path.read_bytes()
    need(identity(raw)=={"bytes":pin["bytes"],"sha256":pin["sha256"]},"source pin differs: "+str(path))
    return raw

def write_new(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("xb") as f:
        f.write(raw)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("java-root","parent-session","out"):
        p.add_argument("--"+name,type=Path,required=True)
    a=p.parse_args();out=a.out.absolute()
    need(not out.exists(),"fresh task-owned HOST output required")
    out.mkdir(parents=True,mode=0o700)
    report={"schema":"hepta.027-owner-retirement-host-qualification.v1","passed":False,
            "scope":"HOST_OWNER_HELPER_SYNTHETIC_CLEANUP_AND_CLASS_FIXTURES",
            "actual_app_slot_exercised":False,"actual_026_jar_amended":False,
            "actual_frozen_r5_source_available":False,"android_executed":False,
            "native_close_calls":0,"app_integration_qualified":False,"commands":[],"sources":[],"gates":{}}
    write_new(out/"RUN-STARTED.json",json.dumps(report,indent=2).encode()+b"\n")
    def command(name,argv,refusal=False):
        row={"name":name,"argv":list(map(str,argv)),"returncode":None,"expected_refusal":refusal,
             "started_monotonic_ns":time.monotonic_ns()}
        report["commands"].append(row);sout,serr=out/(name+".stdout"),out/(name+".stderr")
        try:
            with sout.open("xb") as o,serr.open("xb") as e:
                proc=subprocess.Popen(row["argv"],cwd=out,stdout=o,stderr=e,start_new_session=True)
                try:
                    row["returncode"]=proc.wait(timeout=90)
                except subprocess.TimeoutExpired:
                    row["timed_out"]=True
                    try:
                        os.killpg(proc.pid,signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    row["returncode"]=proc.wait(timeout=10)
                    raise RuntimeError("HOST command timed out: "+name)
        finally:
            row["finished_monotonic_ns"]=time.monotonic_ns()
            for label,path in (("stdout",sout),("stderr",serr)):
                if path.is_file():
                    row[label+"_sha256"]=sha(path.read_bytes())
        need(row["returncode"]!=0 if refusal else row["returncode"]==0,"HOST command outcome: "+name)
        return sout
    try:
        need(os.name=="posix","explicit POSIX HOST timeout runner")
        sources={}
        for rel,pin in PINS.items():
            raw=read_pin(a.java_root/rel,pin);target=out/"inputs"/rel
            write_new(target,raw);sources[rel]=target
            report["sources"].append({"path":str((a.java_root/rel).absolute()),"snapshot":rel,**pin})
        raw=a.parent_session.read_bytes();parent=raw+b"\n" if identity(raw)==PUBLISHED else raw
        need(identity(parent)==PARENT,"exact recovered original parent required")
        text=parent.decode();need(text.count(OLD)==1,"one exact full-parent worker anchor required")
        new=OLD.replace("new Thread(operation,name)","new Thread(GeneralAppHtpOwnerLoop.wrap(operation),name)")
        changed=text.replace(OLD,new)
        proof={"schema":"hepta.027-original-session-worker-structure.v1","scope":"PARENT018_REFERENCE_ONLY",
               "input":identity(raw),"restored_parent":PARENT,"exact_full_source_match_count":1,
               "old_method_sha256":sha(OLD.encode()),"new_method_sha256":sha(new.encode()),
               "reference_candidate_sha256":sha(changed.encode()),"actual_026_source_assembled":False,
               "missing_r5_patch":{"bytes":3455,"sha256":"8b85ed840466e2c78090e7c22359d14514604ed4b2885e91f003be4f2470bd19"}}
        write_new(out/"ORIGINAL-SESSION-STRUCTURE.json",json.dumps(proof,indent=2).encode()+b"\n")
        patch="".join(difflib.unified_diff(text.splitlines(True),changed.splitlines(True),
                        fromfile="original-parent018/GeneralAppSession.java",
                        tofile="reference-only-owner-loop/GeneralAppSession.java"))
        write_new(out/"PARENT018-REFERENCE-ONLY.patch",patch.encode())
        report["original_session_structure"]=proof;report["gates"]["original_parent_anchor_unique"]=True
        java=Path(shutil.which("java") or "").resolve(strict=True);need(java.is_file(),"actual Java required")
        report["java"]={"path":str(java),"sha256":sha(java.read_bytes())}
        command("java-version",[java,"-version"])
        command("javac-version",[java,"-m","jdk.compiler/com.sun.tools.javac.Main","-version"])
        classes,fixtures,bad,empty=[out/n for n in ("classes","fixture-classes","bad-fixture-classes","empty-sourcepath")]
        for d in (classes,fixtures,bad,empty):
            d.mkdir()
        helper=sources["source/org/trillionnium/hepta/local/GeneralAppHtpOwnerLoop.java"]
        suite=sources["host-tests/source/org/trillionnium/hepta/local/OwnerRetirementHostTests.java"]
        tool=sources["tools/PatchHtpOwnerLoop.java"]
        javac=[java,"-m","jdk.compiler/com.sun.tools.javac.Main","-encoding","UTF-8",
               "-Xlint:all","-Werror","-proc:none","-implicit:none","-sourcepath",empty]
        command("compile-helper-suite-tool",[*javac,*EXPORTS,"-d",classes,helper,suite,tool])
        tests=json.loads(command("run-owner-suite",[java,"-cp",classes,
            "org.trillionnium.hepta.local.OwnerRetirementHostTests"]).read_bytes())
        need(tests["passed"] is True and tests["case_count"]==21 and len(set(tests["cases"]))==21
             and tests["native_close_calls"]==0 and tests["synthetic_cleanup_predicate_only"] is True
             and tests["actual_app_slot_exercised"] is False and tests["android_executed"] is False
             and tests["app_integration_qualified"] is False,"owner suite scope/inventory differs")
        report["owner_protocol"]=tests;report["gates"]["owner_protocol_21"]=True
        fixture_sources=[sources[k] for k in PINS if k.startswith("host-tests/fixtures/")]
        command("compile-fixtures",[*javac,"-classpath",classes,"-d",fixtures,*fixture_sources])
        def jar(target,fixture_root):
            entries={f.relative_to(fixture_root).as_posix():f.read_bytes() for f in fixture_root.rglob("*.class")}
            for f in (classes/"org/trillionnium/hepta/local").glob("GeneralAppHtpOwnerLoop*.class"):
                entries[f.relative_to(classes).as_posix()]=f.read_bytes()
            with zipfile.ZipFile(target,"x",zipfile.ZIP_DEFLATED) as z:
                for name,content in sorted(entries.items()):
                    z.writestr(name,content)
            return entries
        original_jar,patched_jar=out/"HOST-FIXTURE-ORIGINAL.jar",out/"HOST-FIXTURE-PATCHED.jar"
        original_entries=jar(original_jar,fixtures);original_sha=sha(original_jar.read_bytes())
        def probe(name,path,mode):
            result=json.loads(command(name,[java,"-cp",path,
                "org.trillionnium.hepta.local.OwnerLoopPatchHostProbe",mode]).read_bytes())
            need(result["passed"] is True and result["owner_scope_seen"] is (mode=="patched")
                 and result["actual_app_jar"] is False,"HOST fixture scope differs")
        probe("run-unpatched-fixture",original_jar,"unpatched")
        report["gates"]["unpatched_fixture_has_no_owner_scope"]=True
        base=[java,*EXPORTS,"-cp",classes,"PatchHtpOwnerLoop"]
        command("patch-host-fixture",[*base,original_jar,original_sha,patched_jar])
        method=json.loads(Path(str(patched_jar)+".json").read_text())
        with zipfile.ZipFile(patched_jar) as z:
            actual={n:z.read(n) for n in z.namelist()}
        need(set(original_entries)==set(actual) and
             [n for n in original_entries if original_entries[n]!=actual[n]]==[ENTRY],
             "one amended HOST class entry required")
        need(method["non_worker_methods_byte_identical"] is True
             and method["original_run_nested_classes_byte_identical"] is True
             and method["app_integration_qualified"] is False,"method preservation scope differs")
        report["fixture_method_proof"]=method;report["gates"]["other_method_and_jar_entries_preserved"]=True
        probe("run-patched-fixture",patched_jar,"patched")
        report["gates"]["actual_inserted_wrapper_runs_in_host_fixture"]=True
        wrong=out/"MUST-NOT-EXIST-WRONG-PIN.jar"
        command("reject-wrong-jar-pin",[*base,original_jar,"0"*64,wrong],True)
        need(not wrong.exists(),"wrong pin emitted a JAR");report["gates"]["wrong_jar_pin_refused"]=True
        repeated=out/"MUST-NOT-EXIST-REPEATED.jar"
        command("reject-repeated-amendment",[*base,patched_jar,sha(patched_jar.read_bytes()),repeated],True)
        need(not repeated.exists(),"repeat emitted a JAR");report["gates"]["repeated_amendment_refused"]=True
        original_fixture=sources["host-tests/fixtures/owner_loop_patch/GeneralAppSession.java"].read_text()
        need(original_fixture.count("new Thread(operation,name)")==1,"fixture constructor anchor")
        bad_source=out/"bad-fixture-source/GeneralAppSession.java"
        write_new(bad_source,original_fixture.replace("new Thread(operation,name)","new Thread(name)").encode())
        command("compile-different-constructor",[*javac,"-classpath",classes,"-d",bad,bad_source,
            *[s for s in fixture_sources if s.name!="GeneralAppSession.java"]])
        bad_jar=out/"HOST-FIXTURE-DIFFERENT-CONSTRUCTOR.jar";jar(bad_jar,bad)
        refused=out/"MUST-NOT-EXIST-CONSTRUCTOR.jar"
        command("reject-different-constructor",[*base,bad_jar,sha(bad_jar.read_bytes()),refused],True)
        need(not refused.exists(),"different constructor emitted a JAR")
        report["gates"]["different_constructor_refused"]=True
        for row in report["sources"]:
            read_pin(row["path"],row)
        need(a.parent_session.read_bytes()==raw,"original parent source changed")
        report["passed"]=len(report["gates"])==8 and all(report["gates"].values())
        report["original_sources_unchanged"]=True
    except Exception as failure:
        report.update(passed=False,error_type=type(failure).__name__,error=str(failure))
    report["finished_monotonic_ns"]=time.monotonic_ns()
    write_new(out/"RESULT.json",json.dumps(report,indent=2,sort_keys=True).encode()+b"\n")
    print(json.dumps({"passed":report["passed"],"report":str(out/"RESULT.json"),
                     "owner_protocol_cases":report.get("owner_protocol",{}).get("case_count",0),
                     "host_gates":report["gates"],"app_integration_qualified":False}))
    return 0 if report["passed"] else 1

if __name__=="__main__":
    raise SystemExit(main())
