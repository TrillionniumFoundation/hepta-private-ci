"""Decode the closed original ledger, never call its arithmetic or native oracle."""
import gzip
import json


def require(ok, message):
    if not ok:
        raise ValueError(message)


def raw_hex(value, length=None):
    require(type(value) is str and len(value) % 2 == 0, "Saved hexadecimal string")
    raw = bytes.fromhex(value)
    require(raw.hex() == value and (length is None or len(raw) == length), "Canonical complete saved bytes")
    return raw


def words(raw):
    require(len(raw) % 8 == 0, "Complete saved u64 words")
    return [int.from_bytes(raw[i:i + 8], "little") for i in range(0, len(raw), 8)]


def finite(word):
    return type(word) is int and 0 <= word < 1 << 64 and ((word >> 52) & 2047) != 2047


def jsonl(path, plan, tick, compressed=False):
    opener = gzip.open if compressed else open
    total = 0
    with opener(path, "rb") as stream:
        while True:
            tick()
            line = stream.readline(plan["single_record_bytes_limit"] + 1)
            if not line:
                break
            total += len(line)
            require(len(line) <= plan["single_record_bytes_limit"] and line.endswith(b"\n")
                    and total <= plan["decompressed_bytes_limit"], "Bounded complete saved JSONL stream")
            yield json.loads(line)


def capture_record(before, after, closure):
    capture = after["capture"]
    status = capture["actor_returned_u64"]
    require(type(status) is int and 0 <= status < 1 << 64
            and capture == closure["capture"] and capture["actor_called"] == 1
            and capture["capture_returned"] == 0
            and status == closure["returned_u64"] == before["reference"]["status"], "One saved full-u64 return")
    report = raw_hex(capture["report_hex"], 256)
    header = words(report[:128])
    require(header == capture["header"] and header[0] == 0x4f52444636344331
            and header[1:4] == [32, 1, status] and header[6:8] == [0, 0], "Saved capture report framing")
    require(report[128:160] == report[224:256] and report[160:192] == report[192:224]
            and header[12] == header[15] and header[13] == header[14], "Complete fenv unchanged and restored")
    require(header[12:16] == [int.from_bytes(report[i + 28:i + 32], "little") for i in range(128, 256, 32)],
            "Capture header binds every raw MXCSR field")
    ec = closure["environment_check"]
    require(ec["full_fenv_unchanged"] is True and ec["original_fenv_restored"] is True
            and ec["mxcsr_before"] == header[13] and ec["mxcsr_after"] == header[14], "Saved fenv summaries")
    return status, report, header


def buffer_record(before, after, closure, status):
    owned = before["owned"]
    allocations = {a["name"]: a for a in owned["allocations"]}
    require(len(allocations) == len(owned["allocations"]) and closure["owned"] == owned
            and before["buffers_initialized"] is True and before["validated"] is False
            and closure["buffers_initialized"] is True and closure["validated"] is True
            and closure["all_mmaps_closed"] is True
            and closure["mmap_count"] == closure["closed_mmap_count"] == len(allocations), "All owned mmap closures")
    snap = {k: raw_hex(v) for k, v in before["owned_before_hex"].items()}
    actual = {k: raw_hex(v) for k, v in after["owned_after_hex"].items()}
    require(set(snap) == set(actual) == set(allocations), "All owned accessible-byte snapshots")
    for name, a in allocations.items():
        require(type(a["accessible_bytes"]) is int and a["accessible_bytes"] > 0
                and len(snap[name]) == len(actual[name]) == a["accessible_bytes"], "Complete allocation span")
    output = None
    if status == 0:
        role = owned["roles"]["out"]
        name, offset = role["allocation"], role["offset"]
        require(type(offset) is int and 0 <= offset and offset + 32 <= len(actual[name]), "Owned output range")
        output = actual[name][offset:offset + 32]
        require(output == raw_hex(before["reference"]["output"], 32), "Returned and saved-reference output agree")
        expected = dict(snap)
        expected[name] = snap[name][:offset] + output + snap[name][offset + 32:]
        require(actual == expected, "Only the declared output bytes changed")
    else:
        require(actual == snap and before["reference"]["output"] is None, "Saved refusal writes no bytes")
    return output, snap


