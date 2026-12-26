"""Census the full eligible single-token set, selecting top-one correctness before edits."""

from collections import Counter
import json
import random
from pathlib import Path
import sys
import torch

from external_select import load, parts, SHA
from vocab_model import Backbone, DIGESTS


def census(m, source, prior):
    excluded = {parts(source[x["id"]])[1] for x in prior["items"]}
    ids = list(source)
    random.Random(50971).shuffle(ids)
    pool = []
    reasons = Counter()
    for j in ids:
        prompt, subject, rel, new, old, p, n = parts(source[j])
        if subject in excluded:
            reasons["prior"] += 1
            continue
        y, t = m.encode(new), m.encode(old)
        if len(y) != 1 or len(t) != 1 or y == t:
            reasons["token"] += 1
            continue
        if not all(1 <= len(m.encode(s)) <= 96 for s in [prompt, *p, *n]):
            reasons["length"] += 1
            continue
        pool.append(dict(id=j, target=y[0], old=t[0], relation=rel))
    assert len(pool) + sum(reasons.values()) == len(source)
    ordered = sorted(pool, key=lambda row: len(m.encode(parts(source[row["id"]])[0])))
    for i in range(0, len(ordered), 64):
        subset = ordered[i : i + 64]
        prompts = [parts(source[row["id"]])[0] for row in subset]
        _, _, logits = m.run(prompts, last_only=True)
        for row, answer in zip(subset, logits.argmax(-1).tolist(), strict=True):
            row.update(top=answer)
        if i % 1024 == 0:
            print(i, len(ordered), flush=True)

    def unique(group, skip):
        result = []
        used = set(skip)
        for row in group:
            text = parts(source[row["id"]])[1]
            if text not in used:
                result.append(row)
                used.add(text)
        return result

    known = unique([r for r in pool if r["old"] == r["top"]], excluded)
    seen = {parts(source[r["id"]])[1] for r in known}
    fresh = unique([r for r in pool if r["target"] != r["top"]], excluded | seen)
    # Leave each selected subject out of the frequency reference.
    reference = Counter(
        (r["relation"], r["old"]) for r in pool if parts(source[r["id"]])[1] not in seen
    )
    lookup = {}
    for (key, value), count in reference.most_common():
        lookup.setdefault(key, value)
    selected = known[:64]
    return dict(
        data=SHA,
        model=DIGESTS,
        seed=50971,
        n=len(source),
        eligible=len(pool),
        top_new=sum(r["top"] == r["target"] for r in pool),
        top_old=sum(r["top"] == r["old"] for r in pool),
        distinct_correct=len(known),
        rejected=reasons,
        calls=m.calls,
        known=selected,
        fresh=fresh[:64],
        majority_correct=sum(lookup.get(r["relation"]) == r["old"] for r in selected),
        relation=Counter(r["relation"] for r in selected),
        old_words=Counter(r["old"] for r in selected),
    )


if __name__ == "__main__":
    torch.set_num_threads(1)
    a = census(
        Backbone(sys.argv[1]),
        load(Path(sys.argv[2])),
        json.loads(Path("external_ids.json").read_text()),
    )
    Path(sys.argv[3]).write_text(json.dumps(a, indent=1, allow_nan=False) + "\n")
    print({k: v for k, v in a.items() if k not in ("model", "known", "fresh")})
