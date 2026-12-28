"""Pinned, finite metadata qualification helpers; no science or process dispatch."""
import argparse
import hashlib
import json
import os
import pathlib
import stat
import sys
import time
import traceback

ROOT = pathlib.Path(__file__).absolute().parent.parent
LIMIT_NS = 120 * 10**9
MAX_OUTPUT = 8 * 1048576
ROSTER = ("complete", "failed", "missing_cost", "retained_uncommitted")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "duplicate JSON key")
        value[key] = item
    return value


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def encoded(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n").encode()


def checked(path):
    path = pathlib.Path(path)
    require(path.is_absolute() and ".." not in path.parts, "absolute source/evidence path")
    require(all(not part.is_symlink() for part in (path, *path.parents)), "no path alias")
    return path


def read_pin(selected, cap=65536):
    require(type(selected) is dict and set(selected) == {"path", "bytes", "sha256"}, "FilePin")
    require(type(selected["bytes"]) is int and 0 <= selected["bytes"] <= cap, "bounded original")
    with checked(selected["path"]).open("rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "independent regular file")
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    stamp = lambda value: (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    require(stamp(before) == stamp(after) and len(raw) == before.st_size == selected["bytes"]
            and hashlib.sha256(raw).hexdigest() == selected["sha256"], "exact unchanged bytes")
    return raw


def argument(path, digest):
    selected = {"path": str(checked(path)), "bytes": pathlib.Path(path).stat().st_size, "sha256": digest}
    return decode(read_pin(selected)), selected


def write(path, value, cap=65536):
    raw = encoded(value)
    require(len(raw) <= cap, "bounded new metadata")
    with checked(path).open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return {"path": str(path), "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def source_guard(manifest):
    require(manifest["schema"] == "hepta.cost-prefix.live-source.v1", "metadata source manifest")
    seen, pins = set(), []
    for entry in manifest["files"]:
        path = pathlib.PurePosixPath(entry["path"])
        require(not path.is_absolute() and ".." not in path.parts and str(path) not in seen,
                "unique relative source")
        seen.add(str(path))
        pin = {"path": str(ROOT / path), "bytes": entry["bytes"], "sha256": entry["sha256"]}
        read_pin(pin)
        pins.append(pin)
    require(len(seen) == manifest["source_file_count"], "whole source closure")
    for name, module in tuple(sys.modules.items()):
        filename = getattr(module, "__file__", None)
        if filename and pathlib.Path(filename).absolute().is_relative_to(ROOT):
            require(str(pathlib.Path(filename).absolute().relative_to(ROOT)) in seen,
                    "every imported local module is frozen")
    return pins


def process_identity():
    raw = pathlib.Path("/proc/self/stat").read_text()
    return {"pid": os.getpid(), "start_ticks": int(raw.rpartition(")")[2].split()[19]),
            "boot_id": pathlib.Path("/proc/sys/kernel/random/boot_id").read_text().strip()}


def boot(operation):
    parser = argparse.ArgumentParser()
    for name in ("manifest", "manifest-sha256", "runtime-contract", "runtime-contract-sha256",
                 "go", "go-sha256", "output"):
        parser.add_argument("--" + name, required=True)
    if operation == "COLD_COST_METADATA_ONLY":
        parser.add_argument("--hot-result", required=True)
        parser.add_argument("--hot-result-sha256", required=True)
    args = parser.parse_args()
    require(sys.flags.isolated == 1 and sys.flags.no_site == 1 and sys.dont_write_bytecode
            and sys.pycache_prefix == "/dev/null", "actual -I -S -B -X pycache_prefix=/dev/null")
    manifest, manifest_pin = argument(args.manifest, args.manifest_sha256)
    go, go_pin = argument(args.go, args.go_sha256)
    _, contract_pin = argument(args.runtime_contract, args.runtime_contract_sha256)
    require(go["schema"] == "hepta.cost-prefix.live-go.v1" and go["decision"] == "GO_ONCE"
            and go["operation"] == operation and go["source_manifest"] == manifest_pin
            and go["runtime_contract"] == contract_pin and go["output_directory"] == args.output
            and go["native_reader_model_calls"] == 0 and go["formal_payload_reads"] == 0
            and go["automatic_retries"] == 0 and go["internal_limit_ns"] == LIMIT_NS
            and go["case_roster"] == list(ROSTER), "exact fresh metadata-only root GO")
    interpreter = go["interpreter"]
    read_pin(interpreter, 128 * 1048576)
    require(os.path.samefile(sys.executable, interpreter["path"]), "bound actual interpreter")
    source_guard(manifest)
    output = checked(args.output)
    require(not output.exists() and output.parent.is_dir(), "create-only output directory")
    output.mkdir(mode=0o700)
    sys.path.insert(0, str(ROOT / "source"))
    import runtime_owner
    import runtime_measure
    write(output / "BOOT_INTENT.json", {"root_go": go_pin, "source_manifest": manifest_pin,
          "runtime_contract": contract_pin, "status": "OWNER_ADMISSION_PENDING",
          "startup_cpu_or_physical_IO_bytes": None, "external_runtime_receipt_required": True})
    try:
        runtime_owner.configure(contract_pin)
        begin = runtime_measure.snapshot(output, exclusive=True)
        write(output / "BEGIN.json", {"root_go": go_pin, "source_manifest": manifest_pin,
              "runtime_contract": contract_pin, "actual_before": begin, "process": process_identity(),
              "native_reader_model_calls": 0, "formal_payload_reads": 0, "automatic_retries": 0})
    except BaseException:
        write(output / "BOOT_FAILURE.json", {"error": traceback.format_exc(),
              "runtime_qualification_established": False, "unobserved_cost_is_not_zero": True,
              "external_runtime_receipt_required": True, "automatic_retries": 0})
        raise
    return args, output, manifest, manifest_pin, go_pin, begin


def time_gate(begin):
    require(time.monotonic_ns() - begin["clock"]["monotonic_ns"] < LIMIT_NS, "finite metadata deadline")
