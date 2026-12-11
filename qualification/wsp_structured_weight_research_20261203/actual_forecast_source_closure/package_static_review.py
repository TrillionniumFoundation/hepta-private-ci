"""Package existing source/metadata only; never import scientific dependencies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parent


def pin(path):
    raw = path.read_bytes()
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def save(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, ensure_ascii=False, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())


def archive(path, files):
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for relative, source in sorted(files.items()):
            zf.writestr(relative, source.read_bytes())
    with path.open("rb") as stream:
        os.fsync(stream.fileno())
    with zipfile.ZipFile(path) as zf:
        if set(zf.namelist()) != set(files):
            raise ValueError("archive membership")
        for relative, source in files.items():
            if zf.read(relative) != source.read_bytes():
                raise ValueError("archive bytes: " + relative)
    return pin(path)


def main():
    result = json.loads((ROOT / "STATIC_PREPARATION_RESULT.json").read_text())
    binding = json.loads((ROOT / "SOURCE_AND_INPUT_BINDING.private.json").read_text())
    plan = json.loads((ROOT / "PROBE_PLAN_FOR_REVIEW.json").read_text())
    if result["status"] != "COMPLETE_STATIC_PREPARATION_NOT_SCIENTIFIC_EXECUTION":
        raise ValueError("metadata preparation incomplete")
    for key, name in [("source", "bind_static_inputs.py"),
                      ("binding", "SOURCE_AND_INPUT_BINDING.private.json"),
                      ("method", "SOURCE_CLOSURE_AND_PROBE_PLAN_ZH.md"),
                      ("plan", "PROBE_PLAN_FOR_REVIEW.json")]:
        if result[key] != pin(ROOT / name):
            raise ValueError("preparation source drift: " + key)
    if any(result["scientific_work"].values()) or plan["scientific_execution_authorized"]:
        raise ValueError("not the frozen static scope")
    safe = ROOT / "safe_publication"
    safe.mkdir()
    for name in ["bind_static_inputs.py", "package_static_review.py",
                 "SOURCE_CLOSURE_AND_PROBE_PLAN_ZH.md", "PROBE_PLAN_FOR_REVIEW.json",
                 "STATIC_PREPARATION_RESULT.json"]:
        shutil.copyfile(ROOT / name, safe / name)
    summary = {
        "schema": "hepta.real-forecast-static-safe-summary.v1",
        "status": result["status"],
        "source_binding": result["binding"],
        "source_review_scope": "full historical launchers/BTC wrappers and returned-object Capture path; paper driver alias/run/JSON/worker call blocks only; no execution",
        "historical_inputs": {
            "already_seen_requests": 2,
            "history_rows_per_input": 24,
            "original_forecast_horizons_seconds": [900, 1800],
            "recorded_model_id": "gpt-6-luna",
            "actual_local_cli_model_control": "openai/gpt-5.6-luna",
            "explicit_alias_in_both_original_producers": True,
            "provider_internal_checkpoint_bound": False,
            "historical_GPT_behavior_is_Laya": False,
        },
        "models": {
            tag: {key: binding["models"][tag][key] for key in
                  ["candidate_id", "base_id", "manifest", "adapter", "stored_F32_parameters"]}
            for tag in ["parent", "current"]
        },
        "base": {
            "bytes": 643835514,
            "sha256": "9d628fd971b700382ac6f65920a86f149777b2e748e0c955fb3b19695aa8f204",
            "parameters": 321908998,
            "new_scan": False,
            "prior_audit_result_sha256": binding["models"]["prior_complete_base_audit"]["sha256"],
        },
        "planned_probe": {
            "horizon_seconds": 300, "new_research_transformation": True,
            "complete_forwards": 4, "full_model_constructions": 1,
            "data_role": plan["data_role"], "parameter_candidates": 0,
            "requires_actual_backend_and_owner_before_execution": True,
            "parameter_attribution_requires_frozen_upstream_word_identity": True,
            "parent_ACT_zero_effective_update_must_be_restored_on_every_switch": True,
            "calibration_temperature_are_separate_from_raw_weight_effect": True,
            "can_certify_quality_or_policy_value": False,
            "no_future_labels_or_rewards": True,
        },
        "scientific_work": result["scientific_work"],
        "complete_original_error_retention": {
            "first_parent_adapter_SSH_255_retained": True,
            "read_only_reconciliation_same_path_succeeded": True,
            "no_scientific_retry": True,
        },
        "private_only": ["requests", "prompts", "forecasts", "quotes", "candidate manifests", "adapter bytes", "raw tool receipts"],
    }
    save(safe / "SUMMARY.json", summary)
    full_files = {str(p.relative_to(ROOT)): p for p in ROOT.rglob("*")
                  if p.is_file() and "safe_publication" not in p.parts
                  and p.name not in {"STATIC_COMPLETE_MANIFEST.json", "PACKAGE_RESULT.json", "LIBRARY_LOCATORS.json"}
                  and not p.name.endswith(".zip")}
    full_manifest = {name: pin(path) for name, path in sorted(full_files.items())}
    save(ROOT / "STATIC_COMPLETE_MANIFEST.json", full_manifest)
    shutil.copyfile(ROOT / "STATIC_COMPLETE_MANIFEST.json", safe / "STATIC_COMPLETE_MANIFEST.json")
    full_files["STATIC_COMPLETE_MANIFEST.json"] = ROOT / "STATIC_COMPLETE_MANIFEST.json"
    safe_files = {str(p.relative_to(safe)): p for p in safe.rglob("*") if p.is_file()}
    outputs = {
        "complete": archive(ROOT / "Forecast_Laya_Static_Source_Closure_COMPLETE_PRIVATE_v1.zip", full_files),
        "safe": archive(ROOT / "Forecast_Laya_Static_Source_Closure_SAFE_v1.zip", safe_files),
        "complete_member_count": len(full_files), "safe_member_count": len(safe_files),
        "scientific_execution": False,
    }
    save(ROOT / "PACKAGE_RESULT.json", outputs)
    print(json.dumps(outputs, sort_keys=True))


if __name__ == "__main__":
    main()
