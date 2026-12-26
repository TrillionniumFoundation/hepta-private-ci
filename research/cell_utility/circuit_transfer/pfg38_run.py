"""Independent bounded replication. Call with a fresh directory only once per study."""
from hashlib import sha256
from pathlib import Path
import json
import subprocess
import sys

PROTOCOL = "1853d1b0e7cb21549781e33f8085da72525fd0648db76cc9e812e1ad84ad58ac"
STATIC = "6753f6662bacef5578643ee63d0069e23c733c6c90d1f5490ac9b5469e8c45ab"


def read(path,digest):
    b = path.read_bytes()
    if sha256(b).hexdigest()!=digest:
        raise ValueError("source")
    return b


def execute(root,work):
    p = read(root/"QUALIFICATION_PROTOCOL.json",PROTOCOL)
    s = json.loads(read(root/"INDEPENDENT_STATIC_REVIEW.json",STATIC))
    m = json.loads(p)
    required = dict(m["sources"])
    required["QUALIFICATION_PROTOCOL.json"] = dict(bytes=len(p),sha256=PROTOCOL)
    if s["decision"]!="PASS_WITH_SCOPE" or s["sources"]!=required:
        raise ValueError("source review")
    work.mkdir(exist_ok=False)
    (work/"QUALIFICATION_PROTOCOL.json").write_bytes(p)
    for name,proof in m["sources"].items():
        (work/name).write_bytes(read(root/name,proof["sha256"]))
    command = "import sys,runpy;sys.path.insert(0,'.');runpy.run_path('qualify_pfg.py',run_name='__main__')"
    proc = subprocess.run([sys.executable,"-IB","-c",command,"--output","result"],cwd=work,timeout=24)
    proc.check_returncode()


if __name__=="__main__":
    execute(*map(Path,sys.argv[1:]))
