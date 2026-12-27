"""Exercise the temporal split and equal-cost checks without any live count request."""
import csv
from datetime import datetime,timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

import january_margin as j
from scale_audit import check


def trial(hour,image):
    with TemporaryDirectory() as root:
        root = Path(root)
        start = datetime(2026,1,1)
        row_count = 27*96+19
        previous = j.SITES
        try:
            j.SITES = {"101":row_count,"102":row_count+1,"103":0}
            for site in j.SITES:
                with (root/(site+".csv")).open("x",newline="") as out:
                    w = csv.writer(out)
                    w.writerow(["id","date","counts","status"])
                    if site=="103":
                        continue
                    for i in range(row_count):
                        stamp = start+timedelta(minutes=15*i)
                        row = [site,stamp.isoformat(),(i*i+int(site))%71,0]
                        if site=="102" and i==0:
                            w.writerow(row)
                        w.writerow(row)
            result = j.run(root,hour,image)
            check(not result["passes"] and result["used"]==2)
            check([r["hours"] for r in result["entries"].values()]==[480,479,0])
            check(result["entries"]["101"]["days"]==20)
            check(result["totals"]["mixed"][2]==2*(120+119))
            j.SITES["101"] -= 1
            try:
                j.run(root,hour,image)
            except ValueError:
                pass
            else:
                raise ValueError("row count")
            return dict(valid=2,missing=1,duplicate_removed=True,late_ignored=True,rows_rejected=True,
                        mix=result["totals"]["mixed"])
        finally:
            j.SITES = previous


if __name__=="__main__":
    print(json.dumps(trial(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
