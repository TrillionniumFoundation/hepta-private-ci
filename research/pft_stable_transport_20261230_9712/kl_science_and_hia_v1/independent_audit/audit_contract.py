"""Typed metadata admission for the fixed new KL experiment, not an attestation."""
import math
from audit_common import (ARCHIVE_CAP, OPERATOR_CAP, CAPSULE_PIN, BINARY_PIN, TEXT_PIN,
                          ROWS, PREFIX, STAGES, identity, parse, pin, require, same, sha, prefix_ids)

SCIENCE_PINS = {
 "science/run_kl_comparison.py":{"bytes":24059,"sha256":"4a2cf750e27d5e936a5546cb90099619afcdb437be4f5f5a549292641794e46d"},
 "science/kl_native.py":{"bytes":9432,"sha256":"0383478906db08ab9ad05c249c8a4cd08397880cf9b28b7d575d132466b1da86"},
 "science/kl_metrics.py":{"bytes":7843,"sha256":"8c0042d649f7b30ac35aa09ece2ff56f2738f268b0a89a4d717e3ed5b10de7c3"},
 "science/kl_io.py":{"bytes":6976,"sha256":"9ae8514dd2ccdbc0a9995d9bab302b7a26267689b66df9d0ace1c73955818db2"},
 "science/kl_metadata.py":{"bytes":13348,"sha256":"deeb900e9a85cbcede3003ee471190906ae1f2feb939d331cceb2c9d3007a913"},
 "science/kl_candidate.py":{"bytes":10348,"sha256":"da8e8d2d4f78acdda7f469412db8f52159c44e72c2d6f519b0b0b8a414712bcd"},
 "science/compressed_projection.py":{"bytes":10335,"sha256":"6137dcc3acf47f1b6b0f61216df9d514983375ac435178671b04a132d0c8c67b"},
 "science/greedy_io.py":{"bytes":3909,"sha256":"4ff8ea05f59a7e08cea6f30ee0717671acc144513d900afbe2cddddd605eed2e"},
 "science/greedy_loader_compat.py":{"bytes":9194,"sha256":"0dbf91e380cfb0aa36fb8f657c302d8ff4da6b956b50503c54e924c4a4ef374b"}}
PROTOCOL_PIN = {"bytes":5391,"sha256":"123faef385f1a7fbd88cd5c372b767aa7cbba84cd094296482136f4cabdeade4"}
FILES = {"new_archive":ARCHIVE_CAP,"producer_receipt":OPERATOR_CAP,"science_freeze":65536,
         "science_protocol":65536,"capsule_json":131072,"capsule_data":26296,"new_texts":4096}
TOKEN_COUNTS = {a+"_"+b:(1 if a == "init" else 32)
                for a in ("init","encode","decode") for b in ("attempted","returned","validated")}
LOAD_COUNTS = {a+"_"+b:1 for a in ("config","model_init","model_to_f32_cpu","safetensors_load","strict_state_load")
               for b in ("attempted","completed")}


def request_contract(request):
    require(type(request) is dict and set(request) == {"schema","run_id","audit_source_freeze_sha256",
            "approved_actual_source","approved_source_archive","files"}, "request_keys")
    require(request["schema"] == "pft.kl-independent-array-audit-request.v1"
            and type(request["run_id"]) is str and 1 <= len(request["run_id"]) <= 96
            and all(c.isascii() and (c.isalnum() or c in "-_") for c in request["run_id"])
            and sha(request["audit_source_freeze_sha256"]), "request_schema_or_identity")
    pin(request["approved_actual_source"],262144)
    pin(request["approved_source_archive"],262144)
    require(type(request["files"]) is dict and set(request["files"]) == set(FILES), "request_input_roster")
    paths = []
    for name,cap in FILES.items():
        spec = request["files"][name]
        require(type(spec) is dict and set(spec) == {"path","identity"}
                and type(spec["path"]) is str and spec["path"].startswith("/"), "request_file_spec")
        pin(spec["identity"],cap)
        paths.append(spec["path"])
    require(len(set(paths)) == len(paths), "request_no_input_aliases")
    fixed = {"capsule_json":CAPSULE_PIN,"capsule_data":BINARY_PIN,"new_texts":TEXT_PIN,
             "science_protocol":PROTOCOL_PIN}
    require(all(request["files"][k]["identity"] == v for k,v in fixed.items()), "fixed_input_identities")
    require(request["files"]["new_archive"]["identity"]["sha256"] !=
            "d229f2aef6c4417fc213a426ccbe70aeae3494fc6c5068fb02470dc0e34f7484", "old_original_npz_archive_forbidden")


