"""Bounded real Dispatcher / indexed12 Provider composition. Prepared, not run."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

V, DEN = 50304, 1 << 149


def need(ok, code):
    if not ok:
        raise RuntimeError(code)


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode() + b"\n"


def write_json(path, value):
    raw = encoded(value)
    need(len(raw) <= 1 << 20, "RESULT_CAP")
    with path.open("xb") as stream:
        need(stream.write(raw) == len(raw), "SHORT_WRITE")
        stream.flush()
        os.fsync(stream.fileno())


def read_bound(path, pin):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path and not path.is_symlink(),
         "CANONICAL_FILE")
    with path.open("rb") as stream:
        raw = stream.read(pin["bytes"] + 1)
    need(len(raw) == pin["bytes"] and hashlib.sha256(raw).hexdigest() == pin["sha256"],
         "FILE_IDENTITY")
    return raw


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


def execution_guard(root, counts):
    python, parent = sys.executable, str(os.getpid())
    def audit(event, args):
        if event.startswith("socket."):
            raise RuntimeError("NETWORK_FORBIDDEN")
        if event == "subprocess.Popen":
            executable, argv, cwd, env = args
            counts["native_spawn_attempts"] += 1
            need(counts["native_spawn_attempts"] <= 88 and executable == python and
                 list(argv) == [python, "-B", "-E", "-s", "-m",
                   "hepta.hia_agent_runner", parent, "268435456", "1"] and
                 str(cwd) == root and env is None, "ONLY_FIXED_NATIVE_CHILD")
        elif event in ("os.system", "os.fork", "os.forkpty", "os.exec", "os.posix_spawn"):
            raise RuntimeError("EXTRA_PROCESS_FORBIDDEN")
    sys.addaudithook(audit)


def main(admission_file):
    admission = json.loads(Path(admission_file).read_bytes())
    need(admission["authorized"] is True and admission["mode"] == "model152", "ADMISSION")
    root, output = Path(admission["source_root"]), Path(admission["output_root"])
    fixture = json.loads(read_bound(root / "FIXTURES_V1.json", admission["fixture_pin"]))
    need(fixture["schema"] == "pft.indexed12-combination-fixtures.v1" and
         (len(fixture["teacher"]), len(fixture["protection"]), len(fixture["recursive"])) == (12, 64, 4),
         "FIXTURE_ROSTER")
    sys.path.insert(0, str(root / "prepared/workers/weight"))
    counts = {"native_spawn_attempts": 0, "model_attempted": 0, "model_returned": 0,
              "field_returned": 0, "parent_counterfactual_returned": 0, "positions_returned": 0}
    execution_guard(str(Path(admission["hepta_root"]).resolve()), counts)
    from weight_runtime.transport import Dispatcher, Deadline, response_bytes
    from weight_runtime.errors import loads
    dispatcher = Dispatcher(admission["run_id"])
    result = {"schema": "pft.runtime-indexed12-combination-result.v1", "status": "entered",
              "generation": "2", "counts": counts, "teacher": [], "protection": [],
              "recursive": [], "raw_forward_records": [], "historical_drift": [], "errors": [],
              "new_weight_constructions": 0, "new_weight_RNE": 0, "retries": 0,
              "HIA_registration_build_or_adoption_calls": 0, "model_trained": False,
              "native_original_stdout_stderr": None, "native_separate_wait4_cpu": None,
              "fresh_holdout": False, "general_knowledge_preservation_claim": False}
    rpc_count, opened, close_attempted = 0, False, False
    requests, responses = (output / "REQUESTS.jsonl").open("xb"), (output / "RESPONSES.jsonl").open("xb")
    def rpc(operation, params):
        nonlocal rpc_count, close_attempted
        if operation == "close":
            need(not close_attempted, "CLOSE_ALREADY_ATTEMPTED")
            close_attempted = True
        rpc_count += 1
        need(rpc_count <= 154, "RPC_CAP")
        request = {"id": f"indexed12-{rpc_count:03d}-{operation}", "op": operation,
                   "session_id": admission["run_id"], "params": params}
        raw = encoded(request)
        need(len(raw) <= 1 << 20, "REQUEST_CAP")
        need(requests.write(raw) == len(raw), "REQUEST_SHORT_WRITE")
        requests.flush(); os.fsync(requests.fileno())
        with Deadline(120000 if operation == "open" else 30000):
            response = dispatcher.handle(loads(raw))
        returned = response_bytes(response)
        need(responses.write(returned) == len(returned), "RESPONSE_SHORT_WRITE")
        responses.flush(); os.fsync(responses.fileno())
        need(response.get("id") == request["id"], "RESPONSE_ID")
        need(response.get("ok") is True, "RPC_FAILURE:" + str(response.get("error", {}).get("code")))
        return response["result"]
    def read_ref(ref, count):
        path = Path(ref["path"])
        need(path.resolve(strict=True) == path and path.is_relative_to(output / "artifacts") and
             ref["byte_length"] == count, "RAW_REFERENCE")
        return read_bound(path, {"bytes": count, "sha256": ref["sha256"]})
    def forward(ids, role, label):
        counts["model_attempted"] += 1
        response = rpc("probe", {"timeout_ms": 30000, "inputs": {
            "generation": "2", "role": role, "input_ids": ids,
            "tokenizer_sha256": admission["tokenizer_sha256"]}})
        counts["model_returned"] += 1
        counts[role + "_returned"] += 1
        counts["positions_returned"] += len(ids)
        rec = response["computation"]
        need(rec["validated"] is True and rec["all_76_restored"] is True and
             rec["body_invocations"] == rec["head_invocations"] == rec["head_returns"] == 1,
             "ORIGINAL_FULL_HEAD_AND_RESTORE")
        logits, hidden = read_ref(rec["raw_logits"], 201216), read_ref(rec["raw_hidden"], 512)
        route = rec["selected_route"]
        need(type(route) is int and 0 <= route <= 12, "ROUTE")
        result["raw_forward_records"].append({"label": label, "role": role, "input_ids": list(ids),
            "logits": rec["raw_logits"], "hidden": rec["raw_hidden"], "route": route,
            "generation_receipt": response["generation_receipt"], "all_76_restored": True})
        return logits, hidden, route
    try:
        result["admission"] = rpc("open", {"input_roots": admission["input_roots"],
            "output_root": str(output / "artifacts"), "provider": "pythia14m_indexed12_v1",
            "cpu_threads": 1, "limits": {"max_forward_examples": 152,
                "max_artifact_bytes": 1048576, "max_artifacts_bytes": 134217728},
            "model": {"profile": "pythia14m_indexed12_v1", "generation": "2",
                "assets": admission["assets"], "hepta_root": admission["hepta_root"],
                "worker_package_sha256": admission["worker_package_sha256"]}})
        opened = True
        for item in fixture["teacher"]:
            logits, hidden, route = forward(item["input_ids"], "field", item["id"])
            result["teacher"].append({**margin(logits, item["target"]), "id": item["id"],
                "route": route, "expected_route": item["expected_route"],
                "route_matches": route == item["expected_route"]})
            result["historical_drift"].append({"id": item["id"],
                "hidden_hash_equal": hashlib.sha256(hidden).hexdigest() == item["historical_hidden_sha256"],
                "logits_hash_equal": hashlib.sha256(logits).hexdigest() == item["historical_logits_sha256"]})
        for item in fixture["protection"]:
            parent, hp, _ = forward(item["input_ids"], "parent_counterfactual", item["id"])
            field, hf, route = forward(item["input_ids"], "field", item["id"])
            result["protection"].append({**retention(parent, field), "id": item["id"],
                "route": route, "parent_route": route == 0, "hidden_bytes_equal": hp == hf})
            result["historical_drift"].append({"id": item["id"],
                "parent_hidden_hash_equal": hashlib.sha256(hp).hexdigest() == item["historical_parent_hidden_sha256"],
                "parent_logits_hash_equal": hashlib.sha256(parent).hexdigest() == item["historical_parent_logits_sha256"]})
        route_by_prefix = {tuple(x["input_ids"]): x["expected_route"] for x in fixture["teacher"]}
        for item in fixture["recursive"]:
            prefix, generated, steps = list(item["initial_ids"]), [], []
            for index in range(item["generation_cap"]):
                logits, _, route = forward(prefix, "field", f'{item["id"]}_recursive_{index}')
                metric = margin(logits, item["expected_ids"][index])
                expected_route = route_by_prefix.get(tuple(prefix))
                steps.append({**metric, "step": index, "input_ids": list(prefix), "route": route,
                    "expected_route_if_target_prefix": expected_route,
                    "target_prefix_route_matches": expected_route is None or expected_route == route})
                actual = metric["argmax"]
                generated.append(actual)
                prefix.append(actual)
                if actual == item["eos_id"]:
                    break
            result["recursive"].append({"id": item["id"], "steps": steps, "generated_ids": generated,
                "expected_ids": item["expected_ids"], "stopped_on_eos": bool(generated and generated[-1] == 0),
                "exact_sequence_including_eos": generated == item["expected_ids"]})
        result["close"] = rpc("close", {})
        opened = False
        result["gates"] = {
            "teacher12_margin_ge1": len(result["teacher"]) == 12 and
                all(x["margin_at_least_one"] and x["route_matches"] for x in result["teacher"]),
            "protect64_parent_route": len(result["protection"]) == 64 and
                all(x["parent_route"] for x in result["protection"]),
            "protect64_full_parent_bytes": len(result["protection"]) == 64 and
                all(x["all_bytes_equal"] and x["hidden_bytes_equal"] for x in result["protection"]),
            "protect64_difference_le_1_over5000": len(result["protection"]) == 64 and
                all(x["max_difference_at_most_1_over5000"] for x in result["protection"]),
            "protect64_argmax": len(result["protection"]) == 64 and
                all(x["argmax_equal"] for x in result["protection"]),
            "four_recursive_eos": len(result["recursive"]) == 4 and all(
                x["exact_sequence_including_eos"] and all(y["target_prefix_route_matches"]
                    for y in x["steps"]) for x in result["recursive"]),
            "positive_full_workload": counts["field_returned"] == 88 and
                counts["parent_counterfactual_returned"] == 64 and
                counts["positions_returned"] == 2032 and counts["native_spawn_attempts"] == 88,
            "all_returned_restore76": len(result["raw_forward_records"]) == counts["model_returned"] and
                all(x["all_76_restored"] for x in result["raw_forward_records"])}
        result["scientific_gates_passed"] = all(result["gates"].values())
        result["status"] = "completed_passed" if result["scientific_gates_passed"] else "completed_negative"
    except BaseException as error:
        result["status"] = "failed_or_unknown"
        result["errors"].append({"type": type(error).__name__, "message": str(error)[:512]})
    finally:
        if opened and not close_attempted and rpc_count < 154:
            try:
                result["close_after_failure"] = rpc("close", {})
            except BaseException as error:
                result["errors"].append({"stage": "close_after_failure", "type": type(error).__name__})
        if opened and close_attempted:
            result["further_close_attempts_forbidden"] = True
        elif opened and rpc_count >= 154:
            result["close_skipped_at_rpc_cap"] = True
        result["rpc_attempts"] = rpc_count
        result["cost_scope"] = "Owner wait4 of the worker tree; native stream SHA is neither raw bytes nor CPU"
        result["historical_drift_scope"] = "Separate historical identity observations, not matched-baseline gates"
        requests.close()
        responses.close()
        write_json(output / "COMBINATION_RESULT.json", result)
    print(json.dumps({"schema": result["schema"], "status": result["status"],
                      "scientific_gates_passed": result.get("scientific_gates_passed"),
                      "counts": counts}, sort_keys=True))
    return 0 if result["status"].startswith("completed_") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))
