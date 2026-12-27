#!/usr/bin/env python3
"""Deterministic synthetic interface checks; no Laya rows or model calls."""
import argparse
import base64
import copy
import hashlib
import json
import pathlib
import struct
import time
import paired_price_replay as api


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def blob(text):
    data = text.encode()
    return {"sha256": hashlib.sha256(data).hexdigest(),
            "bytes_base64": base64.b64encode(data).decode()}


def fixture():
    models = {}
    for role in api.ROLES:
        models[role] = {"candidate_id": role, "manifest_sha256": sha(role + "manifest"),
                        "adapter_sha256": sha(role + "adapter"), "base_sha256": sha("base"),
                        "source_bundle_sha256": sha("source"), "input_profile": "synthetic-input",
                        "calibration_sha256": sha(role + "calibration"),
                        "all_task_parameter_bytes_bound": True}
    protocol = {"schema": "hepta.wsp.price-pair-protocol.v1", "task": "PRICE7", "max_rows": 3,
                "asof_ms": 1000, "fit_end_ms": 100, "fit_end_evidence_sha256": sha("fit-end"),
                "extractor_sha256": sha("extractor"), "coverage_audit_sha256": sha("coverage"),
                "target_definition_sha256": sha("synthetic-target"), "horizon_ms": 10,
                "instruments": ["SYNTHETIC"], "model_bindings": models,
                "channels": list(api.CHANNELS), "selection": "FIRST_BY_ANCHOR_INSTRUMENT_ROW_KEY",
                "statistical_claim": "DESCRIPTIVE_ONLY"}
    rows, label_rows = [], []
    for n, anchor in enumerate((110, 115, 200, 250)):
        key = "synthetic-" + str(n)
        label = {"row_key": key, "class_index": 0, "target_definition_sha256": sha("synthetic-target"),
                 "label_source_sha256": sha(key + "label-source"), "label_available_ms": anchor + 12}
        label_rows.append(label)
        rows.append({"row_key": key, "task": "PRICE7", "instrument": "SYNTHETIC",
                     "anchor_ms": anchor, "input_start_ms": anchor - 2, "input_end_ms": anchor,
                     "input_known_at_ms": anchor, "target_end_ms": anchor + 10,
                     "label_available_ms": anchor + 12, "label_commitment_sha256": api.digest(label),
                     "raw_observation": blob(key + "raw"),
                     "model_inputs": {role: {"profile": "synthetic-input", "bytes": blob(key + "input")}
                                      for role in api.ROLES},
                     "source_event_sha256s": [sha(key + "event")], "provenance_sha256": sha(key + "source")})
    corpus = {"schema": "hepta.wsp.identity-only-price-corpus.v1", "extractor_sha256": sha("extractor"),
              "coverage_audit_sha256": sha("coverage"), "rows": rows}
    ledger = {"schema": "hepta.wsp.exposure-ledger.v1", "coverage_audit_sha256": sha("coverage"),
              "coverage": {key: True for key in ("all_ancestor_fit_presentations", "calibration_and_measurement_rows",
                           "rolled_back_or_rejected_fit_rows", "previous_quality_or_selection_reads",
                           "all_source_events_and_target_intervals")}, "rows": []}
    return protocol, corpus, ledger, label_rows


def exposure(row):
    return {"row_key": row["row_key"], "instrument": row["instrument"],
            "raw_observation_sha256": row["raw_observation"]["sha256"],
            "model_input_sha256s": [v["bytes"]["sha256"] for v in row["model_inputs"].values()],
            "source_event_sha256s": row["source_event_sha256s"],
            "support_start_ms": row["input_start_ms"], "support_end_ms": row["target_end_ms"],
            "provenance_sha256": row["provenance_sha256"]}


def words(values):
    return [struct.pack("<d", v).hex() for v in values]


