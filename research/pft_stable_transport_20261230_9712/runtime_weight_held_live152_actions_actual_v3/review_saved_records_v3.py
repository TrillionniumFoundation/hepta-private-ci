#!/usr/bin/env python3
"""Independent saved-record audit. No producer import, F32 decoding, model, ELF, or network."""
from pathlib import Path, PurePosixPath
from collections import Counter
from decimal import Decimal
import hashlib, json, os, resource, struct, sys, time, traceback

ROOT = Path(sys.argv[1]).resolve()
SCI = ROOT / "science_original"
PREFIX = "/home/runner/work/_temp/pft971240-runtime-held-live152-actions-v2-53230001514/"
MAIN = ROOT / "original/pft971240-live-held152-v2-53230001514"
LAUNCH = ROOT / "original/pft971240-live-held152-launcher-v2-53230001514"
REPORT = ROOT / "audit/SAVED_RECORD_REVIEW_V3.json"
CHECKS, FAILURES, INPUTS, SUMMARY, DEFECTS = [], [], {}, {}, []
START = time.monotonic_ns()
CPU = time.process_time_ns()
MAX_READ = 50 << 20

def sha(b):
    return hashlib.sha256(b).hexdigest()

def canonical(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def check(scope, name, ok, details=None):
    good = ok is True
    rec = {"scope":scope, "name":name, "pass":good}
    if details is not None:
        rec["details"] = details
    CHECKS.append(rec)
    if not good:
        FAILURES.append(rec)
    return good

def read(p):
    p = Path(p)
    st = p.lstat()
    if not p.is_file() or p.is_symlink() or st.st_size > MAX_READ:
        raise ValueError("AUDIT_INPUT_TYPE_OR_CAP:" + str(p))
    b = p.read_bytes()
    if len(b) != st.st_size:
        raise ValueError("AUDIT_INPUT_CHANGED:" + str(p))
    rel = str(p.relative_to(ROOT))
    ident = {"bytes":len(b), "sha256":sha(b)}
    if rel in INPUTS and INPUTS[rel] != ident:
        raise ValueError("AUDIT_REPEATED_INPUT_CHANGED:" + rel)
    INPUTS[rel] = ident
    return b

def jread(p):
    def pairs(items):
        d = {}
        for k,v in items:
            if k in d:
                raise ValueError("DUPLICATE_JSON_KEY")
            d[k] = v
        return d
    return json.loads(read(p), object_pairs_hook=pairs,
                      parse_constant=lambda x: (_ for _ in ()).throw(ValueError("NONFINITE_JSON")))

def local_ref(ref):
    value = ref["path"]
    if not isinstance(value, str) or not value.startswith(PREFIX):
        raise ValueError("UNBOUND_ORIGINAL_PATH")
    rel = PurePosixPath(value[len(PREFIX):])
    if rel.is_absolute() or ".." in rel.parts or not rel.parts:
        raise ValueError("UNSAFE_ORIGINAL_PATH")
    return SCI / str(rel)

def ref_bytes(ref, label):
    p = local_ref(ref)
    b = read(p)
    expected = ref.get("bytes", ref.get("byte_length"))
    check("raw_ref", label, len(b) == expected and sha(b) == ref["sha256"])
    return b

def ref_json(ref, label):
    b = ref_bytes(ref, label)
    return json.loads(b)

def frames(data, label):
    pos, result = 0, []
    while pos < len(data):
        if len(data)-pos < 4:
            raise ValueError("PARTIAL_FRAME_LENGTH:" + label)
        n = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if n == 0 or n > 65536 or n > len(data)-pos:
            raise ValueError("FRAME_BODY_CAP:" + label)
        raw = data[pos:pos+n]
        pos += n
        val = json.loads(raw)
        check("wire", label + "/canonical/" + str(len(result)), canonical(val) == raw)
        result.append(val)
    check("wire", label + "/complete_consumption", pos == len(data))
    return result

def cpu_decimal(wait4):
    return sum((Decimal(str(x["user_seconds"])) + Decimal(str(x["system_seconds"]))
                for x in wait4), Decimal(0))

def main():
    manifest = jread(SCI / "ARCHIVE_MANIFEST.json")
    check("archive", "manifest_complete", manifest["complete_after_known_owner_terminal"] is True)
    check("archive", "2534_unique_scientific_members",
          len(manifest["files"]) == 2534 and len({x["path"] for x in manifest["files"]}) == 2534)
    for e in manifest["files"]:
        q = PurePosixPath(e["path"])
        if q.is_absolute() or ".." in q.parts:
            raise ValueError("UNSAFE_MANIFEST_PATH")
        b = read(SCI / str(q))
        check("archive_member", e["path"], len(b) == e["bytes"] and sha(b) == e["sha256"])
    actual_paths = {str(p.relative_to(SCI)) for p in SCI.rglob("*") if p.is_file()}
    check("archive", "no_missing_or_extra_scientific_files",
          actual_paths == {x["path"] for x in manifest["files"]} | {"ARCHIVE_MANIFEST.json"})
    check("archive", "scientific_raw_total", sum(x["bytes"] for x in manifest["files"]) == 42164241)

    owner = jread(SCI / "model/OWNER_RESULT.json")
    worker = jread(SCI / "model/worker/HELD152_RESULT.json")
    actions = jread(MAIN / "artifacts/RUN_RECEIPT.json")
    delivery = jread(MAIN / "delivery/DELIVERY_SEAL.json")
    fixture = jread(ROOT / "source_pins/FIXTURES_V1.json")
    profile = jread(ROOT / "source_pins/PYTHIA_INDEXED12_PROFILE_V1.json")
    expected_counts = {
        "field_validated":88, "helper_spawn_attempts":1, "model_attempted":152,
        "model_returned":152, "model_validated":152, "native_replies_validated":88,
        "parent_counterfactual_validated":64, "positions_attempted":2032,
        "positions_validated":2032}
    check("terminal", "worker_completed_passed", worker["status"] == "completed_passed" and worker["errors"] == [])
    check("terminal", "actions_completed_passed",
          actions["status"] == "completed_passed" and actions["completed"] is True
          and actions["scientific_completed"] is True and actions["errors"] == []
          and actions["terminal_unknown"] is False)
    check("terminal", "owner_known_accepted",
          owner["accepted_completed_result"] is True and owner["primary_exit_code"] == 0
          and owner["primary_terminal_received"] is True and owner["terminal_unknown"] is False
          and owner["owned_tree_empty"] is True and owner["cleanup_errors"] == []
          and owner["errors"] == [])
    check("terminal", "delivery_complete",
          delivery["complete"] is True and delivery["raw_model_archive_complete"] is True
          and delivery["scientific_gates_passed"] is True and delivery["errors"] == [])
    check("counts", "worker_counts_exact", worker["counts"] == expected_counts)
    check("counts", "actions_counts_exact", actions["scientific_counts"] == expected_counts)
    check("terminal", "all_worker_scientific_gates_true", len(worker["gates"]) == 9 and all(x is True for x in worker["gates"].values()))
    check("terminal", "gates_same_across_levels", owner["scientific_gates"] == worker["gates"])
    for k in ["external_runtime_generation_authority","fresh_holdout","general_knowledge_preservation_claim","model_training","saved88_replay"]:
        check("scope", "worker_nonclaim/" + k, worker[k] is False)
    for k in ["new_weight_RNE","new_weight_constructions"]:
        check("scope", "worker_zero/" + k, worker[k] == 0)
    check("scope", "native_per_query_cost_unknown", worker["native_per_query_cpu_or_rss"] is None)
    check("scope", "whole_worker_cost_is_outer", worker["whole_worker_wait4"] is None)
    check("source", "owner_input_before_after_exact", owner["input_before"] == owner["input_after"] and owner["input_unchanged"] is True)
    check("source", "owner_sources_before_after_exact", owner["source_before"] == owner["source_after"] and owner["source_unchanged"] is True)
    check("source", "actions_sources_before_after_exact", actions["source_before"] == actions["source_after"] and actions["source_unchanged"] is True)
    check("source", "actions_model_sources_before_after_exact", actions["model_source_before"] == actions["model_source_after"])
    check("source", "actions_supplier_sources_before_after_exact", actions["supply_source_before"] == actions["supply_source_after"])
    check("source", "source_rosters", len(owner["source_before"]["held_files"]) == 48 and len(owner["source_before"]["owner_files"]) == 5)
    check("source", "fixed_7_asset_names", set(owner["input_before"]["assets"]) == set(profile["assets"]))
    for name, pin in profile["assets"].items():
        obs = owner["input_before"]["assets"][name]
        check("input_asset", name, obs["bytes"] == pin["bytes"] and obs["sha256"] == pin["sha256"])
    check("source", "339_hepta_closure", len(owner["input_before"]["hepta_sources"]) == 339 and owner["input_before"]["hepta_total_bytes"] == 5242035)

    load_receipt = ref_json(worker["open"]["model"]["admission_receipt"], "loader")
    check("load", "one_model_init_no_forward", load_receipt["status"] == "admitted" and load_receipt["model_init_attempted"] == load_receipt["model_init_returned"] == 1 and load_receipt["model_forward_calls"] == 0)
    check("load", "no_new_weights", load_receipt["candidate_RNE"] == load_receipt["candidate_constructions"] == 0)
    check("load", "loader_source_before_after", load_receipt["source_before"] == load_receipt["source_after"])
    check("load", "strict_load", all(type(load_receipt["strict_load"][k]) is int and load_receipt["strict_load"][k] == 1 for k in ["attempted","returned","validated"]))
    check("load", "fixed_parent76", load_receipt["parent_state_validation"]["all_76_fixed_fields_match"] is True)
    heads = ref_json(load_receipt["thirteen_derived_heads"], "13_derived_heads")
    check("load", "thirteen_head_keys", set(heads["heads"]) == {str(i) for i in range(13)})
    check("load", "head_derivation_is_byte_only", load_receipt["head_identity_derivation_work"]["hash_returned"] == 13 and load_receipt["head_identity_derivation_work"]["F32_RNE"] == 0 and load_receipt["head_identity_derivation_work"]["head_forwards"] == 0)
    body = ref_bytes(load_receipt["packed_body"], "packed_body")
    check("load", "packed_body_fixed", len(body) == 6272 and sha(body) == "ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac")
    check("load", "same_software_contract", load_receipt["software_metadata"] == {k:owner["input_before"]["software_contract"][k] for k in ["machine","packages","python"]})

    requests = [json.loads(x) for x in read(SCI / "model/worker/REQUESTS.jsonl").splitlines()]
    responses = [json.loads(x) for x in read(SCI / "model/worker/RESPONSES.jsonl").splitlines()]
    rpc = worker["rpc_records"]
    check("rpc", "155_request_response_done", len(requests) == len(responses) == len(rpc) == worker["rpc_attempts"] == 155)
    check("rpc", "fixed_op_order", [x["op"] for x in requests] == ["open"] + ["probe"]*152 + ["seal","close"])
    check("rpc", "unique_ids", len({x["id"] for x in requests}) == 155)
    done_objects = []
    for i, rr in enumerate(rpc):
        scope = str(i+1)
        d = ref_json(rr["done"], "rpc/" + scope)
        done_objects.append(d)
        check("rpc", scope + "/returned_record", rr["ordinal"] == i+1 and rr["returned"] is True and rr["successful_done_verified"] is True)
        if rr["request"] != requests[i]:
            original_summary = rr["request"]
            authoritative_wire = requests[i]
            projected = json.loads(json.dumps(original_summary))
            old_ids = projected["params"]["inputs"]["input_ids"]
            real_ids = authoritative_wire["params"]["inputs"]["input_ids"]
            projected["params"]["inputs"]["input_ids"] = real_ids
            check("known_metadata_defect", scope + "/exact_recursive_list_alias_difference",
                  142 <= i+1 <= 153 and projected == authoritative_wire
                  and old_ids[:len(real_ids)] == real_ids and 1 <= len(old_ids)-len(real_ids) <= 3)
            DEFECTS.append({"kind":"recursive_rpc_summary_list_alias","ordinal":i+1,
                            "original_summary_request":original_summary,
                            "authoritative_original_wire_request":authoritative_wire,
                            "done_ref":rr["done"],"extra_summary_suffix":old_ids[len(real_ids):],
                            "original_summary_bytes_modified":False})
        else:
            check("rpc", scope + "/record_and_wire", True)
        check("rpc", scope + "/durable_response", d["response"] == responses[i] and responses[i]["id"] == requests[i]["id"] and responses[i]["ok"] is True)
        check("rpc", scope + "/request_digest", d["request_sha256"] == sha(canonical(requests[i])))
    check("known_metadata_defect","exactly_original_12_recursive_summary_records",
          [x["ordinal"] for x in DEFECTS] == list(range(142,154)))
    check("rpc", "open_record", worker["open"] == responses[0]["result"])
    check("rpc", "close_record", worker["close"] == responses[-1]["result"])

    records = worker["forward_records"]
    check("forward", "152_records", len(records) == 152)
    expected = [(x["id"],"field",x["input_ids"],x["expected_route"]) for x in fixture["teacher"]]
    for x in fixture["protection"]:
        expected += [(x["id"],"parent_counterfactual",x["input_ids"],0),
                     (x["id"],"field",x["input_ids"],0)]
    for ex, got in zip(fixture["recursive"], worker["recursive"]):
        ids = list(ex["initial_ids"])
        check("recursive", ex["id"] + "/fixed_identity", got["id"] == ex["id"] and got["expected_ids"] == ex["expected_ids"] and len(got["steps"]) <= ex["generation_cap"])
        emitted = []
        for step in got["steps"]:
            k = len(emitted)
            check("recursive", ex["id"] + "/" + str(k) + "/actual_prior_output_prefix", step["step"] == k and step["input_ids"] == ids)
            expected.append((ex["id"]+"_recursive_"+str(k),"field",list(ids),step["route"]))
            emitted.append(step["argmax"])
            ids.append(step["argmax"])
            check("recursive", ex["id"] + "/" + str(k) + "/no_premature_padding", step["argmax"] != ex["eos_id"] or k == len(got["steps"])-1)
        check("recursive", ex["id"] + "/complete_eos_chain", emitted == got["generated_ids"] == ex["expected_ids"] and emitted[-1] == ex["eos_id"] and got["stopped_on_eos"] is True and got["exact_sequence_including_eos"] is True)
    check("forward", "expected_full_workload", len(expected) == 152)
    check("forward", "positions_from_typed_prefixes", sum(len(x["input_ids"]) for x in records) == 2032)
    parent_state = profile["parent_state"]
    check("state", "fixed_parent_contract", len(parent_state) == 76 and owner["input_before"]["parent_state_contract"] == parent_state)
    hidden_rows, logit_rows, state_hashes, field_records = [], [], [], []
    positions = field_count = parent_count = field_positions = parent_positions = 0
    for i, f in enumerate(records):
        tag = str(i+1)
        label, role, ids, route = expected[i]
        check("forward", tag + "/fixture_role_route_prefix", (f["label"],f["role"],f["input_ids"],f["route"]) == (label,role,ids,route))
        check("forward", tag + "/provisional_restored", f["all_76_restored"] is True and f["provisional"] is True)
        check("forward", tag + "/request_binding", requests[i+1]["params"]["inputs"]["input_ids"] == ids and requests[i+1]["params"]["inputs"]["role"] == role and requests[i+1]["params"]["inputs"]["generation"] == "2")
        check("forward", tag + "/done_binding", f["done"] == rpc[i+1]["done"])
        d = done_objects[i+1]["response"]["result"]
        c = d["computation"]
        ev = ref_json(f["evidence"], tag + "/evidence")
        gr = ref_json(f["generation_receipt"], tag + "/generation_receipt")
        check("forward", tag + "/evidence_computation", ev["computation"] == c and gr["computation"] == c and gr["session_evidence"] == f["evidence"])
        check("forward", tag + "/one_body_full_head", c["body_invocations"] == c["head_invocations"] == c["head_returns"] == 1 and c["head_input_shape"] == [1,len(ids),128] and c["full_head_output_shape"] == [1,len(ids),50304])
        check("forward", tag + "/all_restore_and_no_training", all(c[k] is True for k in ["restore_attempted","restore_completed","returned","validated","all_76_restored"]) and all(c[k] == 0 for k in ["backprop_calls","optimizer_calls","tokenizer_calls"]))
        check("forward", tag + "/no_early_finalization", c["provisional"] is True and c["generation_finalized"] is False and c["helper_termination_confirmed"] is False and gr["generation_finalized"] is False and gr["termination_confirmed"] is False and gr["external_runtime_generation_authority"] is False)
        h, l, t = ref_bytes(f["hidden"],tag+"/hidden"),ref_bytes(f["logits"],tag+"/logits"),ref_bytes(f["outputs"],tag+"/safetensors")
        hidden_rows.append(h);logit_rows.append(l)
        check("forward", tag + "/raw_shapes_bytes", len(h) == 512 and len(l) == 201216)
        n = struct.unpack_from("<Q", t)[0]
        header = json.loads(t[8:8+n]); payload = t[8+n:]
        check("forward", tag + "/safetensor_roster", set(header)-{"__metadata__"} == {"last_hidden","next_token_logits"})
        for name,b,shape in [("last_hidden",h,[1,128]),("next_token_logits",l,[1,50304])]:
            z = header[name]; a,e = z["data_offsets"]
            check("forward",tag+"/safetensor_raw_match/"+name,z["dtype"] == "F32" and z["shape"] == shape and payload[a:e] == b and e-a == len(b))
        obs = c["state_observations"]
        check("state", tag + "/three_observations", len(obs) == 3 and [x["label"] for x in obs] == ["before","selected_before_original_head","restored"])
        for j, ob in enumerate(obs):
            st = ref_json(ob["full_state_artifact"],tag+"/state/"+str(j))
            check("state",tag+"/"+str(j)+"/roster_and_digest", ob["fields"] == 76 and set(st["state"]) == set(parent_state) and ob["state_sha256"] == sha(canonical(st["state"])))
            wanted = dict(parent_state)
            if j == 1:
                wanted["lm_head.weight"] = heads["heads"][str(route)]
            for name, pin in wanted.items():
                check("state_field",tag+"/"+str(j)+"/"+name,st["state"][name] == pin)
            state_hashes.append(ob["state_sha256"])
        positions += len(ids)
        if role == "field":
            field_count += 1;field_positions += len(ids);field_records.append((i,f))
        else:
            parent_count += 1;parent_positions += len(ids)
        budget = gr["budget"]
        check("budget",tag+"/exact_prefix_counters", all(budget[k] == i+1 for k in ["admitted","attempted","invoked","returned","validated"]) and all(budget[k] == positions for k in ["positions_reserved","positions_invoked","positions_returned","positions_validated"]) and budget["field_reserved"] == field_count and budget["parent_counterfactual_reserved"] == parent_count and budget["field_positions"] == field_positions and budget["parent_counterfactual_positions"] == parent_positions)
    check("budget","role_counts_positions", (field_count,parent_count,field_positions,parent_positions) == (88,64,1136,896))

    for i,(ex,t) in enumerate(zip(fixture["teacher"],worker["teacher"])):
        check("teacher",ex["id"]+"/recorded_margin_and_route",t["id"] == ex["id"] and t["target"] == ex["target"] and t["route"] == t["expected_route"] == ex["expected_route"] and t["argmax"] == ex["target"] and t["route_matches"] is True and t["margin_at_least_one"] is True and t["strict_target_argmax"] is True and int(t["margin_units_2pow_minus149"]) >= 1<<149)
    check("teacher","exact_12_metrics",len(worker["teacher"]) == 12)
    for k,(ex,p) in enumerate(zip(fixture["protection"],worker["protection"])):
        i=12+2*k
        check("protection",ex["id"]+"/complete_logit_byte_equality",len(logit_rows[i]) == len(logit_rows[i+1]) == 201216 and logit_rows[i] == logit_rows[i+1])
        check("protection",ex["id"]+"/complete_hidden_byte_equality",hidden_rows[i] == hidden_rows[i+1])
        check("protection",ex["id"]+"/metric_record",p["id"] == ex["id"] and p["route"] == 0 and p["changed_bit_patterns"] == 0 and p["max_units_2pow_minus149"] == "0" and all(p[x] is True for x in ["all_50304_compared","all_bytes_equal","argmax_equal","hidden_bytes_equal","max_difference_at_most_1_over5000","parent_route"]))
    check("protection","exact_64_metrics",len(worker["protection"]) == 64)
    hist=[]
    for i,ex in enumerate(fixture["teacher"]):
        rec={"id":ex["id"],"hidden_hash_equal":sha(hidden_rows[i]) == ex["historical_hidden_sha256"],"logits_hash_equal":sha(logit_rows[i]) == ex["historical_logits_sha256"]};hist.append(rec)
    for k,ex in enumerate(fixture["protection"]):
        i=12+2*k
        rec={"id":ex["id"],"parent_hidden_hash_equal":sha(hidden_rows[i]) == ex["historical_parent_hidden_sha256"],"parent_logits_hash_equal":sha(logit_rows[i]) == ex["historical_parent_logits_sha256"]};hist.append(rec)
    check("historical","all76_report_matches_original_hashes",hist == worker["historical_drift"])
    SUMMARY["historical_equal_counts"]={k:sum(x.get(k) is True for x in hist) for k in ["hidden_hash_equal","logits_hash_equal","parent_hidden_hash_equal","parent_logits_hash_equal"]}

    raw=worker["seal"]["raw_custody"]; raw_bytes={}
    check("raw","inventory_and_stream_complete",raw["complete"] is True and raw["observed_file_inventory_complete"] is True and raw["stream_capture_complete"] is True and raw["live_process_may_append"] is False)
    for file in raw["files"]:
        b=bytearray()
        for ch in file["chunks"]:
            check("raw_chunk",file["path"]+"/"+str(len(b))+"/offset",ch["metadata"]["offset"] == len(b) and ch["metadata"]["relative_path"] == file["path"])
            b.extend(ref_bytes(ch,"helper_chunk/"+file["path"]+"/"+str(len(b))))
        b=bytes(b)
        check("raw_file",file["path"],len(b) == file["bytes"] and sha(b) == file["sha256"])
        raw_bytes[file["path"]]=b
    check("raw","362_raw_files_total",len(raw_bytes) == 362 and sum(map(len,raw_bytes.values())) == raw["bytes"] == 1098312)
    cap=raw["capture"]
    check("raw","EOF_and_no_capture_cleanup_errors",cap["output_eof_observed"] == ["stderr","stdout"] and cap["capture_errors"] == cap["abort_cleanup_errors"] == cap["owned_cleanup_errors"] == [] and cap["capture_finished"] is True and cap["terminal_and_owned_cost_complete"] is True)
    for name in ["stdin","stdout","stderr"]:
        pin=cap["sinks"][name];b=raw_bytes["helper."+name+".raw"]
        check("raw","sink/"+name,pin["all_observed_bytes_retained"] is True and pin["fd_closed"] is True and pin["bytes"] == len(b) and pin["sha256"] == sha(b))
    sin,sout=frames(raw_bytes["helper.stdin.raw"],"stdin"),frames(raw_bytes["helper.stdout.raw"],"stdout")
    check("wire","90_frames_per_stream",len(sin) == len(sout) == 90)
    check("wire","frame_kinds", [x["kind"] for x in sin] == ["bootstrap"]+["query"]*88+["finish"] and [x["kind"] for x in sout] == ["ready"]+["reply"]*88+["final"])
    check("wire","empty_stderr",raw_bytes["helper.stderr.raw"] == b"")
    check("wire","bootstrap_body_elf_generation",sin[0]["body"] == {"bytes":6272,"sha256":sha(body)} and sin[0]["elf"]["sha256"] == profile["assets"]["router.so"]["sha256"] and sin[0]["generation_hi_u32"] == 0 and sin[0]["generation_lo_u32"] == 2 and sin[0]["max_queries"] == 88)
    natives=worker["native_u64_records"]
    check("native","88_native_records",len(natives) == len(field_records) == 88)
    for k,(nr,(i,f)) in enumerate(zip(natives,field_records),1):
        rep=nr["complete_reply"];pg=nr["provisional_gate_record"];q=sin[k]
        check("native",str(k)+"/live_forward_binding",nr["hidden"] == f["hidden"] and nr["label"] == f["label"] and nr["input_ids"] == f["input_ids"])
        check("native",str(k)+"/complete_reply_wire",rep == sout[k] and pg["native_reply"] == rep)
        check("native",str(k)+"/full_u64",len(rep["native_u64_hex"]) == 16 and int(rep["native_u64_hex"],16)>>32 == rep["abi_status_u32"] == 0 and int(rep["native_u64_hex"],16)&0xffffffff == rep["core_u32"] == f["route"] and 0 <= rep["core_u32"] <= 12)
        check("native",str(k)+"/exact_query_body",q["ordinal"] == rep["ordinal"] == k and q["query"] == rep["query"] == {"bytes":512,"sha256":sha(hidden_rows[i])} and q["body"] == rep["body"] == {"bytes":6272,"sha256":sha(body)} and raw_bytes["snapshots/query-%03d.bin"%k] == hidden_rows[i] and raw_bytes["snapshots/body-%03d.bin"%k] == body)
        check("native",str(k)+"/readbufs_unchanged",rep["buffer_bytes_unchanged"] is True and rep["mappings_closed"] is True and rep["buffers"] == [{"argument":0,"byte_length":512,"kind":"readbuf","sha256":sha(hidden_rows[i])},{"argument":1,"byte_length":6272,"kind":"readbuf","sha256":sha(body)}])
        check("native",str(k)+"/provisional_not_terminal",rep["helper_terminal"] is False and pg["accepted"] is False and pg["termination_confirmed"] is False and pg["retry_allowed"] is False and pg["status"] == "reply_observed_provisional" and pg["native_wait4_cpu_seconds"] is None and pg["native_wait4_rss_bytes"] is None)
        check("native",str(k)+"/known_count_and_generation",rep["native_attempted"] == rep["native_returned"] == 1 and rep["generation"] == q["generation"] == "2" and rep["session"] == q["session"] == sin[0]["session"])
        check("native",str(k)+"/transport_deadlines",pg["pipe_write"]["frame_fully_written"] is True and pg["pipe_write"]["completed_within_deadline"] is True and pg["pipe_read"]["returned_within_deadline"] is True)
    final=sout[-1]
    check("native","normal_final_after88",final["status"] == "normal" and final["error"] is None and final["native_attempted"] == final["native_returned"] == final["queries_seen"] == final["replies_written"] == 88 and all(final[k] is True for k in ["input_eof_observed","runtime_after_verified","source_after_verified","sealed_context_closed"]))
    check("native","ctypes_elapsed_sum",int(final["ctypes_ns_sum"]) == sum(int(x["complete_reply"]["elapsed_ns"]) for x in natives))
    check("wire","all_stdin_intentions_delivered",cap["io_cutoff"]["stdin_frames_prepared"] == cap["io_cutoff"]["stdin_frames_sent"] == cap["io_cutoff"]["stdin_frames_sent_in_time"] == 90 and cap["io_cutoff"]["pipe_write_bytes_returned"] == len(raw_bytes["helper.stdin.raw"]) and cap["io_cutoff"]["pipe_read_bytes_returned"] == len(raw_bytes["helper.stdout.raw"]))

    candidate=ref_json(worker["seal"]["candidate"],"seal_candidate")
    commit=ref_json(worker["seal"]["done"],"seal_done")
    response=worker["seal"]["response"]
    check("seal","eligible_is_not_accepted",candidate["status"] == "eligible_pending_local_commit" and candidate["accepted_queries"] == 0 and candidate["generation_finalized"] is False and candidate["termination_confirmed"] is True and len(candidate["probe_receipts"]) == 152)
    check("seal","all152_probe_custody",candidate["complete_probe_custody"]["probes"] == 152 and len(candidate["complete_probe_custody"]["done_records"]) == 152 and candidate["complete_probe_custody"]["model_or_native_reexecution"] is False)
    for i, drec in enumerate(candidate["complete_probe_custody"]["done_records"]):
        f=records[i]; original_done=done_objects[i+1]
        check("seal_probe_custody",str(i+1)+"/durable_refs",
              drec["done"] == {k:f["done"][k] for k in ("bytes","sha256")}
              and drec["request"]["done_path"] == f["done"]["path"]
              and drec["request"]["request_id"] == requests[i+1]["id"]
              and drec["request"]["request_sha256"] == original_done["request_sha256"]
              and drec["evidence"] == f["evidence"]
              and drec["generation_receipt"] == f["generation_receipt"]
              and drec["outputs"] == f["outputs"]
              and drec["response_sha256"] == sha(canonical(responses[i+1])))
    check("seal","durable_done_is_same_response",commit == done_objects[153] and commit["response"]["result"] == response and worker["seal"]["done"] == owner["final_seal_done"])
    check("seal","only_local_commit_accepts",response["status"] == "locally_committed_by_durable_done" and response["accepted_queries"] == response["eligible_queries"] == 88 and response["complete_probe_count"] == 152 and response["probe_roles"] == {"field":88,"parent_counterfactual":64} and response["generation_finalized"] is True and response["provisional"] is False and response["termination_confirmed"] is True and response["external_runtime_generation_authority"] is False and response["production_activation"] is False)
    check("seal","final_parent_restore",response["all_76_parent_fields_restored"] is True and candidate["all_76_parent_fields_restored"] is True)
    helper=worker["seal"]["helper_process"]
    check("seal","one_helper_known_wait4",helper["start_attempted"] is True and helper["handle_returned"] is True and helper["primary_terminal_received"] is True and helper["primary_exit_code"] == 0 and helper["terminal_unknown"] is False and helper["owned_tree_empty"] is True and helper["cleanup_errors"] == [] and len(helper["wait4"]) == 1 and helper["wait4"][0]["exit_code"] == 0)
    check("seal","same_helper_cost_record",owner["helper_wait4"] == helper)
    check("seal","close_retains_without_recompute",worker["close"]["closed"] is True and worker["close"]["artifacts_retained"] is True and worker["close"]["forward_examples"] == 152 and worker["close"]["patch_candidates"] == 0)

    check("bytes","model_owner_stdout_original",read(MAIN/"artifacts/logs/held_model.stdout") == read(SCI/"model/OWNER_RESULT.json"))
    check("bytes","actions_shell_stdout_original",read(LAUNCH/"pft971240-runtime-held-live152-actions-v2-launcher-53230001514/entry.stdout") == read(MAIN/"artifacts/RUN_RECEIPT.json"))
    check("bytes","empty_shell_stderr_exit0",read(LAUNCH/"pft971240-runtime-held-live152-actions-v2-launcher-53230001514/entry.stderr") == b"" and read(LAUNCH/"pft971240-runtime-held-live152-actions-v2-launcher-53230001514/entry.exit") == b"0\n")
    check("cost","seven_phase_names",[x["name"] for x in actions["phases"]] == ["A","B","venv","install","pip_check","installed","held_model"])
    phase_cost=[]
    for ph in actions["phases"]:
        check("phase",ph["name"]+"/known_terminal",ph["completed"] is True and ph["primary_exit_code"] == 0 and ph["terminal_unknown"] is False and ph["owned_tree_empty"] is True and ph["cleanup_errors"] == [] and ph["errors"] == [] and len(ph["wait4"]) == 1)
        for stream in ["stdout","stderr"]:
            b=read(MAIN/"artifacts/logs"/(ph["name"]+"."+stream))
            check("phase",ph["name"]+"/"+stream,len(b) == ph[stream]["bytes"] and sha(b) == ph[stream]["sha256"])
        phase_cost.append({"name":ph["name"],"wait4_cpu_seconds_decimal":str(cpu_decimal(ph["wait4"])),"wall_through_cleanup_seconds":ph["wall_seconds_through_cleanup"],"peak_rss_kib":ph["raw_wait4_peak_rss_max_kib"]})
    SUMMARY.update({
        "actual_status":worker["status"],"counts":expected_counts,"scientific_gates":worker["gates"],
        "original_run":53230001514,"original_job":164840596169,"commit":"f4a17f21f3e15e78a4615f1b7f215337ad687aee",
        "scientific_files":2534,"scientific_raw_bytes":42164241,"rpc_records":155,
        "state_observations_in_probes":456,"state_field_comparisons":456*76,
        "reported_teacher_margins_units_2pow_minus149":[x["margin_units_2pow_minus149"] for x in worker["teacher"]],
        "protection_complete_byte_equal_pairs":64,"compared_logit_bytes_per_pair":201216,
        "native_reply_records":88,"helper_frames_per_direction":90,
        "helper_ctypes_ns_sum":final["ctypes_ns_sum"],"phases":phase_cost,
        "seven_phase_wait4_cpu_seconds_decimal":str(sum((cpu_decimal(x["wait4"]) for x in actions["phases"]),Decimal(0))),
        "whole_worker_wait4_cpu_seconds_decimal":str(cpu_decimal(owner["wait4"])),
        "helper_wait4_cpu_seconds_decimal":str(cpu_decimal(helper["wait4"])),
        "helper_wait4_peak_rss_kib":helper["raw_wait4_peak_rss_max_kib"],
        "whole_worker_wait4_peak_rss_kib":owner["raw_wait4_peak_rss_max_kib"],
        "owner_prefix_cpu_seconds":owner["owner_prefix_cpu_seconds"],
        "owner_prefix_wall_seconds":owner["owner_prefix_wall_seconds"],
        "actions_owner_prefix":actions["actions_owner_prefix"],
        "cost_nesting":"The helper is included in worker wait4, which is included in held_model phase wait4. Do not add these nested values to the seven direct-phase total.",
        "cpu_scope_correction":"Actions RUSAGE_SELF is cumulative and includes imports. Its main wall prefix begins after imports. The old excludes_imports label is not a valid qualification of cumulative self CPU.",
        "audit_scope":"Full file/hash/CRC custody, JSON/schema/identity and raw-byte equalities only. No numeric F32 decoding, margin recomputation, model forward, ELF helper, new route, training or weight construction.",
        "numeric_claim_limit":"Margins, finite values and argmax are original saved producer observations; this audit checks their exact integer records, thresholds and cross-record binding, not a fresh numerical evaluation.",
        "generation_authority":"Local durable Runtime Dispatcher done only; external authority and cross-host lease remain false."
    })

try:
    main()
except BaseException as exc:
    FAILURES.append({"scope":"auditor","name":"unexpected_reader_exception","pass":False,"details":{"type":type(exc).__name__,"message":str(exc),"traceback":traceback.format_exc()}})
result={
    "schema":"pft.held152-r3.independent-saved-record-review.v3",
    "status":"saved_record_verified_with_summary_alias_defect" if not FAILURES else "saved_record_review_failed",
    "complete":not FAILURES,"checks_total":len(CHECKS),"checks_passed":sum(x["pass"] for x in CHECKS),
    "failures":FAILURES,"original_summary_defects":DEFECTS,"all_original_summary_copies_consistent":False,"counts_by_scope":dict(Counter(x["scope"] for x in CHECKS)),
    "inputs":INPUTS,"summary":SUMMARY,"checks":CHECKS,
    "reviewer_process":{"wall_ns_to_encoding":time.monotonic_ns()-START,"cpu_ns_to_encoding":time.process_time_ns()-CPU,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
    "new_model_or_native_calls":0,"producer_imports":0,"F32_word_decode_calls":0}
raw=(json.dumps(result,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
REPORT.parent.mkdir(parents=True,exist_ok=True)
with REPORT.open("xb") as out:
    out.write(raw);out.flush();os.fsync(out.fileno())
print(json.dumps({"status":result["status"],"checks_total":len(CHECKS),"checks_passed":result["checks_passed"],"failures":FAILURES,"result_bytes":len(raw),"result_sha256":sha(raw),"summary":SUMMARY},sort_keys=True))
sys.exit(0 if not FAILURES else 1)

