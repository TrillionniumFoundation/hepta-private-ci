from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from ..direct_flight.simulator import check,digest,encode
from ..direct_flight_prior.run import HERE as PRIOR,lock as old_lock
from ..direct_flight_prior.stream import replay,lock as stream_lock
from .build import build
from ..direct_flight_update.kernel import machine
from ..direct_flight_update.build import build as dense_build
from ..direct_flight_update.run import HERE as DENSE,lock as dense_lock
from .kernel import REPEATS,verify,sweep
from .replay import exercise

HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","replay.py","kernel.py","daily.hia","daily.c",
         "build.py","run.py","test_native.py","../direct_flight_prior/source.json",
         "../direct_flight_prior/results.json","../direct_flight_prior/stream.json",
         "../direct_flight_update/source.json","../direct_flight_update/results.json")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(repo,order,clock_path):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"program")
    old = json.loads((PRIOR/"results.json").read_bytes())
    sealed = json.loads((PRIOR/"stream.json").read_bytes())
    check(old["source"]==old_lock() and sealed["source"]==stream_lock()
          and digest(sealed)==old["previous"],"original stream")
    dense = json.loads((DENSE/"results.json").read_bytes())
    check(dense["source"]==dense_lock() and dense["previous"]==digest(old),"dense reference")
    output = dict(source=source,previous=digest(old),dense=digest(dense),repeated=REPEATS,
                  artifacts={},instructions={})
    calls,compilation = {},{}
    for key,compile_program in (("active",build),("dense",dense_build)):
        with TemporaryDirectory() as tmp:
            _,calls[key],output["artifacts"][key],compilation[key] = compile_program(Path(tmp))
            output["instructions"][key] = machine(Path(tmp))
    output["checks"] = verify(calls["active"])
    synthetic = sweep(calls,bool(int(order)))

    def step(name,i,days,requests,outcomes,reverse,clocks):
        row = exercise(calls,i,days,requests,outcomes,old[name][i],reverse,clocks)
        check(row==dense[name][i],"all old forecasting receipts")
        output.setdefault(name,[]).append(row)

    seen = replay(repo,order,clock_path,step,sealed)
    check(seen==sealed,"same input stream")
    clock = json.loads(Path(clock_path).read_bytes())
    clock["build"] = compilation
    clock["density"] = synthetic
    Path(clock_path).write_bytes(encode(clock)+b"\n")
    return output


if __name__=="__main__":
    print(encode(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
