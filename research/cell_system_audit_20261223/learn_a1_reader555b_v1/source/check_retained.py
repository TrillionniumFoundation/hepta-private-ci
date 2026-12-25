"""Read-only independent replay of retained A1 bytes; never loads a native image."""
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import json
from pathlib import Path
import struct
import traceback
import fraction_oracle
import signed_oracle

Q = 16777216

def check(condition, message):
    if not condition:
        raise ValueError(message)

def load(path):
    return json.loads(Path(path).read_bytes())

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def unpack(raw):
    check(len(raw) % 8 == 0, "word extent")
    return list(struct.unpack("<" + "Q" * (len(raw) // 8), raw))

def signed(value):
    return value if value < 9223372036854775808 else value - 18446744073709551616

def pack(values):
    return b"".join((v % 18446744073709551616).to_bytes(8, "little") for v in values)

def bound_input(raw):
    values = unpack(raw)
    check(len(values) >= 24, "header")
    before = pack(values[8:12])
    values[8:12] = [0, 0, 0, 0]
    check(before.hex() == digest(b"hepta.learn.a1.fixed16x12.v1\0" + pack(values)), "input binding")

def decode_evidence(value):
    if isinstance(value, dict) and set(value) == {"bytes_hex"}:
        return bytes.fromhex(value["bytes_hex"])
    if isinstance(value, dict):
        return {k: decode_evidence(v) for k, v in value.items()}
    if isinstance(value, list):
        return [decode_evidence(v) for v in value]
    return value

def reader_phase(directory):
    raw = (directory / "CASES.json").read_bytes()
    cases = json.loads(raw)
    result = load(directory / "READER.stdout")
    command = load(directory / "READER.COMMAND.json")
    check(command["returncode"] == 0 and not command["timeout"], "original Reader command failed")
    check(command["stdout_sha256"] == digest((directory / "READER.stdout").read_bytes()), "Reader stdout pin")
    check(result["schema"] == "hepta.learn.a1.reader-numeric.v1", "Reader schema")
    check(result["request_sha256"] == digest(raw), "Reader whole-request binding")
    check(result["reader_calls"] == len(cases) == len(result["records"]), "Reader count")
    check(not result["r1_current_loaded"] and result["production_owner_commits"] == 0, "A1 scope")
    for case, result_case in zip(cases, result["records"], strict=True):
        ordered = {key: case[key] for key in ("id", "x", "query", "key", "theta")}
        encoded = json.dumps(ordered, separators=(",", ":"), ensure_ascii=False).encode()
        check(case["id"] == result_case["id"] and result_case["input_digest"] == digest(encoded), "Reader case binding")
        integer, rational = signed_oracle.forward_and_eligibility(case), fraction_oracle.analyze(case)
        check(result_case["score_q24"] == integer["score"] == rational["score"], "actual Reader vs two oracles")
        check(result_case["head_parameter_count"] == 49 and result_case["plastic_parameter_count"] == 25
              and result_case["attention_pairs"] == 136 and result_case["authority"] == "DENY_ALL",
              "Reader dimensions and non-authority")
    return cases, {r["id"]: r for r in result["records"]}

def inspect_call(directory, specification):
    expected = load(directory / "EXPECTED_CALL.json")
    check(expected == specification, "fixed native order/case/extent/status")
    raw = (directory / "INPUT.bin").read_bytes()
    before, after = load(directory / "F0_BEGIN.json"), load(directory / "F0_RETURN.json")
    command, outcome = load(directory / "TRANSPORT.COMMAND.json"), load(directory / "CALL_OUTCOME.json")
    check(command["returncode"] == 0 and not command["timeout"], "native transport failure")
    check(after == load(directory / "TRANSPORT.stdout"), "durable/transport reply")
    check(command["stdout_sha256"] == digest((directory / "TRANSPORT.stdout").read_bytes()), "transport stdout pin")
    check(before["schema"] == "hepta.learn.a1.native-intent.v1"
          and after["schema"] == "hepta.learn.a1.native-reply.v1", "intent/reply schema")
    check(before["ctypes_return"] == "c_uint32" and after["native_confirmed"] == 1, "native ABI/confirmed count")
    check(before["source_sha256"] == digest(raw) and before["source_bytes"] == len(raw), "native input identity")
    check(outcome["status"] == "PASS" and outcome["confirmed_returns"] == 1
          and outcome["unknown_entry_attempts"] == 0, "native outcome completeness")
    n, w = specification["output_length"], specification["workspace_length"]
    check(before["output_length"] == n and before["workspace_length"] == w, "actual call extents")
    expected_source = b"\xd3" * 32 + (raw or b"\xa5") + b"\x3d" * 32
    expected_output = b"\xd3" * 32 + b"\xa5" * max(1, n) + b"\x3d" * 32
    expected_work = b"\xd3" * 32 + (b"\x7b" * w if w else b"\xa5") + b"\x3d" * 32
    check(bytes.fromhex(before["source_before_hex"]) == expected_source
          and bytes.fromhex(after["source_after_hex"]) == expected_source, "source/full redzone")
    check(bytes.fromhex(before["workspace_before_hex"]) == expected_work
          and bytes.fromhex(after["workspace_after_hex"]) == expected_work, "workspace/full redzone")
    check(bytes.fromhex(before["output_before_hex"]) == expected_output, "original sentinel")
    output = bytes.fromhex(after["output_after_hex"])
    status = specification["expected_status"]
    check(after["return_u32"] == status, "exact original return")
    if status in (4294967295, 4294967294):
        check(output == expected_output and not (directory / "OUTPUT.bin").exists(), "rejection zero-write")
        return raw, None
    check(len(output) == len(expected_output)
          and output[:32] == expected_output[:32]
          and output[32 + status:] == expected_output[32 + status:], "success extent/tail")
    retained = (directory / "OUTPUT.bin").read_bytes()
    check(retained == output[32:32 + status] and len(retained) == status, "full original output bytes")
    bound_input(raw)
    return raw, retained

def check_eligibility(raw, returned, case):
    check(unpack(raw)[:8] == [int.from_bytes(b"HPLAEI01", "little"), 1, 1, 16, 12, 25, 24, 1], "eligibility header")
    numbers = [signed(v) for v in unpack(raw)]
    check(len(numbers) == 265, "eligibility input size")
    actual = {"id": case["id"], "query": numbers[24:36], "key": numbers[36:48],
              "theta": numbers[48:73], "x": [numbers[73 + 12*i:85 + 12*i] for i in range(16)]}
    check(actual == case, "actual eligibility input vs retained artificial case")
    check(pack(unpack(raw)[16:20]).hex() == digest(pack(case["query"] + case["key"] + case["theta"])),
          "full head array binding")
    check(pack(unpack(raw)[20:24]).hex() == digest(pack([v for row in case["x"] for v in row])),
          "full source array binding")
    integer, rational = signed_oracle.forward_and_eligibility(case), fraction_oracle.analyze(case)
    fields = ("phi", "query_rows", "key_rows", "weights")
    for reference in (integer, rational):
        body = [value for key in fields for value in reference[key]]
        expected = pack([int.from_bytes(b"HPLAEO01", "little"), *unpack(raw)[1:24], *body])
        check(returned == expected, "whole eligibility/diagnostic frame")
    return integer

def check_update(raw, returned, case):
    check(unpack(raw)[:8] == [int.from_bytes(b"HPLAUI01", "little"), 1, 2, 16, 12, 25, 24, 1], "update header")
    numbers = [signed(v) for v in unpack(raw)]
    check(len(numbers) == 698 and numbers[24:49] == case["theta"]
          and numbers[49:74] == case["parent"], "complete update parent/candidate input")
    actual_records = []
    for i in range(16):
        offset = 74 + i * 39
        actual_records.append({"score": numbers[offset+12], "label": numbers[offset+13],
                               "phi": numbers[offset+14:offset+39]})
    check(actual_records == [{k: r[k] for k in ("score", "label", "phi")} for r in case["records"]],
          "complete gradient input records")
    references = [signed_oracle.update(case["theta"], case["parent"], actual_records),
                  fraction_oracle.update(case["theta"], case["parent"], actual_records)]
    for reference in references:
        expected = pack([int.from_bytes(b"HPLAUO01", "little"), *unpack(raw)[1:24],
                         *reference["theta"], *reference["gradient"]])
        check(returned == expected, "whole update frame")
    return references[0]

def expected_rejection_input(role, name, base):
    if name == "source_short":
        return base[:-1]
    if name == "source_long":
        return base + bytes(1)
    if name == "source_empty":
        return b""
    if name in ("output_short", "output_empty", "workspace_nonempty"):
        return base
    data = unpack(base)
    header = {
        "header_magic": (0, 0), "header_version": (1, 2), "header_role": (2, 3),
        "header_rows": (3, 15), "header_width": (4, 11), "header_parameters": (5, 24),
        "header_fraction_bits": (6, 23), "header_profile": (7, 0),
    }
    if name in header:
        index, value = header[name]; data[index] = value
    elif name.startswith("zero_identity_"):
        first = int(name.rsplit("_", 1)[1]); data[first:first + 4] = [0] * 4
    else:
        replacements = {}
        if role == "eligibility":
            for prefix, first in (("query", 24), ("key", 36), ("value", 48), ("local", 60)):
                replacements[prefix + "_high"] = (first, Q + 1, 1)
                replacements[prefix + "_low"] = (first, -Q - 1, 1)
            replacements.update({"bias_low": (72, Q // 4 - 1, 1),
                                 "bias_high": (72, 3 * Q // 4 + 1, 1)})
            for prefix, first in (("source_first", 73), ("source_last", 264)):
                replacements[prefix + "_high"] = (first, Q // 48 + 1, 1)
                replacements[prefix + "_low"] = (first, -(Q // 48) - 1, 1)
        else:
            for prefix, first in (("theta", 24), ("parent", 49)):
                replacements[prefix + "_high"] = (first, Q + 1, 1)
                replacements[prefix + "_low"] = (first, -Q - 1, 1)
                replacements[prefix + "_bias_low"] = (first + 24, Q // 4 - 1, 1)
                replacements[prefix + "_bias_high"] = (first + 24, 3 * Q // 4 + 1, 1)
            replacements.update({
                "score_low": (86, -1, 1), "score_high": (86, Q + 1, 1),
                "label_nongrid": (87, 1, 1), "phi_high": (88, 174763, 1),
                "phi_low": (88, -174763, 1), "phi_bias": (112, Q - 1, 1),
                "last_score": (671, Q + 1, 1), "record_head_mismatch": (82, data[16] ^ 1, 1),
                "record_zero_source": (74, 0, 4), "record_zero_eligibility": (78, 0, 4),
            })
        check(name in replacements, "unknown rejection case")
        first, value, count = replacements[name]
        data[first:first + count] = [value] * count
    return pack(data)

def inspect_lineage(source, root, manifest_raw, external_go, external_lineage):
    """Independent byte-level admission; does not import the execution admission module."""
    import stat

    def bounded(path):
        info = path.lstat()
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 131072,
              "bounded regular lineage evidence")
        raw = path.read_bytes()
        check(len(raw) == info.st_size, "complete lineage input")
        return raw

    def inventory(directory, encoded, count):
        value = json.loads(encoded)
        check(value["schema"] == "hepta.learn.a1.source-manifest.v1"
              and value["file_count"] == len(value["files"]) == count, "lineage inventory count")
        rows = {}
        for item in value["files"]:
            name = item["path"]
            check(isinstance(name, str) and Path(name).name == name
                  and name not in (".", "..") and name not in rows, "lineage flat unique name")
            raw = bounded(directory / name)
            row = {"bytes": len(raw), "sha256": digest(raw)}
            check(row == {"bytes": item["bytes"], "sha256": item["sha256"]}, "lineage member identity")
            rows[name] = row
        check(set(rows) == {path.name for path in directory.iterdir()}, "lineage exact source members")
        return rows

    prior_sha = "f19bed0e34845abab8e6d5d49ad6dfe23226b63174f5d2c2839a1d53143b4d47"
    hia_sha = "eaa110ec546ba160f834c830e1133d4312ee0c9a2f8560386698b597ff83b172"
    head = "555b6055d7ff17abf1e503821dd95f9839213511"
    tree = "ca426884ddc476d3f5e091b69c0751b9f1121537"
    example_sha = "dda95c9787cea86aaa0e7388c4e0cde19e38ae87579c0f4962b02117af43e7c7"
    profile = {"CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0", "CARGO_PROFILE_TEST_DEBUG": "0"}
    changes = {"REFERENCE_PINS.json", "build_reader.py", "qualify.py", "check_retained.py",
               "PROTOCOL.json", "README_ZH.md"}
    additions = {"lineage_admission.py"}
    libraries = {
        "eligibility": {"bytes": 62248, "sha256": "be34e0c89ed0d670de1922dc5969e2339743aa47c6c4367e7a34bbe5f8ca10c8"},
        "update": {"bytes": 45864, "sha256": "c6c4ed10821f92f5ded74ae07bc4d6840a66457d26c314b004dd51f8c7448300"},
    }
    go_raw, lineage_raw = bounded(external_go), bounded(external_lineage)
    check(bounded(root / "EXECUTION_GO.json") == go_raw
          and bounded(root / "LINEAGE_MANIFEST.json") == lineage_raw, "external GO and lineage byte equality")
    go, lineage = json.loads(go_raw), json.loads(lineage_raw)
    check(go["schema"] == "hepta.learn.a1.execution-go.v1" and go["status"] == "GO"
          and set(go["permitted_phases"]) == {"build_reader", "qualify"}
          and go["public_data_reads"] == go["training_runs"] == 0, "exact artificial-only phase authorization")
    check(go["source_manifest_sha256"] == digest(manifest_raw)
          and go["lineage_manifest_sha256"] == digest(lineage_raw)
          and go["prior_source_manifest_sha256"] == prior_sha
          and go["old_hia_build_result_sha256"] == hia_sha
          and go["reader_base_commit"] == head and go["reader_base_tree"] == tree, "external GO full lineage pins")
    prior_raw = bounded(root / "PRIOR_SOURCE_MANIFEST.json")
    check(digest(prior_raw) == prior_sha, "unmodified original V2 manifest")
    previous = inventory(root / "prior-source", prior_raw, 23)
    current = inventory(source, manifest_raw, 24)
    check(set(current) - set(previous) == additions and set(previous) <= set(current),
          "only reviewed source addition")
    actual_changes = {name for name in previous if current[name] != previous[name]}
    check(actual_changes == changes, "exact reviewed six-file control/document delta")
    delta = [{"path": name, "before": previous[name], "after": current[name]} for name in sorted(changes)]
    added = [{"path": name, "after": current[name]} for name in sorted(additions)]
    unchanged = sorted(set(previous) - changes)
    check(lineage["schema"] == "hepta.learn.a1.reader555b-lineage.v1"
          and lineage["prior_source_manifest_sha256"] == prior_sha
          and lineage["current_source_manifest_sha256"] == digest(manifest_raw)
          and lineage["old_hia_build_result_sha256"] == hia_sha
          and lineage["new_hia_builds"] == 0 and lineage["changed_files"] == delta
          and lineage["added_files"] == added and lineage["unchanged_files"] == unchanged
          and len(unchanged) == 17, "complete independent bidirectional source proof")
    check(current["learn_a1_reader_numeric.rs"] == {"bytes": 7082, "sha256": example_sha}
          and lineage["case_plan_sha256"] == current["CASE_PLAN.json"]["sha256"]
          and lineage["abi_sha256"] == current["ABI_V1.json"]["sha256"]
          and lineage["expected_native_calls"] == 106 and lineage["expected_reader_forwards"] == 52,
          "same numeric entry, case roster and ABI")
    pins = json.loads(bounded(source / "REFERENCE_PINS.json"))["reader"]
    old_pins = json.loads(bounded(root / "prior-source/REFERENCE_PINS.json"))["reader"]
    key = "codex-rs/hepta-infer-worker-host/src/lib.rs"
    check(set(pins["source_files"]) == set(old_pins["source_files"])
          and {name for name in pins["source_files"]
               if pins["source_files"][name] != old_pins["source_files"][name]} == {key}
          and pins["source_files"][key] == "79560de4aa4d6edd55d308723a739df9ace21143c6c6c53c57c447ebc136921c",
          "eleven unchanged direct pins and exact published re-export")
    check(pins["base_commit"] == head and pins["base_tree"] == tree
          and lineage["reader_source_files"] == pins["source_files"]
          and lineage["reader_profile"] == go["reader_profile"] == profile, "new tree and explicit build profile")
    hia_raw, reader_raw = bounded(root / "HIA_BUILD_RESULT.json"), bounded(root / "READER_BUILD_RESULT.json")
    check(digest(hia_raw) == hia_sha, "old build receipt kept byte-for-byte")
    hia, reader = json.loads(hia_raw), json.loads(reader_raw)
    check(hia["schema"] == "hepta.learn.a1.hia-build.v1" and hia["status"] == "PASS"
          and hia["source_manifest_sha256"] == prior_sha, "actual old HIA build source")
    check(reader["schema"] == "hepta.learn.a1.reader-build.v1" and reader["status"] == "PASS"
          and reader["source_manifest_sha256"] == digest(manifest_raw)
          and reader["execution_go_sha256"] == digest(go_raw)
          and reader["base_commit"] == head and reader["base_tree"] == tree
          and reader["example_sha256"] == example_sha
          and reader["reader_source_pins"] == pins["source_files"]
          and reader["cargo_lock_sha256"] == pins["source_files"]["codex-rs/Cargo.lock"]
          and reader["execution_profile"] == profile
          and reader["materialized_baseline_sha256"] == lineage["materialized_baseline_sha256"],
          "actual distinct Reader source receipt")
    check(lineage["libraries"] == libraries, "explicit original two library identities")
    for role, expected in libraries.items():
        entry = hia["libraries"][role]
        check({"bytes": entry["bytes"], "sha256": entry["sha256"]} == expected
              and entry["generated_sha256"] == current[role + ".hepta"]["sha256"],
              "unmodified generated HIA and actual old native image")
    proof = {
        "schema": "hepta.learn.a1.reader555b-admitted-lineage.v1",
        "prior_source_manifest_sha256": prior_sha,
        "current_source_manifest_sha256": digest(manifest_raw),
        "lineage_manifest_sha256": digest(lineage_raw), "execution_go_sha256": digest(go_raw),
        "hia_build_result_sha256": digest(hia_raw), "reader_build_result_sha256": digest(reader_raw),
        "reader_base_commit": head, "reader_base_tree": tree,
        "reader_executable_sha256": reader["executable_sha256"],
        "unchanged_files": unchanged, "changed_files": delta, "added_files": added,
        "libraries": libraries, "expected_native_calls": 106, "expected_reader_forwards": 52,
        "new_hia_builds": 0, "old_receipt_rewritten": False,
    }
    check(load(root / "BUILD_LINEAGE.json") == proof, "independently reconstructed admitted lineage")
    return proof

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", required=True, type=Path)
    parser.add_argument("--source-manifest", required=True, type=Path)
    parser.add_argument("--execution-go", required=True, type=Path)
    parser.add_argument("--lineage-manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    check(sys.flags.optimize == 0, "no optimized Python")
    source, root = Path(__file__).resolve().parent, arguments.artifacts.resolve()
    output = arguments.output.resolve()
    check(output != source and source not in output.parents
          and output != root and root not in output.parents, "external create-only check output")
    output.mkdir(parents=True, exist_ok=False)
    report = {"schema": "hepta.learn.a1.retained-check.v1", "status": "FAIL",
              "new_native_calls": 0, "new_reader_forwards": 0, "public_data_reads": 0}
    try:
        manifest_raw = arguments.source_manifest.read_bytes()
        manifest = json.loads(manifest_raw)
        check(manifest["schema"] == "hepta.learn.a1.source-manifest.v1", "source manifest")
        paths = [item["path"] for item in manifest["files"]]
        check(manifest["file_count"] == len(paths) == len(set(paths)) == 24, "complete source inventory")
        check(all(Path(path).name == path and path not in (".", "..") for path in paths), "flat source paths")
        check(set(paths) == {p.name for p in source.iterdir()}, "exact source directory")
        for item in manifest["files"]:
            raw = (source / item["path"]).read_bytes()
            check(digest(raw) == item["sha256"] and len(raw) == item["bytes"], "frozen checker/source")
        check((root / "SOURCE_MANIFEST.json").read_bytes() == manifest_raw, "original qualification manifest")
        result = load(root / "QUALIFICATION_RESULT.json")
        check(result["status"] == "PASS" and result["source_manifest_sha256"] == digest(manifest_raw),
              "original qualification successful/status/source")
        lineage = inspect_lineage(source, root, manifest_raw, arguments.execution_go,
                                  arguments.lineage_manifest)
        check(result["build_lineage"] == lineage, "qualification summary carries exact admitted lineage")
        plan = load(source / "CASE_PLAN.json")
        first_cases, first_reader = reader_phase(root / "reader/ELIGIBILITY_22")
        update_reader_cases, update_reader = reader_phase(root / "reader/UPDATE_30")
        retained_eligible = load(root / "ELIGIBILITY_CASES.json")
        check(first_cases == retained_eligible, "Reader consumed exact artificial cases")
        eligibility = {case["id"]: case for case in retained_eligible}
        updates = {case["id"]: case for case in decode_evidence(load(root / "UPDATE_CASES.json"))}
        check(list(eligibility) == plan["eligibility_ids"] and list(updates) == plan["update_ids"],
              "full fixed legal inventories")
        expected_directories = [
            f'{spec["ordinal"]:03d}_{spec["role"]}_{spec["case"]}'
            for spec in plan["ordered_native_calls"]
        ]
        check(sorted(p.name for p in (root / "native").iterdir()) == expected_directories,
              "exact full native attempt inventory")
        returned_eligible, returned_updates, bases = {}, {}, {}
        accepted = refused = 0

        for name, specification in zip(expected_directories, plan["ordered_native_calls"], strict=True):
            directory = root / "native" / name
            raw, returned = inspect_call(directory, specification)
            role, case_id = specification["role"], specification["case"]
            if returned is None:
                check(raw == expected_rejection_input(role, case_id, bases[role]), "actual rejection mutation")
                refused += 1
                continue
            accepted += 1
            if role == "eligibility":
                if case_id == "oversized_output_tail":
                    check(raw == bases[role] and returned == returned_eligible["zero"][1],
                          "oversized tail exact original result")
                    continue
                reference = check_eligibility(raw, returned, eligibility[case_id])
                check(reference["score"] == first_reader[case_id]["score_q24"], "eligible/Reader same case")
                returned_eligible[case_id] = (raw, returned, reference)
                if case_id == "zero":
                    bases[role] = raw
            else:
                reference = check_update(raw, returned, updates[case_id])
                returned_updates[case_id] = (raw, returned, reference)
                if case_id == "zero_gradient":
                    bases[role] = raw
        check(accepted == 38 and refused == 68 and len(expected_directories) == 106, "complete native count")
        check(len(first_cases) + len(update_reader_cases) == 52, "complete Reader count")
        check(result["native_accepted"] == accepted and result["native_rejected_zero_write"] == refused
              and result["native_confirmed_returns"] == 106 and result["native_unknown_entry_attempts"] == 0
              and result["reader_confirmed_forwards"] == 52 and result["reader_unknown_forward_upper_bound"] == 0,
              "reported counts vs original raw records")
        expected_reader_ids = [name + suffix for name in plan["update_ids"] for suffix in (":parent", ":candidate")]
        check([case["id"] for case in update_reader_cases] == expected_reader_ids, "candidate Reader inventory")
        numeric_changes = []
        reader_cases_by_id = {case["id"]: case for case in update_reader_cases}
        for case_id in plan["update_ids"]:
            case = updates[case_id]
            original = dict(case["reader_case"], id=case_id + ":parent")
            next_theta = returned_updates[case_id][2]["theta"]
            candidate = dict(original, id=case_id + ":candidate", theta=next_theta)
            check(reader_cases_by_id[original["id"]] == original
                  and reader_cases_by_id[candidate["id"]] == candidate,
                  "actual Reader consumed exact original/candidate numerical parameters")
            old, new = update_reader[original["id"]]["score_q24"], update_reader[candidate["id"]]["score_q24"]
            numeric_changes.append({
                "id": case_id, "provenance": case["provenance"], "old_theta": case["theta"],
                "new_theta": next_theta, "old_actual_score": old, "new_actual_score": new,
                "label0_brier_numerators": [old * old, new * new],
                "label1_brier_numerators": [(Q - old) ** 2, (Q - new) ** 2],
                "brier_denominator": Q * Q,
            })

        check(numeric_changes == load(root / "ARTIFICIAL_PARAMETER_EFFECTS.json")
              == result["artificial_parameter_effects"], "recomputed full numerical effect table")
        chain_raw, chain_return, chain_numeric = returned_eligible["mixed_positive_odd"]
        update_raw, _, _ = returned_updates["actual_chain"]
        chain_words, update_words = unpack(chain_raw), unpack(update_raw)
        for i in range(16):
            offset = 74 + i * 39
            check(pack(update_words[offset:offset+4]) == pack(chain_words[20:24]),
                  "actual chain source identity")
            check(pack(update_words[offset+4:offset+8]).hex() == digest(chain_return),
                  "actual chain consumes original native eligibility result")
            check(pack(update_words[offset+8:offset+12]) == pack(chain_words[16:20]),
                  "actual chain full original head identity")
            check(signed(update_words[offset+12]) == first_reader["mixed_positive_odd"]["score_q24"]
                  and signed(update_words[offset+13]) == Q,
                  "actual chain modulator uses actual Reader and fixed artificial label")
            check([signed(v) for v in update_words[offset+14:offset+39]] == chain_numeric["phi"],
                  "actual chain complete eligibility consumption")
        chain = numeric_changes[-1]
        check(chain["id"] == "actual_chain" and chain["old_theta"] != chain["new_theta"]
              and chain["old_actual_score"] < chain["new_actual_score"], "actual candidate numerical effect")
        check(chain["label1_brier_numerators"][1] < chain["label1_brier_numerators"][0]
              and chain["label0_brier_numerators"][1] > chain["label0_brier_numerators"][0],
              "both artificial utility directions retained")
        host = load(root / "HOST_BINDING_REFUSALS.json")
        check(host == {"cases": plan["host_refusal_ids"], "new_native_calls": 0}, "host rejection inventory")
        custody = load(root / "CUSTODY.json")
        hia_build, reader_build = load(root / "HIA_BUILD_RESULT.json"), load(root / "READER_BUILD_RESULT.json")
        check(lineage["hia_build_result_sha256"] == digest((root / "HIA_BUILD_RESULT.json").read_bytes())
              and lineage["reader_build_result_sha256"] == digest((root / "READER_BUILD_RESULT.json").read_bytes()),
              "build receipts unchanged after numerical replay")
        native_wall = native_cpu = 0
        raw_outcomes = []
        for name, spec in zip(expected_directories, plan["ordered_native_calls"], strict=True):
            directory = root / "native" / name
            begin, reply = load(directory / "F0_BEGIN.json"), load(directory / "F0_RETURN.json")
            role = spec["role"]
            library = (root / "libraries" / (role + ".so")).read_bytes()
            check(digest(library) == begin["library_sha256"] == hia_build["libraries"][role]["sha256"]
                  == custody["libraries"][role]["sha256"], "actual role library pin")
            transport = load(directory / "TRANSPORT.BEGIN.json")
            check(transport["stdin_sha256"] is None, "native source arrives by retained exact file")
            command = transport["argv"]
            for option, value in (("--library-sha256", begin["library_sha256"]),
                                  ("--output-length", str(spec["output_length"])),
                                  ("--workspace-length", str(spec["workspace_length"]))):
                check(command.count(option) == 1 and command[command.index(option)+1] == value,
                      "actual native command arguments")
            native_wall += reply["f0_wall_ns"]
            native_cpu += reply["f0_cpu_ns"]
            raw_outcomes.append(load(directory / "CALL_OUTCOME.json"))
        check(raw_outcomes == result["native_outcomes"], "exact raw outcomes vs summary")
        report.update(
            status="PASS", source_manifest_sha256=digest(manifest_raw), build_lineage=lineage,
            original_native_calls=106, original_native_accepted=38, original_native_refused=68,
            original_reader_forwards=52, original_native_f0_wall_ns=native_wall,
            original_native_f0_cpu_ns=native_cpu, numerical_effects=numeric_changes,
            claimed_scope="artificial numeric/ABI qualification only; no R1 adoption or training benefit",
        )
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        with (output / "CHECK.json").open("x", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, sort_keys=True, allow_nan=False)
            handle.write("\n")

if __name__ == "__main__":
    main()
