"""Freeze the already authorized data-only phase before any acquisition."""
import ast
import json
from pathlib import Path
import resource
import subprocess
import sys
import time

from preparation_io import encode, publish, sha


def pin(path):
    raw = path.read_bytes()
    return {"file": path.name, "bytes": len(raw), "sha256": sha(raw)}


def main():
    here = Path(__file__).resolve().parent
    names = ["SCIENTIFIC_PLAN.declared.public.json", "EXPOSURE_AUDIT.public.json", "PREPROCESS_QUALIFICATION.public.json",
        "RESAMPLE_COEFFICIENTS.f64le", "preprocess_math.py", "preparation_io.py", "selection.py", "exposure_match.py",
        "acquire_source.py", "prepare_external.py", "test_preparation.py", "freeze_preparation.py"]
    before = [pin(here / name) for name in names]
    for name in names:
        if name.endswith(".py"):
            ast.parse((here / name).read_bytes(), filename=name)
    started, cpu = time.monotonic(), time.process_time()
    child0 = resource.getrusage(resource.RUSAGE_CHILDREN)
    test = subprocess.run([sys.executable, "-B", "-m", "unittest", "-v", "test_preparation"], cwd=here,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
    child1 = resource.getrusage(resource.RUSAGE_CHILDREN)
    after = [pin(here / name) for name in names]
    assert before == after and test.returncode == 0, test.stderr.decode()
    qualification = {"schema": "hepta.speech-stage-e.wrapper-qualification.v1", "status": "PASS_FIVE_SYNTHETIC_CONTROLS",
        "sources": before, "stdout": test.stdout.decode(), "stderr": test.stderr.decode(), "exit_code": test.returncode,
        "source_downloads": 0, "candidate_audio_decodes": 0, "model_calls": 0,
        "wall_seconds": time.monotonic() - started, "CPU_seconds": time.process_time() - cpu,
        "children_CPU_seconds": child1.ru_utime + child1.ru_stime - child0.ru_utime - child0.ru_stime}
    qualification_pin = publish(here / "WRAPPER_QUALIFICATION.public.json", encode(qualification))
    audit = Path("/workspace/scratch/9b72e7570ca3/speech_stage_d/FSDD_POOL_EXPOSURE_AUDIT.private.json")
    protocol = {"schema": "hepta.speech-stage-e.preparation-protocol.v1", "task_directory": str(here), "sources": before,
        "wrapper_qualification": qualification_pin,
        "preprocess_qualification": pin(here / "PREPROCESS_QUALIFICATION.public.json"),
        "known_FSDD_exposure": {"path": str(audit), **{k: v for k, v in pin(audit).items() if k != "file"}},
        "exposure_label": "cross_corpus_current_checkpoint_lineage_unseen_after_identity_exclusion_history_incomplete_single_speaker",
        "maximum_source_bytes": 9192059, "maximum_source_redirects": 4,
        "maximum_candidate_decodes": 73, "maximum_preparation_wall_seconds": 600,
        "scientific_quality_evaluations": 0, "model_imports": False, "checkpoint_loads": 0,
        "resource_binding": "local qualified preprocessing environment; no GPU or original ROG environment mutations",
        "authorization": "root authorized exact source acquisition, deterministic decode, exposure matching and 64-member freeze; quality evaluation deferred",
        "original_E_scientific_plan_unchanged": True, "head_refit_candidate_selection_must_precede_quality_evaluation": True,
        "global_historical_nonexposure_proven": False}
    receipt = publish(here / "PREPARATION_PROTOCOL.declared.public.json", encode(protocol))
    print(json.dumps({"protocol": receipt, "qualification": qualification_pin}))


if __name__ == "__main__":
    main()
