"""Fetch only the declared phase and columns of the two municipal counters."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

SITES = {"street": ("avwm-i8ym","_2nd_ave_cycletrack"), "bridge": ("65db-xm6k","fremont_bridge")}
CASES = [("street",year) for year in range(2017,2026)] + [("bridge",2025)]


def key(site,y,p):
    return f"{site}{y}{p}"


def query(site,y,p):
    if (site,y) not in CASES or p not in ("A","B","C"):
        raise ValueError("unplanned data")
    identifier,column = SITES[site]
    t = [f"{y}-01-01", f"{y}-05-01", f"{y}-09-01", f"{y+1}-01-01"]
    i = "ABC".index(p)
    condition = f"date >= '{t[i]}T00:00:00.000' AND date < '{t[i+1]}T00:00:00.000'"
    params = {"$select":"date,"+column,"$where":condition,"$order":"date","$limit":"10000"}
    return "https://data.seattle.gov/resource/"+identifier+".csv?"+urlencode(params)


def obtain(folder,site,y,p):
    dest = folder/(key(site,y,p)+".csv")
    if dest.exists():
        raise FileExistsError("already present")
    req = Request(query(site,y,p),headers={"User-Agent":"HeptaResearch/1.0"})
    with urlopen(req, timeout=40) as r:
        data = r.read(1048577)
    if len(data)>1048576:
        raise ValueError("response limit")
    table = list(csv.reader(io.StringIO(data.decode("ascii"))))
    if not table or table[0] != ["date",SITES[site][1]] or len(table)>=10001:
        raise ValueError("response schema")
    with dest.open("xb") as f:
        f.write(data)
    return dict(rows=len(table)-1,bytes=len(data),sha256=hashlib.sha256(data).hexdigest())


def fetch(folder,parts):
    if parts not in {"AB","C"}:
        raise ValueError("phase")
    folder.mkdir()
    for site,y in CASES:
        for p in parts:
            name = key(site,y,p)
            try:
                result = obtain(folder,site,y,p)
            except Exception as e:
                print(name,type(e).__name__,getattr(e,"code",None),flush=True)
            else:
                print(name,json.dumps(result,sort_keys=True),flush=True)


if __name__=="__main__":
    fetch(Path(sys.argv[1]),sys.argv[2])
