"""Finite synthetic component cases; no real model/feature-table execution."""
import ast
import gzip
import json
from pathlib import Path
import struct
import sys
from fractions import Fraction as F
from artifact_binding import Pin, Sidecar, SidecarBinding, digest, load_sidecar, load_parent
from exact_words import ContractError, Counts, FloatToken, decode_word, float_word, public_word, round_binary64, word_float
from semantic_taps import prepare_public, evaluate
from semantic_policy import apply_residual, parent_reference_code, snapshot_plain, verify_loaded_program
from full_tap_binder import checked_world

def run(parent_spec, program_sha256, record_case):
    records = []
    def check(name, action):
        try:
            value = action()
            assert value is True, name
        except BaseException as error:
            record = {"name": name, "passed": False, "error_type": type(error).__name__}
            records.append(record); record_case(record)
            raise
        record = {"name": name, "passed": True}
        records.append(record); record_case(record)
    def rejects(action, exception=ContractError):
        try:
            action()
        except exception:
            return True
        return False
    identity = SidecarBinding("0"*64, "1"*64, "2"*64)
    def make(words, binding=identity, mutate=None):
        header = {"__metadata__": binding.metadata(),
                  "semantic.q12": {"dtype": "F32", "shape": [2, 5], "data_offsets": [0, 40]}}
        if mutate is not None:
            mutate(header)
        encoded = json.dumps(header, separators=(",", ":")).encode()
        encoded += b" "*((-len(encoded)) % 8)
        raw = struct.pack("<Q", len(encoded))+encoded+struct.pack("<10I", *words)
        return raw
    def loaded(words):
        raw = make(words)
        return load_sidecar(raw, Pin(len(raw), digest(raw)), identity)
    zero = [0]*10
    one = 0x3f800000
    check("F32_normal_subnormal_negative_word_lifts", lambda:
          decode_word(one, 32) == 1 and decode_word(1, 32) == F(1, 1 << 149)
          and decode_word(0xbf800000, 32) == -1)
    check("RN64_normal_tie_to_even", lambda:
          round_binary64(F(1)+F(1, 1 << 53)) == 0x3ff0000000000000
          and round_binary64(F(1)+F(3, 1 << 53)) == 0x3ff0000000000002)
    check("RN64_signed_subnormal_ties", lambda:
          round_binary64(F(1, 1 << 1075)) == 0
          and round_binary64(F(3, 1 << 1075)) == 2
          and round_binary64(-F(3, 1 << 1075)) == (1 << 63)|2)
    check("RN64_smallest_normal_boundary", lambda:
          round_binary64(F((1 << 53)-1, 1 << 1075)) == 1 << 52)
    check("RN64_overflow_rejected", lambda: rejects(lambda: round_binary64(F(1 << 1024))))
    check("JSON_decimal_public_binary64", lambda:
          public_word(FloatToken("0.1")) == 0x3fb999999999999a
          and public_word(FloatToken("-1e-999999999999")) == 1 << 63
          and public_word(FloatToken("0e999999999999")) == 0)
    check("JSON_public_overflow_rejected", lambda: rejects(lambda: public_word(FloatToken("1e999999999999"))))
    check("ten_word_sidecar_raw_binding", lambda: loaded(zero).words == tuple(zero))
    raw = make(zero)
    check("sidecar_wrong_full_hash_rejected", lambda: rejects(lambda: load_sidecar(raw, Pin(len(raw), "f"*64), identity)))
    check("sidecar_parent_binding_rejected", lambda: rejects(lambda: load_sidecar(raw, Pin(len(raw), digest(raw)), SidecarBinding("3"*64, "1"*64, "2"*64))))
    check("sidecar_cannot_inject_words_field", lambda: rejects(lambda: Sidecar(raw, Pin(len(raw), digest(raw)), identity, words=(one,)*10), TypeError))
    for flat in (7, 8):
        for word in (one, 0x80000000):
            values = list(zero); values[flat] = word
            check("fixed_zero_%d_%08x_rejected" % (flat, word), lambda values=values: rejects(lambda: loaded(values)))
    for word in (0x7f800000, 0x7fc00000):
        values = list(zero); values[0] = word
        check("nonfinite_%08x_rejected" % word, lambda values=values: rejects(lambda: loaded(values)))
    wrong_shape = make(zero, mutate=lambda h: h["semantic.q12"].update(shape=[True, 10]))
    check("bool_shape_rejected", lambda: rejects(lambda: load_sidecar(wrong_shape, Pin(len(wrong_shape), digest(wrong_shape)), identity)))
    trailing = raw+b"x"
    check("sidecar_trailing_byte_rejected", lambda: rejects(lambda: load_sidecar(trailing, Pin(len(trailing), digest(trailing)), identity)))
    public = {"schema": "joint-current-at-due-fixed-deadline-v1", "deadline": 6,
              "target_tick": 6, "duration": [1.0]*6, "latency_price": 0.5, "id": "synthetic"}
    state = {"terminal": False, "tick": 2, "history": [{"source_tick": 0, "observation_tick": 1, "observation": 1}],
             "pending": {"source_tick": 2, "due_tick": 3}, "broken": True}
    def tap_values():
        count = Counts(128)
        return evaluate(prepare_public(public, count), state, count)
    check("five_exact_causal_taps", lambda: tap_values() == (F(2, 3), F(1, 6), F(1), F(2, 3), F(2)))
    read_state = dict(state, pending=None, broken=False)
    def read_zero():
        count = Counts(128); value = evaluate(prepare_public(public, count), read_state, count)
        return value[2] == value[3] == 0
    check("legal_READ_structural_zero_taps", read_zero)
    invalid_history = dict(state, history=[{"source_tick": 2, "observation_tick": 2, "observation": 1}])
    check("observation_chronology_rejected", lambda: rejects(lambda: evaluate(prepare_public(public, Counts(128)), invalid_history, Counts(128))))
    parent = {"q": [0.0, -0.0, 0.25, 0.5, -0.75, 0.75], "belief": 0.875,
              "mass": [0.5, 0.5], "bank": [0.1], "logit": 1.0}
    def zero_preserved():
        result, trace = apply_residual(parent, loaded(zero), public, state, Counts(128))
        return (trace["parent_q_words"] == trace["result_q_words"]
                and float_word(result["q"][1]) == 1 << 63
                and all(result[k] is parent[k] for k in parent if k != "q"))
    check("zero_residual_exact_q_and_parent_fields", zero_preserved)
    values = list(zero); values[0] = one; values[5] = 0xbf800000
    def head_mapping():
        result, trace = apply_residual(parent, loaded(values), public, state, Counts(128))
        return (trace["residual_exact"] == ["2/3", "-2/3"]
                and float_word(result["q"][1]) == round_binary64(F(2, 3))
                and float_word(result["q"][2]) == round_binary64(F(1, 4)-F(2, 3))
                and all(float_word(result["q"][i]) == float_word(parent["q"][i]) for i in (0, 3, 4, 5)))
    check("head_major_exact_residual_and_unchanged_actions", head_mapping)
    check("producer_snapshot_isolated", lambda:
          snapshot_plain(state) == state and snapshot_plain(state)["history"] is not state["history"])
    # Two synthetic states only. No actual world, raw law, feature table or model is read here.
    world = {"public": public, "states": [state, read_state],
             "masks": [[True]*6, [True]*6], "raw_laws": {}, "root": 0}
    def world_packet(value):
        body = json.dumps(value, separators=(",", ":")).encode()
        packed = gzip.compress(body, mtime=0)
        case = {"states": 2, "root": 0, "public_id": "synthetic", "world": {"bytes": len(packed), "sha256": digest(packed)}}
        return packed, case
    wr, wc = world_packet(world)
    check("synthetic_complete_world_binding", lambda:
          len(checked_world(wr, wc, (0, 1), {0: ((1, 0),), 1: ((2, 1),)})[0]["states"]) == 2)
    truncated = dict(world, states=[state]); tr, tc = world_packet(truncated)
    check("world_state_truncation_rejected", lambda: rejects(lambda: checked_world(tr, tc, (0, 1), {0: ((1, 0),), 1: ((2, 1),)})))
    check("world_missing_comparison_rejected", lambda: rejects(lambda: checked_world(wr, wc, (0, 1), {0: ((1, 0),)})))
    receipt = verify_loaded_program(program_sha256)
    check("actual_loaded_four_source_closure", lambda: receipt["sha256"] == program_sha256 and receipt["live_original_code_checks"] > 0)
    check("wrong_program_closure_rejected", lambda: rejects(lambda: verify_loaded_program("f"*64)))
    bundle = load_parent(parent_spec)
    compiled = parent_reference_code(bundle)
    check("parent_complete_bytes_and_extracted_global_dependencies", lambda: len(compiled) == 3 and "numpy" not in sys.modules)
    source = Path(__file__).parent/"source/semantic_policy.py"
    tree = ast.parse(source.read_bytes())
    wrapper = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "SemanticPolicy")
    predict = next(n for n in wrapper.body if isinstance(n, ast.FunctionDef) and n.name == "predict_with_trace")
    calls = [n for n in ast.walk(predict) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
             and n.func.attr == "predict" and isinstance(n.func.value, ast.Attribute) and n.func.value.attr == "_parent"]
    check("wrapper_source_has_one_parent_predict_call", lambda: len(calls) == 1)
    return {"cases": records, "passed": len(records), "failed": 0, "program_receipt": receipt,
            "actual_parent_constructed": False, "actual_parent_forward_calls": 0,
            "numpy_imported": "numpy" in sys.modules, "full_binder_or_tap_table_calls": 0,
            "real_parameter_candidates_created": 0, "native_owner_verified": False,
            "original_global_budget_evaluated": False, "model_quality_or_NDU_qualified": False}
