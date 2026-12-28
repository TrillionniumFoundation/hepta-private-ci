"""Construct the issue frame from public IDs only. No result-conditioned selection."""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from urllib.request import urlopen
import _duckdb as duckdb


SOURCES=(
    ("SWE-bench/SWE-bench_Lite","b0dde1093fe417d83b7184254edf8199c1f0dff5",2702170,
     "438e281d80587aa7be470896ce410557002fde02d2ceee3e099331d308f62dd3"),
    ("princeton-nlp/SWE-bench_Lite","6ec7bb89b9342f664a54a6e0a6ea6501d3437cc2",1119540,
     "7a21f37b8bc179c7db5beeb14e88ac538ba283455c776e6b2535bbfb6e3551b4"),
)


def read(name,commit,size,digest,directory):
    url=f"https://huggingface.co/datasets/{name}/resolve/{commit}/data/test-00000-of-00001.parquet"
    target=directory/(digest+".parquet")
    if target.is_file():
        raw=target.read_bytes()
    else:
        with urlopen(url,timeout=55) as res:
            raw=res.read(size+1)
    if len(raw)!=size or sha256(raw).hexdigest()!=digest:
        raise ValueError("input identity")
    if not target.is_file():
        with target.open("xb") as f:
            f.write(raw)
    with duckdb.connect(config={"threads":1,"allow_unsigned_extensions":False}) as con:
        rows=con.execute("SELECT instance_id FROM read_parquet(?)",[str(target)]).fetchall()
    values=[x for x, in rows]
    if len(values)!=300 or len(set(values))!=300:
        raise ValueError("frame size")
    if not all(re.fullmatch(r"[A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+-[0-9]+",v) for v in values):
        raise ValueError("issue id")
    def key(s):
        repo,n=s.rsplit("-",1)
        return repo,int(n),s
    return sorted(values,key=key)


def run(dest):
    dest.mkdir(exist_ok=True)
    a,b=[read(*row,dest) for row in SOURCES]
    if a!=b:
        raise ValueError("different frames")
    sys.stdout.write(json.dumps(a,separators=(",",":"))+"\n")


if __name__=="__main__":
    run(Path(sys.argv[1]))
