"""Independently audit saved native bytes and chain records without executing HIA."""

import hashlib
import json
from pathlib import Path
import struct

BASE = Path(__file__).resolve().parent
EVIDENCE = BASE / "evidence_v1"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def state_bytes(state):
    return b"".join(struct.pack("<ii", *pair) for pair in state)


def main():
    manifest = json.loads((EVIDENCE / "MANIFEST.json").read_text())
    for name, expected in manifest["sha256"].items():
        assert sha((EVIDENCE / name).read_bytes()) == expected, name
    probe = json.loads((BASE.parent / "evidence_v1/native_probe_inputs_and_integer_oracle.json").read_text())
    frames = [json.loads(line) for line in (EVIDENCE / "NATIVE_TRACE.jsonl").read_text().splitlines()]
    assert len(frames) == 172
    call = 0
    final_chains = {}
    for name, arm in probe["arms"].items():
        previous = state_bytes([[0, 0] for _ in range(4)])
        chain = sha(name.encode() + previous)
        for expected in arm["steps"]:
            before, after = frames[2 * call:2 * call + 2]
            call += 1
            assert before["event"] == "before" and after["event"] == "after"
            assert before["call"] == after["call"] == call
            assert before["arm"] == after["arm"] == name
            assert before["step"] == after["step"] == expected["step"]
            source, initial_output, workspace = [bytes.fromhex(value) for value in before["payloads_hex"]]
            observed_source, output, observed_workspace = [bytes.fromhex(value) for value in after["payloads_hex"]]
            assert source == previous == state_bytes(expected["state_in_q24"])
            assert initial_output == b"\xcc" * 32
            required_workspace = struct.pack("<QQ", expected["T"], 4) + b"".join(struct.pack("<Hhhh", *p) for p in expected["parameters"])
            assert workspace == required_workspace
            assert observed_source == source and observed_workspace == workspace
            assert output == state_bytes(expected["expected_state_out_q24"])
            assert before["guards_hex"] == after["guards_hex"]
            assert before["guards_hex"] == [[(bytes([0x91 + i]) * 16).hex(), (bytes([0xe1 + i]) * 16).hex()] for i in range(3)]
            assert after["status_u64"] == 32 and after["oracle_match"] is True
            assert before["previous_output_sha256"] == after["previous_output_sha256"] == sha(previous)
            assert before["input_state_sha256"] == sha(source)
            assert before["previous_chain_sha256"] == after["previous_chain_sha256"] == chain
            chain = sha(bytes.fromhex(chain) + source + workspace + output)
            assert after["next_chain_sha256"] == chain
            assert after["output_state_sha256"] == sha(output)
            ranges = before["buffer_ranges"]
            assert all(ranges[i][1] <= ranges[j][0] or ranges[j][1] <= ranges[i][0] for i in range(3) for j in range(i))
            previous = output
        final_chains[name] = chain
    receipt = json.loads((EVIDENCE / "RESULT.json").read_text())
    assert call == receipt["native_calls"] == 86
    assert all(receipt["final_states"][name]["chain_sha256"] == value for name, value in final_chains.items())
    result = {
        "status": "PASS", "saved_native_calls_audited": call, "trace_frames": len(frames),
        "coordinate_outputs_checked": call * 8, "unchanged_guard_segments_checked": call * 6,
        "oracle_used_only_for_comparison": True, "actual_output_chain_verified": True,
        "new_native_calls_in_this_audit": 0, "audit_script_sha256": sha(Path(__file__).read_bytes()),
    }
    (BASE / "TRACE_AUDIT.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
