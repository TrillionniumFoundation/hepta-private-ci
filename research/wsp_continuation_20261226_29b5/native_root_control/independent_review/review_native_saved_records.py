"""Read-only reconstruction of native call evidence. No model/native imports."""
import argparse
import collections
import gzip
import hashlib
import json
import math
import pathlib
import struct
import time

REQUEST_SHA = "6dc83e361cde79f4dfa73b840be5b7a69fcd8961936f3905d0dd558a06317760"
ARMS = ("b17", "ball_direct", "ball_adam", "full_mlp_adam")
INITIAL = {"broken": False, "budget": 3, "charges": 0.0, "elapsed": 0.0,
           "history": [], "last_reliability": 0.5, "last_symbol": 0,
           "pending": None, "submitted": None, "terminal": False, "tick": 0}
RECORD = struct.Struct("<8Q")


def pin(data):
    return {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_bound(record):
    data = pathlib.Path(record["path"]).read_bytes()
    require(pin(data) == {k: record[k] for k in ("bytes", "sha256")}, "input identity changed")
    return data


def decode_word(word):
    return struct.unpack("<d", struct.pack("<Q", word))[0]


def decide(words):
    phase, parent, root, pw, left, right = words
    require(all(type(x) is int and 0 <= x < 2**64 for x in words), "non-u64 input")
    if phase not in (0, 1):
        return 11
    if parent not in range(6):
        return 7
    if root not in (0, 1):
        return 8
    if root == 0 or parent not in (4, 5):
        return parent
    price = decode_word(pw)
    if not math.isfinite(price):
        return 6
    if 0.03 <= price <= 0.12:
        return parent
    if phase == 0:
        return 10
    q4, q5 = decode_word(left), decode_word(right)
    if not math.isfinite(q4) or not math.isfinite(q5):
        return 9
    return 4 if q4 > q5 else 5 if q5 > q4 else parent


def review(request_path, evidence, process, gate_path):
    started_cpu, started_wall = time.process_time(), time.monotonic()
    request_bytes = request_path.read_bytes()
    require(pin(request_bytes)["sha256"] == REQUEST_SHA, "request differs from reviewed freeze")
    request = json.loads(request_bytes)
    input_bytes = {k: read_bound(v) for k, v in request["inputs"].items()}
    input_pins = {k: pin(v) for k, v in input_bytes.items()}
    observed = {}
    for name in ("RESULT.public.json", "OUTER_COMPLETION.public.json", "PREFLIGHT.private.json", "REQUEST.private.json"):
        observed[name] = (evidence / name).read_bytes()
    result = json.loads(observed["RESULT.public.json"])
    outer = json.loads(observed["OUTER_COMPLETION.public.json"])
    preflight = json.loads(observed["PREFLIGHT.private.json"])
    require(observed["REQUEST.private.json"] == request_bytes, "executed request bytes differ")
    require(result["ok"] is True and result["error"] is None, "worker did not complete")
    require(result["request"] == pin(request_bytes) == preflight["request"], "request bindings differ")
    require(result["bindings"] == input_pins == preflight["bindings"], "worker input bindings differ")
    require(result["source"] == input_pins["runner"], "worker source differs")
    for field in ("new_endpoint_calls", "new_model_calls", "new_worlds", "new_random_draws", "training_steps", "new_quality_alpha"):
        require(type(result[field]) is int and result[field] == 0, "unexpected additional work declaration")
    raw = (evidence / "CALLS.private.bin").read_bytes()
    require(pin(raw) == result["raw_calls"], "call file identity differs")
    require(len(raw) == 127458 * RECORD.size, "call file size differs")
    records = iter(RECORD.iter_unpack(raw))
    counts, returns, changes = collections.Counter(), collections.Counter(), collections.Counter()

    def consume(words, kind, saved=None):
        require(len(words) == 6, "wrong ABI arity")
        expected = decide(words)
        if saved is not None:
            require(expected == saved, "saved action differs from independent decision")
        record = next(records)
        require(tuple(record[:6]) == tuple(words), "record inputs or sequence differ")
        require(record[6] == expected == record[7], "record output differs from independent decision")
        counts[kind] += 1
        counts["recorded_calls"] += 1
        returns[str(record[7])] += 1
        return record[7]

    edges = json.loads(input_bytes["edges"])
    require(edges["calls"] == 1194 == len(edges["arguments"]), "boundary count differs")
    for words in edges["arguments"]:
        consume(words, "boundary_calls")
    saved_root = pathlib.Path(request["saved_root"])
    manifest = json.loads(input_bytes["saved_manifest"])
    names = sorted(n for n in manifest["files"] if n.startswith("observations/"))
    require(names == [f"observations/{i:04d}.jsonl.gz" for i in range(128)], "chunk sequence differs")
    checked_saved = set()
    for name in names:
        compressed = (saved_root / name).read_bytes()
        require(pin(compressed) == manifest["files"][name], "saved chunk identity differs")
        checked_saved.add(name)
        lines = gzip.decompress(compressed).splitlines()
        require(len(lines) == 256, "chunk row count differs")
        for line in lines:
            row = json.loads(line)
            require(row["schema"] == "hepta.root-scope.actual-world.v3" and row["index"] == counts["saved_worlds"], "world identity differs")
            d = row["decision"]
            require(d["state"] == INITIAL and d["legal"] == [0, 1, 2, 4, 5] and d["scope"] is True, "root state contract differs")
            predictions = d["complete_prediction_f64le_hex"]
            parent_q = struct.unpack("<6d", bytes.fromhex(predictions["e6"]["q"]))
            require(all(math.isfinite(q) for q in parent_q), "saved parent scores nonfinite")
            parent = sorted(d["legal"], key=lambda a: (-parent_q[a], a))[0]
            require(parent == d["parent_action"], "saved parent action differs")
            price = row["public"]["read_price"][0]
            require(type(price) is float and price in (0.01, 0.18), "saved public price support differs")
            price_word = struct.unpack("<Q", struct.pack("<d", price))[0]
            phase0 = (0, parent, 1, price_word, 0x7FF0000000000001, 0xFFF0000000000000)
            consume(phase0, "saved_phase0_calls", 10 if parent in (4, 5) else parent)
            if parent in (4, 5):
                counts["parent_submit_worlds"] += 1
                require(set(predictions) == {"e6", *ARMS}, "saved candidate menu differs")
                for arm in ARMS:
                    qwords = struct.unpack("<6Q", bytes.fromhex(predictions[arm]["q"]))
                    answer = consume((1, parent, 1, price_word, qwords[4], qwords[5]), "saved_phase1_calls", d["sides"][arm])
                    changes[arm] += answer != parent
            else:
                counts["parent_non_submit_worlds"] += 1
                require(set(predictions) == {"e6"} and all(d["sides"][a] == parent for a in ARMS), "inactive candidate computation or action differs")
            counts["saved_worlds"] += 1
        counts["saved_chunks"] += 1
    require(next(records, None) is None, "trailing native record")
    expected_counts = {"boundary_calls": 1194, "saved_phase0_calls": 32768,
        "saved_phase1_calls": 93496, "saved_worlds": 32768, "saved_chunks": 128,
        "parent_submit_worlds": 23374, "parent_non_submit_worlds": 9394, "recorded_calls": 127458}
    require(dict(counts) == expected_counts, "reconstructed counts differ")
    require(all(result["counters"][k] == v for k, v in counts.items()), "reported counts differ")
    require(result["counters"]["actual_native_calls"] == 127458 and result["counters"].get("mismatches", 0) == 0, "reported native completion differs")
    require(dict(returns) == result["return_code_counts"] and dict(changes) == result["side_changes"], "reported outcomes differ")
    for name, expected in manifest["files"].items():
        if name not in checked_saved:
            require(pin((saved_root / name).read_bytes()) == expected, "other saved evidence differs")
            checked_saved.add(name)
    require(len(checked_saved) == 270, "saved file count differs")
    build_freeze = json.loads(input_bytes["build_source_freeze"])
    for name, expected in build_freeze["source_files"].items():
        require(pin((pathlib.Path(build_freeze["source_root"]) / name).read_bytes()) == expected, "build source current identity differs")
    read_bound(build_freeze["linker"])
    require(len(build_freeze["source_files"]) == 319, "build source count differs")
    for phase in ("before", "after"):
        require(result["counters"]["build_source_files_" + phase] == 319 and result["counters"]["saved_files_" + phase] == 270, "reported before/after source count differs")
    process_bytes = {name: (process / name).read_bytes() for name in ("PROCESS_COST.public.json", "FREEZE.private.json", "stdout.log", "stderr.log")}
    cost = json.loads(process_bytes["PROCESS_COST.public.json"])
    freeze = json.loads(process_bytes["FREEZE.private.json"])
    require(cost["freeze"] == pin(process_bytes["FREEZE.private.json"]), "process freeze binding differs")
    require(cost["stdout"] == pin(process_bytes["stdout.log"]) and cost["stderr"] == pin(process_bytes["stderr.log"]), "process log binding differs")
    log = json.loads(process_bytes["stdout.log"])
    require(log["ok"] is True and log["error"] is None and log["counters"] == result["counters"], "process stdout differs")
    expected_argv_tail = [request["inputs"]["runner"]["path"], "--request", str(request_path), "--out", str(evidence)]
    require(freeze["argv"][1:] == expected_argv_tail and freeze["source"] == input_pins["driver"], "executed command identity differs")
    require(freeze["mode"] == cost["mode"] == "native", "wrong process mode")
    require(freeze["CPU_limit_seconds"] == 120 and freeze["wall_limit_seconds"] == 300 and freeze["address_space_limit_bytes"] == 536870912, "declared process limits differ")
    gate_bytes = gate_path.read_bytes(); gate = json.loads(gate_bytes)
    require(gate["request_sha256"] == REQUEST_SHA and gate["maximum_measured_child_CPU_seconds"] == 120 and gate["maximum_measured_child_wall_seconds"] == 300, "completion gate differs")
    checks = {"zero_exit": cost["exit_code"] == 0, "no_forced_kill": cost["forced_owned_group_kill"] is False,
        "CPU_limit": math.isfinite(cost["CPU_total_seconds"]) and 0 <= cost["CPU_total_seconds"] <= 120,
        "wall_limit": math.isfinite(cost["wall_seconds"]) and 0 <= cost["wall_seconds"] <= 300,
        "native_calls": result["counters"]["actual_native_calls"] == 127458,
        "raw_count": len(raw) == 127458 * RECORD.size, "raw_pin": pin(raw) == result["raw_calls"],
        "result_ok": result["ok"] is True, "all_raw_expected_equal_actual": True}
    require(all(checks.values()) and outer["checks"] == checks and outer["ok"] is True, "outer completion differs")
    require(outer["gate"] == pin(gate_bytes) and outer["result"] == pin(observed["RESULT.public.json"]) and outer["cost"] == pin(process_bytes["PROCESS_COST.public.json"]), "outer evidence binding differs")
    require(outer["CPU_total_seconds"] == cost["CPU_total_seconds"] and outer["wall_seconds"] == cost["wall_seconds"], "outer timing differs")
    require(freeze["frozen_unix_ns"] <= result["started_unix_ns"] <= result["finished_unix_ns"] <= outer["observed_unix_ns"], "receipt time sequence differs")
    for record in request["inputs"].values():
        read_bound(record)
    return {"schema": "hepta.wsp.root-native-saved-record-independent-review.v1", "ok": True,
        "request": pin(request_bytes), "source": pin(pathlib.Path(__file__).read_bytes()),
        "native_result": pin(observed["RESULT.public.json"]), "raw_calls": pin(raw),
        "outer_completion": pin(observed["OUTER_COMPLETION.public.json"]), "completion_gate": pin(gate_bytes),
        "process_cost": pin(process_bytes["PROCESS_COST.public.json"]), "reconstructed_counts": dict(counts),
        "return_code_counts": dict(returns), "side_changes": dict(changes),
        "current_build_source_files_matched": 319, "current_saved_files_matched": 270,
        "input_order_mismatches": 0, "expected_output_mismatches": 0, "actual_output_mismatches": 0,
        "source_scope": "Current bytes and saved before/after receipts checked; not an independent observation of historical execution timing.",
        "producer_whole_child_CPU_seconds": cost["CPU_total_seconds"], "producer_whole_child_wall_seconds": cost["wall_seconds"],
        "producer_maximum_RSS_KiB": cost["maximum_RSS_KiB"], "outer_measured_budget_gate_passed": True,
        "new_model_calls": 0, "new_native_calls": 0, "new_worlds": 0, "new_endpoint_calls": 0,
        "new_solver_queries": 0, "new_random_draws": 0, "quality_alpha": 0,
        "CPU_seconds": time.process_time() - started_cpu, "wall_seconds": time.monotonic() - started_wall,
        "scope": "Pure saved-record reconstruction; unchanged quality sample. Does not retroactively execute native control in the original shared model replay."}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("request", "evidence", "process", "gate", "output"):
        p.add_argument("--" + name, type=pathlib.Path, required=True)
    args = p.parse_args()
    result = review(args.request, args.evidence, args.process, args.gate)
    with args.output.open("x") as f:
        f.write(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"ok": result["ok"], "records": result["reconstructed_counts"]["recorded_calls"], "CPU_seconds": result["CPU_seconds"], "wall_seconds": result["wall_seconds"]}))
