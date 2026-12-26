from hashlib import sha256
import json
from pathlib import Path
import sys

from ..direct_span.lock import HERE as PREVIOUS,bind as prior
from ..model import check


HERE = Path(__file__).resolve().parent


def bind(*args):
    source,training,center,costs,models = prior(*args)
    check(source==json.loads((PREVIOUS/"source.json").read_text()),"source")
    frozen = json.loads((HERE/"../direct_line/frozen.json").read_text())
    files = ("PLAN.md","metric.py","search.py","lock.py","fit.py","scoring.py",
             "test_roots.py","../direct_span/lock.py","../direct_span/results.json",
             "../direct_line/frozen.json","../direct_line/results.json")
    code = {n:sha256((HERE/n).read_bytes()).hexdigest() for n in files}
    return dict(code=code,anchor=frozen["stamp"]),training,center,costs,models,frozen["panels"]


if __name__=="__main__":
    print(json.dumps(bind(*sys.argv[1:])[0],sort_keys=True,indent=1))
