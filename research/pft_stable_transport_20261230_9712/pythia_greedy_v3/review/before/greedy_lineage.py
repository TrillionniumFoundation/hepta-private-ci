"""Bind existing tokenization evidence; model execution itself needs only config."""
import hashlib
import json
from pathlib import Path


def require(value, code):
    if not value:
        raise ValueError(code)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def bound_json(path, expected):
    with Path(path).open('rb') as stream:
        raw = stream.read(65537)
    require(len(raw) <= 65536 and identity(raw) == expected, "lineage_input_bytes")
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, "lineage_duplicate_key")
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: require(False, "lineage_nonfinite_json"))


def verify_preflight_lineage(prepared, protocol, inputs, software, original_assets):
    prepared = Path(prepared)
    line = protocol["execution_lineage"]
    require(line["scope"] == "reuse_completed_public_tokenization_only_no_model_qualification",
            "lineage_scope")
    report = bound_json(prepared / 'PREFLIGHT_REPORT.json', line["preflight_report"])
    preparation = bound_json(prepared / 'PREPARATION_STATUS.json', line["preparation_status"])
    original = bound_json(prepared / 'ORIGINAL_SCIENTIFIC_PROTOCOL.json', line["original_scientific_protocol"])
    original_source = bound_json(prepared / 'ORIGINAL_SOURCE_MANIFEST.json', line["original_source_manifest"])
    original_asset_record = bound_json(prepared / 'ORIGINAL_ASSETS_MANIFEST.json', line["original_assets_manifest"])
    require(original_asset_record == original_assets, "lineage_original_assets_manifest")
    require(original["source_manifest_sha256"] == line["original_source_manifest"]["sha256"]
            and original["assets_manifest_sha256"] == line["original_assets_manifest"]["sha256"],
            "lineage_original_protocol_sources")
    for key, value in original.items():
        if key != 'source_manifest_sha256':
            require(protocol.get(key) == value, "lineage_original_scientific_field_changed")
    require(set(protocol) == set(original) | {'execution_lineage', 'model_load_assets_manifest_sha256'},
            "lineage_protocol_exact_additions")
    require(report["status"] == "passed_public_metadata_and_environment_preflight"
            and report["errors"] == [] and report["prepare_attempted"] == report["prepare_completed"] == 1
            and report["source_unchanged"] is True and report["source_before"] == report["source_after"]
            and report["new_inputs_match_historical_bytes"] is True, "lineage_preflight_success")
    require(report["freeze_sha256"] == line["preflight_freeze_sha256"]
            and report["protocol_sha256"] == line["preflight_protocol_sha256"], "lineage_preflight_freeze")
    require(report["source_before"]["source/SOURCE_MANIFEST.json"] == line["original_source_manifest"]
            and report["source_before"]["PUBLIC_ASSETS.json"] == line["original_assets_manifest"],
            "lineage_preflight_original_manifests")
    for entry in original_source["files"]:
        require(report["source_before"]["source/" + entry["path"]] ==
                {k: entry[k] for k in ("bytes", "sha256")}, "lineage_preflight_original_source")
    for entry in original_assets["files"]:
        require(report["source_before"]["metadata/" + entry["path"]] ==
                {k: entry[k] for k in ("bytes", "sha256")}, "lineage_preflight_tokenizer_asset")
    require(report["prepared_artifacts"]["INPUTS.json"] == line["prepared_inputs"]
            and line["prepared_inputs"]["sha256"] == protocol["inputs_sha256"]
            and report["prepared_artifacts"]["SOFTWARE_LOCK.json"] == line["software_lock"]
            and line["software_lock"]["sha256"] == protocol["software_lock_sha256"], "lineage_prepared_bytes")
    require(all(report["runtime"][key] == software[key] for key in ('python', 'packages', 'machine'))
            and report["official_before"] == report["official_after"], "lineage_software_sources")
    require(software["official_class_source_sha256"] ==
            {row["resolved_class"]: row["sha256"] for row in report["official_before"].values()},
            "lineage_official_class_hashes")
    require(report["scope"]["complete_model_forwards_by_this_entry"] == 0
            and report["scope"]["model_instances_constructed_by_this_entry"] == 0,
            "lineage_preflight_not_model_execution")
    require(preparation["prepared"] is True and preparation["checkpoint_weights_opened"] is False
            and preparation["model_forwards"] == 0 and preparation["source_and_assets_unchanged"] is True
            and preparation["tokenizer_fast_instance_verified"] is True,
            "lineage_preparation_status")
    require(preparation["source_sha256"] == original["source_manifest_sha256"]
            and preparation["assets_sha256"] == original["assets_manifest_sha256"]
            and preparation["protocol_sha256"] == line["original_scientific_protocol"]["sha256"],
            "lineage_preparation_binding")
    require(inputs["N"] == preparation["N"] == original["N"]
            and inputs["edited_token_ids"] == preparation["edited_token_ids"]
            and inputs["assets_manifest_sha256"] == original["assets_manifest_sha256"],
            "lineage_token_input_binding")
    return {"scope": line["scope"], "preflight_report": line["preflight_report"],
        "original_source_manifest": line["original_source_manifest"],
        "original_assets_manifest": line["original_assets_manifest"],
        "prepared_inputs": line["prepared_inputs"], "software_lock": line["software_lock"],
        "tokenizer_payload_reread_in_this_science": False, "new_tokenization_calls": 0,
        "model_compatibility_proven_by_preflight": False,
        "current_model_asset_roster": ['config.json'], "status": "bound_prior_tokenization_evidence"}
