"""Index local times first. Convert loads only in an explicitly requested cohort/phase."""
from datetime import datetime,timedelta
from decimal import Decimal,ROUND_HALF_UP
from hashlib import sha256
import hashlib
import json
import os
from pathlib import Path
import sys
from zipfile import ZipFile

ZIP = "f6c4d0e0df12ecdb9ea008dd6eef3518adb52c559d04a9bac2e1b81dcfc8d4e1"
FIRST = datetime(2012,1,1,2,15)
HOURS = [2,8,14,20]
SEGMENTS = {"A":(0,35),"B":(35,63),"C":(63,105)}
HERE = Path(__file__).resolve().parent


def check(ok,why):
    if not ok:
        raise ValueError(why)


def packed(obj):
    return (json.dumps(obj,sort_keys=True,separators=(",",":"))+"\n").encode()


def identity(obj):
    return sha256(packed(obj)).hexdigest()


def index(source,folder):
    with source.open("rb") as stream:
        check(hashlib.file_digest(stream,"sha256").hexdigest()==ZIP,"wrong archive")
    folder.mkdir()
    expected = {(FIRST+timedelta(hours=6*i)).strftime('"%Y-%m-%d %H:%M:%S"').encode():i
                for i in range(1050*4)}
    seen = set()
    count = 0
    handles = {}
    try:
        with ZipFile(source) as z,z.open("LD2011_2014.txt") as stream:
            header = stream.readline().rstrip().split(b";")
            check(header==[b'""']+[f'"MT_{j:03}"'.encode() for j in range(1,371)],"entities")
            for raw in stream:
                count += 1
                stamp = raw.partition(b";")[0]
                i = expected.get(stamp)
                if i is None:
                    continue
                check(i==len(seen) and stamp not in seen,"time order or missing position")
                seen.add(stamp)
                cohort,day = divmod(i//4,105)
                phase = next(k for k,(lo,hi) in SEGMENTS.items() if lo<=day<hi)
                name = f"{cohort}-{phase}"
                if name not in handles:
                    handles[name] = (folder/name).open("xb")
                handles[name].write(raw)
    finally:
        for stream in handles.values():
            stream.close()
    check(len(seen)==len(expected) and count==140256,"clock coverage")
    hashes = {name:sha256((folder/name).read_bytes()).hexdigest() for name in handles}
    return dict(source=ZIP,total=count,selected=len(seen),raw_hashes=hashes)


def watt(raw):
    kw = Decimal(raw.replace(b",",b".").decode("ascii"))
    check(kw.is_finite() and kw>=0,"nonnegative load")
    return int((kw*1000).to_integral_value(rounding=ROUND_HALF_UP))


def sample(folder,g,phase):
    lo,hi = SEGMENTS[phase]
    name = f"{g}-{phase}"
    check(0<=g<10,"group")
    book = json.loads((HERE/"meter_index.json").read_bytes())
    data = (folder/name).read_bytes()
    check(book["source"]==ZIP and sha256(data).hexdigest()==book["raw_hashes"][name],"raw phase")
    meters = {k:[] for k in range(g+1,371,10)}
    rows = data.splitlines()
    check(len(rows)==4*(hi-lo),"phase length")
    for index,raw in enumerate(rows):
        t = FIRST+timedelta(days=105*g+lo,hours=index*6)
        parts = raw.split(b";")
        check(len(parts)==371 and parts[0].decode()==t.strftime('"%Y-%m-%d %H:%M:%S"'),"timestamp")
        for col,history in meters.items():
            history.append(watt(parts[col]))
    for col,v in meters.items():
        records = []
        for i in range(28,len(v)):
            stamp = FIRST+timedelta(days=105*g+lo,hours=i*6)
            records.append((4*int(stamp.weekday()>=5)+HOURS.index(stamp.hour),v[i-28],v[i]))
        meters[col] = records
    return meters


if __name__=="__main__":
    os.umask(0o077)
    print(json.dumps(index(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
