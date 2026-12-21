"""Prospective normal functional checks of the actual F36 binaries; never a training run."""
import argparse
import ctypes
import hashlib
import json
import math
from pathlib import Path
import subprocess

FIXTURES = [{"file":"r19_normal.model","bytes":6610,"sha256":"4a48b2fa731949c94c3653a6c7fb34d95829ca584589073f76130c01e2d69aec"},{"file":"r19_valid.tape","bytes":62,"sha256":"3ceaa7f1891e60ef3b0919c079869379d5345b0106c65b240fcdf22a69063bd4"},{"file":"r19_blank_prefix.tape","bytes":40,"sha256":"7477f5ea40ebae62a60b82be88e8b7d592b391c69cfa1ac558b4c30efe7d7907"},{"file":"r19_empty.tape","bytes":0,"sha256":"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"},{"file":"r13_stationary.model","bytes":88,"sha256":"ca9889a9feee696f32be269c9679b834ad9ef176501e5f4343bed301b594c93d"},{"file":"r13_advance.script","bytes":13,"sha256":"0d3bfc99f3dd3911f41faed7300066b7c05c9fc4ae139e0d0935f00e407a5f3e"}]
R13_SOURCES = {"original":"28c61eda4094fe95ab1d9d367395fed1e9f16d78595213bd7a58079035f8bd02","patched":"d1b47ad48e4db55e8ef11268aaa0c8c0caea3d0f6364444ae624529279bf81b9"}
checks = 0

def require(value, message):
    global checks
    checks += 1
    if not value:
        raise AssertionError(message)

def write_new(path, data):
    with path.open("xb") as stream:
        stream.write(data)

def record(path, value):
    write_new(path, (json.dumps(value, indent=2, sort_keys=True) + "\n").encode())

def run(work, name, command, expected):
    try:
        result = subprocess.run(command, capture_output=True, timeout=10, check=False)
    except subprocess.TimeoutExpired as error:
        write_new(work / (name + ".stdout"), error.stdout or b"")
        write_new(work / (name + ".stderr"), error.stderr or b"")
        record(work / (name + ".receipt.json"), {"command": command, "timeout_seconds": 10, "timed_out": True})
        raise
    write_new(work / (name + ".stdout"), result.stdout)
    write_new(work / (name + ".stderr"), result.stderr)
    record(work / (name + ".receipt.json"), {"command": command, "returncode": result.returncode, "timed_out": False})
    require(result.returncode == expected, name + " exit")
    return result

def finite_close(values, expected, tolerance):
    require(len(values) == len(expected), "numeric shape")
    require(all(math.isfinite(x) and abs(x-y) <= tolerance for x, y in zip(values, expected)), "normal finite result")

def check_c_abi(path):
    library = ctypes.CDLL(str(path))
    u64 = ctypes.c_uint64
    size = ctypes.c_size_t
    double_p = ctypes.POINTER(ctypes.c_double)
    library.hcsn_model_create.argtypes = [size, double_p, u64, ctypes.POINTER(u64)]
    library.hcsn_model_create.restype = ctypes.c_int32
    library.hcsn_model_release.argtypes = [u64]
    library.hcsn_model_release.restype = ctypes.c_int32
    library.hcsn_propagate_batch.argtypes = [u64, u64, ctypes.c_double, ctypes.c_uint32, size, double_p, double_p]
    library.hcsn_propagate_batch.restype = ctypes.c_int32
    library.hcsn_observe_batch.argtypes = [u64, u64, size, double_p, double_p, size, double_p]
    library.hcsn_observe_batch.restype = ctypes.c_int32
    generator = (ctypes.c_double * 4)(-1.0, 1.0, 1.0, -1.0)
    prior = (ctypes.c_double * 2)(0.5, 0.5)
    likelihood = (ctypes.c_double * 2)(1.0, 3.0)
    zero_likelihood = (ctypes.c_double * 2)(0.0, 0.0)
    unnormalized = (ctypes.c_double * 2)(0.25, 0.25)
    handle = u64()
    require(library.hcsn_model_create(2, generator, 7, ctypes.byref(handle)) == 0, "normal model create")
    results = []
    released = None
    try:
        for mode in (0, 1):
            output = (ctypes.c_double * 2)(-7.0, -7.0)
            require(library.hcsn_propagate_batch(handle, 7, 0.125, mode, 1, prior, output) == 0, "normal propagate")
            values = list(output)
            finite_close(values, [0.5, 0.5], 1e-12)
            results.append([x.hex() for x in values])
        output = (ctypes.c_double * 2)(-7.0, -7.0)
        require(library.hcsn_observe_batch(handle, 7, 1, prior, likelihood, 1, output) == 0, "normal Bayes")
        finite_close(list(output), [0.25, 0.75], 1e-15)
        results.append([x.hex() for x in output])
        output = (ctypes.c_double * 2)(-7.0, -7.0)
        require(library.hcsn_observe_batch(handle, 7, 1, prior, zero_likelihood, 1, output) == 4, "zero evidence remains Normalization")
        require(list(output) == [-7.0, -7.0], "refusal keeps caller buffer")
        require(library.hcsn_propagate_batch(handle, 7, 0.125, 0, 1, unnormalized, output) == 4, "unnormalized prior remains Normalization")
        require(list(output) == [-7.0, -7.0], "normalization refusal keeps caller buffer")
    finally:
        released = library.hcsn_model_release(handle)
    require(released == 0, "normal release")
    return results

