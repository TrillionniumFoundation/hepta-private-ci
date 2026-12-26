"""Disjoint households selected by coverage and a salted order, before parsing readings."""
from datetime import timedelta
from hashlib import sha256
import json
import os
from pathlib import Path
import sys

from london_index import ARCHIVE,frames,from_time,position
from memory_support import remaining
from meter_source import HERE,SEGMENTS,check,packed,watt


def names(wave,phase):
    check(wave in range(3) and phase in SEGMENTS,"index key")
    return f"{wave}-{phase}"


def index(path,folder):
    free = remaining(path)
    covered = [k for k,v in free.items() if all(w in v for w in range(3))]
    check(len(covered)==3916,"coverage")
    covered.sort(key=lambda n:(sha256(b"hepta-gepa-retention-v1\0"+n).digest(),n))
    check(sha256(packed([[i//370,i%370+1,n.decode("ascii")]
                         for i,n in enumerate(covered[:1110])])).hexdigest()==
          json.loads((HERE/"retention_index.json").read_bytes())["allocation"],"prior selection")
    allocated = {n:(i//370,1+i%370) for i,n in enumerate(covered[1110:2220])}
    check(len(allocated)==1110,"disjoint")
    pieces = {names(g,tag):{} for g in range(3) for tag in SEGMENTS}
    for name,start,raw in frames(path):
        if name not in allocated:
            continue
        w,c = allocated[name]
        seq = raw.split(b",")
        offset = position(start,w)
        for tag,(a,b) in SEGMENTS.items():
            values = seq[offset+48*a:offset+48*b:12]
            check(len(values)==4*(b-a),"positions")
            pieces[names(w,tag)][c] = b",".join(values)
    folder.mkdir()
    hashes = {}
    for key,table in pieces.items():
        raw = b"".join(table[j]+b"\n" for j in range(1,371))
        (folder/key).write_bytes(raw)
        hashes[key] = sha256(raw).hexdigest()
    households = [[w,c,k.decode("ascii")] for k,(w,c) in allocated.items()]
    return dict(archive=ARCHIVE,unused_eligible=len(covered)-2220,count=len(allocated),
                allocation=sha256(packed(sorted(households))).hexdigest(),pieces=hashes)


def sample(folder,wave,g,tag):
    check(g in range(10),"cohort")
    key = names(wave,tag)
    source = json.loads((HERE/"coverage_index.json").read_bytes())
    raw = (folder/key).read_bytes()
    check(source["archive"]==ARCHIVE and sha256(raw).hexdigest()==source["pieces"][key],"slice")
    rows = raw.splitlines()
    a,b = SEGMENTS[tag]
    check(len(rows)==370,"rows")
    answer = {}
    for c in range(g+1,371,10):
        seq = [watt(v) for v in rows[c-1].split(b",")]
        check(len(seq)==4*(b-a),"length")
        result = []
        for j in range(28,len(seq)):
            instant = from_time(wave)+timedelta(days=a,hours=6*j)
            slot = 4*int(instant.weekday()>=5)+j%4
            result.append((slot,seq[j-28],seq[j]))
        answer[c] = result
    return answer


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(index(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
