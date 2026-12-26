"""Use only the fixed counterfactual rows, a public tokenizer and input token arrays."""

import json
import hashlib
from pathlib import Path
import sys

from tokenizers import Tokenizer
from external_select import load, parts
from large_core import TOKENIZER


def sample(large, small, data):
    assert (
        hashlib.sha256((large / "tokenizer.json").read_bytes()).hexdigest() == TOKENIZER
    )
    a, b = (Tokenizer.from_file(str(q / "tokenizer.json")) for q in (large, small))
    if a.get_vocab() != b.get_vocab():
        raise ValueError("vocabulary")
    template = json.loads((small / "fixture.json").read_text())
    groups = json.loads(Path("robust_ids.json").read_text())["items"]
    pool = load(data)

    def encode(text):
        ids = [t.encode(text, add_special_tokens=False).ids for t in (a, b)]
        if ids[0] != ids[1]:
            raise ValueError("changed tokenization")
        return ids[0]

    rows = []
    for row in groups:
        p, s, rel, new, old, para, near = parts(pool[row["id"]])
        assert [row["target"]] == encode(new) and [row["old"]] == encode(old)
        keys = [encode(s), encode(" " + s)]
        train = (
            [p]
            + [z + p for z in template["train_prefixes"]]
            + [s + ": " + v for v in template["dev_preservation"]]
        )
        test = [p, *para, *near] + [s + "\n" + v for v in template["test_preservation"]]
        inputs = list(map(encode, train + test))
        rows.append(
            dict(id=row["id"], new=row["target"], old=row["old"], keys=keys, ids=inputs)
        )
    return rows


if __name__ == "__main__":
    rows = sample(*map(Path, sys.argv[1:4]))
    serialized = json.dumps(rows, separators=(",", ":")).encode()
    Path(sys.argv[4]).write_bytes(serialized)
    print(len(rows), len(serialized), hashlib.sha256(serialized).hexdigest())
