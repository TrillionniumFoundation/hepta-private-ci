from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_bitstar.lock import HERE as STAR,identities
from ..direct_pin.lock import HERE as PIN
from ..direct_single.lock import HERE as SINGLE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args,smoke=False):
    source,training,reference,baseline,_,_,_ = prior(*args)
    check(source==identities(SINGLE),"single-pass source")
    earlier = json.loads((PIN/"results.json").read_text())
    check(earlier["source"]==identities(PIN),"hold protocol")
    star = identities(STAR)
    folder = args[-1]
    records = [(k,str(folder/(k+"_1.so")),v) for k,v in star["projection"].items()]
    counts = [(k,str(folder/("moments-"+k+".so")),star["codec"][k]["image"]) for k in ("hia","c")]
    lexical = [(k,str(folder/("single-"+k+".so")),source["images"][k]["image"]) for k in ("hia","c")]
    for k,path,digest in records+counts+lexical:
        check(sha256(Path(path).read_bytes()).hexdigest()==digest,"binary "+k)
    names = ("PLAN.md","PROOF.md","protocol.py","worker.py","client.py","reference.py",
             "run.py","lock.py","smoke.py","test_hold.py","../direct_bitstar/source.json",
             "../direct_single/lock.py","../direct_single/source.json","../direct_pin/source.json",
             "../direct_pin/results.json","../direct_pin/lock.py")
    code = {} if smoke else {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code),training,reference,baseline,earlier["panels"],((records,counts),lexical)


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
