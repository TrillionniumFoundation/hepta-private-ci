"""Freeze both repeated training runs and their complete development selection tables."""
from fractions import Fraction
from hashlib import sha256
import json
from pathlib import Path
import sys

from prefix import DOMAINS, HERE, require
from split_fit import options, selection


def documents(one, two):
    values = [json.loads(p.read_bytes()) for p in (one,two)]
    require(values[0]["sources"]==values[1]["sources"],"sources")
    for d in DOMAINS:
        a,b = [v[d] for v in values]
        times = [p.pop("ns") for p in (a,b)]
        require(a==b, "changed training")
        a["ns"] = times
        docs = a["pruning"].pop("evidence")
        pages = {}
        for i in range(0,len(docs),150):
            name = f"split_dev_{d}_{i//150}.json"
            raw = json.dumps(docs[i:i+150], separators=(",",":"))+"\n"
            pages[name] = sha256(raw.encode()).hexdigest()
            yield name,raw
        a["pruning"]["pages"] = pages
    yield "split_lock.json", json.dumps(values[0],sort_keys=True,indent=1)+"\n"


def lock(folder=HERE):
    record = json.loads((folder/"split_lock.json").read_bytes())
    for name,digest in record["sources"].items():
        require(sha256((HERE/name).read_bytes()).hexdigest()==digest,"code changed")
    for d in DOMAINS:
        data = record[d]
        nodes = {int(k):v for k,v in data["nodes"].items()}
        config = data["pruning"]
        board = {}
        for name,sha in config["pages"].items():
            raw = (folder/name).read_bytes()
            require(sha256(raw).hexdigest()==sha,"page")
            for c,_,_,*r in json.loads(raw):
                require(tuple(c) not in board and len(r)==3,"duplicate")
                board[tuple(c)] = tuple(map(Fraction,r))
        require(list(board)==list(options(nodes)) and len(board)==config["plans"],"choices")
        picked, safe = selection(board)
        require({k:list(v) for k,v in picked.items()} == config["picked"] and safe==config["safe"],
                "selection")
        for k,values in config["budget"].items():
            chosen,_=selection({c:v for c,v in board.items() if len(c) < int(k)})
            require(all(list(chosen[name])==values[name] for name in ("main","mean")),"cap")
    return record


if __name__=="__main__":
    dst, first, second = map(Path,sys.argv[1:])
    dst.mkdir(mode=0o700)
    for p,text in documents(first,second):
        (dst/p).write_text(text)
    lock(dst)
