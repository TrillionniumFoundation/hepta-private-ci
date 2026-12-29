"""Read existing identity metadata only. No model, annotation CSV, payload or embedding I/O.

The old-candidate input is a separate whitelisted projection of an already saved
label-bearing metadata document. Its source read scope is disclosed verbatim.
This program does not execute any scientific or previous selection module.
"""
import csv
from fractions import Fraction
import hashlib
import io
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
WORK = ROOT.parent
ORIGINALS = ROOT / "metadata_originals"
PINS = {
    "EPIC_100_video_info.csv": (27721, "75fd040f6662cb407b4ca2eed4811ca94df280a1aba00b6bf8a5cd286deff382"),
    "epic_100_splits.csv": (58813, "7f03f09311ebe28d9a4b4b825041dd476fdee8b828d725de2e0bd89d253593f8"),
    "publisher_md5.csv": (236630, "3f9c31899ff5807c8f0fed5d26a8fe62300f3f4c40dc3eea767345212c2e83c7"),
    "BANK_MANIFEST.original.json": (61803, "c7fab5b1b86aef45aa2cadd047f01e097899abeaa6365f806007fc6fb88898fc"),
    "SELECTED_METADATA.original.json": (8351, "7ac4267dbccc592657a3f93e8b77fca90a30f05eae28b03c2713921a160ad76b"),
    "OLD_CANDIDATES.metadata_projection.json": (18831, "786fb6b3a451fc0a5ab83b9f84fae540be2a7f0d78b7d1bf6b182e54c4087dab"),
    "FROZEN_C_BINDING.original.json": (2637, "5516586bce8c6c27b1e13f283e8368c931e3500b63fd4b8aa063abe920ec9953"),
}
EXTERNAL = {
    "observed": ("ndu_text_block_owner_v2_runner/source/bindings/OBSERVED_MANIFEST.original.json", 10782,
        "3032ea5e97263948215fd9639447903c9538ca925a52c92e1e348e926698a3e8"),
    "range_provenance": ("ndu_text_block_owner_v2_runner/source/bindings/PRIVATE_DESCRIPTOR_ADMISSION.original.json", 38663,
        "62fcc374a40d8be76146c2f297901d982f7f66e6b09ca3ab9607a4b71014f00c"),
    "owner": ("ndu_text_block_owner_v2_runner/source/bindings/OWNER_ARCHIVE_IDENTITIES.original.json", 1705,
        "7c7466c08eb263abfd369ab0e55a20099d2ff5debdf2ff204e17b1291e690b08"),
}
BASES = {"55": "https://data.bris.ac.uk/datasets/3h91syskeag572hl6tvuovwv4d/",
         "100": "https://data.bris.ac.uk/datasets/2g1n6qdydwa9u22shpxqzp0t8m/"}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def original(path, expected):
    raw = path.read_bytes()
    if (len(raw), sha(raw)) != expected:
        raise ValueError("Changed existing metadata: " + str(path))
    return raw


