"""Restore the fixed 39-package CPU environment; no model import, assets or inference."""
import base64, csv, email.parser, hashlib, importlib.metadata as md, io, json, os, platform, re
import resource, shutil, signal, stat, subprocess, sys, time, traceback, zipfile
from pathlib import Path, PurePosixPath
ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-science-restore-20261218-v1")
TARGET = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv")
BASE = "/usr/bin/python3.12"
BASE_SHA = "665275d9e92ca17f6d04903b20c235ff1071d121c0a920ce1e08b6f234c7091a"
PLAN_SHA = "24c83f92428be7766742f509e88a4274cadc1398ec36c87558de2221b26a7136"
DOWNLOADER = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed39-wheel-download-20261218-v1.py")
DOWNLOADER_SHA = "26f14fdce7997488fca22257273a647e7b4168bb5a2c59566dd5b6fd7f8117de"
START = time.monotonic()
EVIDENCE, ACTIVE, UNSAFE = None, None, False
R = {"schema":"hepta.encoder.fixed39-environment-restoration.v1","commands":[],
     "environment_restored":False,"model_imported":False,"model_downloaded":False,"encoder_accepted":False,
     "science_executed":False,"automatic_next_stage":False,"retries":0,
     "command_deadline_seconds":840,"outer_timeout_requested_seconds":900}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def check():
    need(time.monotonic()-START < 840, "COMMAND_CHECKPOINT_DEADLINE")

def stamp(s):
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]

def encode(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()

def raw_pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),
            "git_blob":hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()}

def file_read(path, cap, target=None, collect=False, deadline=True):
    path=Path(path)
    if deadline:check()
    need(path.is_absolute() and path.resolve()==path,"CANONICAL_FILE")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    h,count,chunks=hashlib.sha256(),0,[]
    try:
        a=os.fstat(fd)
        need(stat.S_ISREG(a.st_mode) and a.st_nlink==1 and not a.st_mode&0o7000
             and 0<=a.st_size<=cap,"REGULAR_BOUNDED_FILE")
        git=hashlib.sha1(b"blob "+str(a.st_size).encode()+b"\0")
        while count<=cap:
            if deadline:check()
            block=os.read(fd,min(1048576,cap+1-count))
            if not block:break
            need(count+len(block)<=cap,"FILE_GROWTH")
            if target is not None:need(target.write(block)==len(block),"COPY_SHORT_WRITE")
            if collect:chunks.append(block)
            h.update(block);git.update(block);count+=len(block)
        b=os.fstat(fd)
        need(count==a.st_size and stamp(a)==stamp(b)==stamp(os.stat(path,follow_symlinks=False)),
             "FILE_CHANGED")
        return {"bytes":count,"sha256":h.hexdigest(),"git_blob":git.hexdigest(),"stat":stamp(b)},b"".join(chunks)
    finally:
        os.close(fd)

def identity(path, cap=4194304):
    found,_=file_read(path,cap,deadline=False)
    return {k:found[k] for k in ("bytes","sha256")}

def exact(path, expected, cap, expected_stat=None):
    found,raw=file_read(path,cap,collect=True)
    need(all(found[k]==v for k,v in expected.items()),"FILE_IDENTITY:"+str(path))
    need(expected_stat is None or found["stat"]==expected_stat,"OBSERVED_FILE_CHANGED:"+str(path))
    return raw

def save_raw(name, raw):
    need(EVIDENCE is not None and len(raw)<=2097152,"EVIDENCE_FILE_BOUND")
    p=EVIDENCE/name
    need(p.parent==EVIDENCE and not p.exists(),"FRESH_EVIDENCE")
    with p.with_name(p.name+".preparing").open("xb") as f:
        need(f.write(raw)==len(raw),"EVIDENCE_WRITE")
        f.flush();os.fsync(f.fileno())
    os.rename(f.name,p)
    return raw_pin(raw)
def save(name, obj):
    return save_raw(name,encode(obj))
def absent(pid):
    try:
        os.killpg(pid, 0)
        return False
    except ProcessLookupError:
        return True

