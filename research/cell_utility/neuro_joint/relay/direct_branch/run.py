from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_affine.run import HERE as PREVIOUS,lock as old_lock
from ..direct_moments.replay import delta,tick
from ..direct_telecom.freeze import freeze,read
from ..direct_telecom.targets import archive
from ..model import check
from .build import HERE,build
from .count import checks
from .study import DRAWS,SEED,panel


FILES = ("PLAN.md","PROOF.md","count.c","count.hia","build.py","count.py","study.py","run.py","test_count.py",
         "../direct_affine/run.py","../direct_affine/source.json","../direct_affine/results.json",
         "../direct_affine/study.py","../direct_affine/guard.py","../direct_few/study.py",
         "../direct_few/wire.py","../direct_telecom/frozen.json","../direct_telecom/targets.py",
         "../direct_telecom/freeze.py","../teacher_transfer/streams.py","../../../transfer_domain/freeze.py")


def lock(folder):
    code = {f:sha256((HERE/f).read_bytes()).hexdigest() for f in FILES}
    kernels,program,images,clocks = build(folder)
    result,clocks["tests"] = checks(kernels,program)
    return dict(code=code,images=images,tests=result),kernels,clocks


def run(repo,source,*args):
    start = tick()
    dest = Path(args[-1])
    dest.mkdir(parents=True,exist_ok=True)
    with TemporaryDirectory(dir=dest) as tmp:
        proof,kernels,clocks = lock(Path(tmp))
        check(proof==json.loads((HERE/"source.json").read_bytes()),"kernel")
        old = json.loads((PREVIOUS/"results.json").read_bytes())
        check(old_lock()==old["source"],"source")
        ready = tick()
        model_version,models,_ = freeze(source,*args[:-1])
        check(model_version==read("frozen.json"),"prior calibrations")
        bound = tick()
        inputs,meta = archive(repo)
        check(meta==read("results.json")["metadata"],"archive")
        projected = tick()
        outcomes,times = {},{}
        for j,(key,base) in enumerate(old["panels"].items()):
            name,side,n = key.split("_")
            outcomes[key],times[key] = panel(inputs[name],side=="last",int(n),j,models,base,kernels)
    gates = all(z["interval"][1]<0 for c in outcomes.values() for z in c["compared"].values())
    timing = dict(total=delta(start,tick()),build=clocks,rebuild=delta(ready,bound),
                  projection=delta(bound,projected),panels=times)
    (dest/"timing.json").write_text(json.dumps(timing,sort_keys=True,separators=(",",":")))
    return dict(source=proof,seed=SEED,draws=DRAWS,success=gates,panels=outcomes)


if __name__=="__main__":
    if len(sys.argv)==1:
        with TemporaryDirectory() as temp:
            print(json.dumps(lock(Path(temp))[0],sort_keys=True,indent=1))
    else:
        print(json.dumps(run(*sys.argv[1:]),sort_keys=True,separators=(",",":"),allow_nan=False))
