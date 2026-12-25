"""Consume the fixed completed buffer proof; do not rerun any old query."""
from hashlib import sha256
import json
from .hia_safe_core import require

PLAN_BYTES = 11675
PLAN_SHA256 = "c8ced50893c36192bd140fda2f25a8980320e8dd87c212edcc603bd6288ef0bb"
NAMES = (
    "B01_actual_two_body_binding", "B02_fourteen_buffer_obligations",
    "B03_saved_query_custody", "B04_changed_retained_image",
    "B05_missing_loader_premise", "B06_no_whole_affine_promotion",
    "B07_reversed_read_byte_order", "B08_abort_rollback_loses_written_prefix",
    "B09_seven_byte_Core_loop", "B10_abort_mutates_result_byte",
)


def consume_buffer_evidence(plan_raw, read_original, subject, ledger, checkpoint):
    """read_original(root, relative, limit) is supplied by the existing bounded IO."""
    ledger.update(complete=False, reads_started=0, reads_returned=0,
                  returned_bytes=0, query_result_pairs=0,
                  previous_solver_checks_replayed=0, internal_failed_read_bytes_unknown=False)
    try:
        require(type(plan_raw) is bytes and len(plan_raw) == PLAN_BYTES
                and sha256(plan_raw).hexdigest() == PLAN_SHA256, "tail fixed evidence plan")
        plan = json.loads(plan_raw)
        pins, root = plan["files"], plan["original_root"]
        require(plan["schema"] == "ndu.affine-publish-tail.retained-buffer-evidence.v1"
                and len(pins) == plan["files_count"] == 39
                and sum(p["bytes"] for p in pins.values()) == plan["bytes_per_pass"] == 619419,
                "tail complete retained original inventory")
        raw = {}
        for name, pin in sorted(pins.items()):
            require(name and not name.startswith("/") and ".." not in name.split("/"),
                    "tail fixed evidence relative path")
            checkpoint()
            ledger["reads_started"] += 1
            try:
                data = read_original(root, name, pin["bytes"]+1)
            except BaseException:
                ledger["internal_failed_read_bytes_unknown"] = True
                raise
            require(type(data) is bytes, "tail retained reader bytes")
            ledger["reads_returned"] += 1
            ledger["returned_bytes"] += len(data)
            require(len(data) == pin["bytes"]
                    and sha256(data).hexdigest() == pin["sha256"],
                    "tail retained whole-file identity:"+name)
            raw[name] = data
            checkpoint()
        manifest = json.loads(raw["OUTPUT_MANIFEST.json"])
        listed = {row["path"]: {"bytes":row["bytes"], "sha256":row["sha256"]}
                  for row in manifest["files"]}
        require(len(listed) == len(manifest["files"]) == 38
                and listed == {n:p for n,p in pins.items() if n != "OUTPUT_MANIFEST.json"}
                and manifest["manifest_excludes_itself"] is True
                and manifest["bytes"] == sum(p["bytes"] for p in listed.values()),
                "tail original complete output manifest")
        proof, result = json.loads(raw["BUFFER_PROOF.json"]), json.loads(raw["RESULT.json"])
        require(proof["schema"] == "hepta.hia.affine-buffer-word-validation.v1"
                and proof["profile"] == "hia.affine-retained-flat.buffer-words.x86_64.v1"
                and proof["complete"] is proof["local_ok"] is True
                and proof["status"] == "smt_validated_local" and proof["phase"] == "complete"
                and proof["first_error"] is None, "tail completed original buffer proof")
        for key in ("full_source_sha256", "canonical_core_sha256"):
            require(proof["subject"][key] == plan[key] == subject[key],
                    "tail same actual source and Core:"+key)
        require(proof["subject"]["full_flat_image_sha256"] ==
                plan["full_flat_image_sha256"] == subject["full_image_sha256"],
                "tail same complete actual image")
        require(proof["source_identity"] == proof["source_identity_after"] ==
                plan["expected_source_identity"] and
                proof["solver"] == proof["solver_after"] == plan["expected_solver"],
                "tail original source and solver identities")
        require(result["source_revision"] == 4 and result["passed"] is True
                and result["first_error"] is None and result["cleanup_errors"] == [],
                "tail completed original finite qualification")
        for key in ("source_before_after_equal", "input_before_after_equal",
                    "compiler_before_after_equal", "inherited_before_after_equal"):
            require(result[key] is True, "tail original closing identity:"+key)
        cases = result["cases"]
        require([c["name"] for c in cases] == list(NAMES)
                and all(c["attempted"] is c["passed"] is True and c["status"] == "passed"
                        for c in cases), "tail exact ten retained finite cases")
        require(result["new_solver_checks"] == {"answers":{"sat":6,"unknown":0,"unsat":12},
                "planned_max":18,"returned":18,"started":18},
                "tail original eighteen actual checks")
        rows = [("queries/", q) for q in proof["obligations"]]
        rows += [("counterexamples/", c["query"]) for c in cases[6:]]
        require(len(proof["obligations"]) == 14 and len(rows) == 18,
                "tail complete original main and negative queries")
        seen = set()
        for prefix, q in rows:
            checkpoint()
            name = prefix+q["query_file"]
            require(name not in seen and name in raw, "tail unique fixed query")
            seen.add(name)
            require(q["started"] is q["returned"] is q["solver_assertions_equal"] is True
                    and q["serialization_complete"] is True and q["result"] == q["expected"]
                    and q["result"] in ("sat", "unsat")
                    and len(raw[name]) == q["query_bytes"] == q["serialized_bytes"]
                    and sha256(raw[name]).hexdigest() == q["query_sha256"]
                    and json.loads(raw[name+".result.json"]) == q,
                    "tail exact original query and separate solver result")
            ledger["query_result_pairs"] += 1
        require([b["function"] for b in proof["bodies"]] == ["f1", "f3"]
                and all(b["completed"] is b["core"]["complete"] is b["machine"]["complete"]
                        is b["specification"]["complete"] is True for b in proof["bodies"]),
                "tail complete retained source/machine/specification models")
        require(proof["bodies"][1]["subject"]["range"] == subject["call"]["range"]
                and proof["bodies"][1]["subject"]["text_sha256"] ==
                subject["call"]["text_sha256"], "tail exact retained f3 summary range")
        for key in ("whole_affine_lowering_refinement",
                    "machine_checked_hardware_ISA_refinement", "production_adoption_authority",
                    "serialized_receipt_authorizes_execution"):
            require(proof[key] is False, "tail prior scope cannot be promoted:"+key)
        ledger.update(complete=True, retained_files=39, retained_queries=18,
                      f3_range=[10329,11252], current_caller_preconditions_still_required=True)
        return {"plan_sha256":PLAN_SHA256, "proof_sha256":pins["BUFFER_PROOF.json"]["sha256"],
                "canonical_core_sha256":plan["canonical_core_sha256"],
                "full_image_sha256":plan["full_flat_image_sha256"],
                "retained_source_identity":plan["expected_source_identity"],
                "retained_solver":plan["expected_solver"],
                "old_H_report_source":plan["reported_H_source"],
                "old_H_report":plan["reported_H"], "complete":True,
                "whole_affine_proved":False, "production_adoption_authority":False}
    except BaseException as exc:
        ledger["first_error"] = {"type":type(exc).__name__, "message":str(exc)}
        raise

