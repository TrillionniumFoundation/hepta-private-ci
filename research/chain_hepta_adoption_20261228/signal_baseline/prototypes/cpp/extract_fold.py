"""Extract one fixed-signal-f64-le-v1 fold from a pre-pinned package."""
import argparse
import hashlib
import json
from pathlib import Path


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def extract(manifest, package, manifest_pin, classifier_pin, index, destination):
    raw = manifest.read_bytes()
    check(sha(raw) == manifest_pin, "manifest digest")
    metadata = json.loads(raw)
    check(metadata["format"] == "fixed-signal-f64-le-v1", "package format")
    check(metadata["source"] == classifier_pin, "classifier digest")
    content = package.read_bytes()
    check(sha(content) == metadata["data"], "package digest")
    frames = metadata["frames"]
    check(0 <= index < len(frames), "fold ordinal")
    offset = 0
    for ordinal, frame in enumerate(frames):
        k, c = frame["prototypes"], frame["classes"]
        check(type(k) is int and type(c) is int and min(k, c) > 0, "model shape")
        length = 8 * (486 + k * (234 + c) + c)
        check(frame["fold"] == ordinal and frame["offset"] == offset, "frame order")
        check(frame["length"] == length and offset + length <= len(content), "frame size")
        check(sha(content[offset:offset + length]) == frame["sha"], "frame digest")
        offset += length
    check(offset == len(content), "package length")
    selected = frames[index]
    begin = selected["offset"]
    with destination.open("xb") as target:
        target.write(content[begin:begin + selected["length"]])
    check(sha(destination.read_bytes()) == selected["sha"], "extracted bytes")
    return {name: selected[name] for name in ("fold", "offset", "length", "sha", "prototypes", "classes")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("package", type=Path)
    parser.add_argument("manifest_pin")
    parser.add_argument("classifier_pin")
    parser.add_argument("index", type=int)
    parser.add_argument("destination", type=Path)
    print(json.dumps(extract(**vars(parser.parse_args())), sort_keys=True))
