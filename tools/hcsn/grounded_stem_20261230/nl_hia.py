"""Recheck private activity totals against selectors and truth masks via HIA."""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from br_hia import verify as replay, payload, writes
from sv_hia import need

METHODS = ["prior","lex","direct","zero","count","noColor","noGeometry","noExist","noExclude","noSide","noExtreme","true","false"]


def verify(path, expected, weights=None, parent=None):
    raw = Path(path).read_bytes()
    need(sha256(raw).hexdigest() == expected, "prediction pin")
    obj = json.loads(raw)
    need(obj["methods"] == METHODS and obj["items"], "methods")
    proof = replay(weights=weights, parent=parent)
    usage = [0]*20
    non_invariant = 0
    for row in obj["items"]:
        u, out = row["u"], row["out"]
        need(len(u) == 20 and all(type(v) is int and v >= 0 for v in u), "counts")
        need(len(out) == len(METHODS) and out[0] == out[2], "reference")
        for role, (_, mask) in enumerate(proof["roles"]):
            count = sum(u[role*4+j]*((mask >> j) & 1) for j in range(4))
            need(count == u[16+role], "truth count")
        usage = [a+b for a, b in zip(usage, u)]
        non_invariant += int(not row["invariant"])
    proof.update(n=len(obj["items"]), usage=usage, non_invariant=non_invariant)
    return proof


if __name__ == "__main__":
    print(json.dumps(verify(sys.argv[1], sys.argv[2]), sort_keys=True))
