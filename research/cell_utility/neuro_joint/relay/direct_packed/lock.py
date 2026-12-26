from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_native.lock import HERE as SOURCE,bind as prior
from ..model import check
from .checks import validate


HERE = Path(__file__).resolve().parent


def bind(relay,reduction,compact,teacher,stack,direct,pcg,line,folder):
    source,training,center,models,old,calls,times = prior(
        relay,reduction,compact,teacher,stack,direct,pcg,line,folder)
    check(source==json.loads((SOURCE/"source.json").read_text()),"previous source")
    names = ("PLAN.md","adapter.py","bench.py","run.py","checks.py","lock.py","test_adapter.py",
             "../direct_native/source.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in names}
    start = perf_counter_ns()
    probes = {k:validate(call) for k,call in calls.items()}
    check(probes["hia"]==probes["c"],"two natives")
    times["adapter_checks"] = perf_counter_ns()-start
    return dict(code=code,prior=source,probes=probes),training,center,models,old,calls,times


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
