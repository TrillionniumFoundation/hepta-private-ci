"""Prepare one isolated CPU environment; no model asset, import, inference or training."""
import argparse
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import platform
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
import traceback
from urllib.parse import parse_qs, unquote, urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v1")
BASE = "/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python"
TF_REV = "c4c4605f961877852b89b97478536bb3a26b6fd1"
TF_WHEEL = "afcd2dd5f603ed28c1e1fcb00a338ccbb4ef5f878ed289635df8b58187afb518"
DIRECT = {"torch": "2.14.1+cpu", "torchvision": "0.29.2+cpu", "numpy": "2.4.6",
          "pillow": "13.0.0", "transformers": "5.19.0", "av": "19.1.0",
          "huggingface-hub": "1.31.0", "tokenizers": "0.23.1", "safetensors": "0.8.0"}
CPU_FILES = {"torch": "torch-2.14.1+cpu-cp312-cp312-manylinux_2_28_x86_64.whl",
             "torchvision": "torchvision-0.29.2+cpu-py3-none-manylinux_2_28_x86_64.whl"}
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
R = {"schema": "hepta.encoder.desktop-environment-preparation.v1", "commands": [],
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

class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hrefs = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.hrefs.extend(v for k, v in attrs if k == "href")

def wheel_url(url, hosts):
    u = urlsplit(url)
    need(u.scheme == "https" and u.hostname in hosts and u.username is None and u.password is None
         and u.port in (None, 443) and not u.query and not re.search(r"\s", url)
         and unquote(u.path).endswith(".whl"), "PUBLIC_WHEEL_URL")
    return u

def cpu_wheels():
    result = {}
    for name, filename in CPU_FILES.items():
        check()
        base = "https://download.pytorch.org/whl/cpu/"+name+"/"
        with urlopen(Request(base, headers={"User-Agent": "hepta-fixed-cpu-environment/1"}), timeout=20) as response:
            need(response.status == 200 and response.url == base, "OFFICIAL_CPU_INDEX")
            raw = response.read(2097153)
        need(len(raw) <= 2097152, "CPU_INDEX_SIZE")
        (EVIDENCE/(name+"_index.original.html")).write_bytes(raw)
        parser = Links()
        parser.feed(raw.decode("utf-8"))
        found = sorted(set(urljoin(base, h) for h in parser.hrefs
                           if Path(unquote(urlsplit(h).path)).name == filename))
        need(len(found) == 1, "EXACT_CPU_WHEEL:"+name)
        u = wheel_url(found[0], {"download.pytorch.org", "download-r2.pytorch.org"})
        hashes = parse_qs(u.fragment)
        need(set(hashes) == {"sha256"} and len(hashes["sha256"]) == 1
             and re.fullmatch("[0-9a-f]{64}", hashes["sha256"][0]), "CPU_WHEEL_SHA256")
        result[name] = {"url": found[0], "sha256": hashes["sha256"][0], "filename": filename}
    save("cpu_wheel_selection.json", result)
    return result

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
    R["resources_before"] = resource_state()
    need(ROOT.parent.resolve() == ROOT.parent and not ROOT.exists(), "FRESH_TASK_REQUIRED")
    ROOT.mkdir(mode=0o700)
    for name in ("sources", "evidence", "tmp", "cache"):
        (ROOT/name).mkdir(mode=0o700)
    EVIDENCE = ROOT/"evidence"
    source_raw = src.read_bytes()
    need(hashlib.sha256(source_raw).hexdigest() == args.source_sha256, "SOURCE_CHANGED")
    (ROOT/"sources"/"prepare_environment.py").write_bytes(source_raw)
    R["task_root"] = str(ROOT)
    save("resource_observation.json", R["resources_before"])
    env = {k:v for k,v in os.environ.items() if not k.startswith("PIP_")}
    env.update(PIP_CONFIG_FILE=os.devnull, PIP_KEYRING_PROVIDER="disabled", NETRC=os.devnull,
               TMPDIR=str(ROOT/"tmp"), XDG_CACHE_HOME=str(ROOT/"cache"),
               HF_HOME=str(ROOT/"cache"/"huggingface"), HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
               HF_HUB_DISABLE_TELEMETRY="1", PYTHONDONTWRITEBYTECODE="1",
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1")
    run("01_venv", [BASE,"-I","-B","-m","venv",str(ROOT/"venv")], 60, env)
    py = str(ROOT/"venv"/"bin"/"python")
    pip = [py,"-I","-B","-m","pip","--disable-pip-version-check","--no-cache-dir","--retries","0","--timeout","20"]
    run("02_pip_version", pip+["--version"], 10, env)
    urls = cpu_wheels()
    required = [x["url"] for x in urls.values()]+[k+"=="+v for k,v in DIRECT.items() if k not in urls]
    report = EVIDENCE/"resolution.original.json"
    run("03_resolve", pip+["install","--dry-run","--ignore-installed","--only-binary=:all:",
         "--index-url","https://pypi.org/simple","--progress-bar","off","--report",str(report)]+required, 360, env)
    need(report.stat().st_size <= 2097152, "RESOLUTION_REPORT_LIMIT")
    resolution = json.loads(report.read_bytes())
    installs = resolution["install"]
    need(isinstance(installs,list) and 9 <= len(installs) <= 64, "RESOLVED_PACKAGE_COUNT")
    locked, lines = {}, []
    for item in installs:
        name = item["metadata"]["name"].lower().replace("_","-").replace(".","-")
        version = item["metadata"]["version"]
        need(re.fullmatch("[a-z0-9-]+",name) and name not in locked, "RESOLVED_NAME")
        info = item["download_info"]
        u = wheel_url(info["url"], {"files.pythonhosted.org","download.pytorch.org","download-r2.pytorch.org"})
        sha = info["archive_info"]["hashes"]["sha256"]
        need(re.fullmatch("[0-9a-f]{64}",sha), "RESOLVED_SHA256")
        if name in DIRECT:
            need(version == DIRECT[name], "DIRECT_VERSION:"+name)
        if name == "transformers":
            need(sha == TF_WHEEL, "TRANSFORMERS_PUBLISHED_WHEEL")
        if name in urls:
            need(sha == urls[name]["sha256"] and Path(unquote(u.path)).name == CPU_FILES[name], "CPU_SELECTION_CHANGED")
        clean_url = urlunsplit((u.scheme,u.netloc,u.path,"",""))
        locked[name] = {"version":version,"url":clean_url,"sha256":sha}
        lines.append(name+" @ "+clean_url+" --hash=sha256:"+sha)
    need(DIRECT.keys() <= locked.keys(), "MISSING_DIRECT_PACKAGE")
    lock = EVIDENCE/"resolved_requirements.lock"
    lock.write_text("\n".join(sorted(lines))+"\n",encoding="utf-8")
    save("resolved_wheels.json", locked)
    run("04_install", pip+["install","--no-index","--no-deps","--only-binary=:all:",
         "--require-hashes","--progress-bar","off","--report",str(EVIDENCE/"installation.original.json"),
         "-r",str(lock)], 360, env)
    run("05_pip_check", pip+["check"], 20, env)
    inventory_source = ROOT/"sources"/"inventory_environment.py"
    inventory_source.write_text(INVENTORY,encoding="utf-8")
    save("inventory_config.json", {"direct":DIRECT,"tf_pins":TF_PINS,"tf_commit":TF_REV,"venv":str(ROOT/"venv")})
    run("06_inventory", [py,"-I","-B",str(inventory_source),str(EVIDENCE/"inventory_config.json")], 20, env)
    raw = (EVIDENCE/"06_inventory.stdout").read_bytes()
    need(len(raw) <= 65536, "RUNTIME_LOCK_SIZE")
    inventory = json.loads(raw)
    need(all(inventory["packages"].get(k) == v["version"] for k,v in locked.items()), "RESOLVED_INSTALLED_DIFFERENCE")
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
