"""Account computed process costs separately from structural budgets and verification."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from meter_source import HERE,check,packed


def summarize(host,rows):
    check(host in ("rog","pocket"),"host")
    booked = json.loads((HERE/"household_fits.json").read_bytes())
    totals = {name:{stage:[0,0] for stage in ["train","serve","cold","initial"]} for name in "GH"}
    for stage in ["train","serve","cold"]:
        check(set(rows[stage])=={str(w)+k for w in range(3) for k in "GH"},"cost coverage")
        for key,entry in rows[stage].items():
            if stage=="train":
                check(entry["report"]==booked[key[0]]["reports"][key[1]],"fit")
            else:
                check(rows["serve"][key]["report"]==rows["cold"][key]["report"],"service")
            for j,field in enumerate(["cpu_us","wall_ns"]):
                check(type(entry[field])==int and entry[field]>0,"duration")
                totals[key[1]][stage][j] += entry[field]
                if stage!="cold":
                    totals[key[1]]["initial"][j] += entry[field]
    ok = all(h<=g for h,g in zip(totals["H"]["initial"],totals["G"]["initial"],strict=True))
    return dict(host=host,observations=rows,cpu_us_and_wall_ns=totals,initial_passed=ok)


def capture(root,host):
    rows = {}
    for stage in ["train","serve","cold"]:
        rows[stage] = {}
        for w in range(3):
            for arm in "GH":
                key = str(w)+arm
                label = f"{key}.{stage}"
                value = json.loads((root/(label+".time")).read_bytes())
                check(value["report"]==sha256((root/(label+".json")).read_bytes()).hexdigest(),"paired cost")
                rows[stage][key] = value
    return summarize(host,rows)


def audit():
    results = json.loads((HERE/"household_check.json").read_bytes())
    observations = {}
    verdict = {}
    for host in ("rog","pocket"):
        info = json.loads((HERE/f"household_{host}.json").read_bytes())
        rows = observations[host] = info["observations"]
        check(summarize(host,rows)==info,"published timing")
        verdict[host] = info["initial_passed"]
        for v in results["waves"]:
            w = v["wave"]
            fit = json.loads((HERE/"household_fits.json").read_bytes())[str(w)]
            for arm,d in [("G","first"),("H","second")]:
                reads = sum(g["reads"] for g in v[arm])
                rec = dict(arm=arm,wave=w,bytes=8*reads,digests=v[d],training=fit["reports"][arm],
                           reads=reads,requests=51800)
                check(rows["serve"][str(w)+arm]["report"]==sha256(packed(rec)).hexdigest(),"actual cost")
    for stage,table in observations["rog"].items():
        for key,r in table.items():
            check(r["report"]==observations["pocket"][stage][key]["report"],"replication")
    verdict["quality"] = results["quality_passed"]
    return dict(verdict=verdict,passed=all(verdict.values()))


if __name__=="__main__":
    result = audit() if len(sys.argv)==1 else capture(Path(sys.argv[1]),sys.argv[2])
    print(json.dumps(result,sort_keys=True,indent=2))
