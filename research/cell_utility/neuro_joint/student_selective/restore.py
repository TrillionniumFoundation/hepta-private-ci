"""Re-evaluate with the original native build and compare every non-timing output."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from threadpoolctl import threadpool_limits

from . import live,train,readout as r


def receipt(actual,expected,binary):
    r.check(actual["backend"]=="rust_checked" and expected["backend"]=="reference")
    fields=sorted(set(actual)-{"clock","elapsed","backend"})
    r.check(actual.keys()==expected.keys() and all(actual[key]==expected[key] for key in fields))
    original=json.loads((train.prior.HERE/"lock.json").read_bytes())["rust"]
    r.check(sha256(binary.read_bytes()).hexdigest()==original)
    return dict(equal=True,fields=fields,backend=actual["backend"],binary=original,
                sources={name:sha256((train.HERE/name).read_bytes()).hexdigest()
                         for name in ("restore.py","results.json","lock.json","live.py","score.py")})


if __name__=="__main__":
    repo,binary=map(Path,sys.argv[1:])
    with threadpool_limits(limits=1):
        observed=live.run(repo,binary)
        prior=json.loads((train.HERE/"results.json").read_bytes())
        print(json.dumps(receipt(observed,prior,binary),sort_keys=True,indent=2))
