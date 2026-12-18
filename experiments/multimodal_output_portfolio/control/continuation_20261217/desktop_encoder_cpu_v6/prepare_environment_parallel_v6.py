"""Prepare one isolated CPU environment; no model asset, import, inference or training."""
import argparse
import hashlib
import base64
import csv
import io
import stat
import importlib.metadata as md
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback
import zipfile
import email.parser
from urllib.parse import parse_qs, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6")
BASE = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
TF_REV = "c4c4605f961877852b89b97478536bb3a26b6fd1"
TF_WHEEL = "afcd2dd5f603ed28c1e1fcb00a338ccbb4ef5f878ed289635df8b58187afb518"
LOCK_FILE = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-wheel-lock-20261218-v6.json")
LOCK_SHA256 = "c772eb3e27f65dac718c10edf74c2b89447ad17f47587f6845bc30db8b015621"
DOWNLOADER = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-wheel-streams-20261218-v6.py")
DOWNLOADER_SHA256 = "48b663b68a738132d4a362489fd8408cc7f4f086856ad1a8c605778f3ca0e21a"
DIRECT = {"torch": "2.14.1+cpu", "torchvision": "0.29.2+cpu", "numpy": "2.4.6",
          "pillow": "13.0.0", "transformers": "5.19.0", "av": "19.1.0",
          "huggingface-hub": "1.31.0", "tokenizers": "0.23.1", "safetensors": "0.8.0"}
TF_PINS = {
    "__init__.py": "49fb16f2b49313c6a11e1795ec14718e7b6707ae",
    "processing_utils.py": "56bc8bb06fbc3b9f8bdd5508bae9e09e647e5268",
    "audio_utils.py": "4f4cfdd6e41f151e1e0c9a122c79b6d33a310558",
    "video_utils.py": "c35a534eb47f4f9eb68a656b98900f8a609b6e30",
    "video_processing_utils.py": "578cad3a0c2803892b7e3813805098ba96cb1e4d",
    "models/embedding_gemma2/modeling_embedding_gemma2.py": "0a3a1b0ddfd79b8945a803484f438647774e7c9a",
    "models/embedding_gemma2/processing_embedding_gemma2.py": "bb8e30a10de574acd6f34f4fdd7b95f9d4f84866",
    "models/embedding_gemma2/video_processing_embedding_gemma2.py": "edd2c4011842e683ca8a1eab86bb7f3d40fd7f46",
    "models/gemma4/feature_extraction_gemma4.py": "e1259fea2cc92e6052491ef376717c34ef3792ce",
    "models/auto/feature_extraction_auto.py": "4634829adcbcae6d2c988020ec55e9644d746e2c",
}
START = time.monotonic()
EVIDENCE, ACTIVE, UNSAFE = None, None, False
R = {"schema": "hepta.encoder.desktop-environment-preparation.v6", "commands": [],
     "environment_prepared": False, "model_downloaded": False, "model_loaded": False,
     "encoder_accepted": False, "science_executed": False, "retries": 0,
     "command_deadline_seconds": 840, "outer_timeout_requested_seconds": 900}

def need(ok, reason):
    if not ok:
        raise RuntimeError(reason)

def check():
    need(time.monotonic()-START < 840, "COMMAND_CHECKPOINT_DEADLINE")

def identity(path):
    with Path(path).open("rb") as f:
        a = os.fstat(f.fileno())
        h = hashlib.sha256()
        for b in iter(lambda: f.read(1048576), b""):
            h.update(b)
        z = os.fstat(f.fileno())
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(a) == stamp(z), "FILE_CHANGED_DURING_READ")
    return {"bytes": a.st_size, "sha256": h.hexdigest()}

def save(name, obj):
    raw = (json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False)+"\n").encode()
    need(len(raw) <= 2097152, "EVIDENCE_JSON_LIMIT")
    p = EVIDENCE/name
    with p.with_name(p.name+".preparing").open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, p)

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

def wheel_url(url, hosts):
    u = urlsplit(url)
    need(u.scheme == "https" and u.hostname in hosts and u.username is None and u.password is None
         and u.port in (None, 443) and not u.query and not re.search(r"\s", url)
         and unquote(u.path).endswith(".whl"), "PUBLIC_WHEEL_URL")
    return u

REUSED = {"einops":"0.8.2","filelock":"3.20.3","fsspec":"2025.9.0","jinja2":"3.1.6",
          "markupsafe":"3.0.3","mpmath":"1.3.0","networkx":"3.5","numpy":"2.4.6",
          "pillow":"13.0.0","setuptools":"80.9.0","sympy":"1.14.0",
          "torch":"2.14.1+cpu","torchvision":"0.29.2+cpu","typing-extensions":"4.15.0"}
