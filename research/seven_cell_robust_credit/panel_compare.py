"""Re-run each original peer audit and payment audit before any paired comparison."""
from pathlib import Path
import json
import subprocess
import sys
from tempfile import TemporaryDirectory

from deferred_check import wire
from meter_report import negative,payments,OPS
from meter_suite import check,install,sha
from routed_setup import install as routed_install
from settle_timing_report import stages,MEASURE,MAX

HERE = Path(__file__).resolve().parent
YEARS = range(2013,2025)
BUILDS = {"meter":"3b7edb934ec85ea4c58830564c6c8562ffc0b9b829b0f96500e1265c8db4d0fb",
          "catalog":"54df0fc196f30a17d7d92cf8ddc8735fcfabc4a0fc43ee8c4050dd218839f2fa",
          "routed":"191058c2891f4d0718f2ab8aeee3ca60d052b1f97f5f0398c176f97ebad69d42"}


def load(file):
    return json.loads((HERE/(file+".json")).read_bytes())


def records(prefix,role):
    return [v for half in ("early","late") for v in load(f"{prefix}_{role}_{half}")]


def arm(study,key,relay,root):
    prefix = "meter" if study=="meter" else study+"_"+key
    src,dst = root/"src",root/"audit"
    src.mkdir()
    for file in HERE.iterdir():
        if file.is_file() and not file.is_symlink() and file.suffix in (".py",".json",".hepta"):
            target = file.name
            if target=="meter_build.json":
                file = HERE/(study+"_build.json")
            if target in ("meter_ac_early.json","meter_ac_late.json","meter_b_early.json","meter_b_late.json"):
                file = HERE/(prefix+target[5:])
            raw = wire(relay) if target=="meter_relay.json" else file.read_bytes()
            (src/target).write_bytes(raw)
    build = BUILDS[study]
    setup = routed_install if study=="routed" else install
    check(setup(src,dst,build)["build"]==build)
    summary = json.loads(subprocess.check_output([sys.executable,"-B","-S","peer_report.py"],cwd=dst))
    ac,b = records(prefix,"ac"),records(prefix,"b")
    check(summary["negative"]==12 and summary["report"]["slots"]==96)
    prev = records("meter","ac")
    peer = records("meter","b")
    summary["payment_negative"] = negative(b[0],root)
    check(summary["payment_negative"]==11)
    slow = []
    paid = []
    volume = [0]*len(OPS)
    years = []
    for y,r,a,j,old,base in zip(YEARS,relay,ac,b,prev,peer,strict=True):
        x,z = a["result"],j["result"]
        check(y==r["year"] and x["binary"]==load(study+"_build")["change"]["sha"])
        for sample,original in ((x,old["result"]),(z,base["result"])):
            for field in ["mode","role","cases","counts"]+(["protocol"] if sample is x else []):
                check(wire(sample[field])==wire(original[field]))
        cost = payments(j,root)
        check([e["panel"] for e in j["payments"]]==[e["panel"] for e in base["payments"]])
        paid.append(len(cost))
        totals = x["elapsed_ns"]
        years.append([y,sum(totals),max(totals),sum(t<=MAX for t in totals),
                      a["meter"]["after"]["usage_usec"]-a["meter"]["prior"]["usage_usec"],
                      j["meter"]["after"]["usage_usec"]-j["meter"]["prior"]["usage_usec"]])
        for i,t in enumerate(totals):
            pair = slice(2*i,2*i+2)
            ex = sum(x["exchange_ns"][pair])
            wait = sum(r["wait_ns"][pair])
            service = sum(z["service_ns"][pair])
            ipc = j["ipc"][i][0]
            event = cost.get(i)
            worker = event["wall"] if event else 0
            quantities = [sum(v[0] for v in event["measures"][op]) if event else 0 for op in OPS]
            volume = [a0+d for a0,d in zip(volume,quantities,strict=True)]
            check(t>=ex>=wait>=service>=ipc>=worker>=sum(quantities)>=0)
            phases = stages(a["wire_ns"][i],t)
            check(sum(phases)==t)
            if t>MAX:
                slow.append(dict(year=y,slot=i,total=t,exchange=ex,relay_wait=wait,service=service,
                                 payment_ipc=ipc,phase=dict(zip(MEASURE,phases,strict=True))))
    check(len(slow)+summary["report"]["on_time"]==96)
    check(sum(paid)==39 and 5*sum(paid)==summary["report"]["counts"]["B"][2])
    check(sum(e[1] for e in years)==summary["report"]["full_ns"])
    summary["measured"] = dict(panel_counts=paid,operations_ns=dict(zip(OPS,volume,strict=True)),
                                late_ns=slow,columns=["year","total_ns","max_ns","on_time","ac_us","b_us"],
                                by_year=years)
    return summary


def paired(left,right):
    fields = ("counts","outputs","restores","records","receipts","categories")
    check(all(left["report"][k]==right["report"][k] for k in fields))
    check(left["measured"]["panel_counts"]==right["measured"]["panel_counts"])
    diffs = [[x[0],x[1]-y[1],x[4]-y[4],x[5]-y[5]] for x,y in zip(
        left["measured"]["by_year"],right["measured"]["by_year"],strict=True)]
    total = sum(t[1] for t in diffs)
    wins = sum(t[1]>0 for t in diffs)
    first = [sum(t[1] for t in diffs if t[0]%2==k) for k in (1,0)]
    cpu = sum(t[2] for t in diffs)
    check(total==left["report"]["full_ns"]-right["report"]["full_ns"])
    check(cpu==left["network"]["endpoints"]["ac"]["cpu_us"]-right["network"]["endpoints"]["ac"]["cpu_us"])
    return dict(default_minus_off=["year","sum_ns","ac_us","b_us"],years=diffs,
                total_ns=total,ac_us=cpu,years_faster=wins,default_first_then_off_first_ns=first,
                consistent=total>0 and wins>=10 and min(first)>0 and cpu>=0)


def run(study):
    check(study in BUILDS)
    relay = load(study+"_relay")
    if study=="meter":
        with TemporaryDirectory() as d:
            receipt = arm(study,"default",relay,Path(d))
        old = load("meter_result")
        check(all(receipt[k]==old[k] for k in ("negative","payment_negative","network","report")))
        return {"historical_match":True}
    keys = ["default","off"] if study=="catalog" else ["default"]
    expected = [(year,a) for year in YEARS for a in (keys if year%2 else keys[::-1])]
    check([(v["year"],v["arm"]) for v in relay]==expected)
    check(len({row["channel"] for row in relay})==len(relay))
    book = {}
    for key in keys:
        rows = [r for r in relay if r["arm"]==key]
        with TemporaryDirectory() as d:
            book[key] = arm(study,key,rows,Path(d))
    if study=="catalog":
        book["comparison"] = paired(book["default"],book["off"])
    book["controller_rows"] = len(relay)
    book["controller_digest"] = sha(wire(relay))
    return book


if __name__=="__main__":
    print(json.dumps(run(sys.argv[1]),sort_keys=True,separators=(",",":")))