def fixed_metadata(raws, request):
    freeze, protocol = parse(raws["science_freeze"]), parse(raws["science_protocol"])
    capsule, texts = parse(raws["capsule_json"]), parse(raws["new_texts"])
    require(type(freeze) is dict and set(freeze) == {"schema","files"}
            and freeze["schema"] == "pft.pythia-kl-source-freeze.v1"
            and type(freeze["files"]) is dict and 1 <= len(freeze["files"]) <= 48, "science_freeze_schema")
    for name,p in freeze["files"].items():
        require(type(name) is str and name and not name.startswith("/") and "\\" not in name
                and all(t not in ("", ".", "..") for t in name.split("/")), "freeze_relative_path")
        pin(p,524288)
    require(all(freeze["files"].get(k) == v for k,v in SCIENCE_PINS.items()), "reviewed_scientific_format_sources")
    require({n for n in freeze["files"] if n.startswith("science/")} == set(SCIENCE_PINS), "complete_science_source_roster")
    mapping = {"SCIENTIFIC_PROTOCOL.json":"science_protocol","data/CAPSULE.json":"capsule_json",
               "data/CAPSULE_DATA.bin":"capsule_data","data/RETENTION_TEXTS_V1.json":"new_texts"}
    require(all(freeze["files"].get(rel) == identity(raws[key]) for rel,key in mapping.items()), "source_input_pins")
    require(protocol["schema"] == "pft.pythia-kl-comparison-protocol.v1"
            and all(protocol["inputs"].get(rel) == freeze["files"][rel] for rel in mapping if rel.startswith("data/")),
            "scientific_input_bindings")
    require(capsule["schema"] == "pft.pythia.kl-reuse-capsule.v1" and capsule["gamma"] == "5001/5000"
            and same(capsule["edited_rows"],list(ROWS)) and type(capsule["eos_id"]) is int and capsule["eos_id"] == 0
            and capsule["data"] == {"path":"CAPSULE_DATA.bin",**BINARY_PIN}, "capsule_policy_and_binary")
    require(capsule["origin_pins"]["old_archive"]["sha256"] == protocol["policy"]["old_archive_sha256"]
            and capsule["origin_pins"]["old_inputs"]["sha256"] == protocol["policy"]["old_input_sha256"], "capsule_prior_provenance")
    targets, expected = capsule["targets"], []
    require(type(targets) is list and len(targets) == 4 and len({t["id"] for t in targets}) == 4, "four_distinct_targets")
    for target in targets:
        prompt, tokens = prefix_ids(target["prompt_ids"]),target["target_ids"]
        require(target["K"] == 3 and type(tokens) is list and len(tokens) == 3
                and tokens[-1] == 0 and all(type(t) is int and t in ROWS for t in tokens)
                and 0 not in tokens[:-1], "target_complete_eos_contract")
        for step,token in enumerate(tokens):
            expected.append({"id":target["id"]+"_step_"+str(step),"sequence_id":target["id"],"step":step,
                             "input_ids":prompt+tokens[:step],"target_id":token})
    keys = ("id","sequence_id","step","input_ids","target_id")
    require(same([{k:r[k] for k in keys} for r in capsule["target_prefixes"]],expected), "frozen_target_prefix_chain")
    old = capsule["target_prefixes"]+capsule["protected_prefixes"]
    require(len(old) == 44 and len(capsule["protected_prefixes"]) == 32
            and len({tuple(prefix_ids(r["input_ids"])) for r in old}) == 44, "old_44_distinct_prefixes")
    require(sum(len(r["input_ids"]) for r in old[:12]) == 120
            and sum(len(r["input_ids"]) for r in old[12:]) == 210, "old_position_counts")
    for row in old:
        require(all(sha(row[k]) for k in ("hidden_sha256","logits_sha256","outside_sha256"))
                and type(row["argmax"]) is int and 0 <= row["argmax"] < 50304, "old_cached_row_metadata")
    require(texts["count"] == 32 and len(texts["prefixes"]) == 32
            and [r["id"] for r in texts["prefixes"]] == ["new"+str(i).zfill(2) for i in range(1,33)]
            and texts["candidate_feedback_allowed"] is False and texts["target_or_protection_fit_allowed"] is False,
            "fixed_new_text_scope")
    return freeze,protocol,capsule,texts


