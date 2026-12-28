"""Only issue IDs and inventory metadata. No result payloads in this stage."""
from hashlib import sha256
from pathlib import Path
import json
import re
import sys
from urllib.request import Request,urlopen
import _duckdb as duckdb

from lineage_source import check,wire

REV="40f164d5b8f1d249bf95a6df8b74b577fd8e519d"
SOURCES={
"multilingual":("846e647b9f33c0b51b739d005d13d85493c9af09",1875846,
                "92abca7cb527b41a9f66d03a26ce441ff7319e3a49f985998fd56be4bb9b08b2",
                "8dfac230993f7271be9776b446781989a200ef32","/per_instance_details.json",14),
"multimodal":("4e6662d51c48e475f7f346e4fa09a6f8b31fcaa5",8083200,
                "ce21141e0b2aadb6b91cf21d27c93e4c159afb1c4c25b7b4ea9222d823dd9da7",
                "59df6f5afed58010ada653c0b3f3eef1dacc9b54","/results/results.json",22)}


def obtain(path,url,limit):
    if not path.exists():
        with urlopen(Request(url,headers={"User-Agent":"hepta-research-data"}),timeout=90) as r:
            raw=r.read(limit+1)
        check(len(raw)<=limit)
        with path.open("xb") as f:
            f.write(raw)
    return path.read_bytes()


def scope(name,directory):
    rev,size,pin,tree,suffix,count=SOURCES[name]
    data=directory/(pin+".parquet")
    url=f"https://huggingface.co/datasets/SWE-bench/SWE-bench_{name.capitalize()}/resolve/{rev}/data/test-00000-of-00001.parquet"
    raw=obtain(data,url,size)
    check(len(raw)==size and sha256(raw).hexdigest()==pin)
    with duckdb.connect(config={"threads":1,"allow_unsigned_extensions":False}) as c:
        rows=c.execute("SELECT instance_id FROM read_parquet(?)",[str(data)]).fetchall()
    ids=sorted(x for x, in rows)
    check(len(set(ids))==len(ids) and len(ids)>=100)
    check(all(re.fullmatch(r"[A-Za-z0-9_.-]+__[A-Za-z0-9_.-]+-[0-9]+",v) for v in ids))
    url=f"https://api.github.com/repos/SWE-bench/experiments/git/trees/{tree}?recursive=1"
    content=json.loads(obtain(directory/("deep-"+name+".json"),url,2000000))
    check(content["sha"]==tree and content["truncated"] is False)
    inventory=sorted([f"evaluation/{name}/"+r["path"],r["sha"],r["size"]]
                     for r in content["tree"] if r["type"]=="blob" and r["path"].endswith(suffix))
    check(len(inventory)==count)
    return dict(ids=ids,submissions=inventory)


if __name__=="__main__":
    directory=Path(sys.argv[1])
    directory.mkdir(exist_ok=True)
    sys.stdout.buffer.write(wire({name:scope(name,directory) for name in SOURCES}))