LAYOUT = "import importlib.metadata as m,json,sys,sysconfig;print(json.dumps({'prefix':sys.prefix,'purelib':sysconfig.get_path('purelib'),'platlib':sysconfig.get_path('platlib'),'pip':m.version('pip')}))"

def copy_existing(layout, record_pins, metadata_pins):
    old=Path(BASE).parent.parent/"lib"/"python3.12"/"site-packages"
    new=Path(layout["purelib"])
    need(old.resolve()==old and old.is_dir() and new.resolve()==new and new.is_relative_to(ROOT/"venv")
         and str(new)==layout["platlib"] and layout["prefix"]==str(ROOT/"venv"),"ISOLATED_PACKAGE_LAYOUT")
    distributions={}
    for d in md.distributions():
        key=d.metadata.get("Name","").lower().replace("_","-").replace(".","-")
        if key in REUSED:
            need(key not in distributions and d.version==REUSED[key]
                 and Path(d.locate_file("")).resolve()==old,"OBSERVED_REUSE_DISTRIBUTION")
            distributions[key]=d
    need(set(distributions)==set(REUSED),"ALL_FIXED_REUSE_DISTRIBUTIONS")
    total,count,seen,summary=0,0,set(),[]
    with (EVIDENCE/"reuse_files.jsonl").open("xb",buffering=0) as ledger:
        for name,d in sorted(distributions.items()):
            check()
            records=[x for x in d.files or [] if len(PurePosixPath(str(x)).parts)==2
                     and PurePosixPath(str(x)).parts[0].endswith(".dist-info")
                     and PurePosixPath(str(x)).parts[1]=="RECORD"]
            need(len(records)==1,"ONE_RECORD:"+name)
            record=Path(d.locate_file(records[0]))
            need(record.resolve().is_relative_to(old) and not record.is_symlink()
                 and record.stat().st_size<=2097152,"RECORD_PATH_SIZE")
            rid=identity(record);need(rid==record_pins[name],"REUSED_RECORD_PIN:"+name)
            raw=record.read_bytes()
            need(hashlib.sha256(raw).hexdigest()==rid["sha256"],"RECORD_CHANGED")
            (EVIDENCE/("reuse_"+name+".RECORD.original.csv")).write_bytes(raw)
            rows=list(csv.reader(io.StringIO(raw.decode("utf-8"))))
            need(1<=len(rows)<=40000,"RECORD_ROW_COUNT")
            local={"name":name,"version":d.version,"record":rid,"copied":0,"skipped_scripts":0,"skipped_pyc":0,
                   "skipped_documentation":[]}
            for row in rows:
                check()
                need(len(row)==3,"RECORD_ROW")
                rel,digest,declared=row
                pure=PurePosixPath(rel)
                need(not pure.is_absolute(),"RECORD_ABSOLUTE_PATH")
                if pure.suffix==".pyc" or "__pycache__" in pure.parts:
                    local["skipped_pyc"]+=1
                    continue
                if pure.parts[:4]==("..","..","..","bin"):
                    need(len(pure.parts)==5,"SCRIPT_PATH")
                    local["skipped_scripts"]+=1
                    continue
                if (name,rel,declared,digest)==("sympy","../../../share/man/man1/isympy.1","6659",
                        "sha256=9DZdSOIQLikrATHlbkdDZ04LBQigZDUE0_oCXBDvdBs"):
                    need(not local["skipped_documentation"],"DUPLICATE_SKIPPED_DOCUMENTATION")
                    local["skipped_documentation"].append({"relative_path":rel,"record_bytes":declared,
                        "record_digest":digest,"original_external_file_read":False,"copied":False})
                    continue
                need(".." not in pure.parts and str(pure)==rel and rel not in seen,"RECORD_PATH_OR_OVERLAP")
                seen.add(rel)
                src=old.joinpath(*pure.parts);dst=new.joinpath(*pure.parts)
                need(not src.is_symlink() and src.resolve().is_relative_to(old)
                     and not dst.exists() and not dst.is_symlink(),"COPY_FILE_PATH")
                if digest:
                    need(digest.startswith("sha256=") and declared.isdigit(),"RECORD_HASH_ALGORITHM_SIZE")
                    expected=base64.urlsafe_b64decode(digest.split("=",1)[1]+"="*(-len(digest.split("=",1)[1])%4)).hex()
                    expected_bytes=int(declared)
                else:
                    need(src==record and not declared,"ONLY_RECORD_UNHASHED")
                    expected,expected_bytes=rid["sha256"],rid["bytes"]
                total+=expected_bytes;count+=1
                need(total<=4*1024**3 and count<=40000,"COPY_TOTAL_BOUND")
                dst.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                need(dst.parent.resolve().is_relative_to(new),"COPY_PARENT_PATH")
                temporary=dst.with_name(dst.name+".hepta-copy-partial")
                fd=os.open(src,os.O_RDONLY|os.O_NOFOLLOW)
                sha,copied=hashlib.sha256(),0
                with os.fdopen(fd,"rb") as original,temporary.open("xb") as target:
                    before=os.fstat(original.fileno())
                    need(stat.S_ISREG(before.st_mode) and not before.st_mode&0o7000
                         and before.st_size==expected_bytes,"RECORD_FILE_SIZE_TYPE")
                    for chunk in iter(lambda:original.read(1048576),b""):
                        check();need(copied+len(chunk)<=expected_bytes,"COPY_GROWTH")
                        target.write(chunk);sha.update(chunk);copied+=len(chunk)
                    target.flush()  # Byte verification follows; no power-loss durability claim.
                    after=os.fstat(original.fileno())
                stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
                need(stamp(before)==stamp(after) and copied==expected_bytes and sha.hexdigest()==expected,"ORIGINAL_RECORD_HASH")
                actual=identity(temporary)
                need(actual=={"bytes":expected_bytes,"sha256":expected},"COPIED_BYTES_HASH")
                if len(pure.parts)==2 and pure.parts[0].endswith(".dist-info") and pure.parts[1]=="METADATA":
                    need(actual==metadata_pins[name],"REUSED_METADATA_PIN:"+name)
                os.replace(temporary,dst);dst.chmod(stat.S_IMODE(before.st_mode))
                ledger.write((json.dumps([name,rel,expected_bytes,expected,bool(digest)],separators=(",",":"))+"\n").encode())
                local["copied"]+=1
            need(identity(record)==rid,"RECORD_CHANGED_AFTER_COPY")
            os.fsync(ledger.fileno());summary.append(local)
    result={"source_site":str(old),"new_site":str(new),"copied_files":count,"copied_bytes":total,
            "distributions":summary,"ledger_columns":["distribution","relative_path","bytes","sha256","record_hash_present"],
            "original_wheel_archive_authenticity_proven":False,"scripts_and_pyc_copied":False,
            "per_file_fsync":False,"power_loss_durability_proven":False}
    save("reuse_summary.json",result)
    R["reused_dependencies"]=result
    return REUSED.copy()

