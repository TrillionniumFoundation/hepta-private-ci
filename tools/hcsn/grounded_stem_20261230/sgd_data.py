"""Public, pinned, split-explicit SGD reader. Raw cache must remain local."""
import hashlib
import json
from pathlib import Path
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.request import urlopen
import time

HERE = Path(__file__).resolve().parent
PIN = "1fc17a485d026c45eb76d222f82d472444d0ab18fc18b2688c206c1242301f5e"
SIZES = {"train": 127, "dev": 20, "test": 34}


def need(ok, text):
    if not ok:
        raise ValueError(text)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"),
                      allow_nan=False).encode("utf-8")


def source():
    data = (HERE / "sgd_sources.json").read_bytes()
    need(digest(data) == PIN, "source manifest drift")
    return json.loads(data)


def names(split, shards):
    if split not in SIZES:
        raise ValueError("unknown split")
    limit = SIZES[split]
    if shards is not None:
        need(split == "train" and type(shards) is int and 1 <= shards <= limit,
             "only train may be restricted to systematic shards")
        limit = shards
    return [split + "/schema.json"] + [
        f"{split}/dialogues_{i:03d}.json" for i in (1 + j * SIZES[split] // limit for j in range(limit))
    ]


def checked(raw, blob):
    prefix = b"blob " + str(len(raw)).encode("ascii") + b"\0"
    need(hashlib.sha1(prefix + raw).hexdigest() == blob, "upstream blob mismatch")
    return raw


def fetch(cache, split, shards):
    """No other split is requested. Never follow arbitrary paths from the network."""
    files, meta = names(split, shards), source()
    cache.mkdir(parents=True, exist_ok=True, mode=0o700)
    (cache / split).mkdir(exist_ok=True, mode=0o700)

    def get(rel):
        path, pin = cache / rel, meta["git_blobs"][rel]
        if path.is_file():
            raw = checked(path.read_bytes(), pin)
        else:
            url = f"https://raw.githubusercontent.com/{meta['repo']}/{meta['commit']}/{rel}"
            for attempt in range(4):
                try:
                    with urlopen(url, timeout=55) as reply:
                        raw = checked(reply.read(16_000_000), pin)
                    break
                except OSError:
                    if attempt == 3:
                        raise
                    time.sleep(2 ** attempt)
            with path.open("xb") as dst:
                dst.write(raw)
        return [rel, len(raw), digest(raw)]

    with ThreadPoolExecutor(4) as workers:
        index = list(workers.map(get, files))
    return {"files": len(index), "bytes": sum(x[1] for x in index),
            "source_sha256": digest(encode(index)), "split": split, "commit": meta["commit"]}


def stream(cache, split, shards=None, limit=None):
    """All speakers in file and dialogue order. A limit spans whole train dialogues."""
    files, meta = names(split, shards), source()
    if limit is not None:
        need(split == "train" and type(limit) is int and limit > 0, "invalid train limit")
    seen = set()
    for rel in files:
        obj = json.loads(checked((cache / rel).read_bytes(), meta["git_blobs"][rel]))
        if rel.endswith("schema.json"):
            service = "Calendar_1" if split == "train" else "Alarm_1"
            need(sum(row["service_name"] == service for row in obj) == 1, "missing service")
            continue
        for dialogue in obj:
            if limit is not None and len(seen) >= limit:
                return
            key = dialogue["dialogue_id"]
            need(key not in seen and dialogue["turns"], "invalid or duplicate dialogue")
            seen.add(key)
            yield dialogue
