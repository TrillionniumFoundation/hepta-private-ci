"""SOURCE_ONLY: live held-generation Dispatcher acceptance on fixed original prefixes."""
import hashlib
import os
from pathlib import Path
import re
import struct
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from acceptance_common import create_json, encoded, error, loads, need, pin, read_exact
PROFILE = "pythia14m_indexed12_held_v1"
FIXTURE_PIN = {"bytes":42643,"sha256":"35e297322206ee9d06a7d71463650114695c4eeb77694de2cfeef7ea2ba7c274"}
PACKAGE_DIGEST = "49075b81aaa54ed74591090d212dfc4369c3996f5021f236e8117fd93f6cf185"
BODY_PIN = {"bytes":6272,"sha256":"ceea54455e7074be3008d191f2a22684d4a174be934bf3fb80539e0166c109ac"}
V, DEN = 50304, 1 << 149
def read_bound(path, expected):
    return read_exact(Path(path), expected)

def units(word):
    fraction, exponent = word & 0x7fffff, (word >> 23) & 255
    need(exponent != 255, "NONFINITE")
    value = fraction if exponent == 0 else ((1 << 23) | fraction) << (exponent - 1)
    return -value if word & 0x80000000 else value


def key(word):
    need(((word >> 23) & 255) != 255, "NONFINITE")
    if (word & 0x7fffffff) == 0:
        word = 0
    return (~word & 0xffffffff) if word & 0x80000000 else (word | 0x80000000)


def words(raw):
    need(type(raw) is bytes and len(raw) == 4 * V, "VOCAB_EXTENT")
    result = tuple(x[0] for x in struct.iter_unpack("<I", raw))
    for w in result:
        need(((w >> 23) & 255) != 255, "NONFINITE")
    return result


def argmax(row):
    return max(range(V), key=lambda i: key(row[i]))


def margin(raw, target):
    row = words(raw)
    need(type(target) is int and 0 <= target < V, "TARGET")
    other = max((i for i in range(V) if i != target), key=lambda i: key(row[i]))
    difference = units(row[target]) - units(row[other])
    return {"target": target, "argmax": argmax(row), "competitor": other,
            "margin_units_2pow_minus149": str(difference),
            "margin_at_least_one": difference >= DEN, "strict_target_argmax": difference > 0}


def retention(parent, field):
    a, b = words(parent), words(field)
    maximum, changed = 0, 0
    for x, y in zip(a, b):
        if x != y:
            changed += 1
            maximum = max(maximum, abs(units(x) - units(y)))
    return {"all_50304_compared": True, "all_bytes_equal": parent == field,
            "changed_bit_patterns": changed, "max_units_2pow_minus149": str(maximum),
            "max_difference_at_most_1_over5000": maximum * 5000 <= DEN,
            "argmax_equal": argmax(a) == argmax(b)}



def execution_guard(held, output, counts):
    helper = str(held / "candidate/workers/weight/weight_runtime/pythia_held_helper.py")
    child_root = str(output / "artifacts/indexed12-held-session-v1")
    executable = str(Path(sys.executable).resolve(strict=True))
    def audit(event, args):
        if event.startswith("socket."):
            raise RuntimeError("NETWORK_FORBIDDEN")
        if event == "subprocess.Popen":
            exe, argv, cwd, env = args
            counts["helper_spawn_attempts"] += 1
            need(counts["helper_spawn_attempts"] == 1 and exe == executable and
                 type(argv) in (list, tuple) and len(argv) == 15 and
                 list(argv[:5]) == [executable, "-I", "-B", "-S", helper] and
                 list(argv[5:8]) == ["--output", child_root, "--session"] and
                 re.fullmatch("[0-9a-f]{64}", argv[8]) and
                 argv[9] == "--manifest-sha256" and re.fullmatch("[0-9a-f]{64}", argv[10]) and
                 argv[11] == "--manifest-bytes" and re.fullmatch("[1-9][0-9]{0,6}", argv[12]) and
                 list(argv[13:]) == ["--parent", str(os.getpid())] and
                 str(cwd) == child_root and env == dict(os.environ), "ONLY_ONE_FIXED_HELPER")
        elif event in ("os.system", "os.fork", "os.forkpty", "os.exec", "os.posix_spawn"):
            raise RuntimeError("EXTRA_PROCESS_FORBIDDEN")
    sys.addaudithook(audit)


