"""Create-only source staging for the immutable-original joint-subtree tightening."""
import time
START = time.monotonic()
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import traceback

TASK = Path("/Users/qianqi/HeptaRuntimeTasks/ndu-teacher-joint-subtree-tightening-20261217-v3")
NAMES = {"strict_intervals.py", "partition_rows.py", "bounded_policy_partition_plan.py", "evaluate_bounded_partition.py", "tighten_ttt_pairs.py", "tighten_one_dimensional.py", "joint_subtree_rows.py", "tighten_joint_subtree.py", "INPUTS_JOINT_SUBTREE.json", "JOINT_COUNT_GAP_SUBTREE_TIGHTENING_ZH.md", "joint_prompt_codec.py", "bounded_runner.py"}
PARTS = {"bundle_01.json", "bundle_02.json", "bundle_03.json", "bundle_04.json"}
DEADLINE = START + 10.0
STAGING_LIMIT = 1024**2
FILE_LIMIT = 64 * 1024


def need(ok, text):
    if not ok:
        raise ValueError(text)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
            "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()}


def read(path):
    path = path.absolute()
    need(path == path.resolve(strict=True) and not path.is_symlink(), "canonical stage input")
    metadata = path.stat()
    need(stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1
         and metadata.st_size <= FILE_LIMIT, "ordinary bounded stage input")
    raw = path.read_bytes()
    need(len(raw) == metadata.st_size, "stage input size changed")
    return raw


def write(path, raw):
    need(len(raw) <= FILE_LIMIT, "stage file size cap")
    fd = os.open(str(path), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())


def pairs(values):
    result = {}
    for key, value in values:
        need(key not in result, "duplicate stage JSON key")
        result[key] = value
    return result


def invalid_number(value):
    raise ValueError("noninteger stage metadata: " + value)


def decode(raw):
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_float=invalid_number, parse_constant=invalid_number)


def receipt(path, record, failure=False):
    raw = (json.dumps(record, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if not failure:
        write(path, raw)
    else:
        need(record["passed"] is False, "failure-only stage receipt replacement")
        temporary = path.with_name("source_stage_receipt.failure.tmp")
        write(temporary, raw)
        os.replace(str(temporary), str(path))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--stager-sha256", required=True)
    args = parser.parse_args()
    owned = False
    record = {"schema": "hepta.joint-subtree-tightening.stage-receipt.v1", "passed": False,
              "scientific_modules_imported": False, "RNG_calls": 0,
              "staged_sources": {}, "automatic_retry": False}
    destination = TASK / "staged"
    record_path = TASK / "source_stage_receipt.json"
    try:
        need(sys.platform == "darwin" and sys.version_info[:3] == (3, 9, 6)
             and sys.flags.isolated == 1 and sys.flags.optimize == 0, "fixed stage interpreter")
        need(TASK == TASK.resolve(strict=True), "canonical fixed task")
        own = read(Path(__file__))
        need(identity(own)["sha256"] == args.stager_sha256, "external stager identity")
        incoming = TASK / "incoming"
        need(incoming == incoming.resolve(strict=True)
             and {p.name for p in incoming.iterdir()} == PARTS | {"manifest.json"},
             "fixed incoming byte closure")
        manifest_raw = read(incoming / "manifest.json")
        need(identity(manifest_raw)["sha256"] == args.manifest_sha256, "external manifest identity")
        manifest = decode(manifest_raw)
        need(manifest["schema"] == "hepta.joint-subtree-tightening.stage-manifest.v1"
             and manifest["task_root"] == str(TASK)
             and set(manifest["source_files"]) == NAMES
             and set(manifest["bundle_files"]) == PARTS
             and manifest["stager"] == identity(own), "frozen stage schema")
        record["manifest_sha256"] = args.manifest_sha256
        record["stager_identity"] = identity(own)
        payload = {}
        before = {"manifest.json": identity(manifest_raw)}
        for part in sorted(PARTS):
            raw = read(incoming / part)
            need(identity(raw) == manifest["bundle_files"][part], "bundle identity")
            before[part] = identity(raw)
            bundle = decode(raw)
            need(bundle["schema"] == "hepta.source-bytes.bundle.v1"
                 and type(bundle["files"]) is list, "source bundle schema")
            for item in bundle["files"]:
                need(set(item) == {"name", "encoding", "content"}
                     and item["name"] in NAMES and item["name"] not in payload
                     and item["encoding"] == "base64" and type(item["content"]) is str,
                     "unique declared source member")
                data = base64.b64decode(item["content"], validate=True)
                need(identity(data) == manifest["source_files"][item["name"]], "source member identity")
                payload[item["name"]] = data
        need(set(payload) == NAMES, "all twelve sources required")
        retained_upper = (sum(item["bytes"] for item in before.values()) + len(own)
                          + sum(len(value) for value in payload.values()) + FILE_LIMIT)
        need(retained_upper <= STAGING_LIMIT, "aggregate retained staging budget")
        need(not destination.exists() and not record_path.exists(), "create-only stage already used")
        need(time.monotonic() < DEADLINE, "deadline before stage mutation")
        destination.mkdir(mode=0o700)
        owned = True
        for name in sorted(payload):
            need(time.monotonic() < DEADLINE, "deadline during stage mutation")
            write(destination / name, payload[name])
            record["staged_sources"][name] = identity(read(destination / name))
        after = {name: identity(read(incoming / name)) for name in before}
        need(after == before and record["staged_sources"] == manifest["source_files"]
             and read(Path(__file__)) == own, "final byte identities")
        record["incoming_before_after"] = before
        record["retained_staging_upper_bytes"] = retained_upper
        record["passed"] = True
    except BaseException as error:
        record["error_type"], record["error"] = type(error).__name__, str(error)
        record["traceback"] = traceback.format_exc()
    if owned:
        if time.monotonic() > DEADLINE:
            record["passed"], record["late_publication"] = False, True
        record["elapsed_before_receipt_seconds"] = time.monotonic() - START
        receipt(record_path, record)
        if time.monotonic() > DEADLINE and record["passed"]:
            record["passed"], record["late_publication"] = False, True
            receipt(record_path, record, failure=True)
    print(json.dumps({"passed": record["passed"], "owned_stage": owned,
                      "staged_files": len(record["staged_sources"]),
                      "elapsed_seconds": time.monotonic() - START}), flush=True)
    if owned and record["passed"] and time.monotonic() > DEADLINE:
        record["passed"], record["late_after_stdout"] = False, True
        receipt(record_path, record, failure=True)
    return 0 if record["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
