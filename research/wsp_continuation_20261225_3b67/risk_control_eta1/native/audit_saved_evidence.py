"""Independently inspect saved eta/native bytes; never invoke a model or kernel."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import struct


def pin(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def checked(path, identity):
    raw = path.read_bytes()
    assert pin(raw) == identity, str(path.name) + " identity mismatch"
    return raw


def read_json(path):
    return json.loads(path.read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("native-root", "science-root", "compiler-root", "publication-manifest", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    native, science = args.native_root, args.science_root
    protocol = read_json(native / "PROTOCOL.json")
    result_raw = (native / "native_v1/RESULT.json").read_bytes()
    result = json.loads(result_raw)
    terminal_raw = (native / "native_v1_logs/TERMINAL.json").read_bytes()
    terminal = json.loads(terminal_raw)
    fixture_root = science / "native_fixture_v2"
    manifest_raw = checked(fixture_root / "MANIFEST.private.json", protocol["fixture"])
    manifest = json.loads(manifest_raw)
    science_result_raw = checked(science / "results/RESULT.json", result["source_control_result"])
    science_result = json.loads(science_result_raw)
    science_public = read_json(science / "PUBLIC_RESULT.json")
    checked(native / "qualify.py", protocol["driver"])
    assert result["driver"] == protocol["driver"]
    assert result["protocol"] == pin((native / "PROTOCOL.json").read_bytes())
    assert terminal["driver_sha256"] == protocol["driver"]["sha256"]
    assert terminal["protocol_sha256"] == result["protocol"]["sha256"]
    assert terminal["exit_code"] == 0 and result["status"] == "passed"
    assert terminal["local_isolated_qualification"] is True and terminal["live_service_used"] is False
    for name, identity in terminal["files"].items():
        checked(native / "native_v1_logs" / name, identity)
    stdout = read_json(native / "native_v1_logs/stdout.txt")
    assert stdout["status"] == "passed" and stdout["native_row_calls"] == 32 and stdout["native_negative_calls"] == 3
    assert terminal["files"]["stderr.txt"]["bytes"] == 0
    for name, identity in protocol["reference_files"].items():
        checked(native / "reference" / name, identity)
    reference_pins = read_json(native / "reference/SOURCE_PINS.json")
    assert reference_pins["commit"] == protocol["kernel_reference_commit"]
    for row in reference_pins["files"]:
        checked(native / "reference" / row["path"], {k: row[k] for k in ("bytes", "sha256")})
    freeze = read_json(science / "FREEZE.json")
    for name, identity in freeze["files"].items():
        checked(science / name, identity)
    assert science_result["source"] == manifest["science_source"] == freeze["files"]["SOURCE.py"]
    assert science_result["protocol"] == manifest["protocol"] == freeze["files"]["PROTOCOL.json"]
    assert science_public["scientific_result"] == pin(science_result_raw)
    assert science_public["selected"] == science_result["selected"]
    assert science_public["factorial_ablation"] == read_json(science / "results/ETA_BIAS_FACTORIAL_ABLATION.json")
    assert science_public["minimum_bias_neighbors"] == read_json(science / "results/BIAS_GRID_NEIGHBORS.json")
    parameter_path = (fixture_root / manifest["parameter_file"]).resolve()
    assert parameter_path.is_relative_to(science.resolve())
    parameters = checked(parameter_path, protocol["parameters"])
    assert result["parameters"] == manifest["parameters"] == science_result["selected"]["parameters"]
    words = struct.unpack("<159d", parameters)
    assert [i for i, value in enumerate(words) if value] == [101]
    assert Fraction(words[101]) == Fraction(science_result["selected"]["READ_bias"])
    assert all(parameters[i * 8:(i + 1) * 8] == bytes(8) for i in range(159) if i != 101)
    checked(native / "native_v1/affine159.so", result["native_image"])
    assert result["adoption"]["active_artifact"]["sha256"] == result["native_image"]["sha256"]
    assert manifest["arms"] == protocol["arms"]
    assert len(manifest["rows"]) == len(result["rows"]) == 32
    manifest_rows = {(row["arm"], row["node"]): row for row in manifest["rows"]}
    assert len(manifest_rows) == 32
    assert set(manifest_rows) == {(arm, node) for arm in protocol["arms"] for node in (2, 9, 23, 66, 149, 389, 391, 392)}
    observed = set()
    aggregates = {arm: dict(rows=0, exact_matches=0, target_matches=0, saved_F64_action_matches=0, tie_mask_matches=0)
                  for arm in protocol["arms"]}
    failures = {arm: [] for arm in protocol["arms"]}
    output_pins = []
    for item in result["rows"]:
        key = item["arm"], item["node"]
        assert key not in observed
        observed.add(key)
        row = manifest_rows[key]
        raw = checked(fixture_root / row["input_file"], row["input"])
        expected = checked(fixture_root / row["expected_file"], row["expected"])
        path = native / "native_v1" / (row["arm"] + "_" + str(row["node"]) + ".output.bin")
        actual = checked(path, item["full_output"])
        assert len(raw) == 3496 and len(actual) == 232 and len(expected) == 200
        assert raw[:8] == b"A1" + bytes((row["tick"], row["mask_u8"])) + bytes(4)
        assert actual[:200] == expected and pin(actual[:200]) == item["semantic_output"]
        assert actual[2:8] == bytes(6)
        source_words = (parameters if row["arm"].endswith("selected_bias") else bytes(1272))
        source_words += bytes.fromhex(row["phi_f64le_hex"]) + bytes.fromhex(row["base_f64le_hex"])
        decoded_f64 = struct.unpack("<218d", source_words)
        assert all(math.isfinite(x) and abs(x) <= 32 for x in decoded_f64)
        # Decode the saved transport independently, without importing codec.py.
        for i, value in enumerate(decoded_f64):
            encoded = int.from_bytes(raw[8 + 16 * i:24 + 16 * i], "little", signed=True)
            assert Fraction(encoded, 2**96) == Fraction(value)
        scores = [Fraction(int.from_bytes(actual[8 + 32 * a:40 + 32 * a], "little", signed=True), 2**192)
                  for a in range(6)]
        assert scores == [Fraction(x) for x in row["exact_scores"]]
        legal = [a for a in range(6) if row["mask_u8"] & (1 << a)]
        maximum = max(scores[a] for a in legal)
        ties = [a for a in legal if scores[a] == maximum]
        expected_action, expected_ties = min(ties), sum(1 << a for a in ties)
        f64_scores = struct.unpack("<6d", bytes.fromhex(row["F64_scores_hex"]))
        assert all(math.isfinite(x) for x in f64_scores)
        f64_action = max(legal, key=lambda a: f64_scores[a])
        assert actual[0] == item["action"] == row["expected_exact_action"] == expected_action
        assert actual[1] == item["tie_mask"] == row["expected_exact_ties_u8"] == expected_ties
        assert item["saved_F64_action"] == row["observed_original_F64_action"] == f64_action
        assert item["target"] == row["target_action"] and item["six_scores_match"] is True
        receipt = item["native_result"]
        assert receipt["status"] == "returned" and receipt["values"] == [0] and receipt["termination_confirmed"] is True
        assert receipt["generation"] == result["adoption"]["current"]["generation"]
        assert receipt["artifact"] == result["adoption"]["active_artifact"]
        assert [(b["argument"], b["kind"]) for b in receipt["buffers"]] == [(0, "readbuf"), (1, "mutbuf")]
        assert receipt["buffers"][0]["sha256"] == row["input"]["sha256"]
        assert receipt["buffers"][1]["sha256"] == item["full_output"]["sha256"]
        tally = aggregates[row["arm"]]
        for name in ("rows", "exact_matches", "saved_F64_action_matches", "tie_mask_matches"):
            tally[name] += 1
        tally["target_matches"] += expected_action == row["target_action"]
        if expected_action != row["target_action"]:
            failures[row["arm"]].append({"actual": expected_action, "node": row["node"], "target": row["target_action"]})
        output_pins.append({"arm": row["arm"], "node": row["node"], "full_output": pin(actual), "semantic_output": pin(actual[:200])})
    assert aggregates == result["aggregates"]
    for arm, rows in failures.items():
        assert rows == science_public["factorial_ablation"][arm]["mismatches"]
    assert len(result["negative_controls"]) == 3
    seed_row = manifest_rows[("eta1_selected_bias", 2)]
    seed = (fixture_root / seed_row["input_file"]).read_bytes()
    illegal = bytearray(seed)
    illegal[3] = 0
    large = bytearray(seed)
    large[8:24] = ((1 << 101) + 1).to_bytes(16, "little", signed=True)
    negatives = {"short_extent": (seed[:-1], 10), "illegal_mask": (bytes(illegal), 11), "out_of_domain": (bytes(large), 12)}
    for item in result["negative_controls"]:
        raw, status = negatives[item["label"]]
        receipt = item["native_result"]
        assert item["status"] == status and item["output_unchanged"] is True
        assert item["output"] == pin(bytes([165]) * 232)
        assert receipt["status"] == "returned" and receipt["values"] == [status] and receipt["termination_confirmed"] is True
        assert receipt["artifact"] == result["adoption"]["active_artifact"]
        assert receipt["buffers"][0]["sha256"] == pin(raw)["sha256"]
        assert receipt["buffers"][1]["sha256"] == item["output"]["sha256"]
    assert result["actual_owned_invocations"] == result["native_row_calls"] + result["native_negative_calls"] == 35
    assert result["confirmed_response_replayed"] is True and result["active_leases"] == 0
    journal_raw = (native / "native_v1/tool_calls.jsonl").read_bytes()
    journal = [json.loads(line) for line in journal_raw.splitlines()]
    assert len(journal) == 28
    for i in range(0, len(journal), 2):
        intent, response = journal[i:i + 2]
        assert intent["phase"] == "intent" and response["phase"] == "response"
        assert intent["sequence"] == response["sequence"] and intent["tool"] == response["tool"]
        assert intent["arguments"] == response["arguments"] and response["response"]["status"] == "completed"
    evaluation = next(x["response"]["result"] for x in journal if x["phase"] == "response" and x["tool"] == "hia_evaluate")
    adoption = next(x["response"]["result"] for x in journal if x["phase"] == "response" and x["tool"] == "hia_adopt")
    assert evaluation == result["evaluation"] and adoption == result["adoption"]
    assert evaluation["outcome"] == "unchanged" and evaluation["termination_confirmed"] is True
    assert evaluation["baseline_artifact"] == evaluation["candidate_artifact"]
    assert all(check["status"] == "proved" for check in result["core_checks"] + result["encoding_checks"])
    publication = read_json(args.publication_manifest)
    compiler_checked = {}
    for name in ("hepta/hia_agent_service.py", "hepta/hia_owned_leases.py"):
        expected = {k: publication["files"][name][k] for k in ("bytes", "sha256")}
        checked(args.compiler_root / name, expected)
        compiler_checked[name] = expected
    audit = {
        "schema": "hepta.eta1-native-independent-saved-evidence-audit.v1",
        "status": "passed", "reviewer": "repo_audit", "audit_source": pin(Path(__file__).read_bytes()),
        "new_native_calls": 0, "new_actor_or_encoder_calls": 0, "new_backward_calls": 0,
        "new_LP_DP_PMF_calls": 0, "original_files_modified": False,
        "raw_result": pin(result_raw), "raw_terminal": pin(terminal_raw), "private_tool_journal": pin(journal_raw),
        "driver": protocol["driver"], "protocol": result["protocol"], "fixture": protocol["fixture"],
        "scientific_result": pin(science_result_raw), "parameters": protocol["parameters"],
        "compiler_protocol_commit": protocol["compiler_base_commit"], "compiler_subset_bytes_checked": compiler_checked,
        "kernel_reference_commit": protocol["kernel_reference_commit"], "reference_files": protocol["reference_files"],
        "saved_native_outputs_independently_checked": 32, "semantic_bytes_per_output": 200,
        "scratch_bytes_per_output_not_semantic": 32, "input_words_per_row_decoded": 218,
        "native_receipts_checked": 35, "negative_statuses_checked": [10, 11, 12],
        "formal_tool_responses_checked": 14, "formal_tool_errors": 0,
        "aggregates": aggregates, "factorial_mismatches": failures, "saved_output_identities": output_pins,
        "source_guarded_cleanup": {"reported_active_leases": 0, "reported_completed_response_replay": True,
            "terminal_exit_code": 0, "database_retained_for_independent_read": False,
            "basis": "Pinned driver asserts owned close and zero active leases before passed; terminal exit0 confirms finally completed; successful driver removes isolated database. No new live database observation claimed."},
        "scope": [
            "Saved-byte and receipt verification only; no rerun of original science or native qualification",
            "35 is the owned ledger invocation count; formal HIA evaluation also executes native work and is not included in this owned count",
            "Evaluation compares the same admitted artifact to itself; unchanged is not an optimization gain",
            "Kernel and codec are unchanged; eta and bias are frozen inputs from an explicitly changed control profile",
            "Only eight previously selected positive-support rows per arm; no population or off-support quality guarantee",
            "No full encoder, resident three-role provider, RNG, joint K/eta/weights adoption or added physical-cost claim"
        ],
        "preparation_failures_retained": manifest["preparation_history"],
    }
    with args.output.open("x") as stream:
        json.dump(audit, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps({"status": "passed", "rows": 32, "receipts": 35, "aggregates": aggregates, "audit": pin(args.output.read_bytes())}))


if __name__ == "__main__":
    main()
