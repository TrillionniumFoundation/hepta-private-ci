"""Read only public package metadata and the 14 declared installed METADATA files."""
import concurrent.futures as cf
import email.parser
import hashlib
import importlib.metadata as md
import json
from pathlib import Path
import sys
import threading
import time
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from pip._vendor.packaging.markers import default_environment
from pip._vendor.packaging.requirements import Requirement
from pip._vendor.packaging.tags import sys_tags
from pip._vendor.packaging.utils import canonicalize_name, parse_wheel_filename
from pip._vendor.packaging.version import Version

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-encoder-package-metadata-20261218-v1")
NEW = {"transformers":"5.19.0","av":"19.1.0","huggingface-hub":"1.31.0",
       "tokenizers":"0.23.1","safetensors":"0.8.0","packaging":"25.0",
       "pyyaml":"6.0.3","regex":"2025.10.23","typer":"0.16.0","tqdm":"4.67.1",
       "click":"8.4.2","hf-xet":"1.5.2","httpx":"0.28.1","httpcore":"1.0.9",
       "anyio":"4.10.0","certifi":"2025.11.12","idna":"3.11","h11":"0.16.0",
       "sniffio":"1.3.1","shellingham":"1.5.4","rich":"14.2.0",
       "markdown-it-py":"4.0.0","pygments":"2.19.2","mdurl":"0.1.2"}
REUSED = {"einops":"0.8.2","filelock":"3.20.3","fsspec":"2025.9.0","jinja2":"3.1.6",
          "markupsafe":"3.0.3","mpmath":"1.3.0","networkx":"3.5","numpy":"2.4.6",
          "pillow":"13.0.0","setuptools":"80.9.0","sympy":"1.14.0",
          "torch":"2.14.1+cpu","torchvision":"0.29.2+cpu","typing-extensions":"4.15.0"}
START, LOCK, TOTAL = time.monotonic(), threading.Lock(), 0
TAGS = {str(t): i for i,t in enumerate(sys_tags())}
OUT = None
R = {"schema":"hepta.encoder.public-package-metadata.v1","packages":[],
     "failures":[],"dependency_violations":[],"metadata_complete":False,
     "dependency_closure":False,"wheel_bodies_downloaded":False,
     "environment_prepared":False,"model_loaded":False,"encoder_accepted":False}

def need(ok, why):
    if not ok:
        raise RuntimeError(why)

def check():
    need(time.monotonic()-START < 95, "METADATA_CHECKPOINT_95")

def allowed(url):
    p = urlsplit(url)
    need(p.scheme=="https" and p.hostname in {"pypi.org","files.pythonhosted.org"}
         and p.username is None and p.password is None and p.port in (None,443)
         and not p.query and not p.fragment, "PUBLIC_METADATA_URL")
    need(p.path.endswith("/json") or p.path.endswith(".whl.metadata"), "METADATA_ONLY_URL")

class Redirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def fetch(url, name):
    global TOTAL
    check(); allowed(url)
    start=time.monotonic()
    with build_opener(Redirect()).open(Request(url,headers={"Accept":"application/json, text/plain",
            "User-Agent":"hepta-public-metadata-observation/1"}),timeout=8) as response:
        need(response.status==200,"HTTP_STATUS")
        data=bytearray()
        for b in iter(lambda:response.read(65536),b""):
            check(); need(len(data)+len(b)<=2097152,"METADATA_FILE_BOUND")
            with LOCK:
                TOTAL+=len(b);need(TOTAL<=16777216,"METADATA_TOTAL_BOUND")
            data.extend(b)
        final=response.geturl();allowed(final)
    raw=bytes(data)
    with (OUT/name).open("xb") as f:f.write(raw)
    return raw,{"path":name,"url":url,"final_url":final,"bytes":len(raw),
                "sha256":hashlib.sha256(raw).hexdigest(),"elapsed_seconds":time.monotonic()-start}

def package(name, version):
    raw, api = fetch("https://pypi.org/pypi/"+name+"/"+version+"/json",name+".pypi.original.json")
    j=json.loads(raw)
    need(canonicalize_name(j["info"]["name"])==name and j["info"]["version"]==version,"PYPI_IDENTITY")
    choices=[]
    for w in j["urls"]:
        if w["packagetype"]!="bdist_wheel" or w.get("yanked"):continue
        n,v,build,tags=parse_wheel_filename(w["filename"])
        ranks=[TAGS[str(t)] for t in tags if str(t) in TAGS]
        if n==name and v==Version(version) and ranks:
            choices.append((min(ranks),w["filename"],w))
    need(choices,"NO_COMPATIBLE_FIXED_WHEEL:"+name)
    wheel=min(choices,key=lambda x:x[:2])[2]
    u=urlsplit(wheel["url"])
    need(u.hostname=="files.pythonhosted.org" and u.path.endswith("/"+wheel["filename"]),"WHEEL_ORIGIN")
    raw, metadata=fetch(wheel["url"]+".metadata",name+".METADATA.original.txt")
    m=email.parser.BytesParser().parsebytes(raw)
    need(canonicalize_name(m["Name"])==name and m["Version"]==version,"WHEEL_METADATA_IDENTITY")
    return {"name":name,"version":version,"origin":"public-wheel-metadata","api":api,
        "metadata":metadata,"filename":wheel["filename"],"url":wheel["url"],"bytes":wheel["size"],
        "sha256":wheel["digests"]["sha256"],"requires_python":m.get("Requires-Python"),
        "requires_dist":m.get_all("Requires-Dist",[]),"wheel_body_verified":False}

