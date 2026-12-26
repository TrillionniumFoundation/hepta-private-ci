"""The two-device commitment covers routing, source support, Q24 fits and every development cut."""
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def encode(c):
    return json.dumps(c, separators=(",",":")).encode()


def verify(model, ref, evidence):
    for key in ("actions","columns","development","train"):
        if model[key]!=ref[key]:
            raise ValueError("profile")
    nodes = sorted((int(i),n) for i,n in model["nodes"].items())
    rows = [[i,n["bit"],n["weight"],n["stats"],n["key"]] for i,n in nodes]
    if len(nodes)!=ref["count"] or sha256(json.dumps(rows).encode()).hexdigest()!=ref["signature"]:
        raise ValueError("tree")
    pruning = model["pruning"]
    for key in ("plans","safe","picked"):
        if pruning[key]!=ref[key]:
            raise ValueError(key)
    if pruning["budget"]!=ref["budgets"]:
        raise ValueError("budgets")
    numerical = sorted([int(i),v] for i,v in pruning["readouts"].items())
    if sha256(encode(numerical)).hexdigest()!=ref["numerical"]:
        raise ValueError("numerical")
    if sha256(encode(evidence)).hexdigest()!=ref["all_choices"]:
        raise ValueError("choices")


if __name__=="__main__":
    from split_lock import lock
    original = lock()
    fixed = json.loads((HERE/"split_device.json").read_bytes())
    for name,target in fixed["policy"].items():
        model = original[name]
        verify(model,target,[v for p in model["pruning"]["pages"] for v in json.loads((HERE/p).read_bytes())])
