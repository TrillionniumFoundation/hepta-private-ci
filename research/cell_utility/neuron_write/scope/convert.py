"""Prepare local-only data with PyArrow. Registration never reads challenge text."""
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

FILES = {
    "test-00000-of-00001-bacb83500fca49a9.parquet":"c7b37802e6ae381998dadac86e8fe89e241c29c356f67448a1700227dd7ba22c",
    "train-00000-of-00001-05d11247db7abce8.parquet":"af168d40d0d6ff6caf6263b8c82a0240b39dbe2a7472ebbb5fc635398a4893e0",
}


def require(ok):
    if not ok:
        raise ValueError("invalid CounterFact input or unsupported configuration")


def compact(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":"),sort_keys=True,allow_nan=False).encode()


def identity(data):
    return sha256(compact(data)).hexdigest()


def read(folder,index,columns):
    import pyarrow.parquet as pq
    name = list(FILES)[index]
    path = folder/name
    require(path.is_file() and not path.is_symlink() and sha256(path.read_bytes()).hexdigest()==FILES[name])
    table = pq.read_table(path,columns=columns)
    require(len(table)==(2191,19728)[index])
    return table.to_pylist()


def registry(folder):
    d = defaultdict(set)
    for x in read(folder,1,["requested_rewrite"]):
        q = x["requested_rewrite"]
        d[q["prompt"]].add(q["relation_id"])
    cases = read(folder,0,["case_id","requested_rewrite"])
    require(len(set(x["case_id"] for x in cases))==len(cases))
    return dict(patterns={k:sorted(v) for k,v in d.items()},cases=cases)


def examples(folder):
    rows = read(folder,0,["case_id","paraphrase_prompts","neighborhood_prompts"])
    require(len(set(x["case_id"] for x in rows))==len(rows))
    return {str(x["case_id"]):[x["paraphrase_prompts"],x["neighborhood_prompts"]] for x in rows}


def readback(folder,stem,digest):
    raw = (folder/(stem+".json")).read_bytes()
    require(sha256(raw).hexdigest()==digest)
    return json.loads(raw)


if __name__=="__main__":
    dest,mode = Path(sys.argv[1]),sys.argv[2]
    obj = {"registry":registry,"examples":examples}[mode](dest)
    with (dest/(mode+".json")).open("xb") as out:
        out.write(compact(obj))
    print(mode,identity(obj))
