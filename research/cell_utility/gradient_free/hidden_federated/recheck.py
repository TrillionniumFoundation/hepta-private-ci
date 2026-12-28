"""Keep the measured resource values and a commitment to all repeated numerical results."""
import json
from hashlib import sha256
from pathlib import Path


def extract(doc, timings):
    if isinstance(doc, dict):
        return {k: extract(v, timings) for k, v in doc.items() if isinstance(v, dict)
                or timings == k.endswith(("_ms", "_kib"))}
    return doc


def digest(doc):
    body = json.dumps(extract(doc, False), sort_keys=True, allow_nan=False).encode()
    return sha256(body).hexdigest()


def verify(first, second):
    if digest(first) != digest(second):
        raise ValueError("replay differs outside time and memory")
    return dict(shared_sha256=digest(first), resources=extract(second, True))


if __name__ == "__main__":
    import sys
    original = json.loads(Path(__file__).with_name("results.json").read_bytes())
    print(json.dumps(verify(original, json.load(sys.stdin)), sort_keys=True, allow_nan=False))
