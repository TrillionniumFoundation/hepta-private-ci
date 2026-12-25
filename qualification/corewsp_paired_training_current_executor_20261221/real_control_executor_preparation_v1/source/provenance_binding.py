"""Byte-only source/producer binding for the supplementary paired control."""
import hashlib
import json

def need(ok, message):
    if not ok:
        raise ValueError(message)

def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def same(a, b):
    return all(a[k] == b[k] for k in ("bytes", "sha256"))

def parse(raw):
    def pairs(items):
        out = {}
        for k, v in items:
            need(k not in out, "duplicate JSON key")
            out[k] = v
        return out
    def reject(s):
        raise ValueError("nonfinite JSON: " + s)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject)

def validate(protocol, raw, sources, metadata, preparation):
    q = {n: parse(raw["synthetic/" + n]) for n in (
        "RESULT.json", "ENTRY_RESULT.json", "PROCESS_RECEIPT.json",
        "RUNTIME_BEFORE.json", "MANIFEST.json", "PROTOCOL_FROZEN.json")}
    result, entry, parent = [q[n] for n in (
        "RESULT.json", "ENTRY_RESULT.json", "PROCESS_RECEIPT.json")]
    qkey = "wsp601614-corewsp-adam-qual13-executor-20261221-v1"
    need(result["schema"] == "corewsp-synthetic-thirteen-qualification-v1"
         and result["science_body_completed"] is True and result["errors"] == [],
         "original synthetic mathematical gate")
    need(entry["key"] == parent["key"] == qkey
         and entry["entry_completed"] is True and entry["scientific_completed"] is True
         and entry["errors"] == [] and entry["denied"]["count"] == 0
         and entry["source_and_provenance_unchanged"] is True
         and entry["closeout"]["all_evidence_closed_and_readback"] is True,
         "original synthetic complete entry")
    need(parent["scientific_completed"] is True and parent["success"] is True
         and parent["child_wait4_returned"] is True and parent["child_exit_code"] == 0
         and parent["collection_complete"] is True and not parent["timeout"]
         and parent["errors"] == [] and parent["archive"]["all_originals_roundtrip"],
         "original synthetic independent parent")
    need(same(pin(raw["synthetic/ENTRY_RESULT.json"]), parent["entry_receipt"]),
         "synthetic parent binds exact entry")
    records = {r["name"]: r for r in entry["closeout"]["records"]}
    for name in ("RESULT.json", "RUNTIME_BEFORE.json", "MANIFEST.json"):
        need(records[name]["status"] == "COMPLETE"
             and records[name]["readback_verified"] is True
             and same(pin(raw["synthetic/" + name]), records[name]),
             "synthetic original scientific bytes")
    old_sources = q["PROTOCOL_FROZEN.json"]["source_pins"]
    for name in ("adam_dense_control", "control_artifacts"):
        need(same(pin(sources[name]), old_sources[name]),
             "qualified algorithm/sink original source changed")
    old_images = q["RUNTIME_BEFORE.json"]["base"]["observed_images"]
    current_images = {r["path"]: r for r in metadata["file_pins"]}
    for path, original in old_images.items():
        need(path in current_images and same(original, current_images[path]),
             "selected qualified runtime image differs")
    p = {n: parse(raw["official/" + n]) for n in (
        "ACTUAL_RESULT.json", "ACTUAL_ENTRY.json", "SOURCE_TERMINAL.json",
        "COLLECT_ORIGINAL.json", "INDEX.json", "FOLD_MODEL_TRAINING_SOURCE_HANDOFF.json")}
    need(p["ACTUAL_RESULT.json"]["fixed_evaluation_completed"] is True
         and p["ACTUAL_RESULT.json"]["complete_numeric_words_equal"] is True
         and p["ACTUAL_RESULT.json"]["errors"] == [], "original official replay")
    need(p["ACTUAL_ENTRY.json"]["entry_completed"] is True
         and p["ACTUAL_ENTRY.json"]["worker_exit_code"] == 0
         and p["ACTUAL_ENTRY.json"]["errors"] == []
         and p["SOURCE_TERMINAL.json"]["scientific_completed"] is True
         and p["SOURCE_TERMINAL.json"]["errors"] == [], "official original source/entry")
    collected = p["COLLECT_ORIGINAL.json"]
    need(collected["ok"] is True and collected["result"]["state"] == "COLLECTED",
         "official original collection state")
    ckey = "wsp601614-corewsp-official-three-fixtures-20261221-v1"
    need(collected["result"]["request_id"] == ckey, "official original request")
    amap = collected["result"]["artifact_manifest"]
    for role, suffix in (("ACTUAL_RESULT.json", "scientific/RESULT.json"),
                         ("ACTUAL_ENTRY.json", "ENTRY_RESULT.json"),
                         ("SOURCE_TERMINAL.json", "CLOUD_SOURCE_RESULT.json"),
                         ("INDEX.json", "scientific/INDEX.json")):
        expected = amap[ckey + "/" + suffix]
        need(expected["size"] == len(raw["official/" + role])
             and expected["sha256"] == pin(raw["official/" + role])["sha256"],
             "official collected object binding")
    index = p["INDEX.json"]
    need(index["complete_logical_objects_readback_passed"] is True
         and index["close_errors"] == [] and not index["raw_poisoned"],
         "original official logical object completion")
    objects = {o["name"]: o for o in index["objects"]}
    proposal = parse(raw["FROZEN_ORIGINAL_PROPOSAL.json"])
    need(proposal["schema"] == "corewsp-training-control-source-only-proposal-v2",
         "original predetermined design")
    ordinal = protocol["case_ordinal"]
    need(ordinal in (0, 1, 2), "case ordinal")
    prior = proposal["cases"][ordinal]
    need(prior["scientific_key"] == protocol["key"], "original unique scientific key")
    case = prior["binding_template"]["case_id"]
    need(case == protocol["case_id"], "original case order")
    for item in prior["data_and_program"] + prior["reference_models"]:
        need(same(pin(raw[item["role"]]), item), "original exact fixture input")
    models = [m for m in p["FOLD_MODEL_TRAINING_SOURCE_HANDOFF.json"]["models"]
              if m["case"] == case]
    need([m["fold"] for m in models] == list(range(5)), "five original fold models")
    references = []
    for fold, model in enumerate(models):
        relative = "inputs/" + case + "/reference_fold_" + str(fold) + ".npz"
        need(same(pin(raw[relative]), model)
             and same(model, objects[model["logical_member"]])
             and objects[model["logical_member"]]["complete"] is True,
             "exact original fold model; no full-development replacement")
        references.append(str(preparation / relative))
    original = parse(raw["ORIGINAL_INPUT_AND_PRODUCER_PINS.json"])
    old_pins = {r["role"]: r for r in original["files"]}
    for name, current in protocol["official_pins"].items():
        need(same(current, old_pins["official_runtime/corewsp/" + name + ".py"]),
             "unchanged official runtime source")
    binding = {"schema": "corewsp-paired-control-bound-case-v1",
               "ready_for_science": True, "synthetic_qualification_passed": True,
               "case_ordinal": ordinal, "case_id": case,
               "task_dir": str(preparation / "inputs" / case),
               "program_path": str(preparation / "inputs" / case / "program.py"),
               "reference_fold_models": references}
    relation = {"original_synthetic_qualification_reused_not_rerun": True,
                "selected_qualified_runtime_image_count": len(old_images),
                "all_selected_qualified_image_bytes_match": True,
                "whole_OS_or_old_Colab_image_parity": False,
                "original_official_replay_binding_complete": True,
                "corresponding_fold_model_count": 5,
                "same_original_fixtures_folds_program_and_architecture_contract": True,
                "paper_exact_trainer_reproduction": False,
                "case_arrays_not_loaded_or_evaluated_by_this_binder": True}
    return binding, relation

