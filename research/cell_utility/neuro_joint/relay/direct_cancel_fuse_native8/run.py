from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns as now
import json,sys
from prefix import encoded
from ..direct_repeated.study import check
from ..direct_cancel_read.tools import open_fixture
from ..direct_cancel_read.run import lock as read_lock
from ..direct_cancel_shift8.run import lock as shift_lock
from ..direct_cancel_quota8.run import lock as quota_lock
from ..direct_cancel_prior_clock8.run import lock as prior_lock
from tempfile import TemporaryDirectory
from ..direct_cancel_hedge8.run import lock as hedge_lock
from ..direct_cancel_hedge8.replay import select,census
from ..direct_cancel_wealth_native18.bench import compile_loop
from .kernels import build
from .bench import capture,exhaustive,trial,ARMS,ROUNDS,PASSES


HERE = Path(__file__).resolve().parent
FILES = ("__init__.py","PLAN.md","PROOF.md","generate.py","kernels.py","request.c","bench.py",
         "run.py","test_native8.py","../direct_cancel_delta/request.hepta",
         "../direct_cancel_wealth_native18/loop.c","../direct_cancel_wealth_native18/bench.py",
         "../direct_cancel_wealth_native18/native.py","../direct_cancel_inside/rebuild.py",
         "../direct_cancel_hedge8/selection.json","../direct_cancel_hedge8/run.py",
         "../direct_cancel_hedge8/replay.py","../direct_cancel_hedge8/blend.py","../../../prefix.py")


def lock():
    return {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}


def run(stage,archive,direction):
    source = lock()
    check(source==json.loads((HERE/"source.json").read_bytes()),"source")
    check(stage in ("audit","timing") and direction in ("0","1"),"stage")
    def read(name):
        return json.loads((HERE.parent/("direct_cancel_"+name)).read_bytes())
    earlier = read("shift8/fit.json")
    previous = read("quota8/selection.json")
    plan = read("prior_clock8/selection.json")
    check(plan["source"]==prior_lock(),"boundaries")
    check(previous["source"]==quota_lock(),"purchases")
    check(earlier["source"]==shift_lock(),"order")
    check(read_lock()==read("read/source.json"),"fixture")
    hedge = read("hedge8/selection.json")
    check(hedge["source"]==hedge_lock(),"shrinkage")
    with TemporaryDirectory() as folder:
        p = Path(folder)
        fns,buildinfo,setup = build(p)
        lib,driver,more = compile_loop(p)
        t = now()
        domain = exhaustive(lib,fns)
        proof_ns = now()-t
        t = now()
        fx = open_fixture(archive)
        streams = census(fx,direction=="1",earlier["fit"])
        heads,tapes,_ = select(fx,streams,previous["receipts"],plan["choice"])
        check(heads==hedge["commitments"],"forecasts")
        replay_ns = now()-t
        t = now()
        raw,summary = capture(streams,plan["choice"],tapes)
        prepare_ns = now()-t
        commitment,measure = trial(lib,fns,raw,stage=="timing")
        check(commitment==summary["stream"],"ABI")
    result = dict(source=source,build=buildinfo,driver=driver,exhaustive=domain,
                  capture=summary,arms=ARMS,rounds=ROUNDS,passes=PASSES)
    if stage=="timing":
        check((HERE/"results.json").read_bytes()==encoded(result)+b"\n","receipt")
        return dict(stages=dict(**setup,**more,domain=proof_ns,replay=replay_ns,capture=prepare_ns),
                    calls=measure)
    return result


if __name__=="__main__":
    print(encoded(lock() if len(sys.argv)==1 else run(*sys.argv[1:])).decode())
