from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_bids.bids import PRIMARY
from ..direct_bids.lock import HERE as LEDGER
from ..direct_process.lock import HERE as BASE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,old,records = prior(*args)
    check(source==json.loads((BASE/"source.json").read_text()),"process source")
    bids = json.loads((LEDGER/"results.json").read_text())
    check(bids["source"]==json.loads((LEDGER/"source.json").read_text()),"budget source")
    for name,h in bids["source"]["code"].items():
        check(sha256((LEDGER/name).read_bytes()).hexdigest()==h,"bid record")
    check(all(r["take"] for p in bids["panels"].values() for t in p[PRIMARY] for r in t["ledger"]),
          "archive must admit every wave")
    names = ("PLAN.md","stream.py","reference.py","worker.py","client.py","lock.py","run.py",
             "test_quoted.py","../direct_process/test_process.py","../direct_bids/test_bids.py","../direct_process/lock.py","../direct_process/source.json",
             "../direct_bids/results.json","../direct_bids/source.json")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    return dict(code=code,images=source["images"]),training,old,bids,records


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
