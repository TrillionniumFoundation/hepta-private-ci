"""Curator-only identity export; no fitting, features, model, or learner.

This function opens labels, including E, only under a separate explicit curator
authorization. It publishes hashes/IDs, not labels. It must not run in a learner.
"""
import pathlib
from bindings import require, pinned, decode, put_json, sha, integer
from curator_inputs import DATA_SOURCE, DESIGN, LABELS, EVAL

def create(path, *, curator_result_pin, original_curator_go_pin, references):
    go = decode(pinned(original_curator_go_pin, 65536))
    require(go["schema"] == "hepta.learn.har.a4-curator-catalog.go.v1"
            and go["status"] == "GO" and go["role"] == "independent_curator"
            and go["label_identity_export_authorized"] is True
            and go["model_calls"] == go["training_updates"] == 0
            and go["curator_result_sha256"] == curator_result_pin["sha256"]
            and pathlib.Path(go["output"]) == pathlib.Path(path),
            "separate source-reviewed curator authorization")
    result = decode(pinned(curator_result_pin))
    require(result["schema"] == "hepta.learn.har-curator.result.v1"
            and result["status"] == "DATA_PREPARED_NO_MODEL_EXECUTION"
            and result["source_manifest_sha256"] == DATA_SOURCE
            and result["design_freeze_sha256"] == DESIGN and result["E_open"] is False,
            "original sealed curator result")
    outputs = result["outputs"]
    selected_pin = outputs["curator/SELECTED_IDS.json"]
    selected = decode(pinned(selected_pin, 1048576))
    roles = {}
    for role in ("V1", "V2", "E"):
        ids = selected["roles"][role]
        subjects = selected["subjects"][role]
        label_pin = outputs[LABELS[role]]
        labels = [decode(line) for line in pinned(label_pin, 1048576).splitlines()]
        require([r["id"] for r in labels] == ids, "original full label order")
        cap = 64 if role == "E" else 32
        groups = {(s, y): 0 for s in subjects for y in (0, 1)}
        for row in labels:
            require(set(row) == {"id", "subject", "target", "original_label"}, "original label schema")
            integer(row["target"], 0, 1, "binary target")
            integer(row["original_label"], 2, 3, "original two classes")
            require(row["target"] == int(row["original_label"] == 2)
                    and (row["subject"], row["target"]) in groups, "original class and subject")
            meta = selected["records"][row["id"]]
            require(all(row[k] == meta[k] for k in ("id", "subject", "target", "original_label")),
                    "original selected metadata and labels agree")
            groups[(row["subject"], row["target"])] += 1
        require(all(16 <= count <= cap for count in groups.values()), "original per subject/class bounds")
        identity = references["exact_metrics"].stable_digest({
            "role": role, "expected_ids_in_frozen_order": ids,
            "subjects": subjects, "labels": labels,
        })
        references["chain_records"].frozen_set(role, ids, subjects, identity)
        roles[role] = {"role": role, "ids": ids, "subjects": subjects,
                       "metric_set_sha256": identity, "original_label_pin": label_pin,
                       "original_feature_pin": outputs[EVAL[role]]}
    catalog = {
        "schema": "hepta.learn.har.a4-curator-catalog.v1", "status": "HASH_IDENTITIES_ONLY",
        "original_curator_result": curator_result_pin, "original_selection": selected_pin,
        "original_catalog_go": original_curator_go_pin, "archive_sha256": result["archive_sha256"],
        "normalizer": result["normalizer"], "roles": roles,
        "labels_in_this_catalog": False, "learner_E_released": False,
        "model_calls": 0, "reader_calls": 0, "native_calls": 0, "training_updates": 0,
        "not_an_OS_security_boundary": True,
    }
    return put_json(path, catalog, 1048576)

def frozen_sets(catalog_pin, curator_result_pin, references):
    """Learner-side: read only this hash/ID catalog, never the original E labels."""
    catalog = decode(pinned(catalog_pin, 1048576))
    require(catalog["schema"] == "hepta.learn.har.a4-curator-catalog.v1"
            and catalog["status"] == "HASH_IDENTITIES_ONLY"
            and catalog["original_curator_result"] == curator_result_pin
            and catalog["labels_in_this_catalog"] is False
            and catalog["learner_E_released"] is False
            and set(catalog["roles"]) == {"V1", "V2", "E"}, "original curator-only identity export")
    return {role: references["chain_records"].frozen_set(
        role, row["ids"], row["subjects"], row["metric_set_sha256"])
        for role, row in catalog["roles"].items()}