def main(admission_file):
    a = loads(read_exact(Path(admission_file), cap=65536))
    need(a["authorized"] is True and a["mode"] == "model152" and
         a["worker_package_sha256"] == PACKAGE_DIGEST, "CHILD_ADMISSION")
    held, out = Path(a["held_root"]), Path(a["worker_output"])
    need(out.is_absolute() and out.parent.resolve(strict=True) == out.parent, "OUTPUT_PATH")
    out.mkdir(mode=0o700, exist_ok=False)
    fixture = loads(read_exact(Path(__file__).with_name("FIXTURES_V1.json"), FIXTURE_PIN))
    need(fixture["schema"] == "pft.indexed12-combination-fixtures.v1" and
         (len(fixture["teacher"]), len(fixture["protection"]), len(fixture["recursive"])) == (12,64,4),
         "FIXTURE_ROSTER")
    need(sum(len(x["input_ids"]) for x in fixture["teacher"]) == 120 and
         sum(len(x["input_ids"]) for x in fixture["protection"]) == 896 and
         sum(sum(len(x["initial_ids"])+i for i in range(3)) for x in fixture["recursive"]) == 120 and
         all(x["generation_cap"] == 3 and len(x["expected_ids"]) == 3 and
             x["eos_id"] == 0 and x["expected_ids"][-1] == 0 for x in fixture["recursive"]),
         "FIXTURE_FIXED_POSITION_CONTRACT")
    sys.path.insert(0, str(held / "candidate/workers/weight"))
    counts = {"helper_spawn_attempts":0, "model_attempted":0, "model_returned":0,
              "model_validated":0, "positions_attempted":0, "positions_validated":0,
              "field_validated":0, "parent_counterfactual_validated":0, "native_replies_validated":0}
    execution_guard(held, out, counts)
    from weight_runtime.transport import Dispatcher, Deadline, response_bytes
    from weight_runtime.errors import digest
    d = Dispatcher(a["session_id"])
    result = {"schema":"pft.held-indexed152-acceptance.v2", "status":"entered", "counts":counts,
              "teacher":[], "protection":[], "recursive":[], "forward_records":[],
              "native_u64_records":[], "rpc_records":[], "historical_drift":[], "errors":[],
              "generation":"2", "external_runtime_generation_authority":False,
              "new_weight_constructions":0, "new_weight_RNE":0, "model_training":False,
              "saved88_replay":False, "fresh_holdout":False,
              "general_knowledge_preservation_claim":False, "native_per_query_cpu_or_rss":None,
              "whole_worker_wait4":None, "whole_worker_cost_location":"launcher OWNER_RESULT.json"}
    requests = responses = None
    rpc_count, opened, close_attempted = 0, False, False
    binding = None
    io = {}

    def rpc(op, params):
        nonlocal rpc_count
        rpc_count += 1
        need(rpc_count <= 155, "FIXED_RPC_CAP")
        request = {"id":"held152-%03d-%s" % (rpc_count,op), "op":op,
                   "session_id":a["session_id"], "params":params}
        raw = encoded(request)
        need(len(raw) <= 8192, "HELD_REQUEST_CAP")
        requests.write(raw); requests.flush(); os.fsync(requests.fileno())
        row = {"ordinal":rpc_count, "request":request, "returned":False,
               "successful_done_verified":False}
        result["rpc_records"].append(row)
        try:
            with Deadline(120000):
                response = d.handle(request)
            row["returned"] = True
            b = response_bytes(response)
            need(len(b) <= 49152, "HELD_RESPONSE_CAP")
            responses.write(b); responses.flush(); os.fsync(responses.fileno())
            need(response.get("id") == request["id"], "RESPONSE_ID")
            need(response.get("ok") is True,
                 "RPC_FAILURE:" + str(response.get("error",{}).get("code")))
            path = out / "artifacts/requests" / (digest(request["id"])+".done.json")
            raw_done = read_exact(path, cap=65536, io=io)
            done = loads(raw_done)
            need(done["request_sha256"] == digest(request) and done["response"] == response,
                 "DURABLE_DONE_RESPONSE_BINDING")
            row.update(successful_done_verified=True, done={"path":str(path), **pin(raw_done)})
            return response["result"], row
        except BaseException as exc:
            d._held_failure(None, "fixture_rpc_retention", exc)
            row["error"] = error(exc, "rpc")
            raise

    def read_ref(ref, size=None):
        p = Path(ref["path"])
        need(p.is_absolute() and p.is_relative_to(out/"artifacts") and
             (size is None or ref["byte_length"] == size), "ARTIFACT_REFERENCE")
        return read_exact(p, {"bytes":ref["byte_length"],"sha256":ref["sha256"]},
                          cap=1<<20, io=io)

    def forward(ids, role, label):
        counts["model_attempted"] += 1
        counts["positions_attempted"] += len(ids)
        need(counts["model_attempted"] <= 152 and counts["positions_attempted"] <= 2032,
             "FIXED_MODEL_BUDGET")
        value, rpc_row = rpc("probe", {"timeout_ms":120000, "inputs":{
            "generation":"2", "role":role, "input_ids":list(ids),
            "tokenizer_sha256":a["assets_pins"]["tokenizer.json"]["sha256"]}})
        counts["model_returned"] += 1
        acceptance = value["generation_acceptance"]
        need(acceptance["provisional"] is True and acceptance["generation_finalized"] is False and
             acceptance["helper_termination_confirmed"] is False and
             acceptance["generation_binding"] == binding, "PROVISIONAL_MODEL_RESPONSE")
        rec = value["computation"]
        need(rec["validated"] is True and rec["all_76_restored"] is True and
             rec["body_invocations"] == rec["head_invocations"] == rec["head_returns"] == 1,
             "SINGLE_BODY_FULL_HEAD_RESTORED")
        need(rec["head_input_shape"] == [1,len(ids),128] and
             rec["full_head_output_shape"] == [1,len(ids),V], "FULL_HEAD_SHAPE")
        for key_name in ("outputs","evidence","generation_receipt"):
            read_ref(value[key_name])
        logits, hidden = read_ref(rec["raw_logits"],201216), read_ref(rec["raw_hidden"],512)
        route = rec["selected_route"]
        need(type(route) is int and 0 <= route <= 12, "ROUTE")
        if role == "field":
            native = rec["gate"]["native_reply"]
            need(re.fullmatch("[0-9a-f]{16}",native["native_u64_hex"]) is not None,
                 "COMPLETE_NATIVE_U64")
            u = int(native["native_u64_hex"],16)
            need(u >> 32 == native["abi_status_u32"] == 0 and
                 (u & 0xffffffff) == native["core_u32"] and
                 (u <= 12 or u == 0x80000000) and route == (u if u <= 12 else 0),
                 "NATIVE_U64_NO_TRUNCATION")
            need(native["buffers"] == [
                {"argument":0,"kind":"readbuf","byte_length":512,
                 "sha256":hashlib.sha256(hidden).hexdigest()},
                {"argument":1,"kind":"readbuf","byte_length":6272,"sha256":BODY_PIN["sha256"]}] and
                 native["buffer_bytes_unchanged"] is True and native["mappings_closed"] is True and
                 native["native_attempted"] == native["native_returned"] == 1 and
                 native["helper_terminal"] is False, "LIVE_HIDDEN_READBUF_BINDING")
            counts["native_replies_validated"] += 1
            result["native_u64_records"].append({"label":label,"input_ids":list(ids),
                "hidden":rec["raw_hidden"],"complete_reply":native,"provisional_gate_record":rec["gate"]})
        else:
            need(route == 0 and rec["gate"]["native_invoked"] is False,
                 "PARENT_WITHOUT_NATIVE_CALL")
        counts["model_validated"] += 1
        counts[role+"_validated"] += 1
        counts["positions_validated"] += len(ids)
        result["forward_records"].append({"label":label,"role":role,"input_ids":list(ids),
            "logits":rec["raw_logits"],"hidden":rec["raw_hidden"],"route":route,
            "outputs":value["outputs"],"evidence":value["evidence"],
            "generation_receipt":value["generation_receipt"],"done":rpc_row["done"],
            "all_76_restored":True,"provisional":True})
        return logits,hidden,route

    try:
        requests = (out/"REQUESTS.jsonl").open("xb")
        responses = (out/"RESPONSES.jsonl").open("xb")
        value,_ = rpc("open",{"timeout_ms":120000,"input_roots":a["input_roots"],
            "output_root":str(out/"artifacts"),"provider":PROFILE,"cpu_threads":1,
            "limits":{"max_forward_examples":152,"max_artifact_bytes":1048576,
                      "max_artifacts_bytes":134217728},
            "model":{"profile":PROFILE,"generation":"2","assets":a["assets"],
                     "hepta_root":a["hepta_root"],"worker_package_sha256":PACKAGE_DIGEST}})
        result["open"] = value
        binding,opened = value["model"]["binding_id"],True
        for item in fixture["teacher"]:
            raw,hidden,route = forward(item["input_ids"],"field",item["id"])
            result["teacher"].append({**margin(raw,item["target"]),"id":item["id"],"route":route,
                "expected_route":item["expected_route"],"route_matches":route==item["expected_route"]})
            result["historical_drift"].append({"id":item["id"],
                "hidden_hash_equal":hashlib.sha256(hidden).hexdigest()==item["historical_hidden_sha256"],
                "logits_hash_equal":hashlib.sha256(raw).hexdigest()==item["historical_logits_sha256"]})
        for item in fixture["protection"]:
            pa,hp,_ = forward(item["input_ids"],"parent_counterfactual",item["id"])
            ca,hc,route = forward(item["input_ids"],"field",item["id"])
            result["protection"].append({**retention(pa,ca),"id":item["id"],"route":route,
                "parent_route":route==0,"hidden_bytes_equal":hp==hc})
            result["historical_drift"].append({"id":item["id"],
                "parent_hidden_hash_equal":hashlib.sha256(hp).hexdigest()==item["historical_parent_hidden_sha256"],
                "parent_logits_hash_equal":hashlib.sha256(pa).hexdigest()==item["historical_parent_logits_sha256"]})
        routes = {tuple(x["input_ids"]):x["expected_route"] for x in fixture["teacher"]}
        for item in fixture["recursive"]:
            prefix,generated,steps = list(item["initial_ids"]),[],[]
            for k in range(item["generation_cap"]):
                raw,_,route = forward(prefix,"field","%s_recursive_%d"%(item["id"],k))
                m = margin(raw,item["expected_ids"][k])
                target_route = routes.get(tuple(prefix))
                steps.append({**m,"step":k,"input_ids":list(prefix),"route":route,
                    "expected_route_if_target_prefix":target_route,
                    "target_prefix_route_matches":target_route is None or route==target_route})
                actual = m["argmax"]
                generated.append(actual)
                prefix.append(actual)
                if actual==item["eos_id"]:
                    break
            result["recursive"].append({"id":item["id"],"steps":steps,"generated_ids":generated,
                "expected_ids":item["expected_ids"],
                "stopped_on_eos":bool(generated and generated[-1]==item["eos_id"]),
                "exact_sequence_including_eos":generated==item["expected_ids"]})
        seal,seal_rpc = rpc("seal",{"generation":"2","binding_id":binding,
            "expected_probe_count":counts["model_validated"],
            "expected_query_count":counts["native_replies_validated"],"timeout_ms":120000})
        need(seal["generation_finalized"] is True and seal["provisional"] is False and
             seal["status"]=="locally_committed_by_durable_done" and
             seal["accepted_queries"]==counts["native_replies_validated"] and
             seal["complete_probe_count"]==counts["model_validated"] and
             seal["termination_confirmed"] is True and
             seal["all_76_parent_fields_restored"] is True,"FINAL_SEAL_DONE")
        candidate=loads(read_ref(seal["seal"]["candidate"]))
        terminal=candidate["helper_terminal"]
        process=terminal["process"]
        need(process["start_attempted"] is True and process["handle_returned"] is True and
             process["primary_terminal_received"] is True and process["primary_exit_code"]==0 and
             process["terminal_unknown"] is False and process["owned_tree_empty"] is True and
             process["complete_owned_cost_available"] is True and len(process["wait4"])==1 and
             terminal["raw"]["schema"] == "hepta.weight.held-raw-custody.v2" and
             terminal["raw"]["complete"] is True and
             terminal["raw"]["observed_file_inventory_complete"] is True and
             terminal["raw"]["stream_capture_complete"] is True and
             terminal["raw"]["capture"]["stream_capture_complete"] is True and
             terminal["raw"]["capture"]["output_eof_observed"] == ["stderr","stdout"] and
             terminal["reply_count"]==counts["native_replies_validated"],"HELPER_FINAL_WAIT4")
        result["seal"]={"response":seal,"done":seal_rpc["done"],"candidate":seal["seal"]["candidate"],
            "helper_process":process,"raw_custody":terminal["raw"],"candidate_was_provisional":True}
        close_attempted=True
        result["close"],_=rpc("close",{"timeout_ms":120000})
        opened=False
        result["gates"]={
            "teacher12_margin_ge1":len(result["teacher"])==12 and all(
                x["margin_at_least_one"] and x["route_matches"] for x in result["teacher"]),
            "protection64_parent_route":len(result["protection"])==64 and all(
                x["parent_route"] for x in result["protection"]),
            "protection64_complete_parent_bytes":len(result["protection"])==64 and all(
                x["all_bytes_equal"] and x["hidden_bytes_equal"] for x in result["protection"]),
            "protection64_difference_le_1_over5000":len(result["protection"])==64 and all(
                x["max_difference_at_most_1_over5000"] for x in result["protection"]),
            "protection64_argmax":len(result["protection"])==64 and all(
                x["argmax_equal"] for x in result["protection"]),
            "four_live_recursive_eos":len(result["recursive"])==4 and all(
                x["exact_sequence_including_eos"] and all(y["target_prefix_route_matches"]
                for y in x["steps"]) for x in result["recursive"]),
            "positive_full_workload":counts["model_validated"]==152 and counts["field_validated"]==88 and
                counts["parent_counterfactual_validated"]==64 and counts["positions_validated"]==2032 and
                counts["native_replies_validated"]==88 and counts["helper_spawn_attempts"]==1,
            "final_durable_seal":seal_rpc["successful_done_verified"] and
                seal["generation_finalized"] is True,
            "all_returns_restore76":len(result["forward_records"])==counts["model_validated"] and
                all(x["all_76_restored"] for x in result["forward_records"])}
        result["scientific_gates_passed"]=all(result["gates"].values())
        result["status"]="completed_passed" if result["scientific_gates_passed"] else "completed_negative"
    except BaseException as exc:
        result["status"]="failed_or_unknown"
        result["errors"].append(error(exc,"fixture"))
        d._held_failure(None,"fixture_failure",exc)
    finally:
        if opened and not close_attempted and rpc_count<155:
            close_attempted=True
            try:
                result["close_after_failure"],_=rpc("close",{"timeout_ms":120000})
            except BaseException as exc:
                result["errors"].append(error(exc,"close_after_failure"))
        for stream in (requests,responses):
            if stream is not None:
                stream.close()
        result["rpc_attempts"]=rpc_count
        result["io_before_result_write"]=dict(io)
        result["cost_scope"]={"whole_worker":"launcher wait4; do not add helper wait4 twice",
            "probe_cost":"original Session.dispatch prefix excludes response/done publication",
            "fixture_metrics":"full-vocabulary integer F32 analysis included in worker CPU",
            "historical_hashes":"original exposed observations, separate from matched-pair gates"}
        create_json(out/"HELD152_RESULT.json",result,2<<20)
    summary={k:result.get(k) for k in ("schema","status","counts","scientific_gates_passed")}
    sys.stdout.buffer.write(encoded(summary));sys.stdout.buffer.flush()
    return 0 if result["status"] in ("completed_passed","completed_negative") else 1

if __name__=="__main__":
    raise SystemExit(main(sys.argv[1]))
