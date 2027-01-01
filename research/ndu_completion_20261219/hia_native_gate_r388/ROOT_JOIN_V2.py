"""Root exact-byte and integer join of one completed native HIA run; no native execution."""
import base64
import hashlib
import itertools
import json
from pathlib import Path
import struct

ROOT = Path("/workspace/scratch/282018167c22/r386_hia_native_actual_root_v1")
pins = {}
def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
def raw(name):
    data = (ROOT / name).read_bytes()
    pins[name] = pin(data)
    return data
def doc(name):
    return json.loads(raw(name))
def payload(wrapper):
    assert wrapper.get("isError") is not True
    values = [v["text"] for v in wrapper["content"] if v["type"] == "text"]
    assert len(values) == 1
    return json.loads(values[0])

bundle = doc("INPUT_BUNDLE.json")
extra = doc("EXTRA_RETAINED.json")
stages = bundle["stages"] | extra
for name, expected in bundle["large_input_pins"].items():
    assert pin(raw(name)) == expected
for item in bundle["inputs"]:
    data = raw(item["filename"])
    original = item["content"].encode() if item["encoding"] == "utf8" else base64.b64decode(item["content"], validate=True)
    assert data == original
    assert pin(data)["sha256"] == item.get("pin", item.get("artifact"))["sha256"]
m = doc("MEASUREMENTS.original.json")
g = doc("GLOBAL_COST.original.private.json")
build = doc("BUILD.original.json")
core = doc("CORE.original.json")
verification = doc("VERIFY.original.json")
evidence = doc("LOWERING_EVIDENCE.original.json")
queries = doc("QUERIES.complete.json")
w = doc("WORKLOAD.original")
objective = doc("OBJECTIVE.original")
cost = doc("COST.original")
context = m["context"]
core_hash = pins["CORE.original.json"]["sha256"]
native_hash = pins["NATIVE.so"]["sha256"]
object_hash = pins["NATIVE.o"]["sha256"]
assert context == build["context"] == verification["context"] == g["context"]
assert core_hash == build["core_sha256"] == verification["candidate_core_sha256"]
assert native_hash == build["native_artifact"]["sha256"] == m["baseline_artifact"]["sha256"] == m["candidate_artifact"]["sha256"]
assert object_hash == build["object_sha256"]
assert build["signatures"] == {"ndu_gate": {"params": ["u64", "u64", "u64"], "returns": ["bool"]}}
assert build["native_build"]["claims"]["direct_machine_code"]
assert not build["native_build"]["claims"]["self_hosted"]
assert not build["native_build"]["claims"]["assembler_used"]
assert not build["native_build"]["claims"]["c_codegen_used"]
assert not build["native_build"]["claims"]["rust_codegen_used"]
assert not build["native_build"]["claims"]["llvm_codegen_used"]
assert build["native_build"]["claims"]["external_linker_used"]
assert len(core["functions"]) == 1
fn = core["functions"][0]
assert fn["name"] == "ndu_gate" and fn["effects"] == [] and len(fn["blocks"]) == 1
ops = fn["blocks"][0]["ops"]
assert [(o["op"], o["args"]) for o in ops] == [
    ("compare.gt", ["candidate_lower", "baseline_upper"]),
    ("int.sub.wrap", ["candidate_lower", "baseline_upper"]),
    ("compare.gt", ["gap", "extra_fee_upper"]),
    ("bool.and", ["above", "fee_covered"]),
]
assert fn["blocks"][0]["term"] == {"op": "ret", "values": ["switch"]}
for label, filename in [("source", "SOURCE.original"), ("workload", "WORKLOAD.original"),
                        ("objective", "OBJECTIVE.original"), ("cost", "COST.original")]:
    assert stages["r386_hia_fee_gate_" + label + "_v2_request"]["source"] == {"kind": "utf8", "text": raw(filename).decode()}