def check_all():
    names = []
    def check(name, condition):
        assert condition, name
        names.append(name)
    def rejected(name, callback):
        try:
            callback()
        except (ValueError, TypeError):
            names.append(name)
            return
        raise AssertionError(name + " was not refused")
    p, c, e, labels = fixture()
    frozen = api.freeze(p, c, e)
    check("fixed earliest three and budget", [r["row_key"] for r in frozen["rows"]] ==
          ["synthetic-0", "synthetic-1", "synthetic-2"] and frozen["capped_count"] == 1)
    check("overlapping support stays one dependence component", frozen["dependence_components"] ==
          [["synthetic-0", "synthetic-1"], ["synthetic-2"]])
    check("freeze is deterministic", api.freeze(p, c, e) == frozen)
    bad = copy.deepcopy(c); bad["rows"][0]["probabilities"] = [1]
    rejected("freeze refuses quality field", lambda: api.freeze(p, bad, e))
    bad = copy.deepcopy(e); bad["coverage"]["all_ancestor_fit_presentations"] = False
    rejected("incomplete ancestry ledger", lambda: api.freeze(p, c, bad))
    bad = copy.deepcopy(p); bad["model_bindings"]["parent"]["all_task_parameter_bytes_bound"] = False
    rejected("missing actual parent parameter used by task", lambda: api.freeze(bad, c, e))
    bad = copy.deepcopy(p); bad["task"] = "ACT2"
    rejected("ACT cannot borrow PRICE label semantics", lambda: api.freeze(bad, c, e))
    bad = copy.deepcopy(c); bad["rows"][0]["model_inputs"]["parent"]["bytes"]["sha256"] = sha("wrong")
    rejected("complete input mismatch", lambda: api.freeze(p, bad, e))
    bad = copy.deepcopy(c); bad["rows"][0]["input_known_at_ms"] = 111
    rejected("future-known input", lambda: api.freeze(p, bad, e))
    bad = copy.deepcopy(c); bad["rows"][0]["target_end_ms"] += 1
    rejected("changed target horizon", lambda: api.freeze(p, bad, e))
    bad = copy.deepcopy(c); bad["rows"][1]["row_key"] = bad["rows"][0]["row_key"]
    rejected("duplicate source row key", lambda: api.freeze(p, bad, e))
    rejected("duplicate JSON key", lambda: api.strict_load('{"a":1,"a":2}'))
    rejected("nonfinite JSON", lambda: api.strict_load('{"a":NaN}'))
    # Independent leakage channels, including a changed row id for identical raw input.
    original = exposure(c["rows"][0])
    for channel, field in (("exposed_row_identity", "row_key"), ("exposed_raw_input", "raw_observation_sha256"),
                           ("exposed_complete_model_input", "model_input_sha256s"),
                           ("exposed_source_event", "source_event_sha256s")):
        other = copy.deepcopy(exposure(c["rows"][3]))
        other.update({"support_start_ms": 1, "support_end_ms": 2})
        other[field] = original[field]
        ledger = copy.deepcopy(e); ledger["rows"] = [other]
        found = api.freeze(p, c, ledger)
        check(channel, any(r["row_key"] == "synthetic-0" and channel in r["reasons"] for r in found["rejected"]))
    ledger = copy.deepcopy(e); other = copy.deepcopy(original)
    other.update({"row_key": "other", "raw_observation_sha256": sha("otherraw"),
                  "model_input_sha256s": [sha("otherview")], "source_event_sha256s": [sha("otherevent")]})
    ledger["rows"] = [other]
    check("support overlap exclusion", len(api.freeze(p, c, ledger)["rejected"]) == 2)
    bad = copy.deepcopy(c); bad["rows"][1]["raw_observation"] = bad["rows"][0]["raw_observation"]
    check("different row ids do not bypass input deduplication", api.freeze(p, bad, e)["rejected"][0]["row_key"] == "synthetic-1")
    bad = copy.deepcopy(p); bad["fit_end_ms"] = 110
    check("fit completion is strict", "not_after_fit_completion" in api.freeze(bad, c, e)["rejected"][0]["reasons"])
    bad = copy.deepcopy(p); bad["asof_ms"] = 121
    check("immature labels excluded", len(api.freeze(bad, c, e)["rows"]) == 0)
    label_doc = {"schema": "hepta.wsp.frozen-price-labels.v1", "freeze_sha256": frozen["freeze_sha256"], "rows": labels[:3]}
    receipt_doc = {"schema": "hepta.wsp.saved-paired-price-receipts.v1", "freeze_sha256": frozen["freeze_sha256"], "rows": []}
    for row in frozen["rows"]:
        for role in api.ROLES:
            raw = [.5, .5, 0, 0, 0, 0, 0] if role == "parent" else [.75, .25, 0, 0, 0, 0, 0]
            final = [.5, .5, 0, 0, 0, 0, 0] if role == "parent" else [.25, .75, 0, 0, 0, 0, 0]
            receipt_doc["rows"].append({"row_key": row["row_key"], "role": role,
                "model_binding_sha256": api.digest(p["model_bindings"][role]),
                "model_input_sha256": row["model_input_sha256s"][role],
                "source_receipt_sha256": sha(row["row_key"] + role + "receipt"),
                "channels": {"raw": words(raw), "frozen_output": words(final)}, "status": "complete"})
    result = api.score(p, frozen, label_doc, receipt_doc)
    check("exact raw Brier gain", result["summaries"]["raw"]["mean_candidate_brier_gain"]["numerator"] == "3"
          and result["summaries"]["raw"]["mean_candidate_brier_gain"]["denominator"] == "8")
    check("retain adverse fixed calibration outcome", result["summaries"]["frozen_output"]["mean_candidate_brier_gain"]["numerator"] == "-5")
    check("no independence or promotion claim", not result["independence_proved"] and not result["promotion_authorized"])
    for name, mutate in (
        ("missing paired output", lambda r: r["rows"].pop()),
        ("failed output is not silently dropped", lambda r: r["rows"][0].update(status="failed")),
        ("other model output", lambda r: r["rows"][0].update(model_binding_sha256=sha("wrong"))),
        ("other complete input", lambda r: r["rows"][0].update(model_input_sha256=sha("wrong"))),
        ("duplicate output", lambda r: r["rows"].append(copy.deepcopy(r["rows"][0]))),
        ("NaN probability", lambda r: r["rows"][0]["channels"]["raw"].__setitem__(0, "010000000000f87f")),
        ("invalid probability mass", lambda r: r["rows"][0]["channels"].update(raw=words([0] * 7)))):
        bad = copy.deepcopy(receipt_doc); mutate(bad)
        rejected(name, lambda bad=bad: api.score(p, frozen, label_doc, bad))
    bad = copy.deepcopy(label_doc); bad["rows"][0]["class_index"] = 1
    rejected("post-freeze target change", lambda: api.score(p, frozen, bad, receipt_doc))
    bad = copy.deepcopy(frozen); bad["rows"].pop()
    rejected("post-freeze cohort change", lambda: api.score(p, bad, label_doc, receipt_doc))
    return {"status": "passed", "checks": len(names), "check_names": names,
            "synthetic_records": 4, "actual_Laya_records": 0, "new_model_calls": 0,
            "new_GPU_calls": 0, "new_worlds": 0, "quality_conclusion": None}


def main():
    parser = argparse.ArgumentParser(); parser.add_argument("--out", required=True); args = parser.parse_args()
    start_cpu, start_wall = time.process_time(), time.monotonic()
    result = check_all()
    result.update({"schema": "hepta.wsp.paired-price-interface-qualification.v1",
                   "CPU_seconds": time.process_time() - start_cpu, "wall_seconds": time.monotonic() - start_wall,
                   "source_pins": {name: hashlib.sha256(pathlib.Path(__file__).with_name(name).read_bytes()).hexdigest()
                                   for name in ("paired_price_replay.py", "qualify_pairing_contract.py")}})
    with pathlib.Path(args.out).open("x") as stream:
        json.dump(result, stream, sort_keys=True, indent=2); stream.write("\n")
    print(json.dumps({key: result[key] for key in ("status", "checks", "CPU_seconds", "wall_seconds")}))


if __name__ == "__main__":
    main()
