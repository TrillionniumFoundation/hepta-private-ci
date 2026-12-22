import collections
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import time

BASE=Path("/home/qian-qi/hepta-linux-combination-d01ae8c518bc-v1")
SOURCE=BASE/"source"
TARGET=BASE/"target-linux-rust196"
OUT=BASE/"diagnostics"/"cancel-resume-v2"
WORKER="1a29ba3e518-d253-75f6"
CLI="1a29b89855f-d253-73d2"
EXPECTED_MANIFEST="c3c21cd72e3373f4ef8e5b105f0eb38f9e226a0afba47446757b3e3f9716ecf3"
EXPECTED_TREE="ee850c3f8d29da5bac7260d9399b173acfb3f6f8"
EXPECTED_CODEX="0040786aab89b22d17cdd5331437fe5abdd838ad"
EXPECTED_LOCK="6e5743bd09843892112cbf1f9286e92f760f05207eeff1536802f88717c4599c"

def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()

def write_new(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("x") as out:
        json.dump(value,out,ensure_ascii=False,indent=2)
        out.write("\n")
        out.flush()
        os.fsync(out.fileno())

def blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()

def tree_of(entries):
    root={}
    for row in entries:
        cursor=root
        parts=row["path"].split("/")
        for part in parts[:-1]:
            cursor=cursor.setdefault(part,{})
        if parts[-1] in cursor:
            raise RuntimeError("duplicate actual tree path")
        cursor[parts[-1]]=(row["mode"],row["git_blob_sha1"])
    def render(node):
        data=bytearray()
        for name in sorted(node,key=lambda n:(n+"/" if isinstance(node[n],dict) else n).encode()):
            item=node[name]
            if isinstance(item,dict):
                mode,oid="40000",render(item)
            else:
                mode,oid=item
            data.extend(mode.encode()+b" "+name.encode()+b"\0"+bytes.fromhex(oid))
        return hashlib.sha1(b"tree "+str(len(data)).encode()+b"\0"+data).hexdigest()
    return render(root),render(root["codex-rs"])

def verify_source():
    manifest_path=BASE/"input/combined-source-manifest.json"
    actual_manifest_sha=digest(manifest_path)
    if actual_manifest_sha!=EXPECTED_MANIFEST:
        raise RuntimeError("manifest identity mismatch")
    manifest=json.loads(manifest_path.read_text())
    expected={row["path"]:row for row in manifest["entries"]}
    actual_paths=set()
    for directory,dirs,files in os.walk(SOURCE,followlinks=False):
        for name in list(dirs):
            p=Path(directory)/name
            if p.is_symlink():
                actual_paths.add(p.relative_to(SOURCE).as_posix())
                dirs.remove(name)
        for name in files:
            actual_paths.add((Path(directory)/name).relative_to(SOURCE).as_posix())
    rows=[]
    changed=[]
    missing=sorted(set(expected)-actual_paths)
    extra=sorted(actual_paths-set(expected))
    modes=collections.Counter()
    for relative in sorted(set(expected)&actual_paths):
        p=SOURCE/relative
        st=p.lstat()
        if stat.S_ISLNK(st.st_mode):
            data=os.readlink(p).encode()
            mode="120000"
        elif stat.S_ISREG(st.st_mode):
            data=p.read_bytes()
            mode="100755" if st.st_mode&stat.S_IXUSR else "100644"
            modes[oct(stat.S_IMODE(st.st_mode))]+=1
        else:
            changed.append({"path":relative,"reason":"unsupported type"})
            continue
        row={"path":relative,"type":"blob","mode":mode,"bytes":len(data),
             "sha256":hashlib.sha256(data).hexdigest(),"git_blob_sha1":blob(data)}
        rows.append(row)
        if row!=expected[relative]:
            changed.append({"path":relative,"expected":expected[relative],"actual":row})
    tree,codex=tree_of(rows)
    lock=digest(SOURCE/"codex-rs/Cargo.lock")
    return {
       "manifest_sha256":actual_manifest_sha,"expected_entries":len(expected),
       "actual_paths":len(actual_paths),"verified_entries":len(rows),
       "missing":missing,"extra":extra,"changed":changed,
       "actual_tree":tree,"actual_codex_tree":codex,"cargo_lock_sha256":lock,
       "path_type_mode_blob_sha256_all_equal":not(missing or extra or changed),
       "expected_tree_equal":tree==EXPECTED_TREE,
       "expected_codex_tree_equal":codex==EXPECTED_CODEX,
       "expected_lock_equal":lock==EXPECTED_LOCK,
       "posix_regular_mode_counts":dict(modes),
       "scope":"No source mutation. Git tracked mode is checked; POSIX group-write bits are reported separately."
    }

def capture_job(job):
    root=Path.home()/".local/state/hepta-runtime-mac-worker/jobs"/job
    dest=OUT/"job_records"/job
    dest.mkdir(parents=True)
    rows=[]
    contents={}
    for name in ("request.json","launch.json","owner-intent.json","started.json",
                 "child.json","cancel-request.json","exit.json","exit.witness.json",
                 "stdout.log","stderr.log"):
        p=root/name
        if not p.exists():
            rows.append({"name":name,"exists":False})
            continue
        b=p.read_bytes()
        with (dest/name).open("xb") as out:
            out.write(b)
        rows.append({"name":name,"exists":True,"bytes":len(b),
                     "sha256":hashlib.sha256(b).hexdigest()})
        if name.endswith(".json"):
            contents[name]=json.loads(b)
    return {"job_id":job,"files":rows,"records":contents}

def command(argv):
    env=os.environ.copy()
    env.setdefault("XDG_RUNTIME_DIR","/run/user/"+str(os.getuid()))
    try:
        p=subprocess.run(argv,env=env,text=True,capture_output=True,timeout=12)
        return {"argv":argv,"exit_code":p.returncode,"stdout":p.stdout,
                "stderr":p.stderr,"timed_out":False}
    except subprocess.TimeoutExpired as error:
        return {"argv":argv,"exit_code":None,"timed_out":True,
                "stdout":(error.stdout or b"").decode(errors="replace") if isinstance(error.stdout,bytes) else error.stdout,
                "stderr":(error.stderr or b"").decode(errors="replace") if isinstance(error.stderr,bytes) else error.stderr}

def owned_matching_processes():
    result=[]
    for p in Path("/proc").iterdir():
        if not p.name.isdecimal() or int(p.name)==os.getpid():
            continue
        try:
            if p.stat().st_uid!=os.getuid():
                continue
            argv=(p/"cmdline").read_bytes()
            if not (str(SOURCE).encode() in argv or str(TARGET).encode() in argv or str(BASE/"run_gate_stage").encode() in argv):
                continue
            status=(p/"status").read_text()
            wanted={}
            for line in status.splitlines():
                if line.split(":",1)[0] in ("Name","State","Pid","PPid","VmRSS","VmHWM"):
                    k,v=line.split(":",1)
                    wanted[k]=v.strip()
            result.append(wanted)
        except (OSError,ValueError):
            continue
    return result

def cache_observation():
    dep=TARGET/"debug/deps"
    entries=list(dep.iterdir()) if dep.exists() else []
    counts=collections.Counter(p.suffix or "<no suffix>" for p in entries if p.is_file())
    prefixes=("codex_hepta_infer_worker_host-","cell_circuit_route-",
              "native_terminal_capture_driver-","native_terminal_capture_durable_driver-",
              "native_terminal_capture_durable_history-","decision_replay_binding-")
    candidates=[]
    for p in sorted(entries):
        if not p.is_file() or not p.name.startswith(prefixes):
            continue
        st=p.stat()
        with p.open("rb") as stream:
            magic=stream.read(4).hex()
        candidates.append({"path":str(p),"bytes":st.st_size,"mode":oct(stat.S_IMODE(st.st_mode)),
                           "elf_magic":magic,
                           "sha256":digest(p) if magic=="7f454c46" else None})
    cli=TARGET/"debug/codex"
    cli_data={"exists":cli.is_file()}
    if cli.is_file():
        with cli.open("rb") as stream:
            magic=stream.read(4).hex()
        cli_data.update({"path":str(cli),"bytes":cli.stat().st_size,"sha256":digest(cli),"elf_magic":magic})
    fresh_junit=TARGET/"nextest/local/junit.xml"
    return {"target":str(TARGET),"deps_entries":len(entries),"file_suffix_counts":dict(counts),
            "fingerprint_directory_exists":(TARGET/"debug/.fingerprint").is_dir(),
            "fingerprint_directories":sum(1 for p in (TARGET/"debug/.fingerprint").iterdir() if p.is_dir()) if (TARGET/"debug/.fingerprint").is_dir() else None,
            "target_exists":TARGET.exists(),"debug_exists":(TARGET/"debug").exists(),
            "target_root_entries":sorted(p.name for p in TARGET.iterdir()) if TARGET.is_dir() else [],
            "debug_root_entries":sorted(p.name for p in (TARGET/"debug").iterdir()) if (TARGET/"debug").is_dir() else [],
            "selected_test_prefix_candidates":candidates,"cli":cli_data,
            "junit":{"exists":fresh_junit.exists(),"path":str(fresh_junit)},
            "note":"File existence/cache inventory is not test execution. No Cargo/Nextest command invoked."}

started=time.time()
OUT.mkdir(parents=True,exist_ok=False)
worker=capture_job(WORKER)
cli_job=capture_job(CLI)
request=worker["records"]["request.json"]
unit=request["unit"]
properties=("LoadState","ActiveState","SubState","Result","ExecMainCode","ExecMainStatus",
            "ExecMainStartTimestamp","ExecMainExitTimestamp","CPUUsageNSec","MemoryCurrent",
            "MemoryPeak","MemoryMax","TasksCurrent","OOMPolicy","ControlGroup","InvocationID")
systemd=command(["/usr/bin/systemctl","--user","show",unit,"--no-pager",
                 "--property="+",".join(properties)])
journal=command(["/usr/bin/journalctl","--user","-u",unit,"--no-pager","-n","100",
                 "--since","@1797907530","--until","@1797908480","-o","json"])
invocation=worker["records"]["started.json"]["invocation_id"]
journal_by_invocation=command(["/usr/bin/journalctl","--user",
                              "_SYSTEMD_INVOCATION_ID="+invocation,
                              "--no-pager","-n","100","-o","json"])
write_new(OUT/"SERVICE_METADATA.json",{"systemd_show":systemd,"journal_by_unit":journal,"journal_by_invocation":journal_by_invocation})
source=verify_source()
write_new(OUT/"SOURCE_POST_CANCEL_VERIFICATION.json",source)
cache=cache_observation()
matches=owned_matching_processes()
st=os.statvfs(BASE)
resources={"available_disk_bytes":st.f_bavail*st.f_frsize,"free_inodes":st.f_favail,
           "loadavg":os.getloadavg(),"memory":{}}
for line in Path("/proc/meminfo").read_text().splitlines():
    if line.split(":",1)[0] in ("MemTotal","MemAvailable","SwapTotal","SwapFree"):
        k,v=line.split(":",1)
        resources["memory"][k]=v.strip()
logs={}
for name in ("cli-build-attempt1.log","worker-linux-attempt1.log"):
    p=BASE/"logs"/name
    t=p.read_text(errors="replace")
    logs[name]={"bytes":p.stat().st_size,"sha256":digest(p),"line_count":len(t.splitlines()),
                "last_lines":t.splitlines()[-40:],
                "nextest_start_or_summary_lines":[line for line in t.splitlines() if "Starting" in line or "Summary" in line or "test result:" in line],
                "required_evidence_lines":[line for line in t.splitlines() if any(marker in line for marker in
                  ("HEPTA_SEQUENCE_PROVIDER_EVIDENCE","HEPTA_ASYNC_HOST_EVIDENCE","HEPTA_CELL_ASYNC_INPUT","RESTORE_PROCESS_EVIDENCE"))]}
result={"schema":"linux_cancel_readonly_diagnostic_v2","observed_unix_s":time.time(),
        "worker":worker,"cli_job":cli_job,"systemd_show":systemd,
        "journal_by_unit":journal,"journal_by_invocation":journal_by_invocation,
        "source_verification":source,"cache":cache,"matching_live_processes":matches,
        "resources":resources,"logs":logs,"wall_seconds":time.time()-started,
        "mutations":"Only new diagnostic outputs below this independent diagnostics directory; no source, target, runtime job records, services or old evidence changed.",
        "rust_commands_executed":[],"rust_jobs_started_or_cancelled":[],
        "interpretation":"Observe explicit cancel request and terminal state. Do not infer requester or reason absent supporting records. No cancelled gate qualifies as PASS."}
write_new(OUT/"CANCELLATION_DIAGNOSTIC_V2.json",result)
print(json.dumps({"output":str(OUT/"CANCELLATION_DIAGNOSTIC_V2.json"),
                  "bytes":(OUT/"CANCELLATION_DIAGNOSTIC_V2.json").stat().st_size,
                  "sha256":digest(OUT/"CANCELLATION_DIAGNOSTIC_V2.json"),
                  "source_verified":source["path_type_mode_blob_sha256_all_equal"],
                  "source_tree":source["actual_tree"],
                  "cli":cache["cli"],
                  "selected_test_prefix_candidates":cache["selected_test_prefix_candidates"],
                  "matching_live_processes":matches,
                  "systemd_exit":systemd["exit_code"],
                  "journal_by_unit_exit":journal["exit_code"],
                  "journal_by_invocation_exit":journal_by_invocation["exit_code"],
                  "wall_seconds":result["wall_seconds"]},indent=2))
