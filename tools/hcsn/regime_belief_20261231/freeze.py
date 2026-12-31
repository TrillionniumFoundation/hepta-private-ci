"""Write the single authored candidate before any task-score evaluation."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from ..numeric_belief_20261231 import compiler as base_compiler
from ..numeric_belief_20261231 import model as base_model
from .compiler import compile_profile, flat_weights
from .model import RUNTIME_ID, RegimeBelief


def freeze(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    control, candidate, specification = compile_profile()
    artifacts = {}
    for name, model in (("zero_reset_control", control), ("regime_rho_1_128", candidate)):
        raw = model.dumps()
        reloaded = RegimeBelief.loads(raw)
        if reloaded.identity != model.identity or reloaded.dumps() != raw:
            raise RuntimeError("stored candidate differs on import")
        file_name = name+".npz"
        (output/file_name).write_bytes(raw)
        artifacts[file_name] = dict(identity=model.identity, parent=model.parent,
            size_bytes=len(raw), artifact_sha256=hashlib.sha256(raw).hexdigest(),
            raw_f32_sha256=hashlib.sha256(flat_weights(model).tobytes()).hexdigest())
    package = Path(__file__).resolve().parent
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in package.glob("*.py")}
    dependencies = {str(Path(module.__file__).relative_to(package.parents[2])):
                    hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                    for module in (base_compiler, base_model)}
    manifest = dict(schema="hepta.regime-belief-freeze.v1",
        frozen_utc=datetime.now(timezone.utc).isoformat(), runtime_id=RUNTIME_ID,
        profile=specification, sources=sources, dependencies=dependencies,
        artifacts=artifacts, task_score_evaluations_in_this_command=0,
        executed_test_protocol="python -B -m unittest tools.hcsn.regime_belief_20261231.test_regime -v",
        production_adoption=False)
    with (output/"FROZEN.json").open("x") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(manifest, sort_keys=True, allow_nan=False), flush=True)
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    freeze(args.output)
