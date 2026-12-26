"""Read retained artifacts only. This is not a second numerical oracle or a replay."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

SUCCESS = 832


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def load_json(path):
    raw = path.read_bytes()
    if len(raw) > 1048576:
        raise ValueError("unexpectedly large retained JSON")
    return json.loads(raw)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def inspect(root, protocol, library_sha):
    science = root / "science"
    outer = load_json(root / "EXECUTION_RESULT.json")
    result = load_json(science / "RESULT.json")
    terminal = load_json(science / "TERMINAL_GATE.json")
    command = load_json(root / "COMMAND_RETURN.json")
    require(outer["status"] == result["status"] == terminal["status"] == "PASS", "failed result")
    require(command["exit_code"] == 0 and command["timed_out"] is False, "no successful terminal")
    require(command["wall_ns"] < 120000000000, "outer deadline exceeded")
    require(terminal["observed_monotonic_ns"] < terminal["original_deadline_ns"], "inner deadline exceeded")
    require(terminal["result_sha256"] == digest((science / "RESULT.json").read_bytes()), "result changed")
    require(outer["retained_intents"] == outer["retained_returns"] == 220
            and outer["unresolved_dispatch_upper_bound"] == 0, "unresolved or extra calls")
    require(result["summary"]["counts"] == protocol["category_counts"], "category counts differ")
    expected = protocol["native_roster"]
    calls = science / "calls"
    require({p.name for p in calls.iterdir()} == {x["id"] for x in expected}, "call directories differ")
    previous_state = (science / "GENESIS.bin").read_bytes()
    genesis_words = [int.from_bytes(b"HPLVTS01", "little"), 1, 1] + [0] * 69
    require(previous_state == struct.pack("<72Q", *genesis_words), "genesis differs")
    previous_return = 0
    totals = {"native": 0, "success": 0, "refusal": 0, "history": 0}
    for index, declared in enumerate(expected, 1):
        case = calls / declared["id"]
        intent, returned, check = (load_json(case / name) for name in ("INTENT.json", "RETURN.json", "CHECK.json"))
        require(intent["case_id"] == returned["case_id"] == check["case_id"] == declared["id"], "case identity differs")
        require(intent["call_index"] == returned["call_index"] == index, "call order differs")
        require(previous_return <= intent["intent_monotonic_ns"] <= returned["started_monotonic_ns"]
                <= returned["returned_monotonic_ns"], "nonsequential recorded call times")
        previous_return = returned["returned_monotonic_ns"]
        require(returned["return_confirmed"] is True and returned["native_calls"] == 1, "missing return")
        require(returned["return_u32"] == check["return_u32"] == declared["status"], "status differs")
        require(intent["library"]["sha256"] == library_sha
                and returned["library_after"] == intent["library"], "library differs")
        require(check["category"] == declared["category"], "category differs")
        source = (case / "input.frame.bin").read_bytes()
        before = [(case / (name + ".before.bin")).read_bytes() for name in ("input", "output", "workspace")]
        after = [(case / (name + ".after.bin")).read_bytes() for name in ("input", "output", "workspace")]
        require(len(source) == intent["input_bytes"] and digest(source) == intent["input_sha256"], "input identity differs")
        state_hash = hashlib.sha256(b"hepta.learn.version_trace.q24.state.v1\0" + source[256:]).digest()
        require(source[128:160] == state_hash, "predecessor binding differs")
        frame_hash = hashlib.sha256(b"hepta.learn.version_trace.q24.frame.v1\0" + source[:64] + bytes(32) + source[96:]).digest()
        require(source[64:96] == frame_hash, "frame binding differs")
        require(before[0] == bytes([0xD3]) * 16 + source + bytes([0xD3]) * 16, "input guard construction differs")
        require(before[1] == bytes([0xA5]) * (intent["output_capacity"] + 32), "output initial bytes differ")
        require(before[2] == bytes([0xC7]) * (intent["workspace_length"] + 32), "workspace initial bytes differ")
        require(before[0] == after[0] and before[2] == after[2], "input/workspace changed")
        require(after[1][:16] == before[1][:16] and after[1][-16:] == before[1][-16:], "outer output guard changed")
        require([digest(x) for x in after] == returned["after_sha256"], "retained buffers differ")
        require(all(returned["guards"].values()), "recorded guard failed")
        require(check["zero_birth_history"] is (declared["category"] == "history"), "history scope differs")
        if declared["status"] == SUCCESS:
            require(after[1][16 + SUCCESS:] == before[1][16 + SUCCESS:], "long output tail changed")
            output = after[1][16:16 + SUCCESS]
            require(len(output) == SUCCESS and digest(output) == check["output_sha256"], "output identity differs")
            require(output[:8] == b"HPLVTO01" and output[8:192] == source[8:192], "output header differs")
            require(check["integer_full_frame_equal"] is True and check["fraction_arithmetic_equal"] is True,
                    "original comparisons not passed")
            totals["success"] += 1
            if declared["category"] == "history":
                require(source[256:] == previous_state, "history does not use actual predecessor output")
                previous_state = output[192:768]
                history = load_json(case / "HISTORY.json")
                require(history["history_origin"] == "actual chained zero genesis", "history origin differs")
                totals["history"] += 1
        else:
            require(after[1] == before[1] and check["normal_rejection_zero_write"] is True, "refusal wrote output")
            totals["refusal"] += 1
        totals["native"] += 1
    host = load_json(science / "HOST_REJECTIONS.json")
    require([x["id"] for x in host] == protocol["host_roster"], "host roster differs")
    require(all(x["status"] == "REJECTED_BEFORE_DISPATCH" and x["native_calls"] == 0 for x in host),
            "host checks used native calls")
    require(totals == {"native": 220, "success": 164, "refusal": 56, "history": 152}, "counts differ")
    require(digest(previous_state) == result["summary"]["final_state_sha256"], "final chained state differs")
    return totals


def inventory(root):
    rows = []
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), "symlink in retained evidence")
        if path.is_file():
            raw = path.read_bytes()
            require(len(raw) <= 2097152, "retained file exceeds declared envelope")
            rows.append({"path": str(path.relative_to(root)), "bytes": len(raw), "sha256": digest(raw)})
    require(len(rows) <= 4096 and sum(x["bytes"] for x in rows) <= 16777216, "retained evidence envelope exceeded")
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qualification-root", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--source-manifest-sha256", required=True)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = args.qualification_root.resolve()
    require(root not in args.output.resolve().parents, "checker output must be outside inspected evidence")
    before = inventory(root)
    manifest_raw = args.source_manifest.read_bytes()
    require(digest(manifest_raw) == args.source_manifest_sha256, "source manifest differs")
    manifest = json.loads(manifest_raw)
    source = Path(__file__).resolve().parent
    for row in manifest["source_files"]:
        require(Path(row["path"]).name == row["path"], "nonlocal source name")
        raw = (source / row["path"]).read_bytes()
        require(len(raw) == row["bytes"] and digest(raw) == row["sha256"], "source differs")
    protocol = load_json(source / "PROTOCOL.json")
    totals = inspect(root, protocol, args.library_sha256)
    require(inventory(root) == before, "evidence changed during inspection")
    result = {"status": "PASS_READ_ONLY", "scope": "recorded artifact consistency, not a new numerical oracle",
              "totals": totals, "host_rejections": 6, "source_manifest_sha256": args.source_manifest_sha256,
              "inspected_files": before, "new_native_calls": 0, "new_numerical_cases": 0}
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "files": len(before), "totals": totals}))


if __name__ == "__main__":
    main()
