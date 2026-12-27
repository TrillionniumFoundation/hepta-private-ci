"""One participant in a separately metered two-machine replay, no external socket listener."""
import json
import os
from pathlib import Path
import shutil
import sys
from time import monotonic_ns as now

from deferred_check import HERE,wire
from fremont_evidence import verify
from fremont_live import check as assigned,join
from fremont_reference import YEARS,recorded
from fremont_setup import index
from scale_audit import check
from selector_fremont import play
from settle_split_check import digest
from settle_timing import limits,usage


def publish(path,data):
    with path.open("xb") as fp:
        fp.write(wire(data))


def install(role,dest,raw,image):
    check(role in ("AC","B"))
    dest.mkdir(mode=0o700)
    tasks,files = dest/role,dest/"calendar"
    tasks.mkdir()
    files.mkdir()
    for year in YEARS:
        for p in role:
            name = str(year)+p+".csv"
            shutil.copyfile(raw/name,files/name)
    check(index(files,image,role,tasks)==recorded("fremont_"+role.lower()+".json"))
    if role=="B":
        public = [json.loads((tasks/f"fremont{y}"/"public").read_bytes()) for y in YEARS]
        publish(dest/"public_ids",public)
        return digest(wire(public))


def attach(dest,raw):
    public = json.loads(raw)
    check(wire(public)==raw and len(public)==len(YEARS))
    for year,ids in zip(YEARS,public,strict=True):
        mode = f"fremont{year}"
        root = dest/"AC"/mode
        check(digest(wire(ids))==recorded("fremont_b.json")["entries"][mode]["public"])
        publish(root/"public",ids)
        join(root,wire(ids))
    return digest(raw)


def play_metered(dest,role,year,binary):
    check(role in ("AC","B") and year in YEARS and bool(binary)==(role=="AC"))
    check(not (dest/("AC" if role=="B" else "B")).exists())
    cpu = sorted(os.sched_getaffinity(0))
    check(len(cpu)==1)
    root = dest/role/f"fremont{year}"
    assigned(root,role)
    cap = limits()
    before = usage()
    begin = now()
    if role=="AC":
        check(digest(Path(os.environ["HEPTA_COGNITIVE_TEST_CODEX_EXE"]).read_bytes())==
              recorded("selector_build.json")["change"]["cli"])
    ok = False
    try:
        play(root,role,"selector",binary)
        ok = True
    finally:
        elapsed = now()-begin
        after = usage()
        publish(root/"meter",dict(role=role,year=year,limits=cap,cpu=cpu,success=ok,
                                   prior=before,after=after,elapsed=elapsed,
                                   source=digest((HERE/"peer_fremont.py").read_bytes())))


def extract(dest,role,year):
    check(role in ("AC","B") and year in YEARS)
    root = dest/role/f"fremont{year}"
    assigned(root,role)
    data = verify(dest/"calendar",year,root,role,timed=True,build="selector")
    for phase,count in data["counts"].items():
        check(json.loads((root/phase/"invocations").read_bytes())==count[2])
    meter = json.loads((root/"meter").read_bytes())
    item = dict(result=data,meter=meter)
    if role=="AC":
        item["wire_ns"] = json.loads((root/"observed").read_bytes())["wire_ns"]
    return item


if __name__=="__main__":
    os.umask(0o077)
    operation,directory,role,*rest = sys.argv[1:]
    folder = Path(directory)
    if operation=="install":
        print(install(role,folder,*map(Path,rest)))
    elif operation=="attach":
        check(role=="AC" and not rest)
        print(attach(folder,sys.stdin.buffer.read(65536)))
    elif operation=="trial":
        check(len(rest)==1+int(role=="AC"))
        play_metered(folder,role,int(rest[0]),Path(rest[1]).resolve() if role=="AC" else None)
    elif operation=="export":
        start,end = map(int,rest)
        sys.stdout.buffer.write(wire([extract(folder,role,y) for y in range(start,end)]))
    else:
        raise ValueError("unexpected peer operation")
