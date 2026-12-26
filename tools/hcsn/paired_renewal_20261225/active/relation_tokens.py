"""Pack anonymous, training-only word vocabularies. Do not send names or test labels."""

from pathlib import Path
import json
import sys
from relation_data import Corpus
from relation_select import sha


def prepare(c, mode):
    train, labels, seen = c.sample(mode)
    words = {w: i + 2 for i, w in enumerate(sorted({w for row in train for w in row}))}

    def encode(row):
        assert len(row) <= 25
        return [words.get(x, 1) for x in row] or [1]

    train_ids = list(map(encode, train))
    query_ids = [tuple(encode(t)) for t in c.test]
    unique = dict.fromkeys(query_ids)
    inv = {key: i for i, key in enumerate(unique)}
    packet = dict(
        train=train_ids,
        labels=labels.tolist(),
        queries=list(unique),
        vocabulary=len(words) + 2,
        classes=len(c.classes),
    )
    return packet, [inv[key] for key in query_ids], seen


if __name__ == "__main__":
    small, path, dest = map(Path, sys.argv[1:])
    corpus = Corpus(small, path)
    contents = {k: prepare(corpus, k)[0] for k in ["full", "half"]}
    dest.write_text(json.dumps(contents, separators=(",", ":")))
    print(sha(dest), dest.stat().st_size)
    for k, items in contents.items():
        print(k, len(items["train"]), len(items["queries"]), items["vocabulary"])
