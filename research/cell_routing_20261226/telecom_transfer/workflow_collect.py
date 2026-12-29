"""Fetch only the fixed public simulated trajectories and verify each git blob."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import urllib.request

HERE = Path(__file__).resolve().parent


def check(ok, why):
    if not ok:
        raise ValueError(why)


def items():
    m = json.loads((HERE/"workflow_sources.json").read_bytes())
    check((m["repo"],m["folder"],m["revision"]) ==
          ("sierra-research/tau2-bench","data/tau2/results/final",
           "9daa383b5fe51615248e320759c86a9e100ba5fa"), "public archive")
    files = m["objects"]
    check(len(files) == len({row["name"] for row in files}) == 14, "fourteen files")
    return files


def verify(path, f):
    check(path.stat().st_size == f["bytes"], "length "+path.name)
    h = hashlib.sha1(b"blob %d\0" % f["bytes"])
    with path.open("rb") as stream:
        while data := stream.read(65536):
            h.update(data)
    check(h.hexdigest() == f["git_blob"], "blob "+path.name)


def download(directory, f):
    name = f["name"]
    check(Path(name).name == name and name.endswith("_4trials.json"),"public name")
    path = directory/name
    if not path.exists():
        url = ("https://raw.githubusercontent.com/sierra-research/tau2-bench/"
               "9daa383b5fe51615248e320759c86a9e100ba5fa/data/tau2/results/final/"+name)
        with TemporaryDirectory(dir=directory) as stage:
            part = Path(stage)/"part"
            with urllib.request.urlopen(url,timeout=110) as src, part.open("xb") as dest:
                shutil.copyfileobj(src,dest)
            verify(part,f)
            path.hardlink_to(part)
    verify(path,f)
    print(name, f["bytes"], "verified", flush=True)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(exist_ok=True,mode=0o700)
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(lambda row: download(folder,row),items()))
