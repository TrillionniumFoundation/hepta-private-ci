"""Freeze a third, disjoint subject panel without querying the backbone."""

import json
import random
from pathlib import Path
from collections import Counter
import sys
from tokenizers import Tokenizer
from external_select import load, parts, SHA
from vocab_model import DIGESTS
from external_suite import array_hash


def select(data, folder):
    path = folder / "tokenizer.json"
    assert array_hash(path) == DIGESTS["tokenizer.json"]
    tok = Tokenizer.from_file(str(path))

    def encode(t):
        return tok.encode(t, add_special_tokens=False).ids

    a = json.loads(Path("external_ids.json").read_text())["items"]
    b = json.loads(Path("known_cases.json").read_text())
    previous = a + b["known"] + b["fresh"]
    used = {parts(data[r["id"]])[1] for r in previous}
    assert len(used) == 149
    order = list(data)
    random.Random(871291).shuffle(order)
    rows = []
    rels = Counter()
    for idx in order:
        p, subject, rel, y, t, para, near = parts(data[idx])
        if subject in used or rels[rel] >= 8:
            continue
        new, old = encode(y), encode(t)
        if len(new) != 1 or len(old) != 1 or new == old:
            continue
        if not all(1 <= len(encode(s)) <= 96 for s in [p, *para, *near]):
            continue
        used.add(subject)
        rels[rel] += 1
        rows.append(dict(id=idx, target=new[0], old=old[0], relation=rel))
        if len(rows) == 96:
            break
    assert len(rows) == 96
    return dict(
        data=SHA,
        tokenizer=DIGESTS["tokenizer.json"],
        seed=871291,
        prior=len(previous),
        counts=rels,
        items=rows,
    )


if __name__ == "__main__":
    data = load(Path(sys.argv[1]))
    print(json.dumps(select(data, Path(sys.argv[2])), indent=1))
