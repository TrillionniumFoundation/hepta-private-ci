from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_branch.run import HERE as BASE
from ..direct_moments.replay import delta,tick
from ..direct_telecom.freeze import read
from ..direct_telecom.targets import archive
from ..model import check
from .build import HERE,build
from .states import checks
from .study import DRAWS,SEED,panel

FILES = ("PLAN.md","EXPOSURE.md","PROOF.md","build.py","count.hia","count.c","states.py","wire.py",
         "study.py","run.py","test_quad.py","../direct_branch/source.json","../direct_branch/results.json",
         "../direct_branch/count.py","../direct_branch/study.py","../direct_few/study.py",
         "../direct_affine/study.py","../direct_telecom/targets.py","../direct_telecom/results.json",
         "../teacher_transfer/streams.py","../../../transfer_domain/freeze.py")


def lock(folder):
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in FILES}
    kernels,program,images,times = build(folder)
    tests,times["tests"] = checks(kernels,program)
    return dict(code=code,images=images,tests=tests),kernels,times


def run(repo,folder):
    start = tick()
    folder = Path(folder)
    folder.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=folder) as tmp:
        proof,kernels,times = lock(Path(tmp))
        check(proof==json.loads((HERE/"source.json").read_bytes()),"source")
        prior = json.loads((BASE/"results.json").read_bytes())
        check(prior["source"]==json.loads((BASE/"source.json").read_bytes()),"branch version")
        ready = tick()
        records,meta = archive(repo)
        check(meta==read("results.json")["metadata"],"matched archive")
        projected = tick()
        outcomes,timing = {},{}
        for j,(key,v) in enumerate(prior["panels"].items()):
            teacher,order,n = key.split("_")
            outcomes[key],timing[key] = panel(records[teacher],order=="last",int(n),j,kernels,v)
    clock = dict(total=delta(start,tick()),build=times,projection=delta(ready,projected),panels=timing)
    (folder/"timing.json").write_text(json.dumps(clock,sort_keys=True,separators=(",",":")))
    success = all(t["interval"][1]<0 for p in outcomes.values() for t in p["compared"].values())
    return dict(source=proof,panels=outcomes,draws=DRAWS,seed=SEED,success=success)


if __name__=="__main__":
    if len(sys.argv)==1:
        with TemporaryDirectory() as tmp:
            print(json.dumps(lock(Path(tmp))[0],sort_keys=True,indent=1))
    else:
        print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
