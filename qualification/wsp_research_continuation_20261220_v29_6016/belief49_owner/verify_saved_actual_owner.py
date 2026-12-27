"""Inspect collected owner bytes and journals. No MCP, model or native call."""
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import struct
import time

BASE = Path(__file__).resolve().parent
SAVED = BASE / "actual_owner_result"
REMOTE = SAVED / "remote"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def f32(raw):
    bits = int.from_bytes(raw, "little")
    exponent = (bits >> 23) & 255
    assert exponent != 255
    mantissa = bits & ((1 << 23) - 1)
    power = -149 if exponent == 0 else exponent - 150
    significand = mantissa if exponent == 0 else mantissa + (1 << 23)
    value = Fraction(significand * (-1 if bits >> 31 else 1))
    return value * (1 << power) if power >= 0 else value / (1 << -power)


def load(name):
    return json.loads((REMOTE / name).read_text())


def main():
    cpu, wall = time.process_time(), time.monotonic()
    source = (REMOTE / "assets/BP4.safetensors").read_bytes()
    expected = (REMOTE / "assets/CANDIDATE_B49.safetensors").read_bytes()
    assert len(source) == len(expected) == 17592
    assert sha(source) == "1bdaf05d66424bf5659a4f3fe9bad4a185aec1ae4bb38b5bee97bca8fe05b134"
    assert sha(expected) == "b980a64de159f9f6c1b7aaf4881d088c62a5e64599d76549b46f4b0950635feb"
    header_size = struct.unpack_from("<Q", source)[0]
    header = json.loads(source[8:8 + header_size])
    assert source[:8 + header_size] == expected[:8 + header_size]
    calls = [load("output/CALL_%02d.returned.private.json" % i) for i in (1, 2)]
    summaries, original_members = [], None
    for index, call in enumerate(calls):
        assert call["response"].get("isError") is False
        assert json.loads(call["response"]["content"][0]["text"]) == call["parsed"]
        receipt = call["parsed"]
        artifact = REMOTE / "state/weight-artifacts-v1" / receipt["artifact_id"]
        manifest_raw = (artifact / "manifest.json").read_bytes()
        manifest = json.loads(manifest_raw)
        output = (artifact / "model.safetensors").read_bytes()
        before, after = (source, expected) if index == 0 else (expected, source)
        assert output == after and receipt["sha256"] == sha(after)
        assert receipt["source_sha256"] == sha(before)
        assert manifest["target_sha256"] == sha(after)
        assert manifest["request"]["expected_sha256"] == sha(before)
        assert manifest["request"]["training"] == {"policy": "inference_only"}
        assert manifest["request"]["maximum_update_l2_norm"] == 1.5
        assert receipt["all_members_verified"] and not receipt["source_modified"]
        assert not receipt["incumbent_pointer_modified"] and not receipt["behavior_evaluated"]
        assert not receipt["production_eligible"] and not receipt["reused"]
        native = receipt["hia_patch"]
        assert native == manifest["hia_patch"]
        assert native["batch_records"] == 49 and native["ffi_return_word"] == 0
        assert native["identity"]["kernel_sha256"] == "3328b2689f05799479ad4f46ca501cf2d65038ce2d0747432cda6d7f2264420b"
        members = manifest["request"]["members"]
        assert [m["tensor_name"] for m in members] == ["network.b2", "network.w2"]
        allowed, differences, squared = set(), 0, Fraction(0)
        reconstructed = bytearray(before)
        for member in members:
            name = member["tensor_name"]
            assert header[name]["dtype"] == "F32"
            expected_indices = [3] if name == "network.b2" else list(range(144, 192))
            assert [edit["index"] for edit in member["edits"]] == expected_indices
            for edit in member["edits"]:
                offset = 8 + header_size + header[name]["data_offsets"][0] + 4 * edit["index"]
                old, new = bytes.fromhex(edit["expected_hex"]), bytes.fromhex(edit["replacement_hex"])
                assert len(old) == len(new) == 4 and old != new
                assert before[offset:offset + 4] == old and after[offset:offset + 4] == new
                reconstructed[offset:offset + 4] = new
                allowed.update(range(offset, offset + 4))
                squared += (f32(new) - f32(old)) ** 2
                differences += 1
        assert bytes(reconstructed) == after and differences == 49
        changed = {i for i, (old, new) in enumerate(zip(before, after)) if old != new}
        assert changed <= allowed and len(changed) == receipt["changed_bytes"] == 181
        budget = receipt["global_budget"]
        units = int(budget["squared_update_units_hex"], 16)
        exponent = budget["squared_update_unit_exponent"]
        reported = Fraction(units, 1 << -exponent) if exponent < 0 else Fraction(units * (1 << exponent))
        assert squared == reported == Fraction(4952076788925513931, 2305843009213693952)
        assert squared <= Fraction(9, 4) and budget["within_budget"]
        assert budget["elements_checked"] == 49
        if index == 0:
            assert call["arguments"] == manifest["request"]
            original_members = members
        else:
            inverse = json.loads(json.dumps(original_members))
            for member in inverse:
                for edit in member["edits"]:
                    edit["expected_hex"], edit["replacement_hex"] = edit["replacement_hex"], edit["expected_hex"]
            assert members == inverse
            assert call["arguments"]["artifact_id"] == calls[0]["parsed"]["artifact_id"]
            assert manifest["parent_artifact_id"] == calls[0]["parsed"]["artifact_id"]
            assert manifest["restored_source_sha256"] == sha(source)
        journal = REMOTE / "state/weight-cohort-journal-v1" / call["arguments"]["request_id"]
        intent = json.loads((journal / "intent.json").read_text())
        outcome = json.loads((journal / "outcome.json").read_text())
        assert intent["artifact_id"] == receipt["artifact_id"]
        assert intent["manifest_sha256"] == sha(manifest_raw)
        assert outcome["intent"] == intent and outcome["target_sha256"] == sha(after)
        assert outcome["all_members_verified"]
        summaries.append({"tool": call["tool"], "artifact_sha256": sha(output),
                          "artifact_bytes": len(output), "manifest_sha256": sha(manifest_raw),
                          "edited_words": differences, "changed_bytes": len(changed),
                          "native_records": native["batch_records"], "journal_consistent": True})
    assert calls[0]["parsed"]["hia_patch"]["snapshot_sha256"] == calls[1]["parsed"]["hia_patch"]["output_sha256"]
    assert calls[0]["parsed"]["hia_patch"]["output_sha256"] == calls[1]["parsed"]["hia_patch"]["snapshot_sha256"]
    result = {"schema": "hepta.belief49-root-saved-owner-inspection.v1", "passed": True,
              "scope": "full saved artifacts, independent header offsets/integer F32 norm, canonical inverse and owner journals",
              "calls": summaries, "new_native_or_MCP_or_model_calls": 0,
              "old_qualification_reexecutions": 0, "quality_admission": False,
              "live_pointer_rollback_or_crash_recovery_tested": False,
              "cpu_seconds": time.process_time() - cpu, "wall_seconds": time.monotonic() - wall}
    target = SAVED / "ROOT_SAVED_BYTES_REVIEW.json"
    with target.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