def receipt_contract(receipt, request, freeze, freeze_raw):
    require(receipt["schema"] == "pft.kl-public-supervisor.v1"
            and receipt["status"] in ("completed_passed","completed_with_failed_scientific_gates")
            and receipt["scientific_completed"] is True and receipt["errors"] == []
            and receipt["artifact_errors"] == [] and receipt["complete_evidence_archive"] is True,
            "producer_complete_evidence_required")
    require(receipt["actual_source_before"] == receipt["actual_source_after"] == request["approved_actual_source"]
            and receipt["source_archive"] == request["approved_source_archive"]
            and receipt["source_freeze"] == identity(freeze_raw), "producer_execution_source_pins")
    expected = {**freeze["files"],"SOURCE_FREEZE.json":identity(freeze_raw)}
    require(same(receipt["source_before"],expected) and same(receipt["source_after"],expected)
            and receipt["source_unchanged"] is True, "producer_source_before_after")
    require(set(receipt["phases"]) == {"fetch","science"}, "producer_two_phase_roster")
    for phase,limit in (("fetch",60),("science",480)):
        row = receipt["phases"][phase]
        require(row["child_terminal_received"] is True and type(row["child_exit_code"]) is int
                and row["child_exit_code"] == 0 and row["timed_out"] is False
                and row["cleanup_completed"] is True and row["errors"] == [] and row["cleanup_errors"] == [],
                "producer_owned_terminal_"+phase)
        require(row["complete_child_cost_available"] is True and all(
            type(row[k]) in (int,float) and math.isfinite(row[k]) and row[k] >= 0
            for k in ("whole_child_tree_cpu_seconds","whole_child_tree_wall_seconds","waited_process_peak_rss_kib")),
            "producer_known_child_cost_"+phase)
        b = row["bootstrap_result"]
        require(b["status"] == "entry_completed" and b["entry_exit_code"] == 0
                and b["bootstrap_exit_code"] == 0 and b["errors"] == [] and b["receipt_errors"] == [],
                "producer_bootstrap_complete_"+phase)
    require(receipt["results_archive"] == request["files"]["new_archive"]["identity"], "producer_new_archive_pin")


def new_inputs_contract(inputs, result, texts, capsule, raw):
    require(inputs["schema"] == "pft.pythia-kl-new-retention-inputs.v1"
            and inputs["candidate_feedback_used"] is False and inputs["original_prefix_count"] == 44
            and inputs["eos_id"] == 0 and inputs["model_instances_before_freeze"] == inputs["forwards_before_freeze"] == 0,
            "new_inputs_pre_model_scope")
    rows = inputs["prefixes"]
    require(type(rows) is list and len(rows) == 32, "new_input_count")
    seen = {tuple(r["input_ids"]) for r in capsule["target_prefixes"]+capsule["protected_prefixes"]}
    for row,expected in zip(rows,texts["prefixes"]):
        require(set(row) == {"id","text","input_ids"} and {k:row[k] for k in ("id","text")} == expected,
                "new_text_input_binding")
        key = tuple(prefix_ids(row["input_ids"]))
        require(key not in seen, "new_input_overlap")
        seen.add(key)
    S = sum(len(r["input_ids"]) for r in rows)
    require(32 <= S <= 2048 and inputs["S"] == S and inputs["exact_forward_position_upper_bound"] == 450+3*S,
            "new_position_formula")
    require(same(inputs["tokenizer_counts"],TOKEN_COUNTS) and same(result["tokenizer_counts"],TOKEN_COUNTS),
            "new_tokenizer_counts")
    record = result["new_inputs_before_model"]
    require(type(record["identity"]) is dict and set(record["identity"]) == {"path","bytes","sha256"}
            and record["identity"] == {"path":"RETENTION_INPUTS.json",**identity(raw)}
            and record["S"] == S and record["position_cap"] == 450+3*S
            and record["tokenizer_asset_before"] == record["tokenizer_asset_after"] == inputs["tokenizer_asset_identities"],
            "new_input_path_bearing_identity")
    return S
