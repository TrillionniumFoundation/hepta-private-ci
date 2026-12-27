"""Consolidated evidence check after the first 20-hour report. No private data required."""
from datetime import datetime
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import sys
from history_20h import check,history

HERE = Path(__file__).resolve().parent
CHAIN = "2270ee0b20b44415db659069dcb7570f435adf70"
HEPTA = "1cf280a6fd4d7eca0e68c3d854a2439963fa2c08"


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def join(a,b):
    check(len(a)==len(b)==2)
    out = []
    for left,right in zip(a,b,strict=True):
        check(left["tip"]==right["base"] and left["repo"]==right["repo"])
        out.append(dict(repo=left["repo"],base=left["base"],tip=right["tip"],
                        commits=left["commits"]+right["commits"]))
    return out


def verify(folder=None,repos=()):
    items = join(read("commits_20h"),read("commits_after_20h"))
    check([x["tip"] for x in items]==[HEPTA,CHAIN])
    timeline = history(items,repos)
    elapsed = (datetime.fromisoformat(timeline["last"])-datetime.fromisoformat(timeline["first"])).total_seconds()
    check(elapsed>=21*3600 and timeline["counts"]==[415,88])
    checked = read("scan155")
    current = read("main159")
    check(current["prior"]==[z["main"] for z in checked])
    data = read("order_censor")
    bins = read("order_lengths")
    timeline0 = read("order_timeline")["orders"]
    check(len(bins)==24 and set(bins)==set(data["orders"])==set(timeline0))
    stats = {}
    for name in ("local","shared","past"):
        positive = beats = passes = idle = unseen = changes = 0
        for key,x in data["orders"].items():
            z = x["stop"][name]
            y = x["shadow"][name]
            if name!="past":
                check(y["all"]==timeline0[key][name]["all"])
            cells = bins[key][name]
            misses,hits,saved = sum(r[1] for r in cells),sum(r[2] for r in cells),sum(r[0]*r[2] for r in cells)
            value = saved-2*misses
            check(z["all"][:7]==[756,5201,hits+misses,hits,misses,saved,value])
            check(z["available"]==756-hits-misses and value==sum(z["domains"].values()))
            changes += int(value!=y["all"][6])
            baseline = x["stop"]["local"]["all"][6]
            positive += int(value>0)
            beats += int(value>baseline)
            passes += int(value>max(0,baseline) and z["unseen"][6]>=0 and min(z["domains"].values())>=0)
            idle += int(hits+misses==0)
            unseen += z["unseen"][2]
        check(passes==data["summary"]["stop/"+name]["passes"])
        stats[name] = [positive,beats,passes,idle,unseen,changes]
    check(stats["past"][4]==0 and stats["shared"][0]==23)
    info = read("review159")
    check(all(F(z["loss_per_nonparent"])>0 for z in info["panel"].values()))
    check(info["native"]==15390 and info["qualified"]==0)
    if folder:
        for name,digest in CHAIN_FILES.items():
            raw = (Path(folder)/name).read_bytes()
            check(sha256(raw).hexdigest()==digest)
        def get(name):
            return json.loads((Path(folder)/name).read_bytes())
        a,b = get("order_sample.json"),get("order_remainder.json")
        start = a["primary"]["counts"]
        check(start==b["counts"]==data["orders"]["0123"]["stop"]["shared"]["all"][2:7])
        for d,z in b["rates"].items():
            check(z["prior"]==a["primary"]["rates"][d][0] and F(z["pass_rate"])>=F(z["prior"]))
        check(not b["target_met"] and not b["settlement"] and b["direct_limits"]==[19,21])
    return dict(history=timeline,commit_span_seconds=int(elapsed),head_counts=[r["heads"] for r in checked],
                main=current["current"],no_teacher_after_takeover=stats,release=False)


CHAIN_FILES = {
    "order_sample.json": "da5f28c3ff1bd6f751dd05288b2131d008e7a1e5c830ccdf8ea9ed5bd0123d36",
    "order_remainder.json": "e8809a57b67fdad776d8baf562917fc6eac2c48136d75e93e89d43e2cf046a3e",
    "order_sample.py": "520b21ad6b7d34bb343d559d411583625f03e7ec59808e1d4269d125a558bef1",
    "order_remainder.py": "55a2fa0c0b52514f0a088fda79e677d91fd669c11b04ad09dfcf65a17bfa999c"
}


if __name__=="__main__":
    print(json.dumps(verify(sys.argv[1] if len(sys.argv)>1 else None,sys.argv[2:]),sort_keys=True,separators=(",",":")))
