"""Independent retained-byte check; never imports ctypes or opens an ELF."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from direct_cases import native_cases, host_cases
from direct_reference import evaluate
from direct_wire import encode

def require(value, label):
    if not value:
        raise RuntimeError(label)


def read(path):
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= 1048576,
            "bounded original regular file")
    data = path.read_bytes()
    after = path.lstat()
    require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns)
            == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
            "original changed while reading")
    return data


def js(path):
    return json.loads(read(path))


def inventory(root):
    records, total = {}, 0
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            require(stat.S_ISDIR((Path(directory) / name).lstat().st_mode), "directory symlink/special")
        for name in files:
            path = Path(directory) / name
            size = path.lstat().st_size
            total += size
            require(total <= 8 * 1024 * 1024 and len(records) < 400, "retained qualification bound")
            data = read(path)
            records[str(path.relative_to(root))] = {"bytes": len(data),
                                                   "sha256": hashlib.sha256(data).hexdigest()}
    return records


def check(root, expected_library_sha256):
    require(stat.S_ISDIR(root.lstat().st_mode), "regular original root directory")
    require({x.name for x in root.iterdir()} == {"native", "host", "QUALIFICATION_RESULT.json"},
            "exact original qualification root")
    before_inventory = inventory(root)
    result = js(root / "QUALIFICATION_RESULT.json")
    require(result["status"] == "PASS" and result["library"]["sha256"] == expected_library_sha256,
            "result/library admission")
    require(not (root / "QUALIFICATION_FAILURE.json").exists(), "failure remains")
    rows = native_cases()
    require({x.name for x in (root / "native").iterdir()} == {r["case_id"] for r in rows},
            "exact native case directory set")
    expected_names = {"input.before.bin", "output.before.bin", "workspace.before.bin",
                      "input.frame.bin", "BEGIN.json", "input.after.bin", "output.after.bin",
                      "workspace.after.bin", "RETURN.json", "OUTCOME.json"}
    success, refusals, wall_sum, cpu_sum = 0, 0, 0, 0
    previous_return = result["inner_started_monotonic_ns"]
    completed = []
    for index, row in enumerate(rows, 1):
        directory = root / "native" / row["case_id"]
        require({x.name for x in directory.iterdir()} == expected_names, "exact native originals")
        raw = read(directory / "input.frame.bin")
        require(raw == row["raw"], "actual input vs fixed roster")
        pre = [read(directory / (n + ".before.bin")) for n in ("input", "output", "workspace")]
        post = [read(directory / (n + ".after.bin")) for n in ("input", "output", "workspace")]
        expected_pre = [bytes([0xd3]) * 16 + raw + bytes([0xd3]) * 16,
                        bytes([0xa5]) * (row["output_capacity"] + 32),
                        bytes([0xc7]) * (row["workspace_length"] + 32)]
        require(pre == expected_pre, "actual admitted guarded buffers")
        status, prefix = evaluate(raw, output_capacity=row["output_capacity"],
                                  workspace_length=row["workspace_length"])
        output = bytearray(pre[1])
        if prefix is not None:
            output[16:144] = prefix
        require(post == [pre[0], bytes(output), pre[2]], "complete actual output/redzones")
        begin, returned, outcome = (js(directory / name) for name in ("BEGIN.json", "RETURN.json", "OUTCOME.json"))
        require(begin["case_id"] == row["case_id"] and begin["index"] == index
                and begin["input_bytes"] == len(raw) and begin["input_sha256"] == hashlib.sha256(raw).hexdigest()
                and begin["output_capacity"] == row["output_capacity"]
                and begin["workspace_length"] == row["workspace_length"]
                and begin["library"] == result["library"] and begin["dispatch_interval_if_no_return"] == [0, 1],
                "original dispatch binding")
        require(all(returned.get(k) == v for k, v in begin.items()), "return vs original begin")
        require(returned["return_confirmed"] is True and returned["native_calls"] == 1
                and returned["status_u32"] == status == row["expected_status"]
                and returned["library_after"] == begin["library"] and returned["identity_error"] is None
                and all(returned["guards"].values()), "actual return")
        require(returned["after_sha256"] == [hashlib.sha256(x).hexdigest() for x in post], "raw buffer pins")
        start, end = returned["call_started_monotonic_ns"], returned["call_returned_monotonic_ns"]
        require(previous_return <= begin["monotonic_ns_before_dispatch"] <= start <= end, "original clock order")
        require(end - start == returned["wall_ns_around_f0"] and returned["process_cpu_ns_around_f0"] >= 0,
                "native cost interval")
        previous_return = end
        wall_sum += end - start
        cpu_sum += returned["process_cpu_ns_around_f0"]
        require(outcome["status"] == "PASS" and outcome["status_u32"] == status
                and outcome["actual_output_sha256"] == hashlib.sha256(post[1]).hexdigest()
                and outcome["expected_output_sha256"] == hashlib.sha256(output).hexdigest(), "outcome")
        success += status == 128
        refusals += status != 128
        completed.append({"case_id": row["case_id"], "status_u32": status, "native_calls": 1,
                          "kind": "success" if status == 128 else "native_refusal"})
    require({x.name for x in (root / "host").iterdir()} == {n for n, _ in host_cases()}, "exact host case set")
    for name, arguments in host_cases():
        directory = root / "host" / name
        require({x.name for x in directory.iterdir()} == {"INPUT.json", "OUTCOME.json"}, "host originals")
        original, outcome = js(directory / "INPUT.json"), js(directory / "OUTCOME.json")
        if arguments is None:
            bad = bytearray(encode(0, hashlib.sha256(b"host-binding-original").digest()))
            bad[16] ^= 4
            require(original["raw_hex"] == bytes(bad).hex(), "binding-negative original")
            message = "full frame binding differs"
        else:
            require(original["pointer_ranges"] == list(arguments), "pointer-negative original")
            message = ("pointer range endpoint overflow" if "overflow" in name else
                       "invalid pointer representation" if name == "negative-address" else
                       "overlapping nonempty buffers")
        require(original["case_id"] == name and original["expected_exception"] == "ValueError"
                and original["expected_message"] == message, "host expectation")
        require(outcome["status"] == "EXPECTED_REJECTION" and outcome["exception"] == "ValueError"
                and outcome["message"] == message and outcome["native_begin_before_after"] == [33, 33]
                and outcome["native_return_before_after"] == [33, 33], "actual host refusal without dispatch")
    require(success == 10 and refusals == 23 and len(rows) == 33, "native counts")
    require(result["completed"] == completed and result["native_begin"] == 33
            and result["native_confirmed_return"] == 33 and result["native_unknown_intervals"] == 0
            and result["native_success"] == success and result["native_refusal"] == refusals
            and result["host_refusal"] == 6, "reported counts")
    require(previous_return - result["inner_started_monotonic_ns"] <= result["whole_inner_wall_ns_before_result"]
            and wall_sum <= result["whole_inner_wall_ns_before_result"]
            and cpu_sum <= result["whole_inner_process_cpu_ns_before_result"], "inner cost contains f0 prefix")
    require(inventory(root) == before_inventory, "all retained originals unchanged")
    return {"schema": "hepta.mem.direct-quarter.retained-check.v1", "status": "PASS",
            "native": 33, "host_refusal": 6, "native_success": 10, "native_refusal": 23,
            "native_unknown_intervals": 0, "original_files": before_inventory,
            "scope": "artifact-only check; external process terminal still required"}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--science", type=Path, required=True)
    parser.add_argument("--library-sha256", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = check(args.science, args.library_sha256)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
        stream.flush()
        os.fsync(stream.fileno())
