"""Independent byte audit of a completed ACT NOOP. No model execution."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
import math
import struct

HERE = Path(__file__).resolve().parent


def pin(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}


def run():
    raw = (HERE / "results/RESULT.json").read_bytes()
    assert pin(raw) == {"bytes": 159131, "sha256": "7ae7e1cb247539b166968c35ba770d07ffb75ceaa86234dd8e40154dfaf56d1b"}
    result = json.loads(raw)
    protocol_raw = (HERE / "NOOP_PROTOCOL.json").read_bytes()
    protocol = json.loads(protocol_raw)
    assert pin(protocol_raw) == result["protocol"]
    assert pin((HERE / "NOOP_SOURCE.py").read_bytes()) == result["source"]
    gate = json.loads((HERE / "run_files/LAUNCH_GATE.json").read_bytes())
    assert gate["status"] == "passed"
    assert gate["science_source"] == result["source"]
    assert gate["science_protocol"] == result["protocol"]
    assert gate["binding"] == pin((HERE / "LAUNCH_BINDING.json").read_bytes())
    assert gate["environment_terminal"] == pin((HERE / "ENV_TERMINAL.raw.json").read_bytes())
    terminal = json.loads((HERE / "H_TERMINAL.raw.json").read_bytes())
    assert terminal["job_id"] == "1a2ae35ef1a-d253-2838f"
    assert terminal["state"] == "succeeded" and terminal["exit_code"] == 0
    assert all(terminal[k] is True for k in ("output_complete", "output_durable", "terminal_publication_confirmed"))
    assert not terminal["cancelled"] and not terminal["timed_out"]
    arrays = {}
    for name, expected in result["artifacts"].items():
        data = (HERE / "results" / name).read_bytes()
        assert pin(data) == expected and len(data) % 4 == 0
        assert all(math.isfinite(x[0]) for x in struct.iter_unpack("<f", data))
        arrays[name] = data
    assert len(arrays) == 7
    adapter = (HERE.parent.parent / "evidence/adapter_20261225.safetensors").read_bytes()
    assert pin(adapter) == {"bytes": 9988, "sha256": "94a8a2275e92fa6343b5c2b662c3a440c3cc870f067d73e86bb1c0069b880ee0"}
    n = struct.unpack("<Q", adapter[:8])[0]
    header = json.loads(adapter[8:8+n])
    for suffix in ("A", "B"):
        entry = header["model.act_head.2." + suffix]
        assert entry["dtype"] == "F32"
        lo, hi = entry["data_offsets"]
        assert adapter[8+n+lo:8+n+hi] == arrays["CHILD_" + suffix + ".private.f32le"]
    for suffix, name in (("weight", "BASE_ACT_WEIGHT.private.f32le"), ("bias", "BASE_ACT_BIAS.private.f32le")):
        f32 = arrays[name]
        f16 = b"".join(struct.pack("<e", x[0]) for x in struct.iter_unpack("<f", f32))
        roundtrip = b"".join(struct.pack("<f", x[0]) for x in struct.iter_unpack("<e", f16))
        assert roundtrip == f32
        original = protocol["base_contract"]["selected"]["act_head.2." + suffix]
        assert pin(f16) == {k: original[k] for k in ("bytes", "sha256")}
    action_counts = {}
    assert len(result["rows"]) == len(result["v2_observations"]) == 72
    for i, (row, obs) in enumerate(zip(result["rows"], result["v2_observations"])):
        assert row["index"] == obs["index"] == i and row["role"] == obs["role"]
        assert pin(arrays["ACT256.private.f32le"][1024*i:1024*(i+1)]) == row["input"]
        assert pin(arrays["BASE_LOGITS.private.f32le"][8*i:8*(i+1)]) == row["base_logits"]
        logits = arrays["REPLAY_LOGITS.private.f32le"][8*i:8*(i+1)]
        assert pin(logits) == row["replay_logits"] == row["saved_logits"]
        z0, z1 = struct.unpack("<ff", logits)
        action = 0 if z0 >= z1 else 1
        assert action == obs["raw_action"] and row["byte_equal"] and row["word_mismatches"] == 0
        action_counts.setdefault(row["role"], Counter())[action] += 1
    recommendations = {role: dict(Counter(x["recommendation"] for x in result["v2_observations"] if x["role"] == role)) for role in action_counts}
    output = {"schema": "hepta.act-noop-independent-byte-audit.v1", "status": "passed",
              "result": pin(raw), "audit_source": pin(Path(__file__).read_bytes()),
              "arrays_verified": {k: pin(v) for k, v in arrays.items()},
              "rows_verified": 72, "raw_actions_by_role": action_counts,
              "recommendations_by_role": recommendations,
              "actual_adapter_A_B_equal": True, "base_F16_identity_reconstructed_exactly": True,
              "launch_and_durable_terminal_bound": True,
              "new_model_or_native_calls": 0, "new_labels_loaded": 0,
              "new_quality_or_generalization_claim": False,
              "scope": "Saved private byte artifacts and durable receipts only; no live-state claim and no arithmetic-backend proof."}
    target = HERE / "ROOT_READONLY_AUDIT.json"
    with target.open("x") as stream:
        json.dump(output, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"result": pin(target.read_bytes()), "rows_verified": 72, "new_model_or_native_calls": 0}))


if __name__ == "__main__":
    run()
