from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from ..direct_flight.run import tick,elapsed
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_half import run as half
from ..direct_flight_hint import run as hint
from .attach import FIELDS,instrument,verify

HERE = Path(__file__).resolve().parent
FILES = ("PLAN.md","PROOF.md","__init__.py","codec.py","attach.py","test_codec.py","run.py",
         "../direct_flight_hint/source.json","../direct_flight_hint/results.json",
         "../direct_flight_half/source.json","../direct_flight_half/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo,order,clock_path):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    t = tick()
    times = {"order":int(order),"units":"ns [wall,cpu]"}
    data = dict(source=source,fields=list(FIELDS))
    with TemporaryDirectory() as work,instrument() as results:
        for tag,program in (("hint",hint),("half",half)):
            path = Path(work)/tag
            old = program.run(repo,order,path)
            check(encode(old)+b"\n"==(program.HERE/"results.json").read_bytes(),"exact replay")
            times[tag] = json.loads(path.read_bytes())["total"]
            data[tag] = digest(old)
            for key,all_rows in results.items():
                if (key=="one")!=(tag=="half"):
                    continue
                at = 0
                for name in ("original","exchanged"):
                    rows = old[name]["observed"]
                    group = data.setdefault(name,{}).setdefault(key,[])
                    for prior in rows["panels"]:
                        item = all_rows[at]
                        verify(item,prior["methods"][key],rows["fields"])
                        group.append(item)
                        at += 1
                check(len(all_rows)==at==34,"all placements")
    times["total"] = elapsed(t)
    Path(clock_path).write_bytes(encode(times)+b"\n")
    return data


if __name__ == "__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