def check_events(binary, fixtures, work, label):
    first = work / (label + ".first.checkpoint")
    second = work / (label + ".second.checkpoint")
    created = run(work, label + ".init", [str(binary), "init", str(fixtures / "r13_stationary.model"), str(fixtures / "r13_advance.script"), str(first), "17"], 0)
    resumed = run(work, label + ".resume", [str(binary), "resume", str(first), str(fixtures / "r13_advance.script"), str(second), "7"], 0)
    records = [json.loads(created.stdout), json.loads(resumed.stdout)]
    for index, value in enumerate(records):
        require(value["source_identity"] == R13_SOURCES[label], "actual source-bound checkpoint identity")
        require(value["time"] == (index + 1) * 0.25, "normal elapsed time")
        require(value["current"] == 0 and value["model_version"] == 7, "normal stationary state")
        require(value["jumps"] == [] and value["counts"] == [0, 0, 0, 0, 0], "stationary no-event trajectory")
        require(value["migrations"] == [], "no implicit migration")
    require(first.exists() and second.exists(), "new checkpoints persisted")
    return [{k: v for k, v in value.items() if k not in ("pid", "source_identity", "checkpoint_sha256")} for value in records]

def check_forward(original, patched, fixtures, work):
    outputs = {}
    for label, binary in (("original", original), ("patched", patched)):
        out = work / (label + ".valid.tsv")
        run(work, label + ".forward_valid", [str(binary), str(fixtures / "r19_normal.model"), str(fixtures / "r19_valid.tape"), str(out)], 0)
        payload = out.read_bytes()
        rows = payload.decode().splitlines()
        require(len(rows) == 2, "two ordinary QUERY outputs")
        for index, row in enumerate(rows):
            fields = row.split("\t")
            require(len(fields) == 205, "complete real forward diagnostic width")
            require(fields[0] == str(index) and fields[1] == "0", "ordinary action and answer")
            require(all(math.isfinite(float(x)) for x in fields[2:]), "finite numerical forward output")
            for key in range(4):
                require(abs(sum(map(float, fields[2+40*key:42+40*key])) - 1.0) < 1e-11, "belief mass")
            require(list(map(float, fields[162:166])) == [3.0, 2.0, 1.0, 0.0], "literal constant head")
        outputs[label] = payload
        empty_out = work / (label + ".empty.tsv")
        run(work, label + ".forward_empty", [str(binary), str(fixtures / "r19_normal.model"), str(fixtures / "r19_empty.tape"), str(empty_out)], 0)
        require(empty_out.read_bytes() == b"", "empty-file behavior unchanged")
    require(outputs["original"] == outputs["patched"], "valid old/new forward exact bytes")
    blank_out = work / "patched.blank.tsv"
    blank = run(work, "patched.forward_blank", [str(patched), str(fixtures / "r19_normal.model"), str(fixtures / "r19_blank_prefix.tape"), str(blank_out)], 2)
    require(b"empty tape record" in blank.stderr and b"panicked" not in blank.stderr, "ordinary empty record is controlled Result error")
    require(blank_out.read_bytes() == outputs["patched"].splitlines(keepends=True)[0], "completed normal prefix retained")
    existing = work / "patched.existing.tsv"
    marker = b"existing normal output must remain\n"
    write_new(existing, marker)
    run(work, "patched.forward_existing", [str(patched), str(fixtures / "r19_normal.model"), str(fixtures / "r19_valid.tape"), str(existing)], 2)
    require(existing.read_bytes() == marker, "create_new contract retained")

def main():
    parser = argparse.ArgumentParser()
    for name in ("original-r13-library", "patched-r13-library", "original-r13-events", "patched-r13-events", "original-r19-forward", "patched-r19-forward", "fixtures", "work"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    fixtures = args.fixtures.resolve(strict=True)
    work = args.work.absolute()
    work.mkdir(exist_ok=False)
    identities = {}
    try:
        for item in FIXTURES:
            data = (fixtures / item["file"]).read_bytes()
            require(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"], "frozen fixture " + item["file"])
        for name in ("original_r13_library", "patched_r13_library", "original_r13_events", "patched_r13_events", "original_r19_forward", "patched_r19_forward"):
            binary = getattr(args, name).resolve(strict=True)
            setattr(args, name, binary)
            identities[name] = {"path": str(binary), "bytes": binary.stat().st_size, "sha256": hashlib.sha256(binary.read_bytes()).hexdigest()}
        old = check_c_abi(args.original_r13_library)
        new = check_c_abi(args.patched_r13_library)
        require(old == new, "normal C ABI old/new exact binary64 values")
        before = check_events(args.original_r13_events, fixtures, work, "original")
        after = check_events(args.patched_r13_events, fixtures, work, "patched")
        require(before == after, "normal event and same-source cold restore parity")
        check_forward(args.original_r19_forward, args.patched_r19_forward, fixtures, work)
        result = {"schema": "hepta-f36-normal-native-functional-result-v1", "passed": True, "checks": checks, "binaries": identities, "training_run": False, "original_blank_reproduction": False, "aggregate_overflow_inputs": False, "whole_repository_gate": False}
        record(work / "RESULT.json", result)
        print(json.dumps(result, sort_keys=True))
    except Exception as error:
        record(work / "FAILURE.json", {"schema": "hepta-f36-normal-native-functional-failure-v1", "checks_completed": checks, "error_type": type(error).__name__, "error": str(error), "binaries": identities})
        raise

if __name__ == "__main__":
    main()
