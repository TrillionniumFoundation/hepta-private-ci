"""Retain equality classes rather than prompt text, for joint consistency tests."""

from pathlib import Path
from collections import defaultdict
import sys, json
from relation_select import sha, dataset, pieces, tokenize


def clusters(items):
    rows = defaultdict(list)
    for i, k in enumerate(items):
        rows[k].append(i)
    return [r for r in rows.values() if len(r) > 1]


def run(small, path):
    tok = tokenize(small)
    data = dataset(path)
    reg = json.loads(Path("relation_ids.json").read_text())
    result = {}
    for sl in ("dev", "test"):
        texts = []
        for a, b, *_ in reg[sl]:
            texts += (
                pieces(data[a])[2]
                + data[a]["neighborhood_prompts"]
                + pieces(data[b])[2]
            )
        ids = [tuple(tok.encode(t, add_special_tokens=False).ids) for t in texts]
        groups = clusters(texts)
        assert clusters(ids) == groups
        result[sl] = dict(size=len(ids), distinct=len(set(ids)), groups=groups)
    return dict(
        sources={
            f: sha(f)
            for f in ["relation_select.py", "relation_ids.json", "registry_identity.py"]
        },
        splits=result,
    )


if __name__ == "__main__":
    print(json.dumps(run(*sys.argv[1:]), separators=(",", ":")))
