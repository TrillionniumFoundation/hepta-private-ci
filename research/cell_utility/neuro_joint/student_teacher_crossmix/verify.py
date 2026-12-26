"""Independently reconstruct slot assignments from the original three single-teacher sets."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from . import train as t
from ..student_teacher_crosscell import verify as reference

u,check=t.u,t.check


def run(repo):
    tick=u.now()
    source=(t.HERE/"models.json").read_bytes()
    cube=json.loads(source)
    check(cube["files"]==t.files() and sorted(cube["models"])==list(t.TAGS))
    tasks=u.s.t.s.t
    cases,_=tasks.slices(tasks.material(repo))
    sources=[cases["paired_"+str(2**j)+"_0"] for j in range(3)]
    columns=[[*sample["retail"],*sample["air"]] for sample in sources]
    check(all(len(col)==72 for col in columns))
    check(all(len({(episode.owner,len(episode.steps)) for episode in row})==1
              for row in zip(*columns,strict=True)))
    core=json.loads((u.HERE/"models.json").read_bytes())
    labels=["retail"]*66+["air"]*6
    cache={}
    results={}
    times=dict(prepare=u.elapsed(tick))
    for idx in range(27):
        current=u.now()
        badges=[idx//9,(idx//3)%3,idx%3]
        name="".join(map(str,badges))
        batch=[columns[badges[i%3]][i] for i in range(72)]
        check(all(ep.source==badges[i%3] for i,ep in enumerate(batch)))
        model=cube["models"][name]
        results[name]=reference.inspect(batch,labels,model,cache)
        check(model["bytes"][0]>0 and all(v>0 for v in model["bytes"]))
        if name in cube["anchors"].values():
            anchor=next(key for key,val in cube["anchors"].items() if val==name)
            check(core["models"][anchor]==model)
        times[name]=u.elapsed(current)
    times["total"]=u.elapsed(tick)
    return dict(models=sha256(source).hexdigest(),verified=results,
                unique_exact_systems=len(cache)),times


if __name__=="__main__":
    check(len(sys.argv)==3)
    u.m.p.emit(*run(Path(sys.argv[2])),Path(sys.argv[1]))
