from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from neuro_joint.relay.direct_flight.simulator import check,encode,digest
from neuro_joint.relay.direct_flight.run import tick,elapsed
from .build import build
from .core import DENOM,REPEATS,verify,bench,summarize

HERE = Path(__file__).resolve().parent
CUBE = HERE.parent/"direct_flight_cooperate"
FILES = ("__init__.py","PLAN.md","PROOF.md","build.py","core.py","fold.hia","fold.c","run.py",
         "test_fold.py","../direct_flight_cooperate/source.json","../direct_flight_cooperate/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def games(data):
    for role in ("original","exchanged"):
        for i,panel in enumerate(data[role]["observed"]["panels"]):
            for key in ("gate","learn2"):
                records = panel["methods"][key]["records"]
                hit = [v[0].bit_count() for v in records]
                check(len(hit)==256 and not hit[0],"roster")
                yield (role,i,key,"hits"),hit
                for fee in (0,8,32):
                    yield (role,i,key,"fee"+str(fee)),[1000*n-r[1]-fee*r[2]
                                                        for n,r in zip(hit,records,strict=True)]


def run(order,clock):
    start = tick()
    source = lock()
    check(order in ("0","1") and json.loads((HERE/"source.json").read_bytes())==source,"source")
    data = json.loads((CUBE/"results.json").read_bytes())
    check(json.loads((CUBE/"source.json").read_bytes())==data["source"],"cube source")
    reverse = bool(int(order))
    inputs = list(games(data))
    check(len(inputs)==272,"all games")
    table,totals,clocks = {},{},{}
    with TemporaryDirectory() as tmp:
        _,calls,builds,compilation = build(Path(tmp))
        synthetic = verify(calls)
        for (role,i,method,label),scores in (reversed(inputs) if reverse else inputs):
            values = bench(calls,scores,reverse,clocks)
            name = "/".join((role,method,label))
            table[name+"/"+str(i)] = values
            if i:
                old = totals.setdefault(name,[0]*8)
                totals[name] = [a+b for a,b in zip(old,values,strict=True)]
    times = dict(order=int(order),unit="ns [wall,cpu] -> [sum,upper median,p95]",
                 compile=compilation,stages=["prepare","single","decode","loop"],
                 counters=summarize(clocks),total=elapsed(start))
    Path(clock).write_bytes(encode(times)+b"\n")
    return dict(source=source,prior=digest(data),build=builds,synthetic=synthetic,denominator=DENOM,
                games=len(table),repeats=REPEATS,records=digest(table),totals=totals)


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
