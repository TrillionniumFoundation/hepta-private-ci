"""Construct the issue frame from public IDs only. No result-conditioned selection."""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from urllib.request import urlopen
import _duckdb as duckdb


SOURCES=(
    ("SWE-bench/SWE-bench","c6fe717fd7a4c3ac1daa4055a4fd082c6a1d28a2",33293897,
     "d4f5a245c75319fa8240c540674958c4d491e82edf274b144d43836bdcbc4567"),
    ("princeton-nlp/SWE-bench","e48e2bd1e9fecd5bbd641e9414ac59da9f2e69f6",12097227,
     "db4f70ef735b3162c74801ddcdf8d7bae8d704193788c6d844f898c20b571cbb"),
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
    if len(values)!=2294 or len(set(values))!=2294:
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
