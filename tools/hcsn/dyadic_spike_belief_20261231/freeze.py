"""Freeze the one authored candidate before any new task-panel scoring."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from ..numeric_belief_20261231 import compiler as base_compiler
from ..numeric_belief_20261231 import model as base_model
from .compiler import compile_profile


def freeze(output):
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    candidate, specification = compile_profile()
    raw = candidate.dumps()
    reloaded = base_model.Belief.loads(raw)
    if reloaded.identity != candidate.identity or reloaded.dumps() != raw:
        raise ValueError("candidate import differs from frozen bytes")
    filename = "dyadic_static_spike.npz"
    (output/filename).write_bytes(raw)
    package = Path(__file__).resolve().parent
    root = package.parents[2]
    sources = {str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(package.glob("*.py"))}
    dependencies = {str(Path(module.__file__).relative_to(root)):
                    hashlib.sha256(Path(module.__file__).read_bytes()).hexdigest()
                    for module in (base_compiler, base_model)}
    manifest = dict(schema="hepta.dyadic-static-spike-freeze.v1",
        frozen_utc=datetime.now(timezone.utc).isoformat(),
        runtime_id=base_model.RUNTIME_ID, profile=specification,
        sources=sources, dependencies=dependencies,
        artifacts={filename:dict(identity=candidate.identity, parent=candidate.parent,
            size_bytes=len(raw), artifact_sha256=hashlib.sha256(raw).hexdigest(),
            raw_f32_sha256=specification["raw_f32_sha256"])},
        task_score_evaluations_in_this_command=0, production_adoption=False,
        authored_after_rejected_regime_panel=True,
        old_panel_is_not_confirmation_for_this_model=True,
        mechanical_qualification_record="QUALIFICATION.json is a separate run record")
    (output/"FROZEN.json").write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
    print(json.dumps(manifest,sort_keys=True),flush=True)
    return manifest


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True)
    freeze(parser.parse_args().output)
