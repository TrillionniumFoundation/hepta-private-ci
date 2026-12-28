"""Construct the issue frame from public IDs only. No result-conditioned selection."""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from urllib.request import urlopen
import _duckdb as duckdb


SOURCES=(
    ("SWE-bench/SWE-bench_Verified","78f471bf655a3137b2e8a75af1501690ec009ec3",6304616,
     "030cfd7f2a704c4c0226e7f104c725a3b41230b1d3517f9c915ad7ea5be3fa25"),
    ("princeton-nlp/SWE-bench_Verified","c104f840cc67f8b6eec6f759ebc8b2693d585d4a",2096679,
     "a45b1fe4e2f0c8390b2b2938ac83e92ed5979000856808f3679c07812e9e6dcd"),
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
    if len(values)!=500 or len(set(values))!=500:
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
