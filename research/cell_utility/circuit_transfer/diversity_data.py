"""Ingest aggregate outcome bits and resource counts only. No submissions or patches."""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from hashlib import sha1, sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PANEL = {"verified":500,"multilingual":300}
PAIR = {"verified":(28,29,30,31,32,33,39,34,35,36,37),
        "multilingual":tuple(range(41,52))}


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def unique(items):
    out = dict(items)
    require(len(out)==len(items),"duplicate field")
    return out


def canon(value):
    return json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()


def digest(value):
    return sha256(canon(value)).hexdigest()


def load(root,meta):
    path = meta["path"]
    require(path.startswith("evaluation/") and ".." not in path and
            path.endswith("/per_instance_details.json"),"input scope")
    raw = (Path(root)/path).read_bytes()
    require(len(raw)==meta["bytes"] and sha256(raw).hexdigest()==meta["sha256"]
            and sha1(b"blob %d\0"%len(raw)+raw).hexdigest()==meta["git_blob"],"object identity")
    data = json.loads(raw,object_pairs_hook=unique,parse_float=Decimal)
    for rec in data.values():
        require(set(rec) in ({"api_calls","resolved"},{"api_calls","cost","resolved"})
                and type(rec["resolved"]) is bool and type(rec["api_calls"]) is int
                and 0 < rec["api_calls"] < 100000,"outcome fields")
        if "cost" in rec:
            require(type(rec["cost"]) in (int,Decimal) and 0<=rec["cost"]<1000,"cost")
    return data


@dataclass
class Panel:
    domain: str
    clients: tuple
    tasks: tuple
    responses: tuple

    def subset(self,which):
        require(len(set(which))==len(which) and set(which)<=set(self.clients),"configuration")
        return Panel(self.domain,tuple(which),self.tasks,
                     tuple(self.responses[self.clients.index(j)] for j in which))


def inspect(root):
    origin = json.loads((HERE/"diversity_sources.json").read_bytes())
    require(origin["commit"]=="40f164d5b8f1d249bf95a6df8b74b577fd8e519d","source")
    out,panels = {},{}
    for domain,n in PANEL.items():
        data = {i:load(root,item) for i,item in enumerate(origin["items"])
                if item["path"].split("/")[1]==domain}
        blocks = Counter(tuple(sorted(x)) for x in data.values() if len(x)==n)
        keys, size = blocks.most_common(1)[0]
        require(size*2>len(data) and all("__" in k and k.rsplit("-",1)[-1].isdigit() for k in keys),
                "unique modal task list")
        use = tuple(i for i,items in data.items() if tuple(sorted(items))==keys)
        rows = tuple(tuple((int(data[i][k]["resolved"]),data[i][k]["api_calls"]) for k in keys)
                     for i in use)
        p = panels[domain] = Panel(domain,use,keys,rows)
        p.subset(PAIR[domain])
        out[domain] = dict(files=len(data),records=sum(map(len,data.values())),used=list(use),
                         aligned=len(use)*len(keys),distinct_projects=len({k.rsplit("-",1)[0] for k in keys}),
                         outcome_rows_unique=len({tuple(v for v,c in t) for t in rows}),
                         union=len(set.union(*(set(x) for x in data.values()))),
                         intersection=len(set.intersection(*(set(x) for x in data.values()))),
                         missing_cost=sum("cost" not in v for t in data.values() for v in t.values()),
                         zero_cost=sum(v.get("cost")==0 for t in data.values() for v in t.values()),
                         task_sha256=digest(keys),matrix_sha256=digest(rows),paired=list(PAIR[domain]),
                         excluded=[dict(id=i,n=len(t),missing=len(set(keys)-set(t)),
                                        extra=sorted(set(t)-set(keys))) for i,t in data.items() if i not in use])
    return out,panels


if __name__=="__main__":
    print(json.dumps(inspect(sys.argv[1])[0],sort_keys=True,indent=2))
