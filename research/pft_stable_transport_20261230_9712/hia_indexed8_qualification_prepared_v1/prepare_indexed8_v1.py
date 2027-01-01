"""Materialize hand-literal bytes and source-only requests; never invoke HIA."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENTRY = "q16_cell_index12x128"
NS = "pft971240-q16-indexed8-r4-v1"
ROUTES = [1, 12, 0, 13, 14, 14, 13, 0]
if (ROOT / "actual_v1").exists() or (ROOT / "INPUT_FREEZE_V1.json").exists():
    raise SystemExit("No automatic preparation reentry or overwrite")

def sha(data):
    return hashlib.sha256(data).hexdigest()

def emit(name, value, compact=False):
    data = json.dumps(value, ensure_ascii=False, allow_nan=False,
                      separators=(",", ":") if compact else None,
                      indent=None if compact else 2) + "\n"
    (ROOT / name).write_text(data, encoding="utf-8")
    return {"bytes": len(data.encode()), "sha256": sha(data.encode())}

def pin(name):
    data = (ROOT / name).read_bytes()
    return {"bytes": len(data), "sha256": sha(data)}

def materialize(descriptor):
    if set(descriptor) == {"bytes_hex"}:
        return bytes.fromhex(descriptor["bytes_hex"])
    if set(descriptor) == {"byte_length", "fill_byte"}:
        return bytes([descriptor["fill_byte"]]) * descriptor["byte_length"]
    raise ValueError("unexpected literal descriptor")

def fill(length, byte=0):
    return {"byte_length": length, "fill_byte": byte}

def hexbuf(pattern, times=1):
    return {"bytes_hex": pattern * times}

# Only literal expansion and hashing. Expected results/resources are hand-written.
plus128_centers = "0000800100000000" * 1536
radius_below = "ffffffffffff7f00"
radius_equal = "0000000000008000"
descriptors = [
    [hexbuf("000080c3", 128), fill(12384)],
    [hexbuf("000000c3", 128), hexbuf(plus128_centers + radius_below * 11 + radius_equal)],
    [hexbuf("000000c3", 128), hexbuf(plus128_centers + radius_below * 12)],
    [fill(0), fill(0)],
    [fill(512), fill(0)],
    [fill(512), fill(12384, 255)],
    [hexbuf("00000000" * 127 + "0000c07f"), fill(12384)],
    [hexbuf("00008043", 128), fill(12384)],
]
ids = ["first_cell_at_negative_bound_zero_radius", "last_cell_closed_boundary",
       "all_cells_last_coordinate_outside", "query_size_precedes_body_size",
       "invalid_body_size", "invalid_body_center_cap", "last_query_word_nan_owned",
       "positive_bound_early_miss"]
allocation = [1, 1, 1, 0, 0, 0, 1, 1]
query_words = [128, 128, 128, 0, 0, 0, 128, 128]
stored_words = [128, 128, 128, 0, 0, 0, 127, 128]
distance_words = [128, 1536, 1536, 0, 0, 0, 0, 12]
body_words = [1548, 1548, 1548, 0, 0, 1, 1548, 1548]
cases, oracle_rows = [], []
for i, arguments in enumerate(descriptors):
    buffers = []
    for index, descriptor in enumerate(arguments):
        data = materialize(descriptor)
        buffers.append({"argument": index, "kind": "readbuf", "byte_length": len(data), "sha256": sha(data)})
    expected = {"status": "returned", "values": [ROUTES[i]], "buffers": buffers}
    cases.append({"function": ENTRY, "arguments": arguments, "expected": expected})
    oracle_rows.append({"id": ids[i], "route": ROUTES[i], "buffers": buffers,
                       "allocation_attempts": allocation[i], "allocations": allocation[i],
                       "frees": allocation[i], "owners_created": allocation[i],
                       "owners_dropped": allocation[i], "peak_bytes": 1024 * allocation[i],
                       "loans_started": stored_words[i] + distance_words[i],
                       "loans_ended": stored_words[i] + distance_words[i],
                       "body_words_loaded": body_words[i], "query_words_attempted": query_words[i],
                       "quantized_words_stored": stored_words[i], "distance_coordinates": distance_words[i],
                       "external_bytes": sum(b["byte_length"] for b in buffers), "external_roots": 2})

raw_core = (ROOT / "Q16_CELL_INDEX12X128.core.json").read_bytes()
canonical = json.dumps(json.loads(raw_core), sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False).encode()
if raw_core != canonical + b"\n":
    raise ValueError("Core differs from canonical-plus-LF")
workload = {"schema": "hepta.hia.agent.workload.v2",
            "foreign_buffer_exports": [{"function": ENTRY, "max_buffer_bytes": 12384}],
            "cases": cases, "warmup_iterations": 0, "repetitions": 1}
workload_pin = emit("WORKLOAD_INDEXED8_V1.json", workload, compact=True)
if workload_pin["bytes"] > 65536:
    raise ValueError("workload exceeds normal inline cap")
literal = {"schema": "pft.q16-indexed8.literal-oracle.v1", "entry": ENTRY,
           "source_core_sha256": sha(raw_core), "dimension": 128, "centers": 12,
           "cases": oracle_rows,
           "facts": {"bound": "256", "scale": "65536", "bias": "16777216",
                     "minus128_query_word_le": "000000c3", "minus256_query_word_le": "000080c3",
                     "plus256_query_word_le": "00008043", "quiet_nan_word_le": "0000c07f",
                     "plus128_biased_center_word_le": "0000800100000000",
                     "minus256_biased_center_word_le": "0000000000000000",
                     "minus128_plus128_coordinate_square": "281474976710656",
                     "minus128_plus128_distance128": "36028797018963968",
                     "minus256_plus256_coordinate_square": "1125899906842624",
                     "maximum_accepted_radius": "36028797018963968",
                     "last_cell_prior11_radius": "36028797018963967",
                     "last_cell_radius": "36028797018963968"},
           "expected_method": "hand powers, bounded F32/RNE, first-hit order, guard order, owner/loan transitions",
           "production_evaluator_invocations_to_prepare_expected": 0,
           "allocation_failure_return15_forced": False,
           "middle_indices2_through11_observed": False,
           "real_body_or_real140_executed": False,
           "literal_supports_are_the_real_disjoint_geometry": False}
literal_pin = emit("LITERAL_ORACLE_INDEXED8_V1.json", literal)
plan = json.loads((ROOT / "basis/REQUEST_SEQUENCE_INLINE2_V1.json").read_text())
replacements = {"pft971240-q16-gate-inline2-v1": NS,
                "Q16_DISTANCE_GATE12X128.core.json": "Q16_CELL_INDEX12X128.core.json",
                "WORKLOAD_INLINE2_V1.json": "WORKLOAD_INDEXED8_V1.json",
                "q16_distance_gate12x128": ENTRY,
                "pft.q16.gate-inline2.request-sequence.v1": "pft.q16.indexed8.request-sequence.v1"}

def replace_tree(value):
    if isinstance(value, str):
        for old, new in replacements.items():
            value = value.replace(old, new)
        return value
    if isinstance(value, list):
        return [replace_tree(v) for v in value]
    if isinstance(value, dict):
        return {replace_tree(k): replace_tree(v) for k, v in value.items()}
    return value

plan = replace_tree(plan)
plan.update(source_core_git_blob="495c92af20601c5ebf97877857eeb9e5b05f09c6",
            raw_core_sha256=sha(raw_core), canonical_sha256=sha(canonical), canonical_bytes=len(canonical),
            independent_from_boolean_inline2=True, status="PREPARED_NOT_SUBMITTED")
plan["old_inline2_actual"] = {"commit": "04650951695c9f31ec0d35a14ff282ec7eeb4143",
    "context": "ctx-dd528d6013b84aefa0a1f7b5d9fdbac5", "no_replay": True,
    "bindings_context_blob": "65cb5906d3bdf4aa33e0720cd36d468697653074",
    "bindings_evaluate_blob": "673e1ba3919c4fa86021d912cc88e42ee5dd5a12"}
plan["expected_call_counts"].update(reference_top_level_calls=16, native_top_level_calls=16,
                                    internal_quantizer_calls_all_roles=2560)
plan["scope"] = {"cases": 8, "hand_literal": True, "expected_return": ROUTES,
    "new_indexed_core_unchanged": True, "gate140_executed": False, "real_patch_or_model_invocations": 0,
    "all_input_native_proof": False, "capture_path_gap_unchanged": True, "forced_allocation_failure": False,
    "indexed_returns_observed": [1, 12], "journal_before_after_every_rpc": True}
plan["client_journal"] = {"required": True, "exclusive_initial_marker": True,
    "max_bytes": 33554432, "max_files": 192, "path": str(ROOT / "actual_v1"),
    "no_reentry_or_automatic_resume": True}
new_pins = {"Q16_CELL_INDEX12X128.core.json": pin("Q16_CELL_INDEX12X128.core.json"),
            "WORKLOAD_INDEXED8_V1.json": workload_pin}
for row in plan["sequence"]:
    if row["step"] in ("core_artifact", "workload_artifact"):
        placeholder = row["arguments"]["source"]["text"]
        identity = new_pins[placeholder["$file_utf8"]]
        placeholder.update(identity)
        row["accept"]["artifact_sha256"] = identity["sha256"]
        row["accept"]["byte_length"] = str(identity["bytes"])
    if row["step"] == "evaluate":
        row["accept"]["then"] = ("Retain original measurements and private full ledger. Exactly 8 hand-literal cases "
            "must match both VM and both native roles, with both readbuf snapshots unchanged. Exactly 8 measured "
            "calls per role, 0 warmup/1 repetition, original image/Core/workload identities and terminal. "
            "This does not execute gate140, the real support body or the 12-patch model caller.")
plan_pin = emit("REQUEST_SEQUENCE_INDEXED8_V1.json", plan)
pins = {name: pin(name) for name in ("Q16_CELL_INDEX12X128.core.json", "WORKLOAD_INDEXED8_V1.json",
    "LITERAL_ORACLE_INDEXED8_V1.json", "OBJECTIVE_FINITE_OBSERVATION_V1.json", "COST_POLICY_V1.json",
    "REQUEST_SEQUENCE_INDEXED8_V1.json")}
emit("INPUT_FREEZE_V1.json", {"schema": "pft.q16-indexed8.input-freeze.v1", "files": pins,
    "canonical_core": {"bytes": len(canonical), "sha256": sha(canonical)},
    "source_materialization_only": True, "core_or_vm_or_native_or_model_calls": 0})
emit("BYTE_PREPARATION_RECEIPT_V1.json", {"schema": "pft.q16-indexed8.byte-preparation.v1",
    "byte_materializations": 16, "expected_routes": ROUTES, "workload": workload_pin,
    "literal": literal_pin, "plan": plan_pin,
    "expanded_external_bytes_per_role": sum(row["external_bytes"] for row in oracle_rows),
    "external_bytes_across_four_roles": 4 * sum(row["external_bytes"] for row in oracle_rows),
    "internal_quantizer_calls_across_four_roles": 4 * sum(query_words),
    "vm_loans_started_expected_across_two_roles": 2 * sum(row["loans_started"] for row in oracle_rows),
    "all_counts_are_preexecution_bounds_not_timings": True, "scientific_execution_calls": 0})
print(json.dumps({"status": "SOURCE_AND_LITERAL_BYTES_PREPARED", "pins": pins,
    "external_bytes": sum(row["external_bytes"] for row in oracle_rows),
    "new_hia_mutations": 0, "core_or_vm_or_native_or_model_calls": 0}, indent=2))
