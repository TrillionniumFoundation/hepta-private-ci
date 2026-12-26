from hashlib import sha256
from pathlib import Path
import json
import sys
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_withdraw.run import HERE as PREVIOUS,lock as previous_lock
from .workers import launch
from .codec import MODES


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","codec.py","workers.py","test_open.py","run.py",
         "../direct_flight_withdraw/results.json","../direct_flight_withdraw/source.json",
         "../direct_flight_mesh/workers.py","../direct_flight_ipc/channel.py",
         "../direct_flight_socket/protocol.py","../direct_flight_graph/wire.py",
         "../direct_flight_stream/wire.py","../direct_flight_phase/stream.py",
         "../direct_flight_delta/codec.py","../direct_flight_hintcode/codec.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def contrast(before,after):
    check(before[17]==0 and after[17]==14,"earlier fees")
    out = [after[6]-before[6],after[8]-before[8],after[9]-before[9]]
    for j,c in enumerate((0,8,32),19):
        quiet = before[18]-c*before[16]
        explicit = after[18]-c*after[16]
        check(quiet==before[j] and explicit==after[j]+14*(c+1),"matched charge")
        out.extend([quiet,after[j],explicit])
    return out


def economics(cases):
    return {key:[[contrast(a,b) for a,b in zip(panel[key]["silent"],panel[key]["declared"],strict=True)]
                 for panel in cases] for key in ("rolling2","learn2")}


def run(order,clock):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"source")
    start = tick()
    previous = json.loads((PREVIOUS/"results.json").read_bytes())
    check(previous["source"]==previous_lock(),"withdrawal")
    timings = dict(order=int(order),units="ns")
    records = {}
    for mode in (reversed(MODES) if int(order) else MODES):
        records[mode],timings[mode] = launch(mode,256,bool(int(order)))
    check(len({r["receipt"] for r in records.values()})==1,"same opening and support")
    results = dict(source=source,previous=digest(previous),sessions=records)
    for role in ("original","exchanged"):
        results[role] = economics(previous[role]["observed"]["panels"])
    timings["total"] = elapsed(start)
    Path(clock).write_bytes(encode(timings)+b"\n")
    return results


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
