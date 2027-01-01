"""Pure byte-selection replay. Original archive extraction is a separate, pending binding.
No model, tokenizer, array library, floating-point logit decode or file I/O.
"""
import json
import cell_gate_core as core

V = 50304
HBYTES = 512
LBYTES = 4*V
ROWS = (0, 2502, 4797)
REPORT_CAP = 262144


def pin_check(raw, expected, size):
    core.need(type(raw) is bytes and len(raw) == size and
              type(expected) is dict and set(expected) == {"bytes", "sha256"} and
              type(expected["bytes"]) is int and expected["bytes"] == size and
              type(expected["sha256"]) is str and len(expected["sha256"]) == 64 and
              all(c in "0123456789abcdef" for c in expected["sha256"]) and
              core.identity(raw) == expected, "REPLAY_RAW_PIN")


def outside_equal(left, right):
    start = 0
    for row in ROWS:
        if left[4*start:4*row] != right[4*start:4*row]:
            return False
        start = row+1
    return left[4*start:] == right[4*start:]


def replay_raw_pairs(body, body_pin, construction, pairs, bindings, trace):
    """Select 64 complete original parent/candidate rows using the frozen integer rule.

    bindings are a separately frozen 64-record projection of the completed
    retention64 experiment, including exact byte pins and its original gate
    booleans. This function checks those bindings, but does not authenticate an
    unprovided original archive/outer receipt. Root must review that later binding.
    Inherited candidate booleans are not newly calculated metrics.
    """
    core.need(type(trace) is dict and not trace, "EMPTY_REPLAY_TRACE")
    trace.update(status="entered", integer={}, pairs_attempted=0, pairs_validated=0,
                 hidden_byte_comparisons=0, outside_byte_comparisons=0,
                 bytes_hashed=0, selected_full_logit_bytes=0, records=[],
                 model_calls=0, tokenizer_calls=0, numeric_logit_decodes=0,
                 native_gated_module_executed=False)
    try:
        gate = core.load_gate(body, body_pin, construction)
        core.need(type(pairs) is list and type(bindings) is list and
                  len(pairs) == len(bindings) == 64, "FIXED_64_REPLAY")
        core.begin(trace["integer"], "replay")
        selected = [bytearray(), bytearray()]
        hidden_rows = bytearray()
        seen_ids = set()
        for index, (pair, binding) in enumerate(zip(pairs, bindings)):
            trace["pairs_attempted"] += 1
            core.need(type(pair) is dict and set(pair) == {
                "parent_hidden", "candidate_hidden", "parent_logits", "candidate_logits"},
                "PAIRED_BYTES_SCHEMA")
            core.need(type(binding) is dict and set(binding) == {
                "index", "id", "input_ids", "raw", "original_candidate_gate"} and
                type(binding["index"]) is int and binding["index"] == index and
                type(binding["id"]) is str and binding["id"].isascii() and
                binding["id"] == f"ret64_{index//8+1:02d}_{index%8+1:02d}" and
                binding["id"] not in seen_ids and
                type(binding["input_ids"]) is list and 8 <= len(binding["input_ids"]) <= 32 and
                all(type(v) is int and 0 < v < V for v in binding["input_ids"]) and
                type(binding["raw"]) is dict and set(binding["raw"]) == set(pair),
                "REPLAY_BINDING_SCHEMA")
            seen_ids.add(binding["id"])
            old_gate = binding["original_candidate_gate"]
            core.need(type(old_gate) is dict and set(old_gate) == {
                "strict_difference_at_most_1_over_5000", "argmax_unchanged", "passed"} and
                all(type(value) is bool for value in old_gate.values()) and
                old_gate["passed"] is (old_gate["strict_difference_at_most_1_over_5000"] and
                                       old_gate["argmax_unchanged"]), "INHERITED_GATE_SCHEMA")
            for name, raw in pair.items():
                size = HBYTES if name.endswith("hidden") else LBYTES
                pin_check(raw, binding["raw"][name], size)
                trace["bytes_hashed"] += len(raw)
            trace["hidden_byte_comparisons"] += 1
            core.need(pair["parent_hidden"] == pair["candidate_hidden"], "PAIRED_HIDDEN_CHANGED")
            trace["outside_byte_comparisons"] += 1
            core.need(outside_equal(pair["parent_logits"], pair["candidate_logits"]),
                      "PAIRED_OUTSIDE_LOGITS_CHANGED")
            record = {"index": index, "id": binding["id"],
                      "input_ids": binding["input_ids"], "gate": None,
                      "original_candidate_gate": dict(old_gate), "completed": False}
            trace["records"].append(record)
            decision = core.route(pair["parent_hidden"], gate, trace["integer"])
            record["gate"] = decision
            candidate = decision["route"] == 1
            chosen = pair["candidate_logits"] if candidate else pair["parent_logits"]
            selected[index//32].extend(chosen)
            hidden_rows.extend(pair["parent_hidden"])
            trace["selected_full_logit_bytes"] += len(chosen)
            record.update(completed=True, selected_logits=core.identity(chosen),
                selected_equals_parent_full_bytes=chosen == pair["parent_logits"],
                selected_strict_gate=(old_gate["strict_difference_at_most_1_over_5000"] if candidate else True),
                selected_argmax_unchanged=(old_gate["argmax_unchanged"] if candidate else True),
                selected_retention_passed=(old_gate["passed"] if candidate else True),
                metric_scope=("inherits separately pinned original candidate metrics" if candidate
                              else "complete selected bytes equal parent; difference and real KL exactly zero"))
            trace["pairs_validated"] += 1
        core.need(len(selected[0]) == len(selected[1]) == 32*LBYTES and
                  len(hidden_rows) == 64*HBYTES and
                  trace["integer"]["queries_returned"] == 64, "REPLAY_COMPLETE_SHAPES")
        payloads = {"SELECTED_A_LOGITS.f32le": bytes(selected[0]),
                    "SELECTED_B_LOGITS.f32le": bytes(selected[1]),
                    "SELECTED_HIDDEN.f32le": bytes(hidden_rows)}
        trace["integer"]["status"] = trace["status"] = "completed"
        passes = sum(r["selected_retention_passed"] for r in trace["records"])
        report = {"schema": "pft.cell-gate.raw-pair-replay.v1", "completed": True,
                  "status": "completed_passed" if passes == 64 else "completed_negative",
                  "rule_sha256": core.RULE_SHA, "numeric_body": body_pin,
                  "selected_retention_passes": passes, "all_selected_retention": passes == 64,
                  "candidate_routes": sum(r["gate"]["route"] for r in trace["records"]),
                  "records": trace["records"],
                  "trace": {k:v for k,v in trace.items() if k != "records"},
                  "outputs": {k:core.identity(v) for k,v in payloads.items()},
                  "original_archive_admission": "external pending binding, not validated by this pure API",
                  "model_calls": 0, "native_gated_module_executed": False,
                  "rule_tuning": False, "population_generalization": False}
        encoded = (json.dumps(report, sort_keys=True, ensure_ascii=True, allow_nan=False,
                              separators=(",", ":"))+"\n").encode()
        core.need(len(encoded) <= REPORT_CAP, "FULL_REPLAY_REPORT_CAP")
        return payloads, report
    except BaseException as exc:
        trace["status"] = "failed"
        trace["error_type"] = type(exc).__name__
        trace["error_code"] = getattr(exc, "code", None)
        trace["error_detail"] = getattr(exc, "detail", None)
        raise
