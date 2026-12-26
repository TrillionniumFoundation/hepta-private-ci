"""London TSF frame index. Only the requested application phase parses actual loads."""
from collections import Counter
from datetime import datetime,timedelta
from hashlib import sha256
import hashlib
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

from meter_source import HERE,SEGMENTS,check,packed,watt

FILE = "london_smart_meters_dataset_without_missing_values.tsf"
ORIGIN = datetime(2013,1,3,2,0,1)
HALF = timedelta(minutes=30)
ARCHIVE = "a1bce05764a90fde8fb43d084fcddda1739bc6c3be70f44ef151b436a311d974"


def frames(path):
    with ZipFile(path) as bundle,bundle.open(FILE) as stream:
        for line in stream:
            if line.strip().lower()==b"@data":
                break
        for line in stream:
            if not line.strip():
                continue
            name,first,raw = line.rstrip(b"\r\n").split(b":",2)
            start = datetime.strptime(first.decode("ascii"),"%Y-%m-%d %H-%M-%S")
            yield name,start,raw


def from_time(wave):
    check(wave in range(4),"wave")
    return ORIGIN+timedelta(days=105*wave)


def position(start,wave):
    distance = from_time(wave)-start
    check(distance%HALF==timedelta(0),"alignment")
    return distance//HALF


def eligible(start,length):
    return [w for w in range(4) if 0<=position(start,w)
            and position(start,w)+12*419<length]


def assignment(frames):
    schedules = {}
    for name,start,raw in frames:
        check(name and name not in schedules,"name")
        check((start.hour,start.minute,start.second)==(0,0,1),"original midnight marker")
        schedules[name] = eligible(start,1+raw.count(b","))
    check(len(schedules)==5560,"series count")
    order = sorted(schedules,key=lambda k:(sha256(b"london-household-v1\0"+k).digest(),k))
    rows = [k for k in order if len(schedules[k])==4]
    groups = [[] for _ in range(4)]
    if len(rows)>=1480:
        groups = [rows[i:i+370] for i in range(0,1480,370)]
    else:
        for name in sorted(order,key=lambda k:len(schedules[k])):
            options = [i for i in schedules[name] if len(groups[i])<370]
            if options:
                groups[min(options,key=lambda i:(len(groups[i]),i))].append(name)
    coverage = Counter(len(x) for x in schedules.values())
    check(all(len(row)==370 for row in groups),f"insufficient coverage {coverage}")
    allocated = {name:(g,i) for g,seq in enumerate(groups) for i,name in enumerate(seq,1)}
    check(len(allocated)==1480,"disjoint subjects")
    return allocated,coverage


def names(wave,phase):
    check(wave in range(4) and phase in SEGMENTS,"index key")
    return f"{wave}-{phase}"


def index(path,folder):
    with path.open("rb") as f:
        check(hashlib.file_digest(f,"sha256").hexdigest()==ARCHIVE,"archive")
    allocated,coverage = assignment(frames(path))
    pieces = {names(g,tag):{} for g in range(4) for tag in SEGMENTS}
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
    return dict(archive=ARCHIVE,distribution=coverage,eligible_all=coverage[4],count=len(allocated),
                allocation=sha256(packed(sorted(households))).hexdigest(),pieces=hashes)


def sample(folder,wave,g,tag):
    check(g in range(10),"cohort")
    key = names(wave,tag)
    source = json.loads((HERE/"london_index.json").read_bytes())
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
