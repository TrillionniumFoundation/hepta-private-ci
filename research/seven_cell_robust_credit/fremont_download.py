"""Fetch only the requested four-month sections of the public Seattle counter."""
from datetime import date
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from cache_tasks import require

URL = "https://data.seattle.gov/resource/65db-xm6k.csv"
YEARS = tuple(range(2013,2025))


def interval(year,phase):
    require(year in YEARS and phase in ("A","B","C"),"calendar section")
    i = "ABC".index(phase)
    return (date(year,1,1),date(year,5,1),date(year,9,1),date(year+1,1,1))[i:i+2]


def pull(folder,year,phase):
    a,b = interval(year,phase)
    query = {"$select":"date,fremont_bridge",
             "$where":f"date >= '{a}T00:00:00.000' AND date < '{b}T00:00:00.000'",
             "$order":"date","$limit":4000}
    target = folder/f"{year}{phase}.csv"
    if not target.exists():
        req = Request(URL+"?"+urlencode(query),headers={"Accept":"text/csv"})
        with urlopen(req,timeout=50) as incoming:
            require(incoming.status==200 and incoming.geturl().startswith("https://data.seattle.gov/"),
                    "official source")
            raw = incoming.read(2**20)
        check(raw)
        with target.open("xb") as out:
            out.write(raw)
    data = target.read_bytes()
    check(data)
    return dict(bytes=len(data),sha256=sha256(data).hexdigest())


def check(data):
    require(1000<len(data)<2**20 and 2<len(data.splitlines())<=4000,"page")
    require(data.splitlines()[0].replace(b'"',b'')==b"date,fremont_bridge","columns")


if __name__=="__main__":
    os.umask(0o077)
    base,role,*years = sys.argv[1:]
    require(role in ("AC","B"),"role")
    directory = Path(base)
    directory.mkdir(exist_ok=True)
    for year in (list(map(int,years)) or YEARS):
        report = {phase:pull(directory,year,phase) for phase in role}
        print(json.dumps([year,report],sort_keys=True),flush=True)
