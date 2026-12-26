from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..direct_word.lock import HERE as SOURCE,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,center,models,old,calls,clocks = prior(*args)
    check(source==json.loads((SOURCE/"source.json").read_text()),"prior")
    names = ("PLAN.md","training.py","worker.py","oracle.py","client.py","lock.py","run.py",
             "wire.py","test_socket.py","../direct_live/client.py","../direct_live/protocol.py",
             "../transport/frames.py","../transport/client.py","../direct_word/source.json",
             "../direct_word/results.json")
    code = {k:sha256((HERE/k).read_bytes()).hexdigest() for k in names}
    identities = dict(inline=source["v9"]["inline"]["image"]["image"],
                      c=source["prior"]["prior"]["installed"]["images"]["c"]["image"])
    records = [(k,str(args[-1]/(k+"_1.so")),v) for k,v in identities.items()]
    return dict(code=code,images=identities),training,models,old,records,clocks


if __name__=="__main__":
    with TemporaryDirectory() as tmp:
        print(json.dumps(bind(*sys.argv[1:],Path(tmp))[0],sort_keys=True,indent=1))
