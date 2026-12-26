#!/usr/bin/env python3
"""Seven finite metadata admission calls; no ELF/model/native/data execution."""
from pathlib import Path
import argparse
import copy
import hashlib
import json
import os
import stat
import sys
import time
import traceback

HERE = Path(__file__).resolve().parent
SOURCE = Path("/home/qian-qi/hepta-cell-fcf2-learn-a4-storage-b2-static-20261223-v2")
SOURCE_SHA = "439f768a54c896725949f8ae176aa1fe21d2e1826d6977facf9b14193a004959"
OUTPUT = HERE / "qualification-output-v1"
ROSTER = (
    ("portable_actual_complete", None),
    ("parent_local_wrong_bytes", "actual pinned artifact bytes"),
    ("parent_local_wrong_identity", "explicit same-byte local parent copy"),
    ("outer_h_nonzero", "original authoritative durable success"),
    ("outer_observed_fail", "actual gate O"),
    ("outer_observed_deadline_equal", "the one original 180-second interval"),
    ("outer_request_nonce_mismatch", "same actual h job/request/launch/terminal"),
)


def require(value, detail):
    if not value:
        raise ValueError(detail)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read(path, limit=1048576):
    path = Path(path)
    require(path.is_absolute() and ".." not in path.parts
            and all(not p.is_symlink() for p in (path, *path.parents)), "exact regular source path")
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= limit, "bounded independent metadata")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    require(len(raw) == before.st_size and
            all(getattr(before, key) == getattr(after, key) for key in
                ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns")), "stable original read")
    return raw


def pairs(items):
    out = {}
    for key, value in items:
        require(key not in out, "duplicate JSON key")
        out[key] = value
    return out


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def pin(path, raw):
    return {"path": str(path), "bytes": len(raw), "sha256": sha(raw)}


def pinned(record):
    raw = read(record["path"])
    require(pin(record["path"], raw) == record, "actual input FilePin")
    return raw


def write(path, raw):
    require(type(raw) is bytes and len(raw) <= 1048576, "bounded metadata output")
    with Path(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return pin(path, raw)


def save(path, value):
    return write(path, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def source_guard():
    raw = read(SOURCE / "SOURCE_MANIFEST_B2_V2.json")
    require(sha(raw) == SOURCE_SHA, "exact reviewed portable core")
    manifest = decode(raw)
    require(len(manifest["files"]) == 83, "complete portable candidate source frontier")
    for row in manifest["files"]:
        path = Path(row["path"])
        require(not path.is_absolute() and ".." not in path.parts, "contained source member")
        content = read(SOURCE / path)
        require(len(content) == row["bytes"] and sha(content) == row["sha256"], "frozen source " + str(path))
    return {"sha256": sha(raw), "files": len(manifest["files"])}


def own_guard():
    raw = read(HERE / "EXECUTION_MANIFEST_V1.json")
    value = decode(raw)
    require(value["source_manifest_sha256"] == SOURCE_SHA, "same source in execution manifest")
    for name, record in value["files"].items():
        raw_file = read(HERE / name)
        require(len(raw_file) == record["bytes"] and sha(raw_file) == record["sha256"],
                "exact qualification input/runner " + name)
    return sha(raw)


def output_size():
    total = 0
    for folder, dirs, names in os.walk(OUTPUT, followlinks=False):
        for name in dirs + names:
            p = Path(folder) / name
            require(not p.is_symlink(), "no output symlink")
        for name in names:
            s = (Path(folder) / name).lstat()
            require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, "independent retained metadata")
            total += s.st_size
    require(total <= 4 * 1048576, "four-MiB metadata-only output cap")
    return total


def original_guards(config):
    # The binary is a metadata identity from the actual root/build receipt.
    # This qualification does not load or execute the retained ELF.
    for role in ("a2_qualification", "a2_parent_qualification",
                 "a2_capacity_admission", "a2_source_manifest"):
        pinned(config[role])


def repin_embedded(receipt, path, transformed):
    record = receipt["main_originals"][path]
    original = decode(record["raw_utf8"])
    transformed(original)
    raw = (json.dumps(original, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    new_pin = pin(path, raw)
    record["raw_utf8"], record["original_pin"] = raw.decode(), new_pin
    indices = [i for i, p in enumerate(receipt["all_checked_original_pins"]) if p["path"] == path]
    require(len(indices) == 1, "exact one corresponding original pin")
    receipt["all_checked_original_pins"][indices[0]] = new_pin


def case_config(name, folder, original_config):
    config = copy.deepcopy(original_config)
    metadata = {"classification": "METADATA_MUTATION_ONLY_NOT_FORMAL_AUTHORITY", "case": name,
                "original_capacity_receipt": original_config["a2_capacity_admission"],
                "original_parent_qualification": original_config["a2_parent_qualification"]}
    if name == "parent_local_wrong_bytes":
        raw = bytearray(pinned(original_config["a2_parent_qualification"]))
        raw[0] ^= 1
        target = folder / "MUTATED_PARENT.json"
        actual = write(target, bytes(raw))
        config["a2_parent_qualification"] = {**original_config["a2_parent_qualification"], "path": str(target)}
        metadata["actual_mutant_pin"] = actual
        metadata["claimed_original_identity_retained"] = config["a2_parent_qualification"]
    elif name == "parent_local_wrong_identity":
        config["a2_parent_qualification"]["bytes"] += 1
    elif name.startswith("outer_"):
        receipt = decode(pinned(original_config["a2_capacity_admission"]))
        e = "/home/alex/work/cell-fcf2-learn-a2-capacity-b2-validation-20261223-v1"
        if name == "outer_h_nonzero":
            path = e + "/root-external-admission-v1/H_TERMINAL_ORIGINAL.json"
            repin_embedded(receipt, path, lambda v: v.__setitem__("exit_code", 1))
        elif name == "outer_observed_fail":
            path = e + "/CAPACITY_OBSERVED_INTERVAL_B2.json"
            repin_embedded(receipt, path, lambda v: v.__setitem__("status", "FAIL"))
        elif name == "outer_observed_deadline_equal":
            path = e + "/CAPACITY_OBSERVED_INTERVAL_B2.json"
            elapsed = receipt["original_deadline_ns"] - receipt["original_started_ns"]
            def late(value):
                value["actual_monotonic_end_ns"] = receipt["original_deadline_ns"]
                value["observed_elapsed_ns"] = elapsed
            repin_embedded(receipt, path, late)
            receipt["observed_elapsed_ns"] = elapsed
        elif name == "outer_request_nonce_mismatch":
            path = "/home/alex/.local/state/hepta-runtime-mac-worker/jobs/1a2a6328db9-d253-17ed4/request.json"
            repin_embedded(receipt, path, lambda v: v.__setitem__("launch_nonce", "0" * 32))
        else:
            raise ValueError("undeclared metadata mutation")
        config["a2_capacity_admission"] = save(folder / "MUTATED_ADMISSION.json", receipt)
        metadata["repinned_embedded_original_path"] = path
        metadata["all_checked_pin_and_outer_FilePin_recomputed"] = True
    return config, metadata


def main():
    start = time.monotonic_ns()
    deadline = start + 45_000_000_000
    parser = argparse.ArgumentParser()
    parser.add_argument("--go-sha256", required=True)
    args = parser.parse_args()
    require(__debug__ and sys.flags.optimize == 0, "qualification may not run with -O")
    execution_sha = own_guard()
    source_before = source_guard()
    inp_raw = read(HERE / "INPUTS_V1.json")
    inputs = decode(inp_raw)
    config = inputs["original_config"]
    original_guards(config)
    go_raw = read(HERE / "ROOT_EXECUTION_GO_V1.json")
    go = decode(go_raw)
    require(sha(go_raw) == args.go_sha256 and go["status"] == "GO"
            and go["stage"] == "portable_capacity_metadata"
            and go["source_manifest_sha256"] == SOURCE_SHA
            and go["execution_manifest_sha256"] == execution_sha
            and go["inputs_sha256"] == sha(inp_raw)
            and go["case_names"] == [x[0] for x in ROSTER]
            and go["metadata_calls"] == 7 and go["automatic_retries"] == 0
            and go["formal_study_authorized"] is False,
            "exact independent root metadata-only GO")
    row = next(x for x in Path("/proc/self/cgroup").read_text().splitlines() if x.startswith("0::"))
    cg = Path("/sys/fs/cgroup") / row[3:].lstrip("/")
    memory = (cg / "memory.max").read_text().strip()
    quota, period = (cg / "cpu.max").read_text().split()
    require(memory != "max" and 0 < int(memory) <= 268435456
            and quota != "max" and 0 < int(quota) <= int(period), "actual bounded one-CPU runtime")
    require(time.monotonic_ns() < deadline, "original budget includes all admission")
    OUTPUT.mkdir()
    save(OUTPUT / "RUN_BEGIN.json", {"input": pin(HERE / "INPUTS_V1.json", inp_raw),
        "root_go": pin(HERE / "ROOT_EXECUTION_GO_V1.json", go_raw), "source_before": source_before,
        "original_started_ns": start, "original_deadline_ns": deadline,
        "actual_cgroup": str(cg), "actual_memory_max": memory, "actual_cpu_max": [quota, period],
        "roster": [x[0] for x in ROSTER], "ELF_or_payload_reads": 0, "models": 0})
    sys.path.insert(0, str(SOURCE / "source"))
    from storage_contract import qualified_a2
    cases, active, error = [], None, None
    try:
        for ordinal, (name, expected_error) in enumerate(ROSTER, 1):
            require(time.monotonic_ns() < deadline, "original metadata deadline before admission")
            folder = OUTPUT / ("%02d-" % ordinal + name)
            folder.mkdir()
            actual, mutation = case_config(name, folder, config)
            case_input = save(folder / "INPUT.json", {"config": actual, "mutation": mutation,
                "expected": "RETURN" if expected_error is None else "ValueError",
                "expected_error_contains": expected_error})
            active = {"ordinal": ordinal, "case": name, "input": case_input}
            save(folder / "BEGIN.json", {**active, "function": "storage_contract.qualified_a2",
                "attempt": 1, "original_deadline_ns": deadline, "models": 0})
            try:
                returned = qualified_a2(actual)
            except ValueError as caught:
                outcome = {"state": "RAISED", "type": type(caught).__name__,
                           "message": str(caught), "traceback": traceback.format_exc()}
                outcome_pin = save(folder / "OUTCOME.json", outcome)
                require(expected_error is not None and expected_error in str(caught),
                        "exact target semantic rejection, not a checksum failure at another layer")
            else:
                outcome_pin = save(folder / "OUTCOME.json", {"state": "RETURNED", "value": returned})
                require(expected_error is None and returned == decode(pinned(config["a2_qualification"])),
                        "actual unchanged complete wrapper returned")
            cases.append({**active, "outcome": outcome_pin, "expected_matched": True})
            active = None
            original_guards(config)
            output_size()
        require(len(cases) == 7, "the whole fixed finite roster")
        own_guard()
        source_after = source_guard()
        require(source_before == source_after, "all original frozen source bytes remain")
        require(time.monotonic_ns() < deadline, "original deadline includes final verification")
    except BaseException:
        error = traceback.format_exc()
    result = {"schema": "hepta.research.har.a4-portable-metadata-result.b2.v2",
        "status": "PASS" if error is None else "FAIL", "cases": cases, "active_or_unverified": active,
        "error": error, "actual_calls_begun": len(cases) + (active is not None),
        "original_started_ns": start, "original_deadline_ns": deadline,
        "actual_checked_end_ns": time.monotonic_ns(), "source_manifest_sha256": SOURCE_SHA,
        "execution_manifest_sha256": execution_sha, "one_positive_six_rejections_if_pass": error is None,
        "new_Reader_native_models": 0, "official_payload_reads": 0, "old_qualification_reruns": 0,
        "original_actual_capacity_count_is_not_counted_again": True}
    result_pin = save(OUTPUT / "RESULT.json", result)
    total = output_size()
    after = time.monotonic_ns()
    passed = error is None and after < deadline
    terminal = {"schema": "hepta.research.har.a4-portable-metadata-terminal.b2.v2",
        "status": "PASS" if passed else "FAIL", "result": result_pin,
        "original_started_ns": start, "original_deadline_ns": deadline, "observed_end_ns": after,
        "observed_elapsed_ns": after - start, "logical_bytes_before_terminal": total,
        "terminal_self_write_included": False, "bootstrap_before_main_included": False,
        "historical_total_active_ns": None, "no_scientific_calls": True}
    terminal_pin = save(OUTPUT / "TERMINAL.json", terminal)
    print(json.dumps({"result": result_pin, "terminal": terminal_pin, "status": terminal["status"]}), flush=True)
    require(passed, "failed or late metadata qualification; preserve originals and stop")


if __name__ == "__main__":
    main()