def cleanup(p, row):
    global UNSAFE
    end = time.monotonic()+2
    try:
        for sig, seconds in ((signal.SIGTERM, .8), (signal.SIGKILL, 1.2)):
            if not absent(p.pid):
                os.killpg(p.pid, sig)
            until = min(end, time.monotonic()+seconds)
            while time.monotonic() < until:
                p.poll()
                if absent(p.pid):
                    break
                time.sleep(.02)
        row["group_absent"] = absent(p.pid)
        row["leader_returncode_after_cleanup"] = p.poll()
    except BaseException as exc:
        row["cleanup_error"] = repr(exc)
        raise
    finally:
        UNSAFE = row.get("group_absent") is not True

def run(name, argv, seconds, env):
    global ACTIVE, UNSAFE
    check()
    need(not UNSAFE, "UNCONFIRMED_CHILD_GROUP")
    row = {"name": name, "argv": argv, "timeout": False, "group_absent": False}
    R["commands"].append(row)
    start = time.monotonic()
    p = None
    try:
        with (EVIDENCE/(name+".stdout")).open("xb") as out, (EVIDENCE/(name+".stderr")).open("xb") as err:
            p = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                 cwd=ROOT, env=env, start_new_session=True)
            ACTIVE = p
            row["pid"] = p.pid
            try:
                row["returncode"] = p.wait(timeout=min(seconds, max(.01, 840-(time.monotonic()-START))))
            except subprocess.TimeoutExpired:
                row["timeout"] = True
                raise
            finally:
                cleanup(p, row)
        need(row["returncode"] == 0 and row["group_absent"], "COMMAND_FAILED:"+name)
    finally:
        ACTIVE = None
        row["elapsed_seconds"] = time.monotonic()-start
        row["logs"] = {s: identity(EVIDENCE/(name+"."+s)) for s in ("stdout", "stderr")
                       if (EVIDENCE/(name+"."+s)).is_file()}
        save("command_"+name+".json", row)

def stop(signum, frame):
    raise TimeoutError("PARENT_SIGNAL:"+str(signum))

def resource_state():
    membership = Path("/proc/self/cgroup").read_text()
    mounts = Path("/proc/self/mountinfo").read_text()
    entries = [line.split(":", 2)[2] for line in membership.splitlines() if line.startswith("0::")]
    normal = [line.split() for line in mounts.splitlines() if " - cgroup2 " in line]
    need(len(entries) == 1 and any(x[3:5] == ["/", "/sys/fs/cgroup"] for x in normal), "KNOWN_CGROUP2_LAYOUT")
    leaf = Path("/sys/fs/cgroup")/entries[0].lstrip("/")
    need(leaf.resolve().is_relative_to(Path("/sys/fs/cgroup")), "CGROUP_PATH")
    rows = []
    for p in [leaf]+list(leaf.parents):
        if p == Path("/sys/fs/cgroup") or not p.is_relative_to(Path("/sys/fs/cgroup")):
            break
        need(len(rows) < 32, "CGROUP_DEPTH")
        row = {"path": str(p), "memory.max": (p/"memory.max").read_text().strip(),
               "cpu.max": (p/"cpu.max").read_text().strip()}
        rows.append(row)
    need(rows[0]["memory.max"] == str(4*1024**3), "NEW_PREPARATION_MEMORY_LIMIT")
    quota, period = rows[0]["cpu.max"].split()
    need(quota != "max" and int(quota) == int(period), "NEW_PREPARATION_ONE_CPU")
    need(all(x["memory.max"] == "max" or int(x["memory.max"]) >= 4*1024**3 for x in rows[1:]), "ANCESTOR_MEMORY_LIMIT")
    need(membership == Path("/proc/self/cgroup").read_text(), "CGROUP_CHANGED")
    free = shutil.disk_usage(ROOT.parent).free
    need(free >= 16*1024**3, "PREPARATION_FREE_DISK")
    return {"cgroup_membership":membership,"cgroup_chain":rows,"disk_free_bytes":free,
            "visible_root_boundary":"/sys/fs/cgroup", "root_control_files_not_applicable":True,
            "rlimits":{str(k):resource.getrlimit(k) for k in (resource.RLIMIT_AS,resource.RLIMIT_FSIZE,resource.RLIMIT_CPU)},
            "space_reserved":False,"physical_cpu_reservation":False}

