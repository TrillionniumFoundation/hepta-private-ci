"""Run the whole transfer driver on artificial current observations, with one absent group."""
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sys
import tempfile

from threadpoolctl import threadpool_limits

from calendar_dry import fixture
from deferred_check import wire
import price_trial as trial
from scale_audit import check
from settle_split_check import digest


def fake(root,y,section):
    if y>2023:
        check((root/f"result{y-1}").is_file())
    if section=="C":
        check((root/f"stage{y}").is_file())
    values,rows,missing = {},{},{}
    for i,site in enumerate(trial.SITES):
        k = trial.year_key(site,y)
        if i==3 and y==2025 and section=="C":
            missing[k] = ["C"]
            continue
        r,v = fixture(datetime(y,9 if section=="C" else 5,1),15,i+y)
        rows[k] = r
        values[k] = [v[s] for s,_ in r]
    return rows,values,missing,dict(fake=digest(wire([rows,values])))


def test(path):
    orig,his,hour,cal,dual,gepa = map(Path,sys.argv[1:])
    with closing(trial.Kernel(hour)) as h,closing(trial.Device(cal)) as c,closing(trial.Ranking(dual)) as q:
        with threadpool_limits(limits=1):
            report,_ = trial.run(orig,his,h,c,q,trial.engine(gepa),path)
    check(report["comparison"]["available"]==7 and q.calls==30)
    check(all(len(t["sites"])+len(t["missing"])==4 for t in report["years"]))
    return digest(wire(report))


if __name__=="__main__":
    trial.source = fake
    with tempfile.TemporaryDirectory() as root:
        p = Path(root)
        a = test(p)
        check(a==test(p))
        try:
            trial.lock(p/"result2024",dict(year=2024))
        except ValueError:
            print(a)
        else:
            raise ValueError("changed result")
