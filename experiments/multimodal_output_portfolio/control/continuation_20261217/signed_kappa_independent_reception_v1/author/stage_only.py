"""ROOT-only metadata staging; never import or execute a data/scientific source."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import time
import traceback

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-phase1-signed-kappa-norm2d-receiver-v1")
INPUT_SHA = "515c48126bf529262b828804ec3102b7eb820c8c507777b5d2d6dcc649ff3c23"
INPUT_BYTES = 17203
FILE_CAP, READ_CAP = 8 << 20, 256 << 20
CHECKS, READ_BYTES = 0, 0
READS = {}
START_CPU, START_WALL = time.process_time(), time.monotonic()


def need(ok, why):
    global CHECKS
    CHECKS += 1
    if time.process_time() - START_CPU > 30 or time.monotonic() - START_WALL > 45:
        raise RuntimeError("fixed metadata-only stage budget")
    if not ok:
        raise ValueError(why)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def git(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw).hexdigest()


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                       allow_nan=False) + "\n").encode("ascii")


def pairs(items):
    out = {}
    for key, value in items:
        need(key not in out, "unique JSON keys")
        out[key] = value
    return out


def parse(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(path, pin=None, cap=FILE_CAP):
    global READ_BYTES
    path = Path(path)
    need(path.is_absolute() and path.resolve() == path, "canonical input path")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink()
         and 0 <= before.st_size <= cap <= FILE_CAP, "bounded ordinary metadata input")
    with path.open("rb") as handle:
        opened = os.fstat(handle.fileno())
        raw = handle.read(cap + 1)
        closed = os.fstat(handle.fileno())
    after = path.lstat()
    stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(stamp(before) == stamp(opened) == stamp(closed) == stamp(after)
         and len(raw) == before.st_size, "stable complete metadata read")
    READ_BYTES += len(raw)
    need(READ_BYTES <= READ_CAP, "fixed aggregate metadata read cap")
    item = {"path": str(path), "bytes": len(raw), "sha256": digest(raw)}
    need(READS.setdefault(str(path), item) == item, "one byte identity per path")
    if pin is not None:
        need(item["bytes"] == pin["bytes"] and item["sha256"] == pin["sha256"],
             "full exact input pin")
        if "git_blob" in pin:
            need(git(raw) == pin["git_blob"], "immutable Git byte identity")
    return raw


def write(path, raw):
    need(0 <= len(raw) <= 1 << 20, "bounded metadata output")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as handle:
        need(handle.write(raw) == len(raw), "complete exclusive write")
        handle.flush()
        os.fsync(handle.fileno())
    need(read(path, cap=len(raw)) == raw, "full byte readback after stage")
    return {"path": str(path), "bytes": len(raw), "sha256": digest(raw), "git_blob": git(raw)}


def pins(value):
    if isinstance(value, dict):
        if all(key in value for key in ("path", "bytes", "sha256")):
            yield value
        else:
            for item in value.values():
                yield from pins(item)
    elif isinstance(value, list):
        for item in value:
            yield from pins(item)


def relative(name):
    need(type(name) is str and name and not name.startswith("/")
         and all(x not in ("", ".", "..") for x in name.split("/")), "canonical relative name")
    return name


def stage(args):
    envelope_raw = read(args.envelope, cap=1 << 20)
    need(digest(envelope_raw) == args.envelope_sha256, "ROOT-bound complete transport envelope")
    envelope = parse(envelope_raw)
    need(envelope["schema"] == "signed-kappa-norm2d-receiver-metadata-envelope.v1"
         and envelope["task_root"] == str(ROOT)
         and envelope["input_sha256"] == INPUT_SHA, "fixed metadata envelope scope")
    payloads = envelope["payloads"]
    need(type(payloads) is dict and len(payloads) == 10 and "INPUT.json" in payloads,
         "exactly ten complete staged files")
    raw_input = payloads["INPUT.json"].encode("utf-8")
    need(len(raw_input) == INPUT_BYTES and digest(raw_input) == INPUT_SHA, "exact frozen receiver input")
    spec = parse(raw_input)
    need(spec["schema"] == "phase-I-signed-kappa-norm2d-three-endpoint-data-input.v1"
         and spec["task_root"] == str(ROOT) and spec["output_root"] == str(ROOT / "actual_one")
         and spec["execution_authority"] == "ROOT-only-reviewed-data-reception"
         and spec["original_science_reexecution_authorized"] is False, "no scientific replay authorized")
    expected = {"INPUT.json": {"path": str(ROOT / "INPUT.json"),
                               "bytes": INPUT_BYTES, "sha256": INPUT_SHA}}
    source_pins = [spec["receiver_source"]] + list(spec["data_modules"].values())
    need(len(source_pins) == 6 and sum(p["bytes"] for p in source_pins) == 256394,
         "six complete frozen data sources")
    for pin in source_pins + [spec["fixed_menu"], spec["work_budget"],
                              spec["producer"]["terminal_observation"]]:
        path = Path(pin["path"])
        need(path.is_absolute() and ROOT in path.parents, "staged dependency inside new task")
        name = relative(path.relative_to(ROOT).as_posix())
        need(name not in expected, "unique complete staged file")
        expected[name] = pin
    need(set(payloads) == set(expected)
         and sum(p["bytes"] for p in expected.values()) == 280751, "fixed stage byte menu")
    for name, text in payloads.items():
        need(type(text) is str, "UTF8 whole-file carrier")
        raw, pin = text.encode("utf-8"), expected[name]
        need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "frozen whole payload")
        if "git_blob" in pin:
            need(git(raw) == pin["git_blob"], "frozen payload Git identity")
        if name.startswith("source/"):
            need(len(raw) <= 131072, "whole-source cap, no old65536 truncation")
    need(ROOT.parent.is_dir() and ROOT.parent.resolve() == ROOT.parent
         and not ROOT.exists(), "exclusive new task; never overwrite an invocation")
    ROOT.mkdir()
    (ROOT / "tmp").mkdir()
    staged_receipts = [write(ROOT / name, payloads[name].encode("utf-8")) for name in sorted(payloads)]
    spec = parse(read(ROOT / "INPUT.json", expected["INPUT.json"]))
    unique = {}
    for area in (spec["producer"], spec["references"]):
        for pin in pins(area):
            need(type(pin["bytes"]) is int and 0 <= pin["bytes"] <= FILE_CAP
                 and type(pin["sha256"]) is str and len(pin["sha256"]) == 64, "bounded dependency pin")
            need(unique.setdefault(pin["path"], pin) == pin, "identical repeated original pin")
    for pin in unique.values():
        read(pin["path"], pin, pin["bytes"])
    producer = spec["producer"]
    manifest = parse(read(producer["manifest"]["path"], producer["manifest"]))
    need(manifest["fixed_menu_completed"] is True and manifest["publication_complete"] is True
         and manifest["scientific_status"] == "COMPLETE_FIXED_THREE_ENDPOINT_SIGNED_KAPPA_RESTORATION",
         "original complete producer publication; no candidate success assumed")
    actual_root = Path(producer["actual_root"])
    files = {}
    for row in manifest["files"]:
        name = relative(row["name"])
        need(name not in files and name != "ARTIFACT_MANIFEST.json", "unique original artifact")
        files[name] = {"path": str(actual_root / name), "bytes": row["bytes"], "sha256": row["sha256"]}
    files["ARTIFACT_MANIFEST.json"] = producer["manifest"]
    need(len(files) == 57 and sum(x["bytes"] for x in files.values()) == 50010377
         == producer["observed_total_bytes"], "entire original57-file publication")
    observed = []
    for directory, directories, names in os.walk(actual_root, followlinks=False):
        need(all(not (Path(directory) / name).is_symlink() for name in directories),
             "ordinary original output subdirectories")
        observed.extend((Path(directory) / name).relative_to(actual_root).as_posix() for name in names)
    need(len(observed) == 57 and set(observed) == set(files), "original output inventory unchanged")
    for pin in files.values():
        read(pin["path"], pin, pin["bytes"])
    bank_pin = spec["references"]["bank_manifest"]
    bank = parse(read(bank_pin["path"], bank_pin))
    train = [item for item in bank["packets"] if item["split"] == "train"]
    need(len(train) == 8, "eight train bank records; no eval payload")
    bank_root = Path(spec["references"]["bank_root"])
    bank_files = {}
    for packet in train:
        for item in packet["targets"] + packet["inputs"] + [packet["embedding"]]:
            name = relative(item["name"])
            need(name not in bank_files, "one original train identity per role")
            bank_files[name] = {"path": str(bank_root / name),
                                "bytes": item["bytes"], "sha256": item["sha256"]}
    need(len(bank_files) == 72, "complete train-only byte closure")
    for pin in bank_files.values():
        read(pin["path"], pin, pin["bytes"])
    terminal_wrapper = parse(read(producer["terminal_observation"]["path"], producer["terminal_observation"]))
    need(terminal_wrapper["isError"] is False and terminal_wrapper["structuredContent"] is None
         and len(terminal_wrapper["content"]) == 1, "original full terminal wrapper")
    terminal = parse(terminal_wrapper["content"][0]["text"].encode("utf-8"))
    need(terminal["job_id"] == producer["original_job_id"] == "1a29655ea98-d253-1a6f"
         and terminal["exit_code"] == 0 and terminal["state"] == "succeeded"
         and terminal["output_complete"] is True and terminal["output_durable"] is True
         and terminal["terminal_publication_confirmed"] is True
         and terminal["automatic_retry"] is False, "actual original normal terminal retained")
    postimages = list(READS.values())
    for pin in postimages:
        read(pin["path"], pin, pin["bytes"])
    receipt = {"schema": "signed-kappa-norm2d-receiver-metadata-stage.v1", "normal": True,
               "metadata_only": True, "task_root": str(ROOT),
               "input_sha256": INPUT_SHA, "envelope_sha256": args.envelope_sha256,
               "staged_files": staged_receipts, "stage_files": 10, "stage_bytes": 280751,
               "original_job_id": producer["original_job_id"],
               "original_artifacts": files, "train_files": bank_files,
               "complete_readonly_dependencies": postimages,
               "checks_before_receipt_publication": CHECKS,
               "total_input_bytes_read": READ_BYTES,
               "cpu_seconds": time.process_time() - START_CPU,
               "wall_seconds": time.monotonic() - START_WALL,
               "source_AST_compile_import_calls": 0, "receiver_calls": 0,
               "model_VJP_solver_codec_norm_calls": 0, "ref_mutations": 0,
               "original_publication_unchanged": True, "native_gradient_payloads_read": 0,
               "actual_candidate_scientific_acceptance_established": False}
    output = write(ROOT / "ROOT_STAGE.json", canonical(receipt))
    print(canonical({"normal": True, "metadata_only": True, "receipt": output}).decode("ascii"), end="", flush=True)
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--envelope", required=True)
    parser.add_argument("--envelope-sha256", required=True)
    args = parser.parse_args()
    try:
        return stage(args)
    except BaseException as error:
        failed = {"schema": "signed-kappa-norm2d-receiver-metadata-stage-failure.v1",
                  "normal": False, "metadata_only": True, "error_type": type(error).__name__,
                  "error": str(error), "traceback": traceback.format_exc(limit=8),
                  "checks": CHECKS, "read_bytes": READ_BYTES, "inputs_read": list(READS.values()),
                  "receiver_or_science_executed": False, "automatic_retry": False}
        try:
            if ROOT.is_dir() and not (ROOT / "ROOT_STAGE_FAILURE.json").exists():
                with (ROOT / "ROOT_STAGE_FAILURE.json").open("xb") as handle:
                    handle.write(canonical(failed))
        except BaseException:
            pass
        print(canonical(failed).decode("ascii"), end="", flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