def validated_input(raw):
    need(len(raw)<=1048576,"INPUT_BOUND")
    data=json.loads(raw);plan_raw=data["plan_original"].encode()
    need(hashlib.sha256(plan_raw).hexdigest()==PLAN_SHA,"PLAN_SHA")
    plan=json.loads(plan_raw);values={}
    need(set(data)=={"schema","plan_original","originals"} and data["schema"]=="hepta.encoder.fixed39-input.v1",
         "INPUT_SCHEMA")
    need(set(data["originals"])==set(plan["originals"]),"ORIGINAL_CLOSURE")
    for key,expected in plan["originals"].items():
        body=data["originals"][key].encode();need(raw_pin(body)==expected,"ORIGINAL_PIN:"+key)
        values[key]=json.loads(body)
    observed,old,lock=(values[k] for k in
        ("observed_restoration_metadata","original_dependency_closure","original_runtime_lock"))
    need(observed["complete"] is True and not observed["failures"] and old["dependency_closure"] is True
         and not old["dependency_violations"] and len(lock["packages"])==39,"ACTUAL_METADATA_CLOSURE")
    wheels=plan["packages"];need(len(wheels)==39 and len({w["name"] for w in wheels})==39,"39_UNIQUE")
    newer={w["name"]:w for w in observed["packages"]};older={w["name"]:w for w in old["packages"]}
    existing={w["name"]:w for w in observed["existing_wheels"]}
    heads={Path(f["path"]).name.split(".")[0]:json.loads(f["text"])
           for f in values["actual_cpu_heads_original"]["files"]}
    for w in wheels:
        n=w["name"];need(lock["packages"].get(n)==w["version"],"FIXED_39_VERSION")
        reference=newer[n] if n in newer else older[n]
        for key in ("name","version","filename","url","bytes","sha256"):
            need(w[key]==reference[key],"FROZEN_WHEEL:"+n+":"+key)
        need(w["metadata_bytes"]==reference["metadata"]["bytes"] and
             w["metadata_sha256"]==reference["metadata"]["sha256"],"OBSERVED_METADATA:"+n)
        if n in older:
            need(w["requires_dist"]==older[n]["requires_dist"] and
                 w["requires_python"]==older[n]["requires_python"],"ORIGINAL_DEPENDENCIES")
        else:
            need(n=="pip" and w["requires_python"]==">=3.7" and w["requires_dist"]==[],"PIP24_DECLARATION")
        reuse=n in existing and existing[n]["state"]=="verified"
        need(w["origin"]==("verified_v6_wheel_copy" if reuse else "official_fixed_url"),"EXPLICIT_ORIGIN")
        need(w["source_path"]==(existing[n]["path"] if reuse else None),"EXPLICIT_REUSE_PATH")
        need(re.fullmatch(r"[A-Za-z0-9._+-]+\.whl",w["filename"]) and type(w["bytes"]) is int
             and 0<w["bytes"]<=196253677,"WHOLE_WHEEL_FILENAME_SIZE")
        if n in ("torch","torchvision"):
            head=heads[n]
            need(head["complete"] and head["status"]==200 and head["final_url"]==w["url"]
                 and head["headers"]["Content-Length"]==str(w["bytes"])
                 and head["headers"]["ETag"]==w["etag"]
                 and head["headers"]["Last-Modified"]==w["last_modified"],"ACTUAL_CPU_HEAD")
        else:need(w["etag"] is None and w["last_modified"] is None,"NO_INVENTED_VALIDATOR")
    copied=[w for w in wheels if w["origin"]=="verified_v6_wheel_copy"]
    remote=[w for w in wheels if w["origin"]=="official_fixed_url"]
    need(len(copied)==19 and sum(w["bytes"] for w in copied)==4124324 and len(remote)==20
         and sum(w["bytes"] for w in remote)==285651470,"EXACT_DOWNLOAD_COPY_TOTALS")
    need(plan["root"]==str(ROOT) and plan["target_venv"]==str(TARGET)
         and plan["verified_original_wheelhouse"]==str(TARGET.parent/"wheelhouse")
         and plan["original_record_root"]==str(TARGET.parent/"evidence"),"FIXED_PATHS")
    return plan,plan_raw,observed,lock

