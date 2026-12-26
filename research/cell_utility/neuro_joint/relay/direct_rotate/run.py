import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from ..direct_stream.reference import panels
from ..model import check
from .schedule import RULES
from .replay import FIELDS,panel
from .lock import HERE,bind


def run(archive,*args):
    start = perf_counter_ns()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old,baseline = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = perf_counter_ns()
        cases = dict(panels(archive,prior))
        projected = perf_counter_ns()
        check(cases.keys()==old["panels"].keys() and len(cases)==12,"cases")
        results,timing = {},{}
        for key,waves in cases.items():
            active = [r["methods"]["mixed"] for r in baseline["panels"][key]]
            results[key],timing[key] = panel(waves,old["panels"][key]["natural"],active)
    clock = dict(total=perf_counter_ns()-start,binding=bound-start,projection=projected-bound,panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=results,rules=RULES,fields=FIELDS)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
