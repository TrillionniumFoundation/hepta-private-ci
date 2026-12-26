"""Select a fixed relation-capped CounterFact set independently of any write scores."""

import json
import sys
import random
import hashlib
from collections import Counter
from pathlib import Path

import torch
from vocab_model import Backbone
from vocab_experiment import DIGESTS

SHA = "d017056125178a13728594e66a801357a8db9ed7973a7425554bb4271de9fc6f"
SEED = 82113


def load(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA:
        raise ValueError("CounterFact digest mismatch")
    records = json.loads(path.read_text())
    assert len(records) == 21919
    return {r["case_id"]: r for r in records}


def parts(r):
    data = r["requested_rewrite"]
    return (
        data["prompt"].format(data["subject"]),
        data["subject"],
        data["relation_id"],
        " " + data["target_new"]["str"],
        " " + data["target_true"]["str"],
        r["paraphrase_prompts"],
        r["neighborhood_prompts"],
    )


def select(model, source):
    ids = list(source)
    random.Random(SEED).shuffle(ids)
    relations = Counter()
    seen = set()
    reasons = Counter()
    keep = []
    for j, idx in enumerate(ids):
        p, subject, relation, new, old, para, near = parts(source[idx])
        y = model.encode(new)
        t = model.encode(old)
        if len(y) != 1 or len(t) != 1 or y == t:
            reasons["tokens"] += 1
            continue
        if subject in seen or relations[relation] >= 8:
            reasons["cap"] += 1
            continue
        if not all(1 <= len(model.encode(s)) <= 96 for s in [p, *para, *near]):
            reasons["length"] += 1
            continue
        top = int(model.run([p])[2][0].argmax())
        if top == y[0]:
            reasons["already"] += 1
            continue
        seen.add(subject)
        relations[relation] += 1
        keep.append(dict(id=idx, relation=relation, target=y[0], old=t[0], top=top))
        if len(keep) == 64:
            break
    if len(keep) != 64 or sum(reasons.values()) + 64 != j + 1:
        raise RuntimeError("sample")
    return dict(
        sha=SHA,
        model=DIGESTS,
        seed=SEED,
        examined=j + 1,
        rejected=reasons,
        counts=relations,
        old_known=sum(r["old"] == r["top"] for r in keep),
        items=keep,
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    result = select(Backbone(sys.argv[1]), load(Path(sys.argv[2])))
    Path(sys.argv[3]).write_text(json.dumps(result, allow_nan=False, indent=1) + "\n")
    print({k: v for k, v in result.items() if k not in ["items", "model"]})
