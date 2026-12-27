"""Check the original two-endpoint receipts and partition the measured critical path."""
from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from meter_reader import validate
from meter_suite import install,check
from settle_timing_report import MAX,MEASURE,stages

HERE = Path(__file__).resolve().parent
PIN = "3b7edb934ec85ea4c58830564c6c8562ffc0b9b829b0f96500e1265c8db4d0fb"
OPS = ("read","append","sync","commit")
ORDER = ("outside_exchange","endpoint","relay","judge","ipc","worker")+OPS


def read(name):
    return json.loads((HERE/(name+".json")).read_bytes())


def series(name):
    return read(name+"_early")+read(name+"_late")


def natural(v):
    return type(v)==int and v>=0


def payments(item,folder):
    r = item["result"]
    events,ipc = item["payments"],item["ipc"]
    check(len(ipc)==8 and all(len(a)==2 and all(map(natural,a)) for a in ipc))
    check(all(x or not c for x,c in ipc))
    expected = [i for i,case in enumerate(r["cases"]) if case[0]]
    check([v["panel"] for v in events]==expected and len(events)*5==r["counts"]["B"][2])
    for v in events:
        check(natural(v["panel"]) and natural(v["wall"]) and natural(v["cpu"]))
        m = v["measures"]
        check(all(len(q)==2 and all(map(natural,q)) for seq in m.values() for q in seq))
        check(sum(q[1] for seq in m.values() for q in seq)<=v["cpu"])
    (folder/"payments_ns").write_text(json.dumps(events))
    check(events==validate(folder,ipc,r["service_ns"]))
    return {e["panel"]:e for e in events}


def negative(sample,folder):
    payments(sample,folder)
    v = sample["payments"][0]
    i = v["panel"]
    mutations = [(("payments",0,"panel"),(i+1)%8),(("payments",0,"wall"),sample["ipc"][i][0]+1),
                 (("payments",0,"measures","commit"),[]),(("payments",0,"measures","read",1,0),-1),
                 (("payments",0,"measures","append",0,1),1.5),(("payments",0,"measures","sync",0,0),v["wall"]+1),
                 (("payments",0,"cpu"),0),(("ipc",i,0),0),(("ipc",i,1),-1),
                 (("result","counts","B",2),0),(("result","service_ns",2*i),sample["ipc"][i][0]-1)]
    for path,value in mutations:
        source = deepcopy(sample)
        dest = source
        for key in path[:-1]:
            dest = dest[key]
        dest[path[-1]] = value
        try:
            payments(source,folder)
        except ValueError:
            continue
        raise ValueError("accepted modified payment")
    return len(mutations)


def chart(root):
    dest = root/"audit"
    check(install(HERE,dest,PIN)==read("meter_manifest"))
    p = subprocess.run([sys.executable,"-B","-S","peer_report.py"],cwd=dest,
                       stdout=subprocess.PIPE,check=True)
    book = json.loads(p.stdout)
    ac,b = series("meter_ac"),series("meter_b")
    other = series("pair_indexed_ac")
    relay = read("meter_relay")
    book["payment_negative"] = negative(b[0],root)
    records = []
    ticks = []
    yearly = []
    count = 0
    paid_cpu = [0]*len(OPS)
    for a,j,r,old in zip(ac,b,relay,other,strict=True):
        year = r["year"]
        check(year==old["meter"]["year"] and a["result"]["cases"]==old["result"]["cases"])
        events = payments(j,root)
        count += len(events)
        throttle = [z["meter"]["after"]["throttled_usec"]-z["meter"]["prior"]["throttled_usec"]
                    for z in (a,j)]
        check(all(map(natural,throttle)))
        yearly.append([year,*throttle])
        for i,t in enumerate(a["result"]["elapsed_ns"]):
            item = events.get(i)
            s = slice(2*i,2*i+2)
            amounts = [0]*len(OPS)
            if item:
                for k,key in enumerate(OPS):
                    amounts[k] = sum(q[0] for q in item["measures"][key])
                    paid_cpu[k] += sum(q[1] for q in item["measures"][key])
            steps = [t,sum(a["result"]["exchange_ns"][s]),sum(r["wait_ns"][s]),
                     sum(j["result"]["service_ns"][s]),j["ipc"][i][0],
                     item["wall"] if item else 0,sum(amounts)]
            pieces = [u-v for u,v in zip(steps,steps[1:])]+amounts
            check(all(map(natural,pieces)) and sum(pieces)==t)
            phases = stages(a["wire_ns"][i],t)
            check(sum(phases)==t)
            before = old["result"]["elapsed_ns"][i]
            records.append([year,i,t,before,*pieces])
            ticks.append(phases)
    total = book["report"]
    check(len(records)==96 and 5*count==total["counts"]["B"][2])
    check(sum(v[2] for v in records)==total["full_ns"])
    check(sum(v[3]<=MAX for v in records)==80)
    check(sum(v[4]>MAX for v in records)==total["without_exchange_late"])
    def sums(rows):
        return dict(zip(ORDER,[sum(v) for v in zip(*(rec[4:] for rec in rows))],strict=True))
    late = [v for v in records if v[2]>MAX]
    check(len(late)+total["on_time"]==96)
    slow = []
    for k in sorted(range(len(records)),key=lambda i:-records[i][2])[:max(5,len(late))]:
        y,i,t,before,*pieces = records[k]
        slow.append(dict(year=y,slot=i,elapsed=t,previous=before,phase_ns=dict(zip(MEASURE,ticks[k])),
                         split_ns=dict(zip(ORDER,pieces))))
    book["path"] = dict(columns=["year","slot","current","previous",*ORDER],records_ns=records,
                        split_ns=sums(records),throttled_us=yearly,slow=slow,
                        panels=count,ops=[count*n for n in [5,5,5,6]],cpu_ns=dict(zip(OPS,paid_cpu)),
                        faster=sum(v[2]<v[3] for v in records),recovered=sum(v[2]<=MAX<v[3] for v in records),
                        regressed=sum(v[3]<=MAX<v[2] for v in records))
    return book


if __name__=="__main__":
    with TemporaryDirectory() as temp:
        print(json.dumps(chart(Path(temp)),sort_keys=True,indent=2))