def wheel_metadata(path,w):
    with zipfile.ZipFile(path) as z:
        entries=z.infolist();largest=max(x.file_size for x in entries);soft=resource.getrlimit(resource.RLIMIT_FSIZE)[0]
        need(soft==resource.RLIM_INFINITY or soft>=largest,"INSTALLED_WHOLE_MEMBER_FSIZE")
        R["wheel_uncompressed_declared_bytes"]=R.get("wheel_uncompressed_declared_bytes",0)+sum(x.file_size for x in entries)
        need(R["wheel_uncompressed_declared_bytes"]<=4*1024**3,"DECLARED_INSTALL_BYTES_BOUND")
        rows=[x for x in entries if len(PurePosixPath(x.filename).parts)==2
              and PurePosixPath(x.filename).parts[0].endswith(".dist-info")
              and PurePosixPath(x.filename).parts[1]=="METADATA"]
        need(len(rows)==1 and rows[0].file_size==w["metadata_bytes"]<=2097152,"OWN_WHEEL_METADATA")
        raw=z.read(rows[0])
    need(hashlib.sha256(raw).hexdigest()==w["metadata_sha256"],"FULL_METADATA_HASH")
    m=email.parser.BytesParser().parsebytes(raw)
    need(re.sub(r"[-_.]+","-",m["Name"]).lower()==w["name"] and m["Version"]==w["version"]
         and m.get("Requires-Python")==w["requires_python"] and
         m.get_all("Requires-Dist",[])==w["requires_dist"],"WHEEL_METADATA_FIELDS")
    save_raw(w["name"]+".METADATA.original.txt",raw)
    return rows[0].filename

def copy_verified(w,observed):
    source=Path(w["source_path"])
    need(source==TARGET.parent/"wheelhouse"/w["filename"],"REUSE_OWNED_PATH")
    partial=ROOT/"wheelhouse"/(w["filename"]+".partial")
    with partial.open("xb") as target:
        found,_=file_read(source,w["bytes"],target=target)
        need(found["stat"]==observed["stat"] and found["bytes"]==w["bytes"]
             and found["sha256"]==w["sha256"],"REUSE_FULL_HASH_AND_OBSERVED_STAT")
        target.flush();os.fsync(target.fileno())
    copied,_=file_read(partial,w["bytes"])
    need(copied["bytes"]==w["bytes"] and copied["sha256"]==w["sha256"],"REUSE_NEW_COPY_FULL_HASH")
    final=ROOT/"wheelhouse"/w["filename"];os.rename(partial,final);final.chmod(0o444)
    copied["stat"]=stamp(final.stat())
    return {"source":str(source),"source_identity":found,"copy_identity":copied,"path":str(final)}

def assemble_downloaded(w,parts,summary):
    partial=ROOT/"wheelhouse"/(w["filename"]+".partial")
    count,h,record_rows=0,hashlib.sha256(),[]
    with partial.open("xb") as target:
        for spec in parts:
            declared=summary[spec["id"]]
            need(declared["complete"] is True,"ALL_PARTS_COMPLETE")
            raw=exact(ROOT/"download_records"/(spec["id"]+".json"),declared["record"],262144)
            row=json.loads(raw)
            need(all(row[k]==v for k,v in spec.items()) and row["complete"] is True
                 and row["request_attempts"]==1 and row["response_admitted"] is True
                 and row["written_bytes"]==spec["bytes"] and row["partial_identity_verified"] is True,
                 "COMPLETE_PART_RECORD")
            path=ROOT/"parts"/(spec["id"]+".part")
            need(row["retained_path"]==str(path) and spec["first"]==count,"EXACT_PART_PATH_ORDER")
            found,body=file_read(path,spec["bytes"],collect=True)
            need(found["bytes"]==spec["bytes"] and
                 all(found[k]==row["disk_identity"][k] for k in ("bytes","sha256","stat")),"PART_DISK_REVALIDATION")
            need(target.write(body)==len(body),"ASSEMBLY_SHORT_WRITE")
            h.update(body);count+=len(body);record_rows.append({"id":spec["id"],"record":declared["record"]})
        target.flush();os.fsync(target.fileno())
    need(count==w["bytes"] and h.hexdigest()==w["sha256"],"FULL_ASSEMBLY_WHEEL_HASH")
    actual,_=file_read(partial,w["bytes"])
    need(actual["bytes"]==w["bytes"] and actual["sha256"]==w["sha256"],"WHEEL_DISK_READBACK")
    final=ROOT/"wheelhouse"/w["filename"];os.rename(partial,final);final.chmod(0o444)
    actual["stat"]=stamp(final.stat())
    return {"path":str(final),"whole_identity":actual,"part_records":record_rows}

