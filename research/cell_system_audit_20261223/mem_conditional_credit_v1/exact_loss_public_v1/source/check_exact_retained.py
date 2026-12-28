"""Independent retained-byte checker. It never imports ctypes or opens a library."""
import argparse
import hashlib
import json
from pathlib import Path
import stat
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exact_cases import native_cases
from exact_reference import evaluate
from exact_native import save_json


def require(value, label):
    if not value:
        raise ValueError(label)


def read(path, maximum=65536, exact=None):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular original")
    require(0 <= before.st_size <= maximum, "bounded original")
    data = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "original changed while reading")
    require(exact is None or len(data) == exact, "exact buffer size")
    return data


def metadata(path):
    return json.loads(read(path))


def check(science, library_sha256, output):
    rows = native_cases()
    expected_names = {row["case_id"] for row in rows}
    actual_names = set()
    for path in (science / "native").iterdir():
        require(stat.S_ISDIR(path.lstat().st_mode), "native directory kind")
        actual_names.add(path.name)
        require(len(actual_names) <= 14, "bounded native directories")
    require(actual_names == expected_names, "exact fixed native directories")
    result = metadata(science / "QUALIFICATION_RESULT.json")
    start = result["started_monotonic_ns"]
    deadline = result["original_deadline_monotonic_ns"]
    observed = result["observed_monotonic_ns"]
    require(all(type(value) is int for value in (start, deadline, observed))
            and 0 <= start <= observed < deadline, "original qualification interval")
    previous_return = start
    results = []
    identity = None
    for index, row in enumerate(rows, 1):
        case = science / "native" / row["case_id"]
        names = {path.name for path in case.iterdir()}
        require(names == {"input.frame.bin", "BEGIN.json", "RETURN.json", "OUTCOME.json",
                          "input.before.bin", "input.after.bin", "output.before.bin",
                          "output.after.bin", "workspace.before.bin", "workspace.after.bin"},
                "exact complete case originals")
        frame = read(case / "input.frame.bin", exact=192)
        require(frame == row["raw"], "case frame equals frozen fixture")
        before = [read(case / (name + ".before.bin"), exact=size)
                  for name, size in (("input", 224), ("output", 224), ("workspace", 32))]
        after = [read(case / (name + ".after.bin"), exact=size)
                 for name, size in (("input", 224), ("output", 224), ("workspace", 32))]
        begin = metadata(case / "BEGIN.json")
        returned = metadata(case / "RETURN.json")
        outcome = metadata(case / "OUTCOME.json")
        require(begin["case_id"] == row["case_id"] and begin["index"] == index
                and begin["input_bytes"] == 192 and begin["output_capacity"] == 192
                and begin["workspace_length"] == 0
                and begin["input_sha256"] == hashlib.sha256(frame).hexdigest()
                and begin["dispatch_interval_if_no_return"] == [0, 1]
                and begin["original_child_deadline_monotonic_ns"] == deadline, "BEGIN identity")
        require(begin["library"]["sha256"] == library_sha256, "selected library")
        if identity is None:
            identity = begin["library"]
        require(identity == begin["library"], "one original loaded library")
        require(all(returned.get(key) == value for key, value in begin.items()), "RETURN/BEGIN")
        require(returned["return_confirmed"] is True and returned["native_calls"] == 1
                and returned["library_after"] == identity and returned["identity_error"] is None,
                "original confirmed return")
        stamps = [begin["monotonic_ns_before_dispatch"], returned["call_started_monotonic_ns"],
                  returned["call_returned_monotonic_ns"]]
        require(all(type(value) is int for value in stamps)
                and previous_return <= stamps[0] <= stamps[1] <= stamps[2] <= observed < deadline
                and returned["wall_ns_around_f0"] == stamps[2] - stamps[1]
                and type(returned["process_cpu_ns_around_f0"]) is int
                and returned["process_cpu_ns_around_f0"] >= 0, "original call timing")
        previous_return = stamps[2]
        require(returned["after_sha256"] == [hashlib.sha256(x).hexdigest() for x in after],
                "actual six-buffer custody")
        require(before[0] == b"\xd3" * 16 + frame + b"\xd3" * 16
                and before[1] == b"\xa5" * 224 and before[2] == b"\xc7" * 32,
                "literal before buffers")
        require(after[0] == before[0] and after[2] == before[2], "read/workspace unchanged")
        status, expected = evaluate(frame)
        require(status == row["expected_status"] == returned["status_u32"], "actual numerical status")
        wanted = bytearray(before[1])
        if expected is not None:
            wanted[16:208] = expected
        require(after[1] == bytes(wanted), "full result/rejection output")
        actual_delta = int.from_bytes(after[1][128:136], "little", signed=True) if status else None
        require(actual_delta == row["expected_delta"], "literal exact signed numerator")
        require(returned["guards"] == {
            "input": True, "workspace": True, "output_prefix_guard": True,
            "output_suffix_guard": True, "output_tail_or_rejection": True,
        }, "guard report matches original buffers")
        require(outcome["status"] == "PASS" and outcome["case_id"] == row["case_id"]
                and outcome["status_u32"] == status and outcome["native_calls"] == 1
                and outcome["return_record_native_calls"] == 1
                and outcome["expected_delta_numerator_q48"] == row["expected_delta"]
                and outcome["actual_delta_numerator_q48"] == actual_delta
                and outcome["output_sha256"] == hashlib.sha256(after[1]).hexdigest()
                and outcome["scope"] == "ABI_SYNTHETIC_NUMERICAL_DOMAIN_ONLY", "outcome binding")
        results.append({"case_id": row["case_id"], "status": status, "delta_q48": actual_delta})
    require(result["schema"] == "hepta.mem.exact-loss.qualification.v1"
            and result["status"] == "PASS" and result["native_begin"] == 14
            and result["native_confirmed_return"] == 14 and result["native_unknown_intervals"] == 0
            and result["native_success"] == 8 and result["native_refusal"] == 6
            and result["host_refusal_cases"] == 0 and result["library"] == identity
            and [row["case_id"] for row in result["completed"]] == [row["case_id"] for row in rows]
            and result["started_monotonic_ns"] <= result["observed_monotonic_ns"]
            < result["original_deadline_monotonic_ns"], "complete child summary")
    for row, recorded in zip(rows, result["completed"], strict=True):
        require(recorded == metadata(science / "native" / row["case_id"] / "OUTCOME.json"),
                "summary equals individual original")
    report = {"schema": "hepta.mem.exact-loss.retained-check.v1", "status": "PASS",
              "native": 14, "native_success": 8, "native_refusal": 6, "host_refusal_cases": 0,
              "native_unknown_intervals": 0, "new_native_calls": 0, "library_sha256": library_sha256,
              "cases": results}
    save_json(output, report)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--science", required=True, type=Path)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    check(args.science, args.library_sha256, args.output)
