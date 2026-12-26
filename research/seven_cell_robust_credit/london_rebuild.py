"""Rebuild all position choices using only the original archive and UTC-free stamps."""
from collections import Counter
from datetime import datetime,timedelta
from hashlib import file_digest,sha256
import json
from pathlib import Path
import sys
import zipfile

HERE = Path(__file__).resolve().parent
STARTS = ("2013-01-03","2013-04-18","2013-08-01","2013-11-14")
DAYS = {"A":range(35),"B":range(35,63),"C":range(63,105)}


def require(flag,name):
    if not flag:
        raise ValueError(name)


def series(source):
    with zipfile.ZipFile(source) as z:
        item, = z.namelist()
        with z.open(item) as stream:
            for line in stream:
                if line.strip()==b"@data":
                    break
            for line in stream:
                if not line.strip():
                    continue
                buffer,_,tail = line.partition(b":")
                stamp,_,raw = tail.partition(b":")
                d,t = stamp.decode().split()
                require(t=="00-00-01","epoch")
                yield buffer,datetime.fromisoformat(d),raw.strip()


def rebuild(source):
    declared = json.loads((HERE/"london_index.json").read_bytes())
    with source.open("rb") as stream:
        require(file_digest(stream,"sha256").hexdigest()==declared["archive"],"input")
    offsets = {}
    for key,origin,row in series(source):
        require(key not in offsets,"duplicate series")
        last = row.count(b",")
        offsets[key] = {}
        for w,start in enumerate(STARTS):
            delta = (datetime.fromisoformat(start)-origin).days
            if delta>=0 and (delta+104)*48+40<=last:
                offsets[key][w] = delta
    require(len(offsets)==5560 and sum(len(v)==4 for v in offsets.values())==643,"support")
    keys = sorted(offsets,key=lambda k:(len(offsets[k]),sha256(b"london-household-v1\x00"+k).digest(),k))
    sizes = [0]*4
    chosen = {}
    for key in keys:
        for size,w in sorted((sizes[w],w) for w in offsets[key]):
            if size<370:
                chosen[key]=(w,size+1)
                sizes[w] += 1
                break
    require(sizes==[370]*4,"batches")
    codes = sorted([w,col,key.decode("ascii")] for key,(w,col) in chosen.items())
    signature = sha256((json.dumps(codes,separators=(",",":"))+"\n").encode()).hexdigest()
    require(signature==declared["allocation"],"identity")
    decoded = {}
    eligible = Counter()
    for key,_,raw in series(source):
        if key in chosen:
            w,col = chosen[key]
            eligible[w,len(offsets[key])] += 1
            delta = offsets[key][w]
            values = raw.split(b",")
            for phase,days in DAYS.items():
                rows = decoded.setdefault(f"{w}-{phase}",{})
                rows[col] = [values[(delta+day)*48+2*hour]
                             for day in days for hour in (2,8,14,20)]
    points = 0
    for name,rows in decoded.items():
        digest = sha256()
        for i in range(1,371):
            points += len(rows[i])
            digest.update(b",".join(rows[i])+b"\n")
        require(digest.hexdigest()==declared["pieces"][name],"position")
    require(points==621600 and len(decoded)==12,"coverage")
    return dict(points=points,houses=len(chosen),assignment=signature,
                by_windows=[[eligible[w,x] for x in range(1,5)] for w in range(4)])


if __name__=="__main__":
    print(json.dumps(rebuild(Path(sys.argv[1])),indent=2,sort_keys=True))