def installed_path(site,rel):
    pure=PurePosixPath(rel)
    need(not pure.is_absolute() and str(pure)==rel and "\\" not in rel,"RECORD_RELATIVE_PATH")
    p=Path(os.path.abspath(site/rel))
    need(p.is_relative_to(TARGET) and p.resolve()==p,"RECORD_OWNED_TARGET")
    return p
def verify_installed(wheels,meta_paths,observed,lock):
    site=TARGET/"lib/python3.12/site-packages"
    need(site.resolve()==site and site.is_dir(),"EXACT_NEW_SITE")
    distributions={}
    for d in md.distributions(path=[str(site)]):
        name=re.sub(r"[-_.]+","-",d.metadata.get("Name","")).lower()
        need(name not in distributions and name in lock["packages"] and
             d.version==lock["packages"][name],"EXACT_INSTALLED_VERSION")
        distributions[name]=d
    need(set(distributions)==set(lock["packages"]),"ALL_39_DISTRIBUTIONS")
    known,summary,total,count={},[],0,0
    with (EVIDENCE/"installed_files.jsonl").open("xb") as ledger:
        for di,w in enumerate(wheels):
            name=w["name"];d=distributions[name]
            exact(site/meta_paths[name],{"bytes":w["metadata_bytes"],"sha256":w["metadata_sha256"]},2097152)
            records=[str(x) for x in d.files or [] if len(PurePosixPath(str(x)).parts)==2
                     and PurePosixPath(str(x)).parts[0].endswith(".dist-info")
                     and PurePosixPath(str(x)).parts[1]=="RECORD"]
            need(len(records)==1,"ONE_TOPLEVEL_RECORD:"+name)
            rp=site/records[0];rid,raw=file_read(rp,2097152,collect=True)
            save_raw(name+".installed.RECORD.original.csv",raw)
            rows=list(csv.reader(io.StringIO(raw.decode())))
            need(0<len(rows)<=40000,"RECORD_ROWS")
            for ri,row in enumerate(rows):
                check();need(len(row)==3,"RECORD_ROW")
                rel,digest,size=row;p=installed_path(site,rel)
                need(str(p) not in known,"INSTALLED_RECORD_OVERLAP")
                if digest:
                    need(re.fullmatch(r"sha256=[A-Za-z0-9_-]{43}",digest) and size.isdigit(),"RECORD_SHA256")
                    expected={"bytes":int(size),"sha256":base64.urlsafe_b64decode(digest[7:]+"=").hex()}
                else:
                    need(p==rp and size=="","ONLY_OWN_RECORD_UNHASHED")
                    expected={k:rid[k] for k in ("bytes","sha256")}
                actual,_=file_read(p,expected["bytes"])
                need(all(actual[k]==v for k,v in expected.items()),"INSTALLED_FULL_HASH:"+name+":"+rel)
                total+=actual["bytes"];count+=1
                need(total<=4*1024**3 and count<=60000,"INSTALLED_BYTES_FILES_BOUND")
                known[str(p)]={k:actual[k] for k in ("bytes","sha256")}
                line=encode([di,ri,actual["bytes"],actual["sha256"]])
                need(ledger.tell()+len(line)<=4194304 and ledger.write(line)==len(line),"LEDGER_BOUND_WRITE")
            need(identity(rp)=={k:rid[k] for k in ("bytes","sha256")},"INSTALLED_RECORD_CHANGED")
            summary.append({"name":name,"version":d.version,"record":rid,"files":len(rows)})
        ledger.flush();os.fsync(ledger.fileno())
    for path in site.rglob("*"):
        check()
        need(not path.is_symlink(),"NO_PACKAGE_TREE_SYMLINK")
        if path.is_file():need(str(path) in known,"UNRECORDED_SITE_FILE")
    comparison=[]
    for row in observed["original_records"]:
        name=row["name"];path=TARGET.parent/"evidence"/("reuse_"+name+".RECORD.original.csv")
        raw=exact(path,{k:row["body"][k] for k in ("bytes","sha256")},2097152,row["stat"])
        matched,skipped=0,{"scripts":0,"pyc":0,"generated_distinfo":0}
        for entry in csv.reader(io.StringIO(raw.decode())):
            need(len(entry)==3,"OLD_RECORD_ROW");rel,digest,size=entry;pure=PurePosixPath(rel)
            if pure.suffix==".pyc" or "__pycache__" in pure.parts:skipped["pyc"]+=1;continue
            if pure.parts[:4]==("..","..","..","bin"):
                need(len(pure.parts)==5,"OLD_SCRIPT_PATH");skipped["scripts"]+=1;continue
            if len(pure.parts)==2 and pure.parts[0].endswith(".dist-info") and pure.parts[1] in (
                    "RECORD","INSTALLER","REQUESTED","direct_url.json"):
                skipped["generated_distinfo"]+=1;continue
            need(re.fullmatch(r"sha256=[A-Za-z0-9_-]{43}",digest) and size.isdigit(),"OLD_PAYLOAD_HASH")
            p=installed_path(site,rel)
            expected={"bytes":int(size),"sha256":base64.urlsafe_b64decode(digest[7:]+"=").hex()}
            need(known.get(str(p))==expected,"OLD_PAYLOAD_DIFFERENCE:"+name+":"+rel);matched+=1
        comparison.append({"name":name,"original_record_path":str(path),"original_record_identity":row["body"],
                           "matched_payloads":matched,"skipped":skipped,"old_external_files_read":False})
    tf={}
    for rel,expected in lock["transformers_sources"].items():
        found,_=file_read(site/"transformers"/rel,2097152)
        actual={"bytes":found["bytes"],"sha256":found["sha256"],"git":found["git_blob"]}
        need(actual==expected,"TRANSFORMERS_SOURCE:"+rel);tf[rel]=actual
    generated={"schema":"hepta.encoder.environment-lock.v1","python":platform.python_version(),
        "python_executable":str(TARGET/"bin/python"),"packages":{n:d.version for n,d in distributions.items()},
        "transformers_commit":lock["transformers_commit"],"transformers_sources":tf,"model_imports":False}
    raw=(json.dumps(generated,sort_keys=True,allow_nan=False)+"\n").encode()
    need(hashlib.sha256(raw).hexdigest()=="d42873ef856eb4d4d3f338895f590e834944a0db43547caa62407efc1078f623",
         "RESTORED_RUNTIME_LOCK_EXACT")
    save_raw("runtime_lock.json",raw)
    save("installed_summary.json",{"packages":summary,"record_verified_bytes":total,"record_verified_files":count,
         "old_payload_comparison":comparison,"old_record_bodies_copied":False,
         "ledger_columns":["distribution_index","record_row_index","bytes","sha256"],
         "original_wheel_archive_identity_inferred_from_RECORD":False})
    return raw_pin(raw)

