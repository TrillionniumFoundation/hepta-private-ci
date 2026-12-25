"""Fetch only pinned public source data and the PocketSphinx test model, into a fresh folder."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

from corpus import SOURCE, inputs, select
from secondary import PINS, check_model


def fetch(repo, sha):
    url = f"https://api.github.com/repos/{repo}/git/blobs/{sha}"
    with urlopen(url, timeout=90) as resp:
        record = json.load(resp)
    if record["encoding"] != "base64":
        raise ValueError("expected a base64 Git blob")
    data = base64.b64decode(record["content"])
    if hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest() != sha:
        raise ValueError("blob identifier differs")
    return data


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("new_directory", type=Path)
    x = ap.parse_args().new_directory
    x.mkdir(parents=True, exist_ok=False)
    data = fetch("vega/vega-datasets", SOURCE)
    if select(data) != inputs():
        raise RuntimeError("The inputs do not match the selection rule")
    (x / "gapminder.json").write_bytes(data)
    for path, pin in PINS.items():
        file = x / "model" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(fetch("cmusphinx/pocketsphinx", pin))
    check_model(x / "model")
