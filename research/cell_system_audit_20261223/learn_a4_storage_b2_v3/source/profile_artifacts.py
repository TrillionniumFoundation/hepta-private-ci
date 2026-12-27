"""One global profile from actual source/curator artifacts, never a per-seed refit."""
from bindings import PROTOCOL, SEEDS, require, integer, token, pinned, decode, put_json
from head_artifacts import ENCODINGS

FIXED_SOURCE_ROLES = {
    "encoder": "610c95762ef81dd2634097b55a4013160cab37a452f63de426c5839075f30024",
    "tokenizer": "05595a859d35f4264520ac3f38e83754768500e5c9b99812927ea0ea2137a190",
    "quantization": "610c95762ef81dd2634097b55a4013160cab37a452f63de426c5839075f30024",
    "preprocessing": "700461880b52d4a32dd050fbeab4b639c29d56ee136dbf58a683f438d749c90d",
}
DATA_SOURCE = "818e71113ea0dc4b4a500e7534e6301d198e050e98c7c450031a0ca9fa2b6a88"
DESIGN = "54cfc72d3147ff3532396f8dbdaba47f00dc0e34684e3490c967fcf7032d20bd"

def create(path, *, study_id, logical_cell_id, curator_result_pin, encoding_files,
           parameter_producer_pin, a2_source_manifest_pin, valid_from_ms, expires_ms):
    """Explicitly invoked once by the coordinator, before the fifty-six units."""
    token(study_id, "shared study ID")
    token(logical_cell_id, "same logical cell ID across scopes")
    integer(valid_from_ms, 0, (1 << 63) - 1, "prefrozen artifact lease start")
    integer(expires_ms, valid_from_ms + 1, valid_from_ms + 72 * 3600 * 1000, "single bounded lease")
    result = decode(pinned(curator_result_pin))
    require(result["schema"] == "hepta.learn.har-curator.result.v1"
            and result["status"] == "DATA_PREPARED_NO_MODEL_EXECUTION"
            and result["source_manifest_sha256"] == DATA_SOURCE
            and result["design_freeze_sha256"] == DESIGN
            and result["model_calls"] == result["native_calls"] == result["training_runs"] == 0,
            "actual original curator terminal")
    require(type(encoding_files) is dict and set(encoding_files) == set(ENCODINGS),
            "six original source artifacts only")
    for role, record in encoding_files.items():
        pinned(record, 1048576)
        if role in FIXED_SOURCE_ROLES:
            require(record["sha256"] == FIXED_SOURCE_ROLES[role], "fixed source meaning: " + role)
    require(encoding_files["normalizer"] == result["normalizer"], "one actual T1 output for all units")
    normalizer = decode(pinned(result["normalizer"], 1048576))
    require(normalizer["fit_role"] == "T1" and normalizer["archive_sha256"] == result["archive_sha256"]
            and normalizer["feature_abs_limit"] == 349525
            and len(normalizer["fit_record_ids"]) == 256, "original normalization contract")
    manifest = decode(pinned(a2_source_manifest_pin, 65536))
    # The binding source is the actual A2 FeatureBatch constructor, not a new
    # learned adapter or a claim that the reference payload is executed as weights.
    features = "codex-rs/hepta-agentd/examples/learn_r1_a2/features.rs"
    require(a2_source_manifest_pin["sha256"] == "636b7b3f36ac77abe2d48b1f4a29308dc2fdca12fc874599d8e87b68301089f1",
            "fixed A2 B2 candidate source; actual PASS remains separately required by science_gate")
    candidates = {row["path"][7:]: row for row in manifest["files"] if row["path"].startswith("source/")}
    require(features in candidates and
            encoding_files["adapter"]["sha256"] == candidates[features]["sha256"],
            "actual frozen FeatureBatch constructor source")
    pinned(parameter_producer_pin, 1048576)
    profile = {
        "schema": "hepta.research.har.shared-profile.v1",
        "study_id": study_id, "source_kind": "har_science", "logical_cell_id": logical_cell_id,
        "protocol_sha256": PROTOCOL, "source_archive_sha256": result["archive_sha256"],
        "normalizer_fit_receipt": curator_result_pin, "parameter_producer_source": parameter_producer_pin,
        "normalizer_fit_split": "T1", "shared_across_all_arms_and_seeds": True,
        "seeds": list(SEEDS), "owner_valid_from_unix_ms": valid_from_ms,
        "owner_expires_unix_ms": expires_ms, "encodings": encoding_files,
    }
    return put_json(path, profile, 65536)
