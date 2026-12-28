"""Materialize frozen WeightCode algebra-review inputs without modifying a release."""
import argparse
import hashlib
import json
from pathlib import Path

EXPECTED_MANIFEST = "fcea1e55ebebc7b19a3067e13c11914811e4172ec87a82abe59d5fdd69508f14"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def prepare(source, layout, output):
    if output.exists():
        raise FileExistsError(output)
    review = source / ("r18_weightcode_review" if layout == "working" else "weightcode_review")
    raw_manifest = (review / "MANIFEST.json").read_bytes()
    if sha(raw_manifest) != EXPECTED_MANIFEST:
        raise ValueError("Frozen algebra-review manifest differs")
    manifest = json.loads(raw_manifest)
    buffered = {"r18_weightcode_review/MANIFEST.json": raw_manifest}
    for name, expected in manifest["files"].items():
        raw = (review / name).read_bytes()
        if len(raw) != expected["bytes"] or sha(raw) != expected["sha256"]:
            raise ValueError("Review source identity: " + name)
        buffered["r18_weightcode_review/" + name] = raw
    inputs = json.loads(buffered["r18_weightcode_review/INPUTS.json"])["files"]
    for name, expected in inputs.items():
        relative = Path(name)
        if relative.parts[0] != "r18_weightcode" or ".." in relative.parts:
            raise ValueError("Undeclared review layout")
        origin = source / relative if layout == "working" else source / "weightcode" / Path(*relative.parts[1:])
        raw = origin.read_bytes()
        if len(raw) != expected["bytes"] or sha(raw) != expected["sha256"]:
            raise ValueError("Review input identity: " + name)
        buffered[name] = raw
    # All source identities have been checked before creating output.
    output.mkdir(parents=True, exist_ok=False)
    for name, raw in sorted(buffered.items()):
        target = output / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(raw)
    receipt = dict(schema="r18-weightcode-review-layout-v1", model_executed=False,
        source_layout=layout, frozen_review_manifest=EXPECTED_MANIFEST,
        files={name: dict(bytes=len(raw), sha256=sha(raw)) for name, raw in sorted(buffered.items())})
    with (output / "PREPARATION.json").open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
        stream.write("\n")
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--layout", choices=("working", "published"), default="published")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.source, args.layout, args.output), sort_keys=True))
