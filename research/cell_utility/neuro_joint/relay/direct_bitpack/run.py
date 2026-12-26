import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_stream.reference import panels
from ..model import check
from .codec import METHODS
from ..direct_moments.replay import CLOCKS,KINDS,REPEATS,STAGES,delta,tick
from .replay import panel
from .lock import HERE,bind


def run(archive,*args):
    start = tick()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old,kernels,build = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = tick()
        cases = dict(panels(archive,prior))
        projected = tick()
        check(cases.keys()==old["panels"].keys() and len(cases)==12,"panels")
        results,timing = {},{}
        for key,waves in cases.items():
            results[key],timing[key] = panel(waves,kernels,old["panels"][key])
    clock = dict(total=delta(start,tick()),binding=delta(start,bound),projection=delta(bound,projected),
                 stages=STAGES,clocks=CLOCKS,repeats=REPEATS,panels=timing,build=build)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=results,methods=METHODS,kinds=KINDS)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
