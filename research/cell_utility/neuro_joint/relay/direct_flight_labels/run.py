from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
from statistics import median
import sys,json
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_permit_live.run import HERE as LIVE,lock as live_lock
from ..direct_flight_duplex.run import HERE as PAIR,lock as pair_lock
from .opening import MODES,CLOCK,trial

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","opening.py","test_opening.py",
         "../direct_flight_permit_live/source.json","../direct_flight_permit_live/results.json",
         "../direct_flight_permit_live/run.py","../direct_flight_permit_live/stream.py",
         "../direct_flight_duplex/source.json","../direct_flight_duplex/stream.py",
         "../direct_flight_duplex/run.py","../direct_flight_half/test_half.py",
         "../direct_flight_socket/protocol.py","../direct_flight_graph/wire.py",
         "../direct_flight_ipc/channel.py","../direct_flight/simulator.py")
AMOUNTS = (0,10,11,30)


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def bill(wire):
    a,b,c,d = wire
    return a+c+8*(b+d)


def compare(panels,observed,failed):
    rows = {}
    n = len(panels)
    for key in ("permit","empty","drop"):
        net = service = 0
        for panel in panels:
            full = panel["methods"]["full"]["total"]
            selected = panel["methods"][key]
            a,b = selected["total"]
            net += full[0]-a+8*(full[1]-b)
            service += selected["cash"][7]-11*selected["cash"][3]
            check(selected["setup"]==[2,2],"old opening")
        check(net+18*n==service,"ledger")
        due = {mode:service-n*(bill(observed[mode])-bill(observed["plain"])) for mode in ("append","name")}
        threshold = str(F(due["name"],due["name"]+n*failed)) if due["name"]>0 else None
        rows[key] = dict(previous=net,service=service,net=due,cutoff=threshold)
    return rows


def timing(values):
    cols = list(zip(*values,strict=True))
    return dict(samples=len(values),sum=[sum(q) for q in cols],median=[median(q) for q in cols],
                largest=[max(q) for q in cols])


def run(order,clock_path):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data = json.loads((LIVE/"results.json").read_bytes())
    check(data["source"]==live_lock() and pair_lock()==json.loads((PAIR/"source.json").read_bytes()),"archives")
    times = dict(labels=CLOCK,reverse=int(order),units="ns")
    observed,cases,errors = {},{},{}
    with ThreadPoolExecutor(max_workers=1) as executor:
        executor.submit(int,0).result()
        for mode in (MODES if order=="0" else MODES[::-1]):
            durations,reads = [],[]
            details = {}
            for i in (range(256) if order=="0" else range(255,-1,-1)):
                balance = AMOUNTS[i%4]
                drop = bool(i>>2&1)
                report,elapsed,accesses = trial(executor,i,mode,balance,drop)
                durations.append(elapsed)
                reads.append(accesses)
                check(observed.setdefault(mode,report["wire"])==report["wire"],"fixed opening")
                slot = str(i%8)
                check(details.setdefault(slot,report["state"])==report["state"],"same outcome")
            cases[mode] = details
            times[mode] = dict(time=timing(durations),reads=timing(reads))
        for issue in ("different","missing"):
            failures = []
            for balance in AMOUNTS:
                event,elapsed,reads = trial(executor,256+balance,"name",balance,False,issue)
                failures.append((elapsed,reads))
                check(errors.setdefault(issue,event)==event and event["state"] is None,"no purchase")
            times[issue] = dict(time=timing([a for a,_ in failures]),reads=timing([b for _,b in failures]))
    check(cases["name"]==cases["append"],"same decision")
    check(observed["plain"]==observed["name"] and
          observed["append"]==[q+int(i%2==0) for i,q in enumerate(observed["plain"])],"wire comparison")
    check(errors["different"]["wire"]==errors["missing"]["wire"]==observed["plain"][:2]+[0,0],"sunk message")
    failed = bill(errors["different"]["wire"])
    out = dict(source=source,history=digest(data),wire=observed,states=cases,errors=errors,sunk=failed)
    for role in ("original","exchanged"):
        panels = data[role]["observed"]["panels"]
        out[role] = dict(old=compare(panels[:1],observed,failed),fresh=compare(panels[1:],observed,failed))
    Path(clock_path).write_text(json.dumps(times,sort_keys=True,separators=(",",":"))+"\n")
    return out


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
