"""No transfer folder argument and no references to prior scores."""
from hashlib import sha256
import json
from pathlib import Path
import resource
import sys

from threadpoolctl import threadpool_limits

from ..order_windows import order,withdraw
from ..native_edit import engine as en
from . import candidate as c

HERE=Path(__file__).parent
CASES=("hash0","retail_first")
FILES=("PLAN.md","candidate.py","freeze.py","../order_windows/order.py","../order_windows/withdraw.py",
       "../amplitude/signals.py","../adaptive/compare.py","../../prefix.py","../../inputs.json")


def paths(roster):
    return [roster[:81],*[v[0] for v in withdraw.drop_rosters(roster)]]


def stage(groups,home,live):
    begin=en.mark()
    data=c.data(groups,home,live)
    result=c.train(data,live)
    elapsed=en.duration(begin)
    return dict(result,timing=elapsed,steps=len(data.y),tasks=len(live),
                airline=sum(k in home for k in live),retail=sum(k not in home for k in live))


def discover(archive):
    begin=en.mark()
    groups,home=order.corpus(archive)
    listings=order.orders(groups,home)
    cases={}
    for name in CASES:
        print("training",name,file=sys.stderr,flush=True)
        cases[name]=[stage(groups,home,live) for live in paths(listings[name])]
    return dict(discovery=cases,elapsed=en.duration(begin),
                max_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sources={f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES})


if __name__=="__main__":
    with threadpool_limits(limits=1):
        print(json.dumps(discover(Path(sys.argv[1])),sort_keys=True,allow_nan=False,separators=(",",":")))
