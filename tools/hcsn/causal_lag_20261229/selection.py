"""Determine untouched offsets from public registration metadata only."""
import json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parent
INDEX=ROOT.parent/'causal_reserve_20261229/SOURCES.json'
BOOKS=json.loads(INDEX.read_bytes())['books']
WIDTH=385
N=128


def check(cond,msg):
    if not cond: raise ValueError(msg)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def intervals(entry):
    lo,hi=entry['body_start'],entry['body_end']
    n=hi-lo
    used=[lo+n*j//100 for j in (16,25,35,45,55,65,75,85)]
    pool=[k for k in range(lo+1024,hi-WIDTH-1024+1,WIDTH)
          if all(k+WIDTH<=u or u+4610<=k for u in used)]
    check(len(pool)>=N,'short disjoint pool')
    chosen=sorted(pool,key=lambda k:sha(f"hepta-lag1/{entry['id']}/{k}".encode()))[:N]
    return dict(positions=chosen,pool=len(pool),excluded=used)


def roster():
    check(len(BOOKS)==len({x['id'] for x in BOOKS})==21,'books')
    return dict(index=sha(INDEX.read_bytes()),windows={b['id']:intervals(b) for b in BOOKS})


if __name__=='__main__':print(json.dumps(roster(),indent=2))