LAYOUT = "import json,sys,sysconfig;print(json.dumps({'prefix':sys.prefix,'purelib':sysconfig.get_path('purelib'),'platlib':sysconfig.get_path('platlib'),'executable':sys.executable,'version':list(sys.version_info[:3]),'model_modules':[n for n in sys.modules if n.split('.')[0] in {'torch','transformers','numpy','PIL','av'}]}))"

def main():
    global EVIDENCE
    need(len(sys.argv)==3 and all(re.fullmatch("[0-9a-f]{64}",x) for x in sys.argv[1:]),"BOUND_ARGUMENTS")
    need(sys.executable==BASE and sys.version_info[:3]==(3,12,3) and sys.platform=="linux"
         and platform.machine()=="x86_64","SYSTEM_PYTHON_IDENTITY")
    source=Path(__file__)
    source_raw=exact(source,{"sha256":sys.argv[1]},65536)
    raw=sys.stdin.buffer.read(1048577)
    need(hashlib.sha256(raw).hexdigest()==sys.argv[2],"STDIN_SHA")
    plan,plan_raw,observed,lock=validated_input(raw)
    R.update(source=raw_pin(source_raw),input=raw_pin(raw),plan=raw_pin(plan_raw),
             system_python=file_read(Path(BASE),8014048)[0])
    need(R["system_python"]["bytes"]==8014048 and R["system_python"]["sha256"]==BASE_SHA,"SYSTEM_BINARY_PIN")
    child_raw=exact(DOWNLOADER,{"sha256":DOWNLOADER_SHA},16384)
    R["resources_before"]=resource_state()
    soft=resource.getrlimit(resource.RLIMIT_FSIZE)[0]
    need(soft==resource.RLIM_INFINITY or soft>=196253677,"WHOLE_FILE_FSIZE_ADMISSION")
    need(ROOT.parent.resolve()==ROOT.parent and TARGET.parent.resolve()==TARGET.parent
         and TARGET.parent.is_dir() and not os.path.lexists(ROOT) and not os.path.lexists(TARGET),
         "NEW_TASK_AND_ABSENT_SCIENCE_VENV")
    ROOT.mkdir(mode=0o700)
    for name in ("evidence","sources","parts","download_records","wheelhouse","tmp","cache"):
        (ROOT/name).mkdir(mode=0o700)
    EVIDENCE=ROOT/"evidence"
    save_raw("input.original.json",raw);save_raw("plan.original.json",plan_raw)
    (ROOT/"sources"/"restore_environment.py").write_bytes(source_raw)
    child=ROOT/"sources"/"download_wheels.py";child.write_bytes(child_raw)
    need(identity(child)=={"bytes":len(child_raw),"sha256":DOWNLOADER_SHA},"STAGED_DOWNLOADER")
    env={k:v for k,v in os.environ.items() if not k.startswith("PIP_")}
    env.update(PIP_CONFIG_FILE=os.devnull,PIP_KEYRING_PROVIDER="disabled",PIP_NO_INPUT="1",
        TMPDIR=str(ROOT/"tmp"),XDG_CACHE_HOME=str(ROOT/"cache"),PYTHONDONTWRITEBYTECODE="1",
        OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1")
    prior={w["name"]:w for w in observed["existing_wheels"]};copies={}
    for w in plan["packages"]:
        if w["origin"]=="verified_v6_wheel_copy":copies[w["name"]]=copy_verified(w,prior[w["name"]])
    save("verified_copy_summary.json",copies)
    duration=min(360,840-(time.monotonic()-START))
    need(duration>0,"DOWNLOAD_WINDOW_REMAINING")
    run("01_download",[BASE,"-I","-S","-B","-u",str(child),DOWNLOADER_SHA,PLAN_SHA,
                      str(int(duration*1000))],duration,env)
    summary_raw=exact(ROOT/"download_records/receipt.json",{},262144)
    need(summary_raw==(EVIDENCE/"01_download.stdout").read_bytes(),"DOWNLOAD_STDOUT_RECEIPT")
    download=json.loads(summary_raw)
    need(download["complete"] is True and download["plan_sha256"]==PLAN_SHA
         and download["source_sha256"]==DOWNLOADER_SHA and download["logical_requests"]==287
         and download["written_bytes"]==285651470 and
         [r["id"] for r in download["parts"]]==[p["id"] for p in plan["parts"]],"COMPLETE_DOWNLOAD")
    rows={r["id"]:r for r in download["parts"]};assembled={}
    for w in plan["packages"]:
        if w["origin"]=="official_fixed_url":
            assembled[w["name"]]=assemble_downloaded(w,[p for p in plan["parts"] if p["name"]==w["name"]],rows)
    save("assembled_wheels.json",assembled)
    need({p.name for p in (ROOT/"wheelhouse").iterdir()}=={w["filename"] for w in plan["packages"]},
         "EXACT_39_WHEELHOUSE")
    meta_paths={}
    for w in plan["packages"]:
        path=ROOT/"wheelhouse"/w["filename"]
        found,_=file_read(path,w["bytes"])
        need(found["bytes"]==w["bytes"] and found["sha256"]==w["sha256"],"PREINSTALL_FULL_WHEEL")
        meta_paths[w["name"]]=wheel_metadata(path,w)
    TARGET.mkdir(mode=0o700)
    run("02_venv",[BASE,"-I","-S","-B","-m","venv","--without-pip","--copies",str(TARGET)],60,env)
    for name in ("python","python3","python3.12"):
        need(identity(TARGET/"bin"/name,8014048)=={"bytes":8014048,"sha256":BASE_SHA},"COPIED_PYTHON_IDENTITY")
    py=str(TARGET/"bin/python");pipwheel=next(w for w in plan["packages"] if w["name"]=="pip")
    save_raw("pip.lock",(str(ROOT/"wheelhouse"/pipwheel["filename"])+" --hash=sha256:"+pipwheel["sha256"]+"\n").encode())
    save_raw("remaining.lock",("\n".join(str(ROOT/"wheelhouse"/w["filename"])+" --hash=sha256:"+w["sha256"]
                                    for w in plan["packages"] if w["name"]!="pip")+"\n").encode())
    pip_flags=["--disable-pip-version-check","--no-cache-dir","--retries","0","--timeout","20"]
    install_flags=["install","--no-index","--no-deps","--no-compile","--only-binary=:all:",
                   "--require-hashes","--progress-bar","off"]
    end=time.monotonic()+360
    run("03_pip",[py,"-I","-B",str(ROOT/"wheelhouse"/pipwheel["filename"])+"/pip"]+pip_flags+
        install_flags+["--report",str(EVIDENCE/"pip_install.original.json"),"-r",str(EVIDENCE/"pip.lock")],60,env)
    remaining = end-time.monotonic()
    need(remaining > 0, "SHARED_INSTALL_WINDOW_REMAINING")
    run("04_install",[py,"-I","-B","-m","pip"]+pip_flags+install_flags+
        ["--report",str(EVIDENCE/"install.original.json"),"-r",str(EVIDENCE/"remaining.lock")],remaining,env)
    need(time.monotonic()<=end,"SHARED_INSTALL_WINDOW")
    run("05_check",[py,"-I","-B","-m","pip"]+pip_flags+["check"],20,env)
    run("06_layout",[py,"-I","-B","-c",LAYOUT],10,env)
    layout=json.loads((EVIDENCE/"06_layout.stdout").read_bytes())
    need(layout=={"prefix":str(TARGET),"purelib":str(TARGET/"lib/python3.12/site-packages"),
                  "platlib":str(TARGET/"lib/python3.12/site-packages"),"executable":py,
                  "version":[3,12,3],"model_modules":[]},"ACTUAL_TARGET_LAYOUT")
    R["runtime_lock"]=verify_installed(plan["packages"],meta_paths,observed,lock)
    need(exact(source,raw_pin(source_raw),65536)==source_raw,"PARENT_SOURCE_UNCHANGED")
    R["resources_after"]=resource_state();check()
    R.update(environment_restored=True,new_python=py,installed_package_count=39,
             downloaded_wheels=20,downloaded_body_bytes=285651470,reused_verified_wheels=19,
             reused_verified_bytes=4124324,old_V6_evidence_modified=False,
             ABI_or_model_loading_tested=False,power_loss_durability_proven=False)

if __name__ == "__main__":
    code=1
    for sig in (signal.SIGTERM,signal.SIGINT):signal.signal(sig,stop)
    try:
        main();code=0
    except BaseException as exc:
        R.update(error=repr(exc),traceback=traceback.format_exc(),environment_restored=False)
    finally:
        R["elapsed_seconds"]=time.monotonic()-START
        own,children=resource.getrusage(resource.RUSAGE_SELF),resource.getrusage(resource.RUSAGE_CHILDREN)
        R["usage"]={"parent_cpu_seconds":own.ru_utime+own.ru_stime,
            "reaped_children_cpu_seconds":children.ru_utime+children.ru_stime,
            "aggregate_cpu_seconds":own.ru_utime+own.ru_stime+children.ru_utime+children.ru_stime,
            "parent_maxrss_bytes":own.ru_maxrss*1024,"children_maxrss_bytes":children.ru_maxrss*1024,
            "maxrss_values_are_not_additive":True}
        R["unsafe_child_group"]=UNSAFE
        if UNSAFE:R["environment_restored"]=False;code=1
        if EVIDENCE is not None:
            try:
                files=[p for name in ("evidence","sources","download_records")
                       for p in sorted((ROOT/name).iterdir()) if p.is_file()]
                R["evidence"]={str(p.relative_to(ROOT)):identity(p) for p in files}
                R["evidence_bytes_before_receipt"]=sum(v["bytes"] for v in R["evidence"].values())
                need(R["evidence_bytes_before_receipt"]<=8388608,"POSTOBSERVED_EVIDENCE_BOUND")
                save("environment_receipt.json",R)
            except BaseException as exc:
                R.update(environment_restored=False,publication_error=repr(exc));code=1
        print(encode(R).decode(),end="")
    sys.exit(code)
