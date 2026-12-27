"""A per-device overlap sketch. The row identifiers and pairwise counts are sensitive."""
from base64 import b64encode,b64decode
from hashlib import sha256
from itertools import combinations_with_replacement
from pathlib import Path
import json
import sys

from four_build import VOCAB
from four_worker import VIEWS,validate
from native_life import need

PAIRS = tuple(combinations_with_replacement(range(64),2))
SCHEMA = "ridge-terminal-public-v1"


def canonical(x):
    return json.dumps(x,separators=(",",":"),allow_nan=False,sort_keys=True).encode("ascii")


def digest(x):
    return sha256(canonical(x)).hexdigest()


def send(doc):
    validate(doc)
    j = doc["view"]
    x = doc["words"][:64]
    raw = bytes(((x[k]&x[l])>>1).bit_count() for k,l in PAIRS)
    return dict(view=j,profile=VOCAB,schema=SCHEMA,labels=digest(doc["train"]),
                gram=b64encode(raw).decode(),source=digest(x))


def recover(rows,train):
    need(len(rows)==4 and all(type(r["view"]) is int for r in rows) and
         sorted(r["view"] for r in rows)==list(VIEWS),"one per view")
    parts = []
    for r in sorted(rows,key=lambda r:r["view"]):
        need(set(r)=={"schema","profile","view","labels","gram","source"} and
             r["schema"]==SCHEMA and r["profile"]==VOCAB and r["labels"]==digest(train)
             and type(r["source"]) is str and len(r["source"])==64 and
             all(c in "0123456789abcdef" for c in r["source"]),"alignment")
        raw = b64decode(r["gram"],validate=True)
        need(len(raw)==len(PAIRS) and b64encode(raw).decode()==r["gram"],"packed upper")
        d = len(range(r["view"],245,4))
        mm = [[0]*64 for _ in range(64)]
        for (i,j),v in zip(PAIRS,raw,strict=True):
            mm[i][j] = mm[j][i] = v
        for i,j in PAIRS:
            a,b = mm[i][i],mm[j][j]
            need(mm[i][j]<=min(a,b) and a+b-mm[i][j]<=d,"intersection")
        parts.append(mm)
    return [[1+sum(t[i][j] for t in parts) for j in range(64)] for i in range(64)]


if __name__=="__main__":
    print(canonical(send(json.loads(Path(sys.argv[1]).read_bytes()))).decode())
