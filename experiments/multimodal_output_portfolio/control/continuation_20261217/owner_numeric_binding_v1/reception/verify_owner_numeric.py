"""Bind six actual Rust owner points to exact intervals; no Rust or test replay."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
from xml.etree import ElementTree as ET

FRAMES_SHA = "b34e7e12e4d4e11b6de4784e7697407ff40c7d8d597fa3ae350a9274156f9d45"
INTERVAL_SHA = "bedcbc9ffecc0da83bcee840ff1539509535de3c15562415ad62790574afa87a"
SOURCE_COMMIT = "2bc2d45fb1d138c76a51160e2e8d8b911242f66b"
SOURCE_TREE = "47eaea665f2917afa2353f642ddc8a6366f343d9"
MARKER = b"HEPTA_OWNER_NUMERIC_V1 "
MAX_REPORT = 112 * 1024
RUST_BLOBS = {
    "lib.rs": "5f8c924303d4deb01705b7008759db72b3fcac14",
    "owner_terminal.rs": "781936fba3ca7503c7307cc9bb932719f53e6e7a",
    "owner_terminal_controlled.rs": "7a89b0179653d05e581f4193f9e8e6635e10bc30",
    "owner_terminal_controlled_tests.rs": "cc23fee886473601f6cab13d1abcfa52b6b53fe9",
    "owner_terminal_joint.rs": "9cf0458b0140c658d4b003a7ebb441c61506aaf3",
    "owner_terminal_joint_tests.rs": "2a0b38b7ced413d24d66213c6da22b9a4f3e966d",
    "owner_terminal_numeric.rs": "6fbb99d15b598dc0b2e7045628622c2976b8c25c",
    "owner_terminal_numeric_tests.rs": "4941e01af3ef080566b2b66b13853098853bde8e",
    "joint_world_model.rs": "a4b7e67d330c5b0c62de3119c84c524de6514177",
    "joint_entropic.rs": "c674248f084d67d5691dde8d0e8f4042ca377ee7",
}
TESTS = (
    "actual_owner_numeric_reference_binding_has_exact_counts_and_input_words",
    "numeric_observation_preserves_owner_correction_and_work_admission",
    "controlled_owner_fit_preserves_actual_artifact_and_ledger",
    "controlled_owner_fit_rejects_short_budget_and_cancelled_control",
    "controlled_owner_fit_rejects_changed_owner_evidence_and_old_time",
)


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read_file(path, cap):
    need(path.is_absolute() and path.resolve() == path, "canonical real input path")
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded regular input")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    need(len(raw) == before.st_size and (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
         == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns), "stable input read")
    return raw


def load_fixed(path, expected):
    raw = read_file(path, 64 * 1024)
    need(identity(raw)["sha256"] == expected, "fixed implementation SHA256")
    namespace = {"__name__": "_owner_numeric_readonly_dependency", "__file__": str(path)}
    exec(compile(raw, str(path), "exec"), namespace)
    return namespace, raw


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-root", required=True, type=Path)
    parser.add_argument("--receipt-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root, out = args.artifact_root, args.output
    need(root.is_absolute() and root.resolve() == root and root.is_dir(), "original artifact root")
    need(out.is_absolute() and out.resolve() == out and not out.is_relative_to(root), "separate canonical output")
    out.mkdir()
    report = {"schema": "owner-terminal-numeric-independent-binding-v1", "passed": False,
              "cases": [], "production_numeric_bound_modified": False, "candidate_accepted": False,
              "population_error_bound": None, "ledger_signatures_reverified": False,
              "runtime_or_owner_authority_created": False, "rust_reexecuted": False,
              "old_interval_verifier_reexecuted": False, "interval_calls_started": 0,
              "interval_calls_completed": 0}
    loaded, inputs = {}, {}

    def publish():
        raw = (json.dumps(report, ensure_ascii=True, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        need(len(raw) <= MAX_REPORT, "bounded report publication")
        temporary = out / "verification.preparing"
        with temporary.open("wb") as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
        os.replace(temporary, out / "verification.json")

    def original(relative, cap):
        need(type(relative) is str and relative and not Path(relative).is_absolute()
             and ".." not in Path(relative).parts, "artifact relative path")
        raw = read_file(root / relative, cap)
        info = identity(raw)
        need(relative not in inputs or inputs[relative] == info, "same original bytes")
        inputs[relative] = info
        return raw

    def bound(raw, claimed, label):
        actual = identity(raw)
        need(all(actual[k] == claimed[k] for k in actual), label)

    try:
        directory = Path(__file__).resolve().parent
        loaded[str(Path(__file__).resolve())] = read_file(Path(__file__).resolve(), 64 * 1024)
        f, raw = load_fixed(directory / "owner_numeric_frames.py", FRAMES_SHA)
        loaded[str(directory / "owner_numeric_frames.py")] = raw
        ref, raw = load_fixed(directory / "empirical_entropic_interval.py", INTERVAL_SHA)
        loaded[str(directory / "empirical_entropic_interval.py")] = raw
        parse = f["parse"]
        f["hx"](args.receipt_sha256, 32)
        raw_receipt = original("execution_receipt.json", 1024 * 1024)
        need(identity(raw_receipt)["sha256"] == args.receipt_sha256, "externally fixed original receipt SHA256")
        receipt = parse(raw_receipt, False)
        need(receipt["schema"] == "hepta.owner-terminal-numeric.actions.v1"
             and receipt["source_commit"] == SOURCE_COMMIT and receipt["source_tree"] == SOURCE_TREE,
             "actual engineering source identity")
        for key in ("tests_passed", "test_source_unchanged", "numeric_observations_retained"):
            need(receipt[key] is True, "actual " + key)
        need(receipt["production_authority"] is False and receipt["scientific_trial"] is False
             and type(receipt["gate_command_replays"]) is int
             and receipt["gate_command_replays"] == 0, "original non-adoption/no-replay scope")
        phase = receipt["phases"]["just_test"]
        need(phase["state"] == "completed" and type(phase["exit_code"]) is int and phase["exit_code"] == 0
             and phase["group_absent"] is True and not phase.get("timed_out", False), "actual test completion")
        for leaf, blob in RUST_BLOBS.items():
            path = "source/codex-rs/hepta-bellman-operator/src/" + leaf
            need(identity(original(path, 128 * 1024))["git_blob"] == blob, "actual tested source " + leaf)
        junit = original("junit.xml", 8 * 1024 * 1024)
        bound(junit, receipt["junit"], "original JUnit identity")
        need(b"<!DOCTYPE" not in junit and b"<!ENTITY" not in junit, "plain bounded JUnit")
        cases = list(ET.fromstring(junit).iter("testcase"))
        need(len(cases) == 64 and all(not any(c.find(k) is not None for k in ("failure", "error", "skipped")) for c in cases), "64 complete passing cases")
        for name in TESTS:
            need(sum(c.get("name", "").split("::")[-1] == name for c in cases) == 1, "required actual test " + name)
        payloads, locations = [], []
        for stream in ("stdout", "stderr"):
            record = phase[stream]; relative = record["path"]
            raw = original(relative, 16 * 1024 * 1024)
            bound(raw, record, "original test " + stream)
            offset = 0
            for number, line in enumerate(raw.splitlines(keepends=True), 1):
                index = line.find(MARKER)
                if index >= 0:
                    need(line.count(MARKER) == 1 and len(payloads) < 6, "unique bounded marker")
                    payload = line[index + len(MARKER):].rstrip(b"\r\n")
                    need(0 < len(payload) <= 64 * 1024, "bounded original observation")
                    payloads.append(payload)
                    locations.append({"origin": relative, "line": number, "marker_byte_offset": offset + index,
                                      "raw_line": identity(line), "extracted_json": identity(payload)})
                offset += len(line)
        need(len(payloads) == 6, "six actual test observations")
        extracted = original("numeric_observations.jsonl", 384 * 1024)
        need(extracted == b"".join(p + b"\n" for p in payloads), "exact original extraction")
        bound(extracted, receipt["numeric_observations"], "retained six-line identity")
        need(parse(original("numeric_observation_locations.json", 64 * 1024)) == locations, "original log locations")
        rows, numerics, seen = [], [], set()
        for index, payload in enumerate(payloads):
            row = parse(payload)
            key, raw = f["check_case"](row)
            need(key not in seen, "no duplicate eta/action")
            rows.append(row); numerics.append(raw); seen.add(key)
            report["cases"].append({"index": index, "eta_f64_bits": key[0], "action": key[1],
                                    "observation_digest": row["observation_digest"], "per_case_framing_validated": True})
        need(seen == {(eta, action) for eta in f["ETAS"] for action in ("read", "abstain")}, "fixed six-case coverage")
        report["whole_model_digest"] = f["check_model"](rows)
        report["engineering_gate_passed_as_reported"] = receipt["gate_passed"]
        report["input_locations"] = locations
        publish()
        for index, (row, raw) in enumerate(zip(rows, numerics)):
            report["interval_calls_started"] += 1
            enclosed = ref["enclose"](raw)
            need(enclosed["input_sha256"] == row["input_sha256"], "same original interval input")
            weights = row["estimate"]["tilted_weights_f64_bits"]
            report["cases"][index].update({"interval": enclosed, "original_weight_bits": weights,
                "original_weight_sum_bits": row["estimate"]["weight_sum_f64_bits"],
                "exact_weight_sum_minus_reported": ref["rational_record"](
                    sum(f["word"](v) for v in weights) - f["word"](row["estimate"]["weight_sum_f64_bits"])),
                "tilted_weight_numeric_error_bound": None})
            report["interval_calls_completed"] += 1
            publish()
        report["passed"] = True
    except Exception as exc:
        report["error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
    finally:
        try:
            report["input_identities"] = inputs
            report["loaded_sources"] = {p: identity(raw) for p, raw in loaded.items()}
            report["input_bytes_unchanged"] = all(identity(read_file(root / p, info["bytes"])) == info for p, info in inputs.items())
            report["loaded_sources_unchanged"] = all(read_file(Path(p), 64 * 1024) == raw for p, raw in loaded.items())
            need(report["input_bytes_unchanged"] and report["loaded_sources_unchanged"], "read-only final identity check")
        except Exception as exc:
            report["passed"] = False
            report["final_identity_error"] = {"type": type(exc).__name__, "message": str(exc)[:2000]}
        publish()
    print(json.dumps({"passed": report["passed"], "interval_calls_completed": report["interval_calls_completed"],
                      "candidate_accepted": False}, sort_keys=True))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
