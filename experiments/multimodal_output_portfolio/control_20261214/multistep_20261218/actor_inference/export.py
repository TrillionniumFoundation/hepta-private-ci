#!/usr/bin/env python3
"""Mechanically export all six final parameter vectors; never select by score."""
import hashlib
import json
from pathlib import Path

import numpy as np

from actor import PARAMETER_SHA256, RESULTS_SHA256, ROOT


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def retain(path, value):
    data = json.dumps(value, separators=(",", ":"), allow_nan=False) + "\n"
    if path.exists() and path.read_text() != data:
        raise FileExistsError(f"Refusing to replace different retained artifact: {path.name}")
    path.write_text(data)


def main():
    science = ROOT.parent
    source = science / "RESULTS.json"
    if digest(source) != RESULTS_SHA256:
        raise ValueError("RESULTS.json no longer matches the registered export source")
    attempt = json.loads(source.read_text())["attempts"][-1]
    if attempt["status"] != "complete" or len(attempt["training"]) != 6:
        raise ValueError("Six completed training records are required")
    models = []
    for record in attempt["training"]:
        model_id = f"{record['method']}_seed{record['seed']}"
        theta = np.asarray(record["final_parameters"], dtype="<f8")
        expected = PARAMETER_SHA256[model_id]
        if (record["status"] != "complete" or theta.shape != (581,)
                or hashlib.sha256(theta.tobytes()).hexdigest() != expected
                or record["final_parameter_sha256"] != expected):
            raise ValueError("Completed source parameter identity check failed")
        value = {"schema": "hepta.synthetic.actor.parameters.v1", "model_id": model_id,
                 "method": record["method"], "seed": record["seed"], "dtype": "float64_le",
                 "results_sha256": RESULTS_SHA256, "parameter_sha256": expected,
                 "parameters": record["final_parameters"]}
        path = ROOT / f"{model_id}.json"
        retain(path, value)
        models.append({"model_id": model_id, "file": path.name, "sha256": digest(path),
                       "parameter_sha256": expected, "parameters": len(theta)})
    if {m["model_id"] for m in models} != set(PARAMETER_SHA256):
        raise ValueError("All six registered models must be exported exactly once")
    sources = {name: digest(ROOT / name) for name in ("actor.py", "export.py", "verify.py", "PROTOCOL.json")}
    index = {"schema": "hepta.synthetic.actor.index.v1", "results_sha256": RESULTS_SHA256,
             "scientific_source_sha256": attempt["source_sha256"], "actor_source_sha256": sources,
             "selection": "All six fixed-final-iteration models; caller must choose an explicit id.",
             "training_updates": 0, "models": models}
    retain(ROOT / "INDEX.json", index)
    print(json.dumps({"exported_models": len(models), "results_sha256": RESULTS_SHA256}))


if __name__ == "__main__":
    main()
