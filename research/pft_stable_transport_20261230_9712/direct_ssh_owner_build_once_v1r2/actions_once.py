#!/usr/bin/env python3
"""One isolated locked build plus 7 new / 23 original nextest cases.
The outer GNU timeout and Actions job bound the entire operation. No production
server, provider, deployment, real SSH target, retry or catalog adoption.
"""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import stat
import sys
import time
import traceback
import xml.etree.ElementTree as ET

NS = "pft971240-direct-ssh-observer-build-v1"
BASE = "837d0b1b78c1230b6953dcc6a35a738799961df7"
MIB, GIB = 1 << 20, 1 << 30

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def encode(x):
    return (json.dumps(x, sort_keys=True, ensure_ascii=True,
                       separators=(",", ":"), allow_nan=False)+"\n").encode()

def read(path, cap=512*MIB):
    p = Path(path)
    fd = os.open(p, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        a = os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_size <= cap, "regular file/size")
        chunks, size = [], 0
        while True:
            b = os.read(fd, MIB)
            if not b:
                break
            size += len(b)
            need(size <= cap, "read cap")
            chunks.append(b)
        z = os.fstat(fd)
        need((a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns) ==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns) and size == a.st_size,
             "changed/short file")
        return b"".join(chunks)
    finally:
        os.close(fd)