def nearest_environment(before, closure, report, header):
    capture, ec = closure["capture"], closure["environment_check"]
    require(before["environment"] == closure["environment"] == capture["environment"] == "nearest_clear"
            and capture["requested_round"] == capture["requested_flags"] == 0
            and header[4:12] == [0] * 8
            and ec["observed_daz"] is False and ec["observed_ftz"] is False,
            "Saved selected call used nearest-clear without DAZ/FTZ")
    for data in (report[160:192], report[192:224]):
        control = int.from_bytes(data[:2], "little")
        sticky = int.from_bytes(data[4:6], "little")
        mxcsr = int.from_bytes(data[28:32], "little")
        require(control & 0xc00 == 0 and mxcsr & (3 << 13) == 0
                and mxcsr & ((1 << 6) | (1 << 15)) == 0
                and (sticky | mxcsr) & 0x3d == 0, "Actual stored RNE/gradual-underflow fenv fields")


def selected_case(raw, before, after, closure, comparison, comparison_row, pins, output, snap):
    case, owned = before["case"], before["owned"]
    seed = case["seed"]
    require(seed in pins["plan"]["seeds"] and type(seed) is int
            and case["group"] in ("retained_route", "retained_remaining")
            and before["scope"] == "retained" and comparison["action_comparison_available"] is True
            and closure["returned_u64"] == comparison["ordered_status"] == 0, "Selected saved successful F64 case")
    require(comparison["legacy"] == case["legacy"] and output == raw_hex(comparison["ordered_output_hex"], 32),
            "The same saved legacy decision and actual output")
    parameters = raw_hex(case["parameters"], 2328)
    features = raw_hex(case["x"], 768)
    parameter_file = "worker/inner/parameters_" + str(seed) + ".bin"
    require(parameters == (raw / parameter_file).read_bytes(), "Case parameter bytes match its one frozen seed file")
    require(owned["lengths"] == [768, 2328, 32] and owned["null_role"] is None, "Nominal selected ABI extents")
    roles = owned["roles"]
    for role, payload in (("x", features), ("parameters", parameters)):
        name, offset = roles[role]["allocation"], roles[role]["offset"]
        require(type(offset) is int and 0 <= offset and offset + len(payload) <= len(snap[name])
                and snap[name][offset:offset + len(payload)] == payload, "Saved inputs match initialized owned role")
        out = roles["out"]
        require(name != out["allocation"] or offset + len(payload) <= out["offset"]
                or out["offset"] + 32 <= offset, "Successful selected output does not overlap inputs")
    ref = before["reference"]
    require(ref["products"] == closure["oracle_products"] == 288
            and ref["additions"] == closure["oracle_additions"] == 291
            and len(ref["trace_words"]) == 579 and all(finite(w) for w in ref["trace_words"])
            and ref["trace_words"][-3:] == words(output[:24]), "Saved finite operation trace and final logits")
    decision = comparison["legacy"]["saved_decision"]
    legal = decision["legal"]
    require(len(legal) == 3 and all(type(v) is bool for v in legal) and legal[0]
            and type(case["mask"]) is int and case["mask"] == sum(1 << i for i, v in enumerate(legal) if v),
            "The exact same saved physical menu")
    require(decision["integer_dot_calls"] == 0 and decision["f64_dot_calls"] == 1
            and decision["actual_actor_macs"] == 288
            and decision["spent_after"] == decision["spent_before"] + 288
            and decision["spent_after"] <= decision["budget"], "Retained legacy fee ledger only")
    if case["group"] == "retained_route":
        require(decision["mode"] == "qualification_route_override"
                and decision["action"] == decision["qualification_route_override"]["prescribed_action"]
                and raw_hex(decision["features_f64_le_hex"], 768) == features, "Forced route is not the original actor choice")
        old_action = decision["qualification_route_override"]["original_action"]
    else:
        require(decision["mode"] == "f64_remaining", "Saved original fallback mode")
        old_action = decision["action"]
    require(type(old_action) is int and 0 <= old_action < 3 and legal[old_action]
            and old_action == comparison["legacy"]["original_softmax_action"], "Actual saved softmax action before forcing")
    return dict(features=features, parameters=parameters, output=output, mask=case["mask"], comparison=comparison,
        name=case["name"], ordinal=before["ordinal"], comparison_row=comparison_row, seed=seed,
        group=case["group"], parameter_file=parameter_file, parameter_identity=pins["raw_files"][parameter_file])