assert m["workload"]["sha256"] == pins["WORKLOAD.original"]["sha256"]
assert m["objective"]["sha256"] == pins["OBJECTIVE.original"]["sha256"]
assert w["warmup_iterations"] == 0 and w["repetitions"] == 1
assert m["planned_workload_complete"] and m["planned_cases"] == len(w["cases"]) == len(m["observations"]) == 512
values = [0, 1, 2, 2**40 - 1, 2**40, 2**40 + 1, 2**63, 2**64 - 1]
grid = list(itertools.product(values, repeat=3))
truth = []
for i, (case, observation, arguments) in enumerate(zip(w["cases"], m["observations"], grid)):
    args = list(arguments)
    assert case["arguments"] == observation["arguments"] == args
    assert all(type(x) is int for x in case["arguments"] + observation["arguments"])
    lower, upper, fee = args
    expected = lower > upper + fee
    assert expected == ((lower > upper) and (((lower - upper) & (2**64 - 1)) > fee))
    truth.append(expected)
    assert case["function"] == observation["function"] == "ndu_gate" and observation["index"] == i
    assert case["expected"] == {"status": "returned", "values": [expected]}
    for side in ("baseline", "candidate"):
        native = observation[side + "_native"]
        vm = observation[side + "_vm"]
        assert native["status"] == vm["status"] == "returned"
        assert type(native["values"][0]) is bool and type(vm["values"][0]) is bool
        assert native["values"] == vm["values"] == [expected]
        assert native["mismatch"] is False
        assert native == m["native_runs"][side]["normal"]["report"]["observations"][i]
        assert vm == m["reference_runs"][side]["report"]["observations"][i]
        ledger = vm["ledger"]
        assert ledger["result"] is expected and ledger["values"] == [expected]
        assert ledger["input_sha256"] == ledger["program_sha256"] == core_hash
        assert ledger["word_bits"] == 64 and ledger["steps"] == 6 and not ledger["source_used"]
        assert all(v == 0 for v in ledger["resources"].values())
        assert ledger["claims"]["finite_core_execution"] and not ledger["claims"]["whole_language_soundness_proved"]
assert sum(truth) == 123 and len(truth) - sum(truth) == 389
for side in ("baseline", "candidate"):
    n = m["native_runs"][side]["normal"]
    r = m["reference_runs"][side]
    for process in (n, r):
        assert process["returncode"] == 0 and process["termination_confirmed"] and process["started"]
        assert process["status"] == "returned"
    assert m["native_runs"][side]["traps"] == []
    for report in (n["report"], r["report"]):
        assert report["complete"] and report["completed_cases"] == report["planned_cases"] == 512
        assert report["warmup"] == 0 and report["repetitions"] == 1
    assert n["report"]["artifact_sha256"] == native_hash and n["report"]["measured_calls"] == 512
    assert not r["report"]["native_code_executed"]
    assert sum(int(x["elapsed_ns"]) for x in n["report"]["observations"]) == int(n["report"]["total_native_ns"])
assert m["outcome"] == "unchanged" and m["improvement_ratio"] == 0
assert m["universal_equivalence_or_native_refinement_proved"] is False
assert int(g["native_child_wall_ns"]) == sum(int(m["native_runs"][s]["normal"]["wall_ns"]) for s in ("baseline", "candidate"))
reference_children_sum_ns = sum(int(m["reference_runs"][s]["wall_ns"]) for s in ("baseline", "candidate"))
reference_parent_ns = int(m["reference_wall_ns"])
assert reference_parent_ns >= reference_children_sum_ns >= 0
assert all(c["status"] == "proved" for c in verification["checks"])
assert {c["claim"] for c in verification["checks"]} == {"encoding_check", "lowering_refinement"}
assert evidence["outcome"] == "proved" and evidence["deadline_met"]
v = evidence["validation"]
assert v["complete"] and v["ok"] and v["status"] == "smt_validated"
assert v["subject"]["final_image_sha256"] == native_hash
assert v["subject"]["core_sha256"] == core_hash and v["subject"]["object_sha256"] == object_hash
assert v["claims"]["all_input_refinement_in_independent_model"]
assert not v["claims"]["python_checker_soundness_proved"] and not v["claims"]["machine_checked_isa_refinement_proved"]
assert len(evidence["queries"]) == len(v["obligations"]) == len(queries) == 5
for i, (query, obligation) in enumerate(zip(evidence["queries"], v["obligations"])):
    text = queries[str(i)]["original_utf8"].encode()
    assert pin(text)["sha256"] == query["sha256"] == obligation["query_sha256"]
    assert query["name"] == obligation["query_file"] and obligation["result"] == obligation["expected"]
    assert obligation["result"] == ("sat" if i == 0 else "unsat")
