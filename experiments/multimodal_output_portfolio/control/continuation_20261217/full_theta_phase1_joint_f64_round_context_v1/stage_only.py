"""ROOT-only write-only metadata stage. Never imports scientific code."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import time

ROOT = Path("/home/qian-qi/HeptaRuntimeTasks/ndu-full-theta-phase1-joint-f64-round2-v1")
ENVELOPE_BYTES = 314574
ENVELOPE_SHA256 = "42252ee586d57f8e93abeeab725c0744e4f3df71f0a7da03b8ef4eb9744e5237"
INPUT_SHA256 = "bfb1169aa8677967dd8d47b8d23f8be0ad9773f104aa0b9fe38174015e7db592"
START_WALL, START_CPU = time.monotonic(), time.process_time()
COUNTS = {"checks": 0, "read_calls": 0, "read_bytes": 0, "written_files": 0, "written_bytes": 0}
ROOT_CREATED = False


def need(condition, message):
    COUNTS["checks"] += 1
    if not condition:
        raise ValueError(message)
    if time.monotonic()-START_WALL > 60 or time.process_time()-START_CPU > 20:
        raise RuntimeError("fixed metadata stage budget")


def parse(raw):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise ValueError("duplicate JSON key")
            value[key] = item
        return value
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def check_identity(raw, pin):
    need(len(raw) == pin["bytes"] and digest(raw) == pin["sha256"], "whole original bytes and SHA256")
    if "git_blob" in pin:
        header = ("blob %d\0" % len(raw)).encode("ascii")
        need(hashlib.sha1(header+raw).hexdigest() == pin["git_blob"], "same complete Git blob identity")


def read_original(path, pin, allow_interpreter_symlink=False):
    requested = Path(path)
    p = requested.resolve() if allow_interpreter_symlink else requested
    need(requested.is_absolute() and p.resolve() == p and 0 <= pin["bytes"] <= 8 << 20,
         "bounded canonical original path")
    before = p.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size == pin["bytes"],
         "regular complete original, no symlink or alias")
    raw = p.read_bytes()
    after = p.lstat()
    need(tuple(getattr(before, key) for key in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns"))
         == tuple(getattr(after, key) for key in ("st_dev","st_ino","st_size","st_mtime_ns","st_ctime_ns")),
         "stable original across complete read")
    need(not allow_interpreter_symlink or requested.resolve() == p,
         "same explicitly allowed interpreter target after complete read")
    COUNTS["read_calls"] += 1
    COUNTS["read_bytes"] += len(raw)
    need(COUNTS["read_calls"] <= 256 and COUNTS["read_bytes"] <= 64 << 20, "fixed metadata IO")
    check_identity(raw, pin)
    return raw


def create_only(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())


def main():
    global ROOT_CREATED
    os.umask(0o077)
    raw = sys.stdin.buffer.read((524288)+1)
    need(len(raw) == ENVELOPE_BYTES and digest(raw) == ENVELOPE_SHA256 and len(raw) <= 524288,
         "full serialized stdin identity below fixed half-MiB cap")
    envelope = parse(raw)
    need(envelope["schema"] == "round-context-byte-only-stage-envelope.v1"
         and envelope["task_root"] == str(ROOT) and envelope["input_sha256"] == INPUT_SHA256,
         "same new contract namespace")
    need(envelope["science_imports"] == envelope["model_codec_LP_VJP_calls"]
         == envelope["git_ref_changes"] == 0, "metadata only")
    records = envelope["records"]
    need(len(records) == envelope["expected_files"] == 37
         and sum(row["bytes"] for row in records) == envelope["expected_written_bytes"] == 994713,
         "fixed complete stage menu")
    need(ROOT.parent.resolve() == ROOT.parent and ROOT.parent.is_dir() and not ROOT.exists(),
         "exclusive new namespace; old tasks are read-only")
    destinations, material = set(), []
    for record in records:
        p = Path(record["destination"])
        need(p.is_absolute() and p.parent in (ROOT, ROOT/"source", ROOT/"inputs")
             and p.name not in ("", ".", "..") and str(p) not in destinations,
             "fixed flat source/input namespace and unique destination")
        destinations.add(str(p))
        if record["kind"] == "utf8":
            need(type(record["content"]) is str, "whole inline source or original JSON")
            content = record["content"].encode("utf-8")
            check_identity(content, record)
        else:
            need(record["kind"] == "copy" and not record["origin_path"].startswith(str(ROOT)+"/"),
                 "exact read-only original copy")
            content = read_original(record["origin_path"], record)
        material.append((p, content, record))
    input_items = [content for p, content, _ in material if p == ROOT/"INPUT.json"]
    need(len(input_items) == 1 and digest(input_items[0]) == INPUT_SHA256, "one frozen INPUT")
    config = parse(input_items[0])
    expected = {pin["path"]: pin for pin in config["sources"].values()}
    expected.update({pin["path"]: pin for pin in config["functional_acceptance"].values()})
    expected.update({pin["path"]: pin for pin in config["previous_partial"].values()})
    expected[config["round_context"]["path"]] = config["round_context"]
    expected[str(ROOT/"INPUT.json")] = {"bytes": len(input_items[0]), "sha256": INPUT_SHA256}
    need(set(expected) == destinations and len(config["sources"]) == 17, "INPUT exactly covers all stage records")
    for path, content, _ in material:
        check_identity(content, expected[str(path)])
    read_only = envelope["read_only"]
    need(len(read_only) == 21 and sum(pin["bytes"] for pin in read_only)
         == envelope["expected_read_only_bytes"] == 26708511, "fixed inherited original preflight")
    need(len({pin["path"] for pin in read_only}) == 21, "unique inherited paths")
    for pin in read_only:
        need(not pin["path"].startswith(str(ROOT)+"/"), "old original read only")
        interpreter = pin["path"] == config["runtime"]["python_executable"]["path"]
        if interpreter:
            need((pin["bytes"], pin["sha256"]) == (config["runtime"]["python_executable"]["bytes"],
                 config["runtime"]["python_executable"]["sha256"]), "only pinned runtime target may be a symlink")
        read_original(pin["path"], pin, allow_interpreter_symlink=interpreter)
    ROOT.mkdir(mode=0o700, exist_ok=False)
    ROOT_CREATED = True
    (ROOT/"source").mkdir(mode=0o700, exist_ok=False)
    (ROOT/"inputs").mkdir(mode=0o700, exist_ok=False)
    outputs = []
    for path, content, record in material:
        create_only(path, content)
        COUNTS["written_files"] += 1
        COUNTS["written_bytes"] += len(content)
        need(read_original(str(path), record) == content, "whole created file readback")
        outputs.append({"path": str(path), "bytes": len(content), "sha256": digest(content),
                        "git_blob": hashlib.sha1(("blob %d\0" % len(content)).encode("ascii")+content).hexdigest()})
    result = {"schema": "round-context-byte-only-stage-result.v1", "normal": True,
              "task_root": str(ROOT), "input_sha256": INPUT_SHA256,
              "envelope_sha256": ENVELOPE_SHA256, "serialized_stdin_bytes": len(raw),
              "sources_and_originals": outputs, "counters": dict(COUNTS),
              "readonly_origins": read_only, "metadata_only": True, "science_imports": 0,
              "model_codec_LP_VJP_calls": 0, "old_files_modified": False,
              "new_actual_one_absent": not (ROOT/"actual_one").exists()}
    encoded = (json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode("ascii")
    need(len(encoded) <= 65536, "full metadata receipt cap")
    create_only(ROOT/"ROOT_STAGE.json", encoded)
    print(json.dumps({"normal": True, "files": len(outputs), "bytes": COUNTS["written_bytes"],
                      "ROOT_STAGE_bytes": len(encoded), "ROOT_STAGE_sha256": digest(encoded),
                      "science_calls": 0}, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    try:
        status = main()
    except BaseException as error:
        status = 1
        print(json.dumps({"normal": False, "metadata_only": True, "error_type": type(error).__name__,
                          "error": str(error), "root_created": ROOT_CREATED, "counters": COUNTS,
                          "partial_new_files_preserved": True, "scientific_status_inferred": False},
                         sort_keys=True), file=sys.stderr, flush=True)
    raise SystemExit(status)
