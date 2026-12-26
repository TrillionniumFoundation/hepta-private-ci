import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_moments.replay import delta,tick
from ..direct_stream.reference import panels
from ..model import check
from .lock import HERE,bind
from .replay import METHODS,STAGES,panel


def run(archive,*args):
    start = tick()
    folder = Path(args[-1])
    folder.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory(dir=folder) as tmp:
        source,prior,old = bind(*args[:-1],Path(tmp))
        check(source==json.loads((HERE/"source.json").read_text()),"binding")
        bound = tick()
        cases = dict(panels(archive,prior))
        projected = tick()
        check(cases.keys()==old.keys() and len(cases)==12,"panels")
        results,timing = {},{}
        for key,waves in cases.items():
            results[key],timing[key] = panel(waves,old[key])
    clock = dict(total=delta(start,tick()),binding=delta(start,bound),projection=delta(bound,projected),
                 panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    return dict(source=source,panels=results,stages=STAGES,methods=METHODS)


if __name__=="__main__":
    print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
