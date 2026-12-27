"""Public 15-minute counters. Do not start a new year before the previous receipt."""
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import sys
from urllib.error import HTTPError,URLError
from urllib.parse import urlencode
from urllib.request import Request,urlopen

from deferred_check import wire
from hour_source import period
from metro_source import CAP,ENDPOINT,LIMIT,SITES as OLD,parse
from scale_audit import check
from settle_split_check import digest

SITES = ("300020241","300024007","300027723","300029647")
YEARS = range(2023,2026)
check(not (set(SITES)&set(OLD)) and len(set(SITES))==4)


def year_key(site,year):
    check(site in SITES and year in YEARS)
    return f"{site}_{year}"


def url(site,year,phase):
    start,end = period(year,phase)
    year_key(site,year)
    params = {"$select":"id,date,counts,status",
              "$where":f"id={site} AND date >= '{start}T00:00:00.000' AND date < '{end}T00:00:00.000'",
              "$order":"date,countid","$limit":LIMIT}
    return ENDPOINT+urlencode(params)


def fetch(root,year,site,phase):
    k = year_key(site,year)+phase
    path = root/(k+".csv")
    if not path.exists():
        try:
            req = Request(url(site,year,phase),headers={"Accept":"text/csv"})
            with urlopen(req,timeout=65) as res:
                check(res.status==200 and res.geturl().startswith("https://data.cityofnewyork.us/"))
                data = res.read(CAP)
        except HTTPError as exc:
            return k,dict(failure="HTTP",code=exc.code)
        except (URLError,OSError,TimeoutError) as exc:
            return k,dict(failure=type(exc).__name__)
        try:
            parse(data,site,year,phase)
        except (ValueError,csv.Error):
            return k,dict(failure="schema",size=len(data),sha256=digest(data))
        with path.open("xb") as out:
            out.write(data)
    check(path.is_file() and not path.is_symlink())
    return k,parse(path.read_bytes(),site,year,phase)[-1]


def inspect(folder,year,section):
    check(year in YEARS and section in ("AB","C") and not folder.is_symlink())
    home = folder.parent
    if year>2023:
        check(json.loads((home/f"result{year-1}").read_bytes())["year"]==year-1)
    if section=="C":
        check(json.loads((home/f"stage{year}").read_bytes())["year"]==year)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    jobs = [(s,p) for s in SITES for p in section]
    check({p.name for p in folder.iterdir()}<={year_key(s,year)+p+".csv" for s,p in jobs})
    with ThreadPoolExecutor(max_workers=2) as ex:
        return dict(ex.map(lambda x:fetch(folder,year,*x),jobs))


if __name__=="__main__":
    os.umask(0o077)
    raise SystemExit("Run price_trial.py with the registered ledger")