def load(raw, pins, tick):
    plan = pins["plan"]
    closures = list(jsonl(raw / "worker/inner/closures.jsonl", plan, tick))
    comparisons = list(jsonl(raw / "worker/inner/comparisons.jsonl", plan, tick))
    require(len(closures) == 532 and len(comparisons) == 300, "Fixed saved ledger extents")
    by_name = {c["name"]: (i + 1, c) for i, c in enumerate(comparisons)}
    require(len(by_name) == 300 and all(type(c["legacy_f64_logits_available"]) is bool for c in comparisons),
            "Unique comparisons and explicit selection flags")
    selected, seen, mmap_count, status_counts = [], set(), 0, {}
    stream = jsonl(raw / "worker/inner/records.jsonl.gz", plan, tick, compressed=True)
    for ordinal, closure in enumerate(closures):
        tick()
        before, after = next(stream), next(stream)
        require(before["event"] == "before_call" and after["event"] == "returned"
                and before["ordinal"] == after["ordinal"] == closure["ordinal"] == ordinal
                and before["name"] == after["name"] == closure["name"] == before["case"]["name"]
                and before["environment"] == closure["environment"] and before["scope"] == closure["scope"],
                "Every intent, return and closure is joined by ordinal and name")
        status, report, header = capture_record(before, after, closure)
        output, snap = buffer_record(before, after, closure, status)
        mmap_count += closure["closed_mmap_count"]
        status_counts[str(status)] = status_counts.get(str(status), 0) + 1
        if before["scope"] == "micro":
            require(before["case"]["expected_u64"] == status, "Original declared micro status, without re-execution")
            continue
        require(before["scope"] == "retained" and before["name"] not in seen, "Unique retained ledger row")
        seen.add(before["name"])
        row, comp = by_name[before["name"]]
        case = before["case"]
        require(comp["ordered_status"] == status and comp["seed"] == case["seed"]
                and comp["group"] == case["group"] and comp["source_rows"] == case["source_rows"], "Saved comparison provenance")
        if comp["legacy_f64_logits_available"] is True:
            nearest_environment(before, closure, report, header)
            selected.append(selected_case(raw, before, after, closure, comp, row, pins, output, snap))
    require(next(stream, None) is None and seen == set(by_name) and len(selected) == 60,
            "Complete gzip EOF/CRC, 1064 rows, 300 comparisons and exactly 60 selected records")
    worker = json.loads((raw / "worker/inner/RESULT.json").read_bytes())
    state = dict(actor_calls_observed=532, capture_intents=532, capture_returns=532,
                 mmap_closed=mmap_count, mmap_created=mmap_count, pending=None, validated_cases=532)
    require(state == worker["state"] and worker["record_rows"] == 1064, "Complete original call and allocation ledger")
    return selected, dict(calls=532, record_rows=1064, comparisons=300, selected_cases=len(selected),
        saved_full_u64_status_counts=status_counts, closed_mmaps=mmap_count,
        complete_before_after_byte_checks=532, complete_fenv_restore_checks=532,
        selected_names=[c["name"] for c in selected], selected_ordinals=[c["ordinal"] for c in selected])
