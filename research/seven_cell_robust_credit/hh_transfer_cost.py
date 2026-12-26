"""Account computed process costs separately from structural budgets and verification."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from meter_source import HERE,check,packed


def summarize(host,rows):
    check(host in ("rog","pocket"),"host")
    booked = json.loads((HERE/"hh_transfer_fits.json").read_bytes())
    totals = {name:{stage:[0,0] for stage in ["train","serve","cold","initial"]} for name in "GHQJFL"}
    for stage in ["train","serve","cold"]:
        check(set(rows[stage])=={str(w)+k for w in range(3) for k in "GHQJFL"},"cost coverage")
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
    ok = {arm:all(j<=t for j,t in zip(totals["J"]["initial"],totals[arm]["initial"],strict=True))
          for arm in "GHQFL"}
    return dict(host=host,observations=rows,cpu_us_and_wall_ns=totals,initial_passed=ok)


def capture(root,host):
    rows = {}
    for stage in ["train","serve","cold"]:
        rows[stage] = {}
        for w in range(3):
            for arm in "GHQJFL":
                key = str(w)+arm
                label = f"{key}.{stage}"
                value = json.loads((root/(label+".time")).read_bytes())
                check(value["report"]==sha256((root/(label+".json")).read_bytes()).hexdigest(),"paired cost")
                rows[stage][key] = value
    return summarize(host,rows)


def audit():
    results = json.loads((HERE/"hh_transfer_check.json").read_bytes())
    observations = {}
    verdict = {}
    for host in ("rog","pocket"):
        info = json.loads((HERE/f"hh_transfer_{host}.json").read_bytes())
        rows = observations[host] = info["observations"]
        check(summarize(host,rows)==info,"published timing")
        verdict[host] = info["initial_passed"]
        for v in results["waves"]:
            w = v["wave"]
            fit = json.loads((HERE/"hh_transfer_fits.json").read_bytes())[str(w)]
            for arm in "GHQJFL":
                reads = sum(g[arm]["reads"] for g in results["rows"][10*w:10*w+10])
                rec = dict(arm=arm,wave=w,bytes=8*reads,digests=v["bills"][arm],training=fit["reports"][arm],
                           reads=reads,requests=51800)
                check(rows["serve"][str(w)+arm]["report"]==sha256(packed(rec)).hexdigest(),"actual cost")
    for stage,table in observations["rog"].items():
        for key,r in table.items():
            check(r["report"]==observations["pocket"][stage][key]["report"],"replication")
    both = {arm:all(verdict[host][arm] for host in ("rog","pocket")) for arm in "GHQFL"}
    return dict(by_machine=verdict,both=both,quality=results["transfer"]["passed"],
                joint={s:ok and results["transfer"]["checks"][s] for s,ok in both.items()},
                all_passed=all(both.values()) and results["transfer"]["passed"])


if __name__=="__main__":
    result = audit() if len(sys.argv)==1 else capture(Path(sys.argv[1]),sys.argv[2])
    print(json.dumps(result,sort_keys=True,indent=2))