def read_lock():
    from pip._vendor.packaging.markers import default_environment
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.specifiers import SpecifierSet
    from pip._vendor.packaging.tags import sys_tags
    from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
    from pip._vendor.packaging.version import Version
    need(re.fullmatch("[0-9a-f]{64}",LOCK_SHA256),"FROZEN_LOCK_REQUIRED")
    with os.fdopen(os.open(LOCK_FILE,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size<=262144,"LOCK_FILE_BOUND")
        raw=f.read(262145);b=os.fstat(f.fileno())
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(raw)==a.st_size<=262144,"LOCK_FILE_CHANGED")
    need(hashlib.sha256(raw).hexdigest()==LOCK_SHA256,"LOCK_SHA256")
    lock=json.loads(raw)
    need(lock["schema"]=="hepta.encoder.wheelhouse-lock.v1" and lock["reused"]==REUSED
         and lock["python_version"]=="3.12.3" and lock["pip_version"]=="24.0","LOCK_CONTEXT")
    need(set(lock["reused_records"])==set(REUSED),"ALL_REUSED_RECORD_PINS")
    wheels=lock["wheels"];need(type(wheels) is list and 1<=len(wheels)<=32,"WHEEL_COUNT")
    versions=REUSED.copy();tags=set(sys_tags());filenames=set();total=0
    for w in wheels:
        need(set(w)=={"name","version","filename","url","bytes","sha256","metadata_bytes",
                      "metadata_sha256","requires_python","requires_dist"},"WHEEL_FIELDS")
        n,v=w["name"],w["version"]
        need(re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*",n) and n not in versions,"NO_REUSED_REINSTALL")
        need(re.fullmatch(r"[A-Za-z0-9._+-]+\.whl",w["filename"])
             and w["filename"] not in filenames,"WHEEL_FILENAME")
        parsed,pv,_,wt=parse_wheel_filename(w["filename"])
        need(parsed==n and pv==Version(v) and tags&wt,"WHEEL_TAG_VERSION")
        u=wheel_url(w["url"],{"files.pythonhosted.org"})
        need(not u.fragment and unquote(u.path).rsplit("/",1)[1]==w["filename"],"WHEEL_URL_FILENAME")
        need(type(w["bytes"]) is int and 0<w["bytes"]<=134217728
             and type(w["metadata_bytes"]) is int and 0<w["metadata_bytes"]<=2097152,"WHEEL_SIZE")
        need(all(re.fullmatch("[0-9a-f]{64}",w[k]) for k in ("sha256","metadata_sha256")),"WHEEL_HASH")
        if n=="transformers":need(w["sha256"]==TF_WHEEL,"TRANSFORMERS_PUBLISHED_WHEEL")
        versions[n]=v;filenames.add(w["filename"]);total+=w["bytes"]
    need(total<=268435456 and sum(w["metadata_bytes"] for w in wheels)<=1048576,"WHEEL_TOTAL_BOUND")
    need(all(versions.get(k)==v for k,v in DIRECT.items()),"DIRECT_LOCK_VERSION")
    environment={**default_environment(),"extra":""}
    rows=wheels+lock["reused_metadata"]
    need({r["name"] for r in lock["reused_metadata"]}==set(REUSED)
         and len(lock["reused_metadata"])==len(REUSED),"REUSED_METADATA_COUNT")
    for row in rows:
        rp=row["requires_python"]
        need(rp is None or Version(environment["python_full_version"]) in SpecifierSet(rp),"REQUIRES_PYTHON")
        need(type(row["requires_dist"]) is list,"DEPENDENCY_LIST")
        for text in row["requires_dist"]:
            dep=Requirement(text)
            if dep.marker and not dep.marker.evaluate(environment):continue
            n=canonicalize_name(dep.name)
            need(not dep.url and not dep.extras and n in versions and Version(versions[n]) in dep.specifier,
                 "FROZEN_DEPENDENCY_CLOSURE:"+row["name"]+":"+text)
    return raw,lock

def verify_wheelhouse(lock):
    house=ROOT/"wheelhouse";expected={w["filename"] for w in lock["wheels"]}
    need({p.name for p in house.iterdir()}==expected,"EXACT_WHEELHOUSE")
    installed={}
    for w in lock["wheels"]:
        check();p=house/w["filename"]
        need(not p.is_symlink() and p.is_file() and p.stat().st_size==w["bytes"],"WHEEL_FILE")
        need(identity(p)=={"bytes":w["bytes"],"sha256":w["sha256"]},"FULL_WHEEL_SHA256")
        with zipfile.ZipFile(p) as z:
            meta=[x for x in z.infolist() if len(PurePosixPath(x.filename).parts)==2
                  and PurePosixPath(x.filename).parts[0].endswith(".dist-info")
                  and PurePosixPath(x.filename).parts[1]=="METADATA"]
            need(len(meta)==1 and meta[0].file_size==w["metadata_bytes"]<=2097152,"WHEEL_OWN_METADATA")
            raw=z.read(meta[0])
        need(hashlib.sha256(raw).hexdigest()==w["metadata_sha256"],"WHEEL_METADATA_MATCHES_OBSERVATION")
        m=email.parser.BytesParser().parsebytes(raw)
        need(m["Name"].lower().replace("_","-").replace(".","-")==w["name"]
             and m["Version"]==w["version"] and m.get("Requires-Python")==w["requires_python"]
             and m.get_all("Requires-Dist",[])==w["requires_dist"],"WHEEL_DEPENDENCY_IDENTITY")
        (EVIDENCE/(w["name"]+".METADATA.original.txt")).write_bytes(raw)
        installed[w["name"]]={"version":w["version"],"sha256":w["sha256"],"bytes":w["bytes"],
                              "filename":w["filename"],"metadata_sha256":w["metadata_sha256"]}
    save("verified_wheels.json",installed)
    return installed

INVENTORY = r"""
import hashlib, importlib.metadata as md, json, pathlib, platform, sys
cfg = json.loads(pathlib.Path(sys.argv[1]).read_text())
names = {}
for d in md.distributions():
    name = d.metadata.get("Name")
    if name:
        key = name.lower().replace("_","-").replace(".","-")
        if key in names: raise RuntimeError("DUPLICATE_DISTRIBUTION:"+key)
        names[key] = d.version
if len(names)>64 or any(names.get(k)!=v for k,v in cfg["direct"].items()):
    raise RuntimeError("INSTALLED_VERSION_SET")
root = pathlib.Path(md.distribution("transformers").locate_file("transformers"))
pins = {}
for name, expected in cfg["tf_pins"].items():
    p = root/name
    raw = p.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    git = hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if git != expected: raise RuntimeError("TRANSFORMERS_SOURCE:"+name)
    pins[name] = {"bytes":len(raw),"sha256":sha,"git":git}
if any(n.split(".")[0] in {"torch","transformers","av","numpy","PIL"} for n in sys.modules):
    raise RuntimeError("UNEXPECTED_MODEL_IMPORT")
if pathlib.Path(sys.prefix) != pathlib.Path(cfg["venv"]):
    raise RuntimeError("ISOLATED_VENV_REQUIRED")
print(json.dumps({"schema":"hepta.encoder.environment-lock.v1","python":platform.python_version(),
    "python_executable":sys.executable,"packages":names,"transformers_commit":cfg["tf_commit"],
    "transformers_sources":pins,"model_imports":False},sort_keys=True,allow_nan=False))
"""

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

def main():
    global EVIDENCE
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-sha256", required=True)
    args = parser.parse_args()
    need(sys.executable == BASE and platform.python_version() == "3.12.3"
         and platform.system() == "Linux" and platform.machine() == "x86_64", "FIXED_BASE_INTERPRETER")
    src = Path(__file__)
    need(not src.is_symlink() and re.fullmatch("[0-9a-f]{64}", args.source_sha256), "SOURCE_ARGUMENT")
    R["source"] = identity(src)
    need(R["source"]["sha256"] == args.source_sha256 and R["source"]["bytes"] <= 32768, "SOURCE_IDENTITY")
    lock_raw, lock = read_lock()
    R["wheel_lock"] = {"bytes":len(lock_raw),"sha256":LOCK_SHA256}
    with os.fdopen(os.open(DOWNLOADER,os.O_RDONLY|os.O_NOFOLLOW),"rb") as f:
        a=os.fstat(f.fileno());need(stat.S_ISREG(a.st_mode) and a.st_size<=16384,"DOWNLOADER_FILE")
        download_raw=f.read(16385);b=os.fstat(f.fileno())
    stamp=lambda x:(x.st_dev,x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns)
    need(stamp(a)==stamp(b) and len(download_raw)==a.st_size<=16384
         and hashlib.sha256(download_raw).hexdigest()==DOWNLOADER_SHA256,"DOWNLOADER_IDENTITY")
    R.update(download_source={"bytes":len(download_raw),"sha256":DOWNLOADER_SHA256},wheel_reuse_set=[])
    R["resources_before"] = resource_state()
    soft=resource.getrlimit(resource.RLIMIT_FSIZE)[0]
    need(soft==resource.RLIM_INFINITY or soft>=max(w["bytes"] for w in lock["wheels"]),"WHEEL_FSIZE_ADMISSION")
    need(ROOT.parent.resolve() == ROOT.parent and not ROOT.exists(), "FRESH_TASK_REQUIRED")
    ROOT.mkdir(mode=0o700)
    for name in ("sources", "evidence", "tmp", "cache", "wheelhouse"):
        (ROOT/name).mkdir(mode=0o700)
    EVIDENCE = ROOT/"evidence"
    source_raw = src.read_bytes()
    need(hashlib.sha256(source_raw).hexdigest() == args.source_sha256, "SOURCE_CHANGED")
    (ROOT/"sources"/"prepare_environment_parallel_v6.py").write_bytes(source_raw)
    download_source=ROOT/"sources"/"download_wheels_v6.py"
    download_source.write_bytes(download_raw)
    R["task_root"] = str(ROOT)
    save("resource_observation.json", R["resources_before"])
    (EVIDENCE/"wheel_lock.original.json").write_bytes(lock_raw)
    env = {k:v for k,v in os.environ.items() if not k.startswith("PIP_")}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_KEYRING_PROVIDER="disabled", NETRC=os.devnull,
               TMPDIR=str(ROOT/"tmp"), XDG_CACHE_HOME=str(ROOT/"cache"),
               HF_HOME=str(ROOT/"cache"/"huggingface"), HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
               HF_HUB_DISABLE_TELEMETRY="1", PYTHONDONTWRITEBYTECODE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    run("01_venv", [BASE,"-I","-B","-m","venv",str(ROOT/"venv")], 60, env)
    py = str(ROOT/"venv"/"bin"/"python")
    pip = [py,"-I","-B","-m","pip","--disable-pip-version-check","--no-cache-dir","--retries","0","--timeout","20"]
    run("02_layout", [py,"-I","-B","-c",LAYOUT], 10, env)
    layout = json.loads((EVIDENCE/"02_layout.stdout").read_bytes())
    need(layout["pip"]==lock["pip_version"],"BOOTSTRAP_PIP_VERSION")
    reused = copy_existing(layout, lock["reused_records"],
                           {r["name"]:r["metadata_identity"] for r in lock["reused_metadata"]})
    R["bootstrap_pip_version"] = layout["pip"]
    remote_lock=EVIDENCE/"remote_wheels.lock"
    remote_lock.write_text("\n".join(w["name"]+" @ "+w["url"]+" --hash=sha256:"+w["sha256"]
                           for w in lock["wheels"])+"\n",encoding="utf-8")
    run("03_download",[py,"-I","-B",str(download_source),DOWNLOADER_SHA256],360,env)
    locked=verify_wheelhouse(lock)
    local_lock=EVIDENCE/"local_wheels.lock"
    local_lock.write_text("\n".join(str(ROOT/"wheelhouse"/w["filename"])+" --hash=sha256:"+w["sha256"]
                          for w in lock["wheels"])+"\n",encoding="utf-8")
    run("04_install",pip+["install","--no-index","--no-deps","--only-binary=:all:",
        "--require-hashes","--progress-bar","off","--report",str(EVIDENCE/"installation.original.json"),
        "-r",str(local_lock)],360,env)
    run("05_pip_check", pip+["check"], 20, env)
    inventory_source = ROOT/"sources"/"inventory_environment.py"
    inventory_source.write_text(INVENTORY,encoding="utf-8")
    save("inventory_config.json", {"direct":DIRECT,"tf_pins":TF_PINS,"tf_commit":TF_REV,"venv":str(ROOT/"venv")})
    run("06_inventory", [py,"-I","-B",str(inventory_source),str(EVIDENCE/"inventory_config.json")], 20, env)
    raw = (EVIDENCE/"06_inventory.stdout").read_bytes()
    need(len(raw) <= 65536, "RUNTIME_LOCK_SIZE")
    inventory = json.loads(raw)
    need(all(inventory["packages"].get(k) == v["version"] for k,v in locked.items())
         and all(inventory["packages"].get(k) == v for k,v in reused.items())
         and set(inventory["packages"]) == set(locked)|set(reused)|{"pip"}, "LOCKED_INSTALLED_DIFFERENCE")
    (EVIDENCE/"runtime_lock.json").write_bytes(raw)
    check()
    R.update(environment_prepared=True, runtime_lock=identity(EVIDENCE/"runtime_lock.json"),
             new_python=py, installed_package_count=len(inventory["packages"]), disk_free_after=shutil.disk_usage(ROOT).free)

if __name__ == "__main__":
    code = 1
    for sig in (signal.SIGTERM,signal.SIGINT):
        signal.signal(sig, stop)
    try:
        main()
        code = 0
    except BaseException as exc:
        R["error"] = repr(exc)
        R["traceback"] = traceback.format_exc()
    finally:
        R["elapsed_seconds"] = time.monotonic()-START
        own, children = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
        R["usage"] = {"parent_cpu_seconds":own.ru_utime+own.ru_stime,
                      "reaped_children_cpu_seconds":children.ru_utime+children.ru_stime,
                      "aggregate_cpu_seconds":own.ru_utime+own.ru_stime+children.ru_utime+children.ru_stime,
                      "parent_maxrss_bytes":own.ru_maxrss*1024,"children_maxrss_bytes":children.ru_maxrss*1024,
                      "maxrss_values_are_not_additive":True}
        R["unsafe_child_group"] = UNSAFE
        if EVIDENCE is not None:
            try:
                R["evidence"] = {p.name:identity(p) for p in sorted(EVIDENCE.iterdir()) if p.is_file()}
                need(sum(v["bytes"] for v in R["evidence"].values()) <= 8388608, "POSTOBSERVED_EVIDENCE_SIZE")
                save("environment_receipt.json", R)
            except BaseException as exc:
                R.update(environment_prepared=False, publication_error=repr(exc))
                code = 1
        print(json.dumps(R,sort_keys=True,allow_nan=False))
    sys.exit(code)
