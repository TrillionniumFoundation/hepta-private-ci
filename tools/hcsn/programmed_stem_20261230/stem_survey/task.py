"""Aggregate-only contract. Targets are real record counts on a fixed finite panel."""
from pathlib import Path
import json,hashlib,sys
import numpy as np
HERE=Path(__file__).resolve().parent
YEARS=(2007,2008,2009)
M=128
DEG=np.array([i.bit_count() for i in range(M)])
CODE=np.arange(M)
INC=((CODE[:,None]&CODE[None,:])!=0).astype(np.int64)
PROBES=[q for t in range(1,4) for q in range(M) if q.bit_count()==t]
WINDOWS=sorted(sum(1<<((r+k)%7) for k in range(4)) for r in range(7))
HOLD=[q for q in range(M) if q and q not in PROBES+WINDOWS]
assert len(PROBES)==63 and len(HOLD)==57
def pack(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def digest(x):return hashlib.sha256(x).hexdigest()
def verify():
    for p,h in json.loads((HERE/'LOCK.json').read_bytes()).items():
        if digest((HERE/p).read_bytes())!=h:raise ValueError('source mismatch '+p)
def save(path,obj):
    with Path(path).open('xb') as f:f.write(pack(obj))
