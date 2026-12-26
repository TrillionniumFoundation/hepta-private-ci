from fractions import Fraction as F
from hashlib import sha256
from pathlib import Path
import json,sys
from ..direct_flight.simulator import check,encode,digest
from ..direct_flight_inherit.run import HERE as BASIS,lock as prior_lock
from .codec import boundary
from .verify import certify,counterexample

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","run.py","verify.py","codec.py","test_codec.py",
         "../direct_flight_inherit/source.json","../direct_flight_inherit/results.json",
         "../direct_flight_inherit/run.py","../direct_flight_inherit/history.py",
         "../direct_flight/simulator.py")
HORIZONS = (1,2,4,8,16,32,64,128)
PAYLOAD = ("finite","unlimited","full","latch")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def apply(record,proof):
    base = F(record["gate_net"])
    check(record["setup"]==2*record["deployments"],"same simulated opening")
    net = {}
    for policy in PAYLOAD:
        mode = "latch" if policy=="latch" else "edit"
        row = record["strategies"][mode]
        cost = proof["charges"][policy]["opening"]
        net[policy] = {law:[str(base+F(v)-cost) for v in row[law]["net"]]
                       for law in ("iid","persistent","mixed")}
    return net


def run(order):
    source = lock()
    check(order in ("0","1") and source==json.loads((HERE/"source.json").read_bytes()),"lock")
    data = json.loads((BASIS/"results.json").read_bytes())
    check(data["source"]==prior_lock(),"prior history")
    horizons = HORIZONS if order=="0" else HORIZONS[::-1]
    proof = {str(h):certify(h) for h in horizons}
    charges = {k:apply(record,proof[str(record["deployments"])]) for k,record in data["tables"].items()}
    return dict(source=source,prior=digest(data),order=data["order"],proof=proof,charges=charges,
                boundary={k:boundary(k) for k in PAYLOAD},counterexample=counterexample())


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
