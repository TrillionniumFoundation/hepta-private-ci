# Copyright 2026 TrillionniumFoundation
# SPDX-License-Identifier: Apache-2.0
"""Bind the independent exact-DAG exporter to the full-MLP training inputs."""
import argparse
import hashlib
import json
import os
from pathlib import Path


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    data, destination = args.data.resolve(), args.output.resolve()
    raw = (data/"BP_INPUT_MANIFEST.json").read_bytes()
    manifest = json.loads(raw)
    result = json.loads((data/"RESULT.json").read_bytes())
    if result.get("phase") != "build" or manifest["worlds"] != 177 or manifest["states"] != 76984:
        raise ValueError("unexpected or incomplete exact-DAG dataset")
    def adapt(identity):
        file = data/identity["name"]
        if pin(file.read_bytes()) != {k: identity[k] for k in ("bytes", "sha256")}:
            raise ValueError("exported file identity mismatch")
        return {"file": os.path.relpath(file, destination.parent),
                **{k: identity[k] for k in ("bytes", "sha256")}}
    names = {"x": "X85.f64le", "learned": "Q6_LEARNED.f64le",
             "independent": "Q6_INDEPENDENT.f64le", "legal": "LEGAL.u8", "out": "E6_OUT4.f64le"}
    worlds = []
    for item in manifest["cases"]:
        if item["group"] != "development177":
            raise ValueError("nondevelopment world in training exporter")
        worlds.append({"name": item["world"], "group": item["group"], "states": item["count"],
                       "files": {key: adapt(item["files"][name]) for key, name in names.items()}})
    index = {"schema": "hepta.full-mlp-bp.input-index.v1", "source_manifest": pin(raw),
             "source_result": pin((data/"RESULT.json").read_bytes()),
             "source_protocol_sha256": manifest["protocol_sha256"],
             "Q_target": manifest["Q_target"], "model": adapt(manifest["model"]), "worlds": worlds}
    encoded = (json.dumps(index, sort_keys=True, indent=2)+"\n").encode()
    with destination.open("xb") as f:
        f.write(encoded)
    print(json.dumps({"index": pin(encoded), "worlds": len(worlds), "states": sum(w["states"] for w in worlds)}))


if __name__ == "__main__":
    main()