def write(name, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()
    path = ROOT / name
    with path.open("xb") as handle:
        handle.write(raw)
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def main():
    raw = {name: original(ORIGINALS / name, pin) for name, pin in PINS.items()}
    extra = {name: json.loads(original(WORK / path, (size, digest)))
             for name, (path, size, digest) in EXTERNAL.items()}
    info = list(csv.DictReader(io.StringIO(raw["EPIC_100_video_info.csv"].decode())))
    split_rows = list(csv.DictReader(io.StringIO(raw["epic_100_splits.csv"].decode())))
    publishers = list(csv.DictReader(io.StringIO(raw["publisher_md5.csv"].decode())))
    splits = {r["video_id"]: r for r in split_rows}
    if len(info) != 700 or len(splits) != 700 or len(split_rows) != 700 or len(publishers) != 3375:
        raise ValueError("Frozen complete metadata extents")
    published = {}
    for row in publishers:
        match = re.fullmatch(r"(?:videos/(?:train|test)/)?(P[0-9]{2})/(?:videos/)?(P[0-9]{2}_[0-9]+)\.MP4", row["file_remote_path"])
        if match is None:
            continue
        participant, episode = match.groups()
        if episode.split("_")[0] != participant or episode in published:
            raise ValueError("Unique official source asset")
        if row["version"] not in BASES or re.fullmatch("[0-9a-f]{32}", row["md5"]) is None:
            raise ValueError("Original publisher metadata")
        published[episode] = row
    if len(published) != 700:
        raise ValueError("Seven hundred unique source MP4 identities")
    bank = json.loads(raw["BANK_MANIFEST.original.json"])
    selected = json.loads(raw["SELECTED_METADATA.original.json"])
    old = json.loads(raw["OLD_CANDIDATES.metadata_projection.json"])
    old_rows = old["projection"]["selected"]
    if len(bank["packets"]) != 16 or len(selected["selected"]) != 16 or len(old_rows) != 16:
        raise ValueError("Exact old and development cohorts")
    old_groups = {r["participant_id"] for r in bank["packets"]}
    new_groups = {r["participant_id"] for r in selected["selected"]}
    if len(old_groups) != 16 or len(new_groups) != 16 or old_groups & new_groups:
        raise ValueError("Two disjoint retained sixteen-participant cohorts")
    if {r["group_id"].removeprefix("participant:") for r in extra["observed"]["rows"]} != new_groups:
        raise ValueError("Actual observed cohort matches its preregistered source identities")
    known = []
    for index, (b, c) in enumerate(zip(bank["packets"], old_rows)):
        if b["video_id"] != c["id"] or b["participant_id"] != c["participant_id"]:
            raise ValueError("Original selected manifest versus actual bank")
        known.append({"cohort": "original16", "ordinal": index, "participant_id": b["participant_id"],
            "episode_id": b["video_id"], "historical_role": b["split"],
            "source_asset_sha256": b["original"]["sha256"], "source_asset_bytes": b["original"]["bytes"],
            "source_url": c["original_url"], "source_publisher_md5": b["original"]["md5"],
            "window_start_seconds_exact": c["window_start_seconds_exact"],
            "window_end_seconds_exact": c["window_end_seconds_exact"],
            "observed_payload_descriptors": b["inputs"], "provenance_descriptor": b["provenance"],
            "scope": "Exposed development, including the original split named eval; no payload reopened."})
    for selected_row, observed, provenance in zip(selected["selected"], extra["observed"]["rows"], extra["range_provenance"]["rows"]):
        if not selected_row["episode_id"] == observed["episode_id"] == provenance["episode_id"]:
            raise ValueError("Actual new16 source ordering")
        known.append({"cohort": "range_development16", "ordinal": observed["ordinal"],
            "participant_id": selected_row["participant_id"], "episode_id": selected_row["episode_id"],
            "historical_role": "generation_and_scoring_development",
            "source_url": selected_row["source_url"], "source_publisher_md5": selected_row["publisher_md5"],
            "source_asset_sha256": None, "whole_source_sha256_not_proved_by_range_fragments": True,
            "observed_payload_descriptors": observed["inputs"],
            "private_target_commitment": observed["private_target_commitment"],
            "producer_root": provenance["producer_root"], "window_root": provenance["window_root"],
            "window_start_seconds_exact": None, "window_end_seconds_exact": None,
            "window_metadata_missing_scope": "Public manifests omit private annotation-selected boundaries; all videos of this participant are excluded regardless.",
            "source": provenance["source"], "normal": provenance["normal"]})
    inventory = []
    seen = set()
    for row in info:
        episode = row["video_id"]
        if episode in seen or episode not in published or episode not in splits:
            raise ValueError("Complete unique source join")
        seen.add(episode)
        participant = episode.split("_")[0]
        flags = splits[episode]
        if any(flags.get(k) not in ("TRUE", "FALSE") for k in ("ar_train", "ar_val", "ar_test")):
            raise ValueError("Exact public split booleans")
        active = [k for k in ("ar_train", "ar_val", "ar_test") if flags[k] == "TRUE"]
        if len(active) != 1:
            raise ValueError("Unique split")
        duration = Fraction(row["duration"])
        reasons = []
        if participant in old_groups:
            reasons.append("participant_in_original_train_or_exposed_eval")
        if flags["ar_test"] == "TRUE":
            reasons.append("official_test_split_outside_existing_labelled_producer_contract")
        if duration < Fraction(6, 5):
            reasons.append("duration_below_frozen_6_over_5_seconds")
        old_eligible = not reasons
        if participant in new_groups:
            reasons.append("participant_in_exposed_range_development16")
        pub = published[episode]
        inventory.append({"episode_id": episode, "participant_id": participant,
            "source_asset_id": "epic" + pub["version"] + ":" + episode,
            "source_url": BASES[pub["version"]] + pub["file_remote_path"],
            "publisher_md5": pub["md5"], "publisher_version": pub["version"],
            "public_split": active[0], "duration_word": row["duration"], "fps_word": row["fps"],
            "resolution_word": row["resolution"], "original_registry_eligible": old_eligible,
            "exclusion_reasons": reasons, "not_excluded_by_known_metadata": not reasons,
            "new_window_or_observation_identity": None,
            "whole_media_sha256": None, "all_history_unexposed_proved": False})
    original_eligible = [r for r in inventory if r["original_registry_eligible"]]
    remaining = [r for r in inventory if r["not_excluded_by_known_metadata"]]
    if len(original_eligible) != 180 or len({r["participant_id"] for r in original_eligible}) != 18:
        raise ValueError("Independent original inventory count differs")
    if len(remaining) != 7 or {r["participant_id"] for r in remaining} != {"P17", "P37"}:
        raise ValueError("Current actual residual inventory differs")
    files = []
    files.append(write("EXPOSURE_LEDGER.json", {
        "schema": "ndu.withheld.metadata-exposure-audit.v1", "known_rows": known,
        "participant_wide_exclusion": sorted(old_groups | new_groups),
        "complete_for_the_two_bound_manifests": True,
        "complete_for_all_historical_project_or_owner_data_access": False,
        "unknown_history_is_not_unexposed": True,
        "raw_annotation_history": old["projection"]["sources"]["annotations"],
        "raw_annotation_file_reads_previously_reported": True,
        "label_file_never_opened_claim": False,
        "foundation_pretraining_overlap": "UNKNOWN",
        "current_audit_annotation_csv_or_target_payload_reads": 0,
        "current_audit_old_label_bearing_metadata_reads": 1,
        "old_label_bearing_metadata_source": old["original"],
        "old_label_fields_exported_or_used_for_selection": False,
        "base_owner": extra["owner"]["shared_all_paths"],
        "owner_historical_admission": json.loads(raw["FROZEN_C_BINDING.original.json"]),
    }))
    files.append(write("CANDIDATE_INVENTORY.metadata.json", {"schema": "ndu.withheld.full-public-inventory.v1", "rows": inventory}))
    files.append(write("RESIDUAL_INVENTORY_AND_GATES.json", {
        "schema": "ndu.withheld.residual-inventory.v1", "authority": "DENY_ALL",
        "rows": remaining, "remaining_group_count_upper_bound": 2,
        "four_new_group_v1_status": "UNSATISFIABLE_IN_THIS_FROZEN_INVENTORY",
        "v1_selection_function_called": False, "chosen_train_or_test_rows": [],
        "new_metadata_does_not_supply": ["private window boundaries", "actual observations", "new embeddings", "complete media hashes", "negative all-owner access history", "foundation pretraining exclusion"],
        "weaker_two_new_test_group_design_is_separate_v2": True,
    }))
    pins = [{"path": str(ORIGINALS / name), "bytes": n, "sha256": h} for name, (n, h) in PINS.items()]
    pins += [{"path": str(WORK / p), "bytes": n, "sha256": h} for p, n, h in EXTERNAL.values()]
    files.append(write("SOURCE_PINS.json", {"schema": "ndu.withheld.metadata-source-pins.v1", "inputs": pins,
        "old_candidate_projection_original_sha256": old["original"]["sha256"]}))
    print(json.dumps({"status": "METADATA_ONLY_COMPLETE_WITH_EXPLICIT_GAPS", "inventory_rows": 700,
        "known_exposed_participants": 32, "original_eligible_rows": 180, "remaining_rows": 7,
        "remaining_groups": ["P17", "P37"], "four_new_groups_feasible": False,
        "model_encoder_codec_target_LP_FD_VJP_calls": 0, "outputs": files}, ensure_ascii=False))


if __name__ == "__main__":
    main()
