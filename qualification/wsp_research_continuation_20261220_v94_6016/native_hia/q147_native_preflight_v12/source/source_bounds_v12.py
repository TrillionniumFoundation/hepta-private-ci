"""Source-only finite CFG bound; never imports or executes HIA/model code."""
from pathlib import Path
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent
CORE = ROOT / "generated_revision02/q147_exact_preflight_v12.core.json"
VISITS = {
    "entry": 1, "header": 1,
    "clear_work": 1025, "clear_work_body": 1024,
    "clear_certificate": 81, "clear_certificate_body": 80,
    "scan_network": 4325, "scan_network_body": 4324,
    "scan_network_finite": 4324, "scan_network_next": 4324,
    "scan_center": 148, "scan_center_body": 147, "scan_center_next": 147,
    "q_loop": 148, "decode_q": 147,
    "product": 441, "add_head": 9 * 441, "add_body": 8 * 441,
    "add_tail": 257 * 441, "add_tail_body": 256 * 441,
    "product_done": 441, "product_next": 441, "q_next": 147,
    "subtract": 265, "subtract_body": 264, "subtract_done": 1,
    "pack": 67, "pack_body": 66,
    "compare_radius": 265, "compare_radius_body": 264, "compare_radius_equal": 264,
    "finish": 1, "bad_extent": 1, "bad_header": 1,
}
raw = CORE.read_bytes()
document = json.loads(raw)
if document["schema"] != "hepta.hia.program.v9" or len(document["functions"]) != 1:
    raise ValueError("fixed single primitive function required")
fn = document["functions"][0]
blocks = {b["id"]: b for b in fn["blocks"]}
if len(blocks) != len(fn["blocks"]) or set(blocks) != set(VISITS):
    raise ValueError("finite CFG proof inventory differs")
global_names = set()
all_defs = []
for b in fn["blocks"]:
    local = {}
    for p in b["params"]:
        if p["name"] in global_names:
            raise ValueError("duplicate SSA parameter")
        local[p["name"]] = p["type"]
        global_names.add(p["name"])
        all_defs.append(p)
    for op in b["ops"]:
        if op["op"] in {"call", "buffer.new", "buffer.try_new", "borrow.read", "borrow.mut"}:
            raise ValueError("proof is for one leaf with no allocation/internal loan creation")
        if any(a not in local for a in op["args"]):
            raise ValueError("Core block not closed")
        for p in op["out"]:
            if p["name"] in global_names:
                raise ValueError("duplicate SSA result")
            local[p["name"]] = p["type"]
            global_names.add(p["name"])
            all_defs.append(p)
    t = b["term"]
    if t["op"] == "ret":
        if len(t["values"]) != 1 or local[t["values"][0]] != "u32":
            raise ValueError("fixed status return")
        edges = []
    elif t["op"] == "jump":
        edges = [t]
    elif t["op"] == "branch":
        if local[t["cond"]] != "bool":
            raise ValueError("branch type")
        edges = [t["then"], t["else"]]
    else:
        raise ValueError("unexpected terminator")
    for edge in edges:
        target = blocks[edge["target"]]
        if edge["target"] == "entry" or len(edge["args"]) != len(target["params"]):
            raise ValueError("entry/backedge or arity")
        if any(local[a] != p["type"] for a, p in zip(edge["args"], target["params"])):
            raise ValueError("closed edge types")
# Pinned _Runtime.invoke ticks once at function entry, once per op and term.
# None of the opcodes here has the bulk-operation per-byte charging path.
rows = [{"block": b["id"], "maximum_visits": VISITS[b["id"]], "ops_per_visit": len(b["ops"]),
         "op_plus_terminator_ticks": VISITS[b["id"]] * (len(b["ops"]) + 1)}
        for b in fn["blocks"]]
ticks = 1 + sum(r["op_plus_terminator_ticks"] for r in rows)
words = lambda p: 2 if p["type"] in {"readbuf", "mutbuf"} else 1
value_words = sum(words(v) for v in all_defs)
edge_words = max(sum(words(v) for v in b["params"]) for b in fn["blocks"])
frame = (8 + 8 * (value_words + edge_words + 1 + 1 + 4) + 15) & -16
if ticks > 10_000_000 or frame > 65536:
    raise ValueError("fixed VM/native structural limits exceeded")
result = {
    "schema": "hepta.wsp.hia-q147-source-derived-bound.v12",
    "core_sha256": hashlib.sha256(raw).hexdigest(),
    "source_only": True, "official_HIA_admission_performed": False,
    "vm_calls": 0, "native_calls": 0, "model_calls": 0,
    "data_numeric_evaluations": 0, "independent_source_structure_scan": True,
    "conditional_reference_VM_tick_upper_bound": ticks,
    "bound_assumptions": [
        "fixed finite input lengths and loop progression as proved in INTEGER_RANGE_PROOF_ZH.md",
        "no installed implementation replacement changing the pinned reference tick semantics",
        "no internal calls or allocating/bulk opcodes; basic u64 loads/stores cost one operation tick",
        "error branches have no more visits than the all-success upper envelope",
    ],
    "reference_no_machine_plan_frame_bytes": frame,
    "real_emission_frame_and_native_wall_not_measured": True,
    "maximum_product_count": 441, "u16_digit_products": 7056,
    "maximum_shifted_product_digit_additions": 3528,
    "maximum_carry_tail_digit_additions": 112896,
    "network_word_pairs": 4324, "protected_word_pairs": 4177,
    "center_words": 147, "result_u64_limbs": 66,
    "input_bytes": 70424, "certificate_bytes": 640, "workspace_bytes": 8192,
    "maximum_workspace_byte_exclusive": 8192,
    "maximum_arithmetic_workspace_byte_exclusive": 6400,
    "blocks": rows,
}
out = ROOT / "SOURCE_BOUNDS_SPECIFIC.json"
data = (json.dumps(result, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()
with os.fdopen(os.open(out, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
    f.write(data)
    f.flush()
    os.fsync(f.fileno())
print(json.dumps({"path": str(out), "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
                  "conditional_reference_VM_tick_upper_bound": ticks,
                  "reference_no_machine_plan_frame_bytes": frame}))