def sections(data):
    eh = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    assert eh[0][:6] == b"\x7fELF\x02\x01" and eh[2] == 62 and eh[11] == 64 and eh[12] <= 64
    headers = [struct.unpack_from("<IIQQQQIIQQ", data, eh[6] + 64 * i) for i in range(eh[12])]
    strings = headers[eh[13]]
    names = data[strings[4]:strings[4] + strings[5]]
    result = {}
    for sh in headers:
        name = names[sh[0]:].split(b"\0", 1)[0].decode()
        assert sh[4] + sh[5] <= len(data) or sh[1] == 8
        result[name] = {"bytes": data[sh[4]:sh[4] + sh[5]], "address": sh[3], "offset": sh[4]}
    return eh, result
eh_obj, so = sections(raw("NATIVE.o"))
eh_final, sf = sections(raw("NATIVE.so"))
assert eh_obj[1] == 1 and eh_final[1] == 3
original_text = so[".text"]["bytes"]
linked_text = sf[".text"]["bytes"]
assert len(original_text) == 311 and pin(original_text)["sha256"] == build["native_build"]["machine_text_sha256"]
binding = v["image_binding"]
assert sf[".text"]["address"] == binding["linked_text_vaddr"] and sf[".text"]["offset"] == binding["linked_text_file_offset"]
patched = bytearray(original_text)
assert [r["symbol"] for r in binding["relocations"]] == ["abort", "__hia_native_fn_0"]
for relocation in binding["relocations"]:
    at = relocation["offset"]
    assert relocation["type"] == 4 and relocation["addend"] == -4 and original_text[at - 1] == 0xe8
    delta = relocation["linked_target"] - (binding["linked_text_vaddr"] + at + 4)
    assert delta == relocation["displacement"]
    patched[at:at + 4] = struct.pack("<i", delta)
assert bytes(patched) == linked_text and pin(linked_text)["sha256"] == binding["linked_text_sha256"]
assert binding["entry_offset"] == 227 and binding["entry_symbol"] == "ndu_gate"
terminal = payload(doc("H_TERMINAL.original.json")["raw"])
read_envelope = doc("H_FULLREAD.original.json")
streams = payload(read_envelope["raw"])
op = stages["r386_hia_fee_gate_evaluate_v2_raw"]["structuredContent"]["operation"]
assert terminal["job_id"] == streams["job_id"] == op["job_id"] == "1a2d0b9e90d-5600-219"
assert terminal["state"] == "succeeded" and terminal["exit_code"] == 0
assert terminal["output_complete"] and terminal["output_durable"] and terminal["terminal_publication_confirmed"]
assert not terminal["cancelled"] and not terminal["timed_out"]
for name in ("stdout", "stderr"):
    stream = streams[name]
    data = bytes.fromhex(stream["bytes_hex"])
    assert stream["offset"] == 0 and stream["eof"] and stream["next_offset"] == stream["size"] == len(data)
    assert data.decode() == stream["text"]
    assert terminal["log_bytes"][name]["stored"] == terminal["log_bytes"][name]["seen"] == len(data)
    assert terminal["log_synced"][name] and not terminal["log_truncated"][name] and terminal["log_errors"][name] is None
