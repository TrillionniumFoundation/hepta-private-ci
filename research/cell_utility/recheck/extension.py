"""Post-exposure inventory for two new public versions. Do not export trial content."""
import hashlib
import json
from pathlib import Path
import sys

from gradient_free.hidden_transfer import corpus
from prefix import root

HERE = Path(__file__).resolve().parent
NS = "hepta-slurp-exposure-v1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(repo):
    source = HERE.parent/"gradient_free/hidden_transfer"
    training = json.loads((source/"freeze.json").read_bytes())["identity"]
    record = json.loads((source/"results.json").read_bytes())
    expected = dict(train=training["raw_sha256"],test=record["test_sha256"])
    tags,assets,count = set(),{},{}
    for split in ("train","test"):
        data = corpus.read(repo,split)
        rows,skipped = corpus.parse(data)
        key = digest(data)
        if key!=expected[split] or skipped:
            raise ValueError("exposure mismatch")
        assets[split] = key
        count[split] = len(rows)
        tags.update(label for _,_,label in rows)
    return dict(profile=NS,previous=digest((HERE/"exposure.json").read_bytes()),assets=assets,
                rows=count,units=sorted(root([NS,"intent",label]) for label in tags))


if __name__=="__main__":
    print(json.dumps(build(Path(sys.argv[1])),sort_keys=True,indent=2))