def pin_bytes(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def pin_file(path):
    # Rust debug harnesses may exceed 512 MiB; hash without materializing.
    fd=os.open(Path(path),os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        need(stat.S_ISREG(s.st_mode) and s.st_size<=8*GIB,"hash file cap")
        h=hashlib.sha256(); count=0
        while True:
            b=os.read(fd,MIB)
            if not b: break
            h.update(b); count+=len(b)
            need(count<=8*GIB,"hash read cap")
        z=os.fstat(fd)
        need((s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)==
             (z.st_dev,z.st_ino,z.st_size,z.st_mtime_ns) and count==s.st_size,
             "changed hash source")
        return {"bytes":count,"sha256":h.hexdigest()}
    finally:
        os.close(fd)

def same(a,b):
    return a["bytes"] == b["bytes"] and a["sha256"] == b["sha256"]

def put(path, raw):
    p=Path(path)
    p.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with p.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())

def document(path):
    def pairs(values):
        result={}
        for k,v in values:
            need(k not in result,"duplicate JSON key")
            result[k]=v
        return result
    return json.loads(read(path,16*MIB),object_pairs_hook=pairs,
                      parse_constant=lambda s: (_ for _ in ()).throw(
                          RuntimeError("nonfinite JSON")))

def package_pins(package,freeze):
    result={}
    for name,want in freeze["files"].items():
        need(not name.startswith("/") and ".." not in Path(name).parts,"package path")
        got=pin_file(package/name)
        need(same(got,want),"package identity "+name)
        result[name]=got
    return result

def tracked_inventory(repo,entries):
    rows,total=[],0
    for item in entries:
        p=repo/item["path"]
        s=p.lstat()
        if item["mode"]=="120000":
            need(stat.S_ISLNK(s.st_mode),"tracked symlink")
            b=os.fsencode(os.readlink(p))
        else:
            need(item["mode"] in ("100644","100755"),"unsupported Git mode")
            need(bool(s.st_mode&0o111)==(item["mode"]=="100755"),"executable bit")
            b=read(p)
        total+=len(b)
        need(total<=GIB,"full tracked-source cap 1 GiB")
        blob=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
        rows.append(dict(item,actual_blob=blob,**pin_bytes(b)))
    return rows

def parse_tree(raw):
    result,seen=[],set()
    for part in raw.split(b"\0"):
        if not part: continue
        left,path=part.split(b"\t",1)
        mode,kind,blob=left.decode("ascii").split()
        name=path.decode("utf-8")
        need(kind=="blob" and name not in seen and not name.startswith("/")
             and ".." not in Path(name).parts,"Git tree row")
        seen.add(name)
        result.append({"path":name,"mode":mode,"blob":blob})
    return result

def observed_selection(raw,want,target):
    obj=json.loads(raw)
    need(type(obj.get("rust-suites")) is dict,"nextest 0.9.137 list schema")
    names,binaries=[],{}
    for sid,suite in obj["rust-suites"].items():
        need(type(suite.get("testcases")) is dict,"nextest testcases")
        for name,case in suite["testcases"].items():
            if case.get("filter-match",{}).get("status")=="matches":
                need(case.get("ignored") is False,"ignored selected case")
                names.append(name)
                p=Path(suite["binary-path"]).resolve(strict=True)
                need(p.is_relative_to(target),"test binary outside isolated target")
                binaries[sid]={"path":str(p),"kind":suite["kind"]}
    need(sorted(names)==sorted(want) and len(names)==len(set(names)),
         "actual selected names/count do not equal frozen roster")
    need(len(binaries)==1 and next(iter(binaries.values()))["kind"]=="lib",
         "one original lib test harness required")
    for b in binaries.values(): b["before"]=pin_file(b["path"])
    return {"names":sorted(names),"count":len(names),"binaries":binaries,
            "listed_test_count_including_filtered":obj["test-count"]}

def junit_result(raw,want):
    need(b"<!DOCTYPE" not in raw and b"<!ENTITY" not in raw,"JUnit declarations")
    root=ET.fromstring(raw)
    cases=root.findall(".//testcase")
    names=[x.attrib.get("name") for x in cases]
    need(sorted(names)==sorted(want) and len(names)==len(set(names)),"actual JUnit roster")
    bad={"failure","error","skipped","flakyFailure","flakyError","rerunFailure","rerunError"}
    need(not any(x.tag in bad for c in cases for x in c.iter()),"failure/skip/retry")
    need(root.attrib.get("tests")==str(len(want)) and
         root.attrib.get("failures")=="0" and root.attrib.get("errors")=="0","JUnit counts")
    return {"names":names,"count":len(names),"all_passed":True,
            "retries_requested":0,"retry_elements_observed":0}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--package",required=True)
    p.add_argument("--runtime",required=True)
    p.add_argument("--task",required=True)
    p.add_argument("--admission",required=True)
    p.add_argument("--admission-sha256",required=True)
    a=p.parse_args()
    package,repo,task=[Path(x).resolve(strict=True) for x in (a.package,a.runtime,a.task)]
    out=task/"retained"
    need(out.is_dir(),"shell must create retained directory before launcher")
    started=time.monotonic()
    result={"schema":"hepta.direct-ssh-observer.build-result.v1","namespace":NS,
            "status":"failed","phases":[],"errors":[],"groups":{},"post_identity":{},
            "build_completed":False,"tests_passed":False,"deployment":False,
            "whole_catalog_adopted":False,"real_host_ssh_calls":0,"provider_calls":0,
            "run_id":os.environ.get("GITHUB_RUN_ID"),
            "run_attempt":os.environ.get("GITHUB_RUN_ATTEMPT"),
            "owner_python":{"version":sys.version,"executable":sys.executable}}
    freeze=None
    phase_module=None
    entries=None
    expected=None
    try:
        need(sys.platform=="linux" and platform.machine()=="x86_64","Linux x86_64")
        need(sys.version_info[:2] in ((3,11),(3,12),(3,13)),"owner stdlib Python policy")
        need(task.is_absolute() and task.lstat().st_uid==os.geteuid() and
             not task.lstat().st_mode&0o022,"private task root")
        result["filesystem_free_start_bytes"]=shutil.disk_usage(task).free
        need(result["filesystem_free_start_bytes"]>=14*GIB,"14 GiB free admission")
        def terminate(signum,frame):
            raise TimeoutError("outer termination signal "+str(signum))
        signal.signal(signal.SIGTERM,terminate)
        signal.signal(signal.SIGINT,terminate)
        event=document(os.environ["GITHUB_EVENT_PATH"])
        adm_raw=read(a.admission,MIB)
        need(pin_bytes(adm_raw)["sha256"]==a.admission_sha256,"admission SHA")
        adm=json.loads(adm_raw)
        need(adm["schema"]=="hepta.direct-ssh-observer.build-admission.v1"
             and adm["authorized"] is True and adm["namespace"]==NS
             and adm["runtime_commit"]==BASE,"positive exact admission")
        need(os.environ.get("GITHUB_EVENT_NAME")=="push"
             and os.environ.get("GITHUB_REPOSITORY")=="TrillionniumFoundation/hepta-private-ci"
             and os.environ.get("GITHUB_REF")=="refs/heads/research/pft-joint-transport-20261229-9712"
             and os.environ.get("GITHUB_RUN_ATTEMPT")=="1","unique Actions context")
        need(re.fullmatch("[0-9a-f]{40}",str(adm["expected_before"])) is not None
             and event["before"]==adm["expected_before"]
             and event["after"]==os.environ["GITHUB_SHA"],"push parent/after")
        freeze_raw=read(package/"SOURCE_FREEZE.json",MIB)
        need(pin_bytes(freeze_raw)["sha256"]==adm["source_freeze_sha256"],"freeze SHA")
        freeze=json.loads(freeze_raw)
        result["package_before"]=package_pins(package,freeze)
        bindings=document(package/"SOURCE_BINDINGS.json")
        roster=document(package/"TEST_ROSTER.json")
        need(bindings["runtime_commit"]==BASE,"baseline binding")
        for name,raw in (("ADMISSION.json",adm_raw),("SOURCE_FREEZE.json",freeze_raw)):
            put(out/name,raw)
        for name in ("SOURCE_BINDINGS.json","TEST_ROSTER.json","RESOURCE_CONTRACT.json",
                     "nextest.toml"):
            put(out/name,read(package/name))
        spec=importlib.util.spec_from_file_location("fixed_phase_runner",package/"phase_runner.py")
        phase_module=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(phase_module)
        phase_module.enable()
        affinity=sorted(os.sched_getaffinity(0))
        need(affinity,"CPU availability")
        os.sched_setaffinity(0,affinity[:2])
        result["cpu_affinity"]=sorted(os.sched_getaffinity(0))
        tools={}
        for name in ("git","rustup","prlimit"):
            found=shutil.which(name)
            need(found is not None,"missing runner tool "+name)
            tools[name]=str(Path(found).resolve(strict=True))
        result["runner_tools"]={k:{"path":v,**pin_file(v)} for k,v in tools.items()}
        for name in ("cargo-home","rustup-home","tools","home","tmp","target"):
            (task/name).mkdir(mode=0o700,exist_ok=False)
        env={"PATH":str(task/"tools/bin")+":"+str(Path(shutil.which("rustup")).parent)+":/usr/bin:/bin",
             "HOME":str(task/"home"),"TMPDIR":str(task/"tmp"),"LANG":"C.UTF-8",
             "LC_ALL":"C.UTF-8","TERM":"dumb",
             "CARGO_HOME":str(task/"cargo-home"),"RUSTUP_HOME":str(task/"rustup-home"),
             "RUSTUP_TOOLCHAIN":"1.95.0","RUSTUP_AUTO_INSTALL":"0",
             "RUSTUP_DIST_SERVER":"https://static.rust-lang.org",
             "RUSTUP_UPDATE_ROOT":"https://static.rust-lang.org/rustup",
             "CARGO_REGISTRIES_CRATES_IO_PROTOCOL":"sparse",
             "CARGO_NET_RETRY":"0","CARGO_HTTP_TIMEOUT":"60","CARGO_INCREMENTAL":"0",
             "CARGO_BUILD_JOBS":"1","CARGO_TARGET_DIR":str(task/"target"),"RUST_BACKTRACE":"1"}
        def phase(name,args,**kw):
            try:
                row=phase_module.run(name,args,repo,kw.pop("env",env),out,**kw)
            except phase_module.PhaseFailure as exc:
                result["phases"].append(exc.result)
                raise
            result["phases"].append(row)
            return out/"phases"/name
        f=phase("baseline_head",[tools["git"],"rev-parse","HEAD"],
                wall=10,cpu=(5,8),as_bytes=512*MIB,stream_cap=MIB)
        need(read(f/"stdout.raw").strip().decode()==BASE,"exact checkout")
        f=phase("baseline_tree",[tools["git"],"ls-tree","-r","-z","HEAD"],
                wall=20,cpu=(10,15),as_bytes=512*MIB,stream_cap=16*MIB)
        entries=parse_tree(read(f/"stdout.raw",16*MIB))
        before=tracked_inventory(repo,entries)
        need(all(x["blob"]==x["actual_blob"] for x in before),"full Git source binding")
        by={x["path"]:x for x in before}
        need(same(by["Cargo.lock"],bindings["cargo_lock"]) and
             same(by["Cargo.toml"],bindings["cargo_manifest"]),"Cargo original pins")
        put(out/"BASELINE_SOURCE_INVENTORY.json",encode(before))
        expected={x["path"]:(x["mode"],x["bytes"],x["sha256"]) for x in before}
        for row in bindings["overlays"]:
            raw=read(package/row["package_path"])
            need(same(pin_bytes(raw),row),"overlay pin")
            rel=row["path"]; dest=repo/rel; old=row["baseline"]
            if old is None:
                need(rel not in by and not dest.exists(),"new source absent")
                put(dest,raw); os.chmod(dest,0o644)
                entries.append({"path":rel,"mode":"100644","blob":row["blob_sha"]})
            else:
                need(same(by[rel],old) and by[rel]["blob"]==old["blob_sha"],"overlay base")
                put(out/"baseline"/rel,read(dest))
                tmp=dest.with_name(dest.name+".pft-new")
                put(tmp,raw); os.chmod(tmp,0o644); os.replace(tmp,dest)
            put(out/"overlay"/rel,raw)
            expected[rel]=("100644",len(raw),row["sha256"])
        applied=tracked_inventory(repo,entries)
        need({x["path"]:(x["mode"],x["bytes"],x["sha256"]) for x in applied}==expected,
             "only five exact overlays")
        put(out/"APPLIED_SOURCE_INVENTORY.json",encode(applied))
        phase("rust195_supply",[tools["rustup"],"toolchain","install","1.95.0",
              "--profile","minimal","--no-self-update"],wall=600,cpu=(300,360),stream_cap=4*MIB)
        cargo=[tools["rustup"],"run","1.95.0","cargo"]
        f=phase("rustc_version",[tools["rustup"],"run","1.95.0","rustc","-vV"],
                wall=15,cpu=(5,8),as_bytes=512*MIB,stream_cap=MIB)
        version=read(f/"stdout.raw").decode()
        need("release: 1.95.0\n" in version and
             "host: x86_64-unknown-linux-gnu\n" in version,"exact Rust release/host")
        phase("cargo_version",cargo+["--version"],
              wall=15,cpu=(5,8),as_bytes=512*MIB,stream_cap=MIB)
        phase("nextest0137_supply",cargo+["install","--locked","--version","0.9.137",
              "cargo-nextest","--root",str(task/"tools")],wall=1200,cpu=(1200,1260),stream_cap=8*MIB)
        f=phase("nextest_version",cargo+["nextest","--version"],
                wall=15,cpu=(5,8),as_bytes=GIB,stream_cap=MIB)
        need(re.match(r"cargo-nextest 0[.]9[.]137(?:\s|$)",read(f/"stdout.raw").decode()),
             "exact nextest version")
        result["nextest_binary"]=pin_file(task/"tools/bin/cargo-nextest")
        result["rust_toolchain_files"]={}
        toolchain=task/"rustup-home/toolchains/1.95.0-x86_64-unknown-linux-gnu"
        for rel in ("bin/rustc","bin/cargo","lib/rustlib/multirust-channel-manifest.toml"):
            result["rust_toolchain_files"][rel]=pin_file(toolchain/rel)
        put(out/"RUST_CHANNEL_MANIFEST.toml",
            read(toolchain/"lib/rustlib/multirust-channel-manifest.toml",4*MIB))
        phase("locked_fetch",cargo+["fetch","--locked","--target","x86_64-unknown-linux-gnu"],
              wall=600,cpu=(300,360),stream_cap=4*MIB)
        supply=[{"path":str(p.relative_to(task)),**pin_file(p)}
                for p in sorted((task/"cargo-home/registry/cache").glob("*/*.crate"))]
        put(out/"SUPPLY_CRATE_INVENTORY.json",encode(supply))
        nextest_locks=list((task/"cargo-home/registry/src").glob("*/cargo-nextest-0.9.137/Cargo.lock"))
        nextest_archives=list((task/"cargo-home/registry/cache").glob("*/cargo-nextest-0.9.137.crate"))
        need(len(nextest_locks)==1 and len(nextest_archives)==1,
             "exact nextest crate and original locked dependency file")
        put(out/"NEXTEST_ORIGINAL_CARGO_LOCK",read(nextest_locks[0]))
        result["nextest_source_archive"]=pin_file(nextest_archives[0])
        offline=dict(env,CARGO_NET_OFFLINE="true")
        phase("locked_full_build",cargo+["test","--no-run","--locked","--offline",
              "--all-targets","--all-features","--message-format=json"],
              env=offline,wall=3300,cpu=(3300,3360),stream_cap=16*MIB)
        result["build_completed"]=True
        for group in ("metadata","original"):
            selected=roster["groups"][group]
            if group=="metadata":
                wall,cpu,test_as,test_cpu,test_file,test_nofile=120,(90,100),256*MIB,(5,8),MIB,64
            else:
                wall,cpu,test_as,test_cpu,test_file,test_nofile=600,(500,550),4*GIB,(120,130),16*MIB,512
            runner=(tools["prlimit"]+" --cpu="+str(test_cpu[0])+":"+str(test_cpu[1])+
                    " --as="+str(test_as)+" --fsize="+str(test_file)+
                    " --nofile="+str(test_nofile)+" --")
            run_env=dict(offline,CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER=runner)
            list_runner=(tools["prlimit"]+" --cpu=5:8 --as="+str(256*MIB)+
                         " --fsize="+str(MIB)+" --nofile=64 --")
            list_env=dict(offline,CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER=list_runner)
            common=["--locked","--offline","--all-features","--lib",
                    "--config-file",str(package/"nextest.toml"),"-E",selected["filter"]]
            f=phase(group+"_list",cargo+["nextest","list"]+common+["--message-format=json"],
                    env=list_env,wall=90,cpu=(80,85),stream_cap=8*MIB)
            actual=observed_selection(read(f/"stdout.raw",8*MIB),selected["names"],task/"target")
            result["groups"][group]={"list":actual,"junit":None,"target_runner":runner,
                                    "list_target_runner":list_runner,"per_test_cpu_rss":None}
            put(out/(group+"_SELECTED.json"),encode(actual))
            try:
                phase(group+"_run",cargo+["nextest","run"]+common+[
                      "--profile",group,"--retries","0","--no-fail-fast","--no-capture"],
                      env=run_env,wall=wall,cpu=cpu,as_bytes=4*GIB,stream_cap=8*MIB)
            finally:
                j=repo/"target/nextest"/group/"junit.xml"
                if j.is_file(): put(out/(group+"_junit.xml"),read(j,16*MIB))
            result["groups"][group]["junit"]=junit_result(
                read(out/(group+"_junit.xml"),16*MIB),selected["names"])
            for b in actual["binaries"].values():
                b["after"]=pin_file(b["path"])
                need(b["before"]==b["after"],"test binary changed")
        need(sum(x["junit"]["count"] for x in result["groups"].values())==30,"30 cases")
        result["tests_passed"]=True
        result["status"]="completed_selected_tests_passed"
    except BaseException as exc:
        result["errors"].append({"type":type(exc).__name__,"message":str(exc),
                                 "traceback":traceback.format_exc()})
    finally:
        post=time.monotonic()
        post_cpu=resource.getrusage(resource.RUSAGE_SELF)
        try:
            if expected is not None:
                after=tracked_inventory(repo,entries)
                put(out/"POST_SOURCE_INVENTORY.json",encode(after))
                good={x["path"]:(x["mode"],x["bytes"],x["sha256"]) for x in after}==expected
                result["post_identity"]["all_tracked_sources_preserved"]=good
                need(good,"source/lock changed")
            if freeze is not None:
                result["package_after"]=package_pins(package,freeze)
                need(result["package_after"]==result["package_before"],"package changed")
            if phase_module:
                result["owned_children_final"]=phase_module.children()
                need(not result["owned_children_final"],"unsettled children")
        except BaseException as exc:
            result["errors"].append({"post_identity":repr(exc),"traceback":traceback.format_exc()})
        after_cpu=resource.getrusage(resource.RUSAGE_SELF)
        result["post_identity"]["wall_seconds"]=time.monotonic()-post
        result["post_identity"]["self_cpu_seconds"]=(
            after_cpu.ru_utime+after_cpu.ru_stime-post_cpu.ru_utime-post_cpu.ru_stime)
        if result["errors"]: result["status"]="failed"
        result["owner_prefix_wall_seconds"]=time.monotonic()-started
        result["owner_prefix_self_cpu_seconds"]=after_cpu.ru_utime+after_cpu.ru_stime
        result["owner_prefix_max_rss_kib"]=after_cpu.ru_maxrss
        result["filesystem_free_after_bytes"]=shutil.disk_usage(task).free
        result["cost_scope"]="Phase wait4 and owner self CPU are separate. Do not add nested test/nextest CPU twice. Self CPU is process-start through the pre-serialization observation, including imports; wall is main-start through that prefix, excluding interpreter/import startup. Both exclude final receipt/fsync and upload. List discovery is not case execution."
        result["pending"]=["no-default feature gate","all original tests","clippy/release",
                           "prospective merge gate","whole operator catalog migration",
                           "real SSH/provider/deployment"]
        raw=encode(result)
        put(out/"RUN_RECEIPT.json",raw)
        sys.stdout.buffer.write(raw)
        sys.stdout.buffer.flush()
    return 0 if result["status"]=="completed_selected_tests_passed" else 1

if __name__=="__main__":
    raise SystemExit(main())
