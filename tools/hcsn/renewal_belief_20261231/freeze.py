"""Freeze the one authored construction only after source-bound semantic checks."""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import json
import hashlib

from .compiler import compile_profile
from .model import RUNTIME_ID,BASE_NPZ_SHA
from .qualify import hashes


def run(base,qualification,output):
    base=Path(base).read_bytes();qualification=Path(qualification)
    report=json.loads((qualification/"QUALIFICATION.json").read_text())
    if (report["tests_run"]!=12 or not report["all_tests_passed"] or not report["source_unchanged"]
            or report["failures"]!=0 or report["errors"]!=0 or report["skipped"]!=0
            or report["source_hashes"]!=hashes() or report["runtime_id"]!=RUNTIME_ID
            or report["scientific_samples"]!=0):
        raise ValueError("unchanged fully passing pre-score semantic checks required")
    model,specification=compile_profile(base)
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    raw=model.dumps();(output/"renewal.npz").write_bytes(raw);(output/"base.npz").write_bytes(base)
    (output/"SPECIFICATION.json").write_text(json.dumps(specification,indent=2,sort_keys=True)+"\n")
    frozen=dict(schema="hepta.renewal-candidate-freeze.v1",frozen_utc=datetime.now(timezone.utc).isoformat(),
        model_id=model.identity,runtime_id=RUNTIME_ID,parent=model.parent,
        base_npz_sha256=BASE_NPZ_SHA,renewal_npz_sha256=hashlib.sha256(raw).hexdigest(),
        specification_sha256=hashlib.sha256((output/"SPECIFICATION.json").read_bytes()).hexdigest(),
        source_hashes=hashes(),qualification_sha256=hashlib.sha256((qualification/"QUALIFICATION.json").read_bytes()).hexdigest(),
        semantic_tests_passed=12,new_task_scores_before_freeze=0,
        complete_f32_word_count=specification["complete_f32_word_count"],joint_states=152,
        original_base_file_and_port_preserved=True,new_schema_runtime=True,
        prior_hia_coverage_inherited=False,production_adoption=False)
    (output/"FROZEN.json").write_text(json.dumps(frozen,indent=2,sort_keys=True)+"\n")
    print(json.dumps(frozen,sort_keys=True),flush=True)
    return frozen


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for name in ("base","qualification","output"):parser.add_argument("--"+name,required=True)
    a=parser.parse_args();run(a.base,a.qualification,a.output)
