"""Grow a balanced public support set without reading evaluation outputs."""
from pathlib import Path
from collections import Counter
import sys
import numpy as np

from clinc_panel import DATA, REV, extract, normalized
from massive_data import checked
from massive_encoder import VERSION, load
from massive_panel import body, digest, require
from massive_second import encode
from reserve_source import prepare, reserve
from wide_source import pin


def select(src):
    old, base, manifest = prepare(src)
    meta, _, cal = extract(src)
    rows = checked(src / "data_full.json", DATA)
    y = [meta["actions"].index(label) for _, label in rows["train"]]
    main, extra, prior, tail = reserve(y)
    require(manifest["prior"] == digest(prior) and base["keep"].all(), "partitions")
    words = [t for t, _ in rows["train"]]
    require([words[i] for i in main] == old["x"] and [words[i] for i in extra] == cal,
            "historical support")
    history = set(map(normalized, old["x"] + cal + old["v"] + old["z"] +
                      [t for key in ("test", "oos_test") for t,_ in rows[key]]))
    freq = Counter(normalized(words[i]) for i in prior)
    bins = [[] for _ in range(150)]
    counts = Counter()
    for i in prior:
        t = normalized(words[i])
        if t in history:
            counts["overlap"] += 1
        elif freq[t] != 1:
            counts["repeat"] += 1
        else:
            bins[y[i]].append(i)
    sizes = [len(b) for b in bins]
    require(len(prior) == sum(sizes)+sum(counts.values()) == 12000 and min(sizes) >= 78,
            "eligible inventory")
    chosen = [b[j] for j in range(78) for b in bins]
    labels = [y[i] for i in chosen]
    text = [words[i] for i in chosen]
    require(len(set(map(normalized,text))) == 11700 and labels == list(range(150))*78,
            "balanced schedule")
    require(set(chosen).isdisjoint(main+tail+extra), "disjoint IDs")
    return text, dict(data=DATA, revision=REV, encoder=VERSION, prior=digest(prior),
                      original=digest(main), sizes=sizes, skipped=dict(counts),
                      unused_unique=sum(sizes)-len(text), ids=digest(chosen),
                      labels=digest(labels), text=digest(text), rows=len(text))


def run(src, model, output):
    text, meta = select(src)
    print(meta["skipped"], meta["unused_unique"], meta["rows"], flush=True)
    net, tok, versions = load(model)
    z, profile = encode(text, tok, net)
    require(z.shape == (11700,384) and np.isfinite(z).all(), "feature array")
    meta.update(versions=versions, pieces=profile[2], vectors=pin(z))
    output.mkdir()
    np.save(output / "extended.npy", z, allow_pickle=False)
    (output / "support_ladder.json").write_bytes(body(meta) + b"\n")
    print(meta["vectors"], flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