def old_metadata(name, version):
    d=md.distribution(name);need(d.version==version,"REUSED_VERSION:"+name)
    candidates=[x for x in d.files or [] if len(x.parts)==2 and x.parts[0].endswith(".dist-info") and x.parts[1]=="METADATA"]
    need(len(candidates)==1,"ONE_OWN_METADATA:"+name)
    p=Path(d.locate_file(candidates[0]))
    old=Path("/home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/lib/python3.12/site-packages")
    need(not p.is_symlink() and p.resolve().is_relative_to(old) and p.stat().st_size<=2097152,"REUSED_METADATA_PATH")
    a=p.stat();raw=p.read_bytes();b=p.stat()
    stamp=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    need(stamp(a)==stamp(b),"REUSED_METADATA_CHANGED")
    (OUT/(name+".reused.METADATA.original.txt")).write_bytes(raw)
    m=email.parser.BytesParser().parsebytes(raw)
    need(canonicalize_name(m["Name"])==name and m["Version"]==version,"REUSED_METADATA_IDENTITY")
    return {"name":name,"version":version,"origin":"declared-existing-distribution",
        "metadata":{"path":name+".reused.METADATA.original.txt","source_path":str(p),"bytes":len(raw),
                    "sha256":hashlib.sha256(raw).hexdigest(),"stat":stamp(a)},
        "requires_python":m.get("Requires-Python"),"requires_dist":m.get_all("Requires-Dist",[])}

def main():
    global OUT
    need(sys.version_info[:3]==(3,12,3) and sys.prefix.endswith("ndu-natural36-desktop-20261217-v1/venv"),"FIXED_METADATA_INTERPRETER")
    source_sha=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    need(len(sys.argv)==2 and sys.argv[1]==source_sha,"SOURCE_IDENTITY")
    ROOT.mkdir(mode=0o700);OUT=ROOT
    R["source_sha256"]=source_sha
    R["marker_environment"]=default_environment();R["pip_version"]=md.version("pip")
    R["compatible_tags"]=list(TAGS);R["selected_versions"]={**REUSED,**NEW}
    for name,version in sorted(REUSED.items()):check();R["packages"].append(old_metadata(name,version))
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(package,n,v):n for n,v in sorted(NEW.items())}
        for f in cf.as_completed(futures):
            try:R["packages"].append(f.result())
            except BaseException as exc:R["failures"].append({"name":futures[f],"error":repr(exc)})
    R["packages"].sort(key=lambda x:x["name"])
    need(not R["failures"] and len(R["packages"])==38,"ALL_FIXED_METADATA")
    R["metadata_complete"]=True
    from pip._vendor.packaging.specifiers import SpecifierSet
    versions=R["selected_versions"];environment={**R["marker_environment"],"extra":""}
    for row in R["packages"]:
        if row["requires_python"] and Version(environment["python_full_version"]) not in SpecifierSet(row["requires_python"]):
            R["dependency_violations"].append({"package":row["name"],"requires_python":row["requires_python"]})
        for text in row["requires_dist"]:
            dep=Requirement(text)
            if dep.marker and not dep.marker.evaluate(environment):continue
            n=canonicalize_name(dep.name)
            if dep.url or dep.extras or n not in versions or Version(versions[n]) not in dep.specifier:
                R["dependency_violations"].append({"package":row["name"],"requirement":text,"selected":versions.get(n)})
    R["dependency_closure"]=not R["dependency_violations"]
    check()

if __name__=="__main__":
    code=1
    try:
        main();code=0 if R["dependency_closure"] else 2
    except BaseException as exc:R["error"]=repr(exc)
    finally:
        R["elapsed_seconds"]=time.monotonic()-START
        R["originals"]=[{"path":p.name,"bytes":p.stat().st_size,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in sorted(OUT.iterdir()) if p.is_file()] if OUT else []
        raw=(json.dumps(R,sort_keys=True,allow_nan=False)+"\n").encode()
        need(len(raw)<=524288,"RECEIPT_BOUND")
        if OUT:
            with (OUT/"metadata_receipt.json").open("xb") as f:f.write(raw)
        sys.stdout.buffer.write(raw)
    raise SystemExit(code)