worker = json.loads(streams["stdout"]["text"])
assert worker["complete"] and worker["request_sha256"] == op["request_sha256"]
assert worker["response"] == stages["r386_hia_fee_gate_evaluate_v2_observe1"]
receipt_record = extra["r386_hia_fee_gate_evaluation_receipt_read"]
receipt = json.loads(receipt_record["content"])
assert pin(receipt_record["content"].encode())["sha256"] == receipt_record["artifact"]["sha256"]
assert receipt["termination_confirmed"] and receipt["planned_workload_complete"] and receipt["report_complete"]
assert not receipt["adopted"] and not receipt["net_optimization_benefit_proved"]
core_receipt_record = read_envelope["core_receipt_complete"]["structuredContent"]["result"]
assert pin(core_receipt_record["content"].encode())["sha256"] == core_receipt_record["artifact"]["sha256"]
core_receipt = json.loads(core_receipt_record["content"])
assert len(core_receipt["checks"]) == 1 and core_receipt["checks"][0]["claim"] == "core_admission"
assert core_receipt["checks"][0]["status"] == "proved"
old = json.loads(extra["r386_hia_fee_gate_texts_v1"]["workload"])
assert len(extra["r386_hia_fee_gate_texts_v1"]["workload"].encode()) == 68254 > 65536
assert pins["WORKLOAD.original"]["bytes"] == 62110 <= 65536
for case in old["cases"]:
    assert case["function"] == "ndu_switch_after_fee"
    case["function"] = "ndu_gate"
assert old == w
assert extra["r386_hia_fee_gate_workload_raw"]["isError"] is True
rows = [row for row in g["entries"] if row["context_id"] == context["id"]]
assert len(rows) == 4 and sum(int(row["wall_ns"]) for row in rows) == int(g["context_tool_wall_ns_before_evaluation"])
assert len(g["entries"]) == 8401 and not g["entries_truncated"]
assert not g["external_costs_complete"] and not g["full_search_cost_complete"] and not g["net_optimization_benefit_proved"]
projection = {k: g[k] for k in ("context", "context_tool_wall_ns_before_evaluation",
    "evaluation_wall_ns_through_report", "native_child_wall_ns", "external_costs",
    "external_costs_complete", "full_search_cost_complete", "net_optimization_benefit_proved")}
projection.update(schema="r386-hia-context-cost-projection-v1", entries=rows, global_original=pins["GLOBAL_COST.original.private.json"],
    excluded_global_entries=8397, unattributed_global_discovery_not_charged=True,
    scope="Current-context prefix plus recorded evaluation only; not a complete physical or economic tariff.")
result = dict(schema="r386-hia-native-fee-gate-root-actual-join-v1", passed=True,
    operation=op, exact_u64_grid_cases=512, true_cases=123, false_cases=389,
    native_calls=1024, vm_observations=1024, new_native_calls_in_this_join=0,
    native_artifact=pins["NATIVE.so"], native_object=pins["NATIVE.o"], code_bytes=311,
    exact_object_to_linked_text_relocation_join=True, native_checker_obligations=5,
    all_input_refinement_scope="Trusted independent Core/x86/ELF models for this unsigned scalar acyclic function under stated caller/loader assumptions.",
    whole_language_safety=False, checker_soundness_proved=False, self_hosted_compiler=False,
    actual_model_or_encoder_calls=0, automatic_adoption=False, net_optimization_benefit_proved=False,
    reported_reference_parent_ns=reference_parent_ns, reference_child_sum_ns=reference_children_sum_ns,
    observed_reference_parent_minus_child_ns=reference_parent_ns-reference_children_sum_ns,
    original_oversize_workload_rejection_retained=True, context_cost_projection=projection, original_input_pins=pins)
for name, value in (("ROOT_JOIN.json", result), ("CONTEXT_COST.json", projection)):
    with (ROOT / name).open("xb") as f:
        f.write((json.dumps(value, sort_keys=True, indent=2) + "\n").encode())
print(json.dumps({"passed": True, "result_path": str(ROOT / "ROOT_JOIN.json"),
                  "result_pin": pin((ROOT / "ROOT_JOIN.json").read_bytes()),
                  "native_calls": 1024, "cases": 512, "true_cases": 123, "false_cases": 389,
                  "context_entries": len(rows)}, sort_keys=True))
