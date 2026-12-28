"""Evaluation-host-only acquisition. No result is sent before the stage it belongs to."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from urllib.parse import quote
from urllib.request import Request,urlopen

from reg70_source import verify,REV
from reg72_calendar import make
from lineage_source import check,digest,wire

HERE=Path(__file__).resolve().parent


def selected():
    schedule=make()
    check(wire(schedule)==(HERE/"reg72_calendar.json").read_bytes())
    check(digest(schedule)=="7dbf9ba48a8babc0f801ea9b89871de29aa8bf2df36cca567602a10e5b7bdca7")
    items=json.loads((HERE/"reg72_inventory.json").read_bytes())
    selection=[]
    for slot in schedule["windows"]:
        path,h,n=items[slot["submission"]]
        check(re.fullmatch(r"evaluation/lite/[A-Za-z0-9_.+-]+/results/results\.json",path))
        check(re.fullmatch(r"[0-9a-f]{40}",h) and 0<n<=29761)
        selection.append((slot,path,h,n))
    return selection


def panel(folder,acquire=False):
    frame=set(json.loads((HERE/"reg72_frame.json").read_bytes()))
    def record(row):
        slot,path,h,n=row
        file=folder/h
        if acquire and not file.exists():
            url=f"https://raw.githubusercontent.com/SWE-bench/experiments/{REV}/"+quote(path)
            with urlopen(Request(url,headers={"User-Agent":"HeptaForecast72/1.0"}),timeout=55) as r:
                raw=r.read(n+1)
            verify(raw,h,n)
            with file.open("xb") as f:
                f.write(raw)
        raw=file.read_bytes()
        pin=verify(raw,h,n)
        solved=json.loads(raw)["resolved"]
        check(type(solved) is list and len(set(solved))==len(solved) and set(solved)<=frame)
        return pin,slot["ticket"],[int(q in solved) for q in slot["questions"]]
    selection=selected()
    if acquire:
        folder.mkdir(exist_ok=True)
        with ThreadPoolExecutor(4) as executor:
            rows=list(executor.map(record,selection))
    else:
        rows=list(map(record,selection))
    check(len(rows)==48)
    return {k:y for pin,k,y in rows},dict(n=len(rows),content=digest([pin for pin,k,y in rows]),
                                            order=digest([k for pin,k,y in rows]))


if __name__=="__main__":
    mode=sys.argv[1]
    if mode=="verify":
        items=selected()
        output=dict(n=len(items),inventory=digest(items))
    else:
        check(mode in ("fetch","review"))
        labels,output=panel(Path(sys.argv[2]),mode=="fetch")
    sys.stdout.buffer.write(wire(output))
