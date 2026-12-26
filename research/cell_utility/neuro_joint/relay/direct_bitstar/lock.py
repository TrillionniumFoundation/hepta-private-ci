from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_bitpack.lock import HERE as BASE,bind as prior
from ..direct_process.lock import HERE as PROCESS
from ..direct_schur.lock import HERE as OLD
from ..model import check


HERE = Path(__file__).resolve().parent


def identities(root):
    source = json.loads((root/"source.json").read_text())
    for name,wanted in source["code"].items():
        check(sha256((root/name).read_bytes()).hexdigest()==wanted,"prior source "+name)
    return source


def bind(*args):
    source,training,_,_,_ = prior(*args)
    previous = json.loads((BASE/"results.json").read_text())
    old = json.loads((OLD/"results.json").read_text())
    check(source==previous["source"]==identities(BASE),"codec baseline")
    check(old["source"]==identities(OLD),"old guard")
    projections = identities(PROCESS)["images"]
    records = [(k,str(args[-1]/(k+"_1.so")),v) for k,v in projections.items()]
    images = [(k,str(args[-1]/("moments-"+k+".so")),source["images"][k]["image"])
              for k in ("hia","c")]
    for k,path,h in records+images:
        check(sha256(Path(path).read_bytes()).hexdigest()==h,"image "+k)
    names = ("PLAN.md","PROOF.md","client.py","protocol.py","reference.py","worker.py",
             "lock.py","run.py","smoke.py","test_star.py","../direct_bitpack/lock.py","../direct_bitpack/source.json",
             "../direct_bitpack/results.json","../direct_schur/source.json","../direct_schur/results.json",
             "../direct_process/source.json","../direct_process/lock.py","../direct_rotate/schedule.py",
             "../direct_bids/bids.py","../direct_bids/replay.py","../direct_projection/rectangles.py")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return (dict(code=code,projection=projections,codec=source["images"]),training,
            old["panels"],previous["panels"],(records,images))


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
