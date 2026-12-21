"""Bounded copy of four existing TREE.json members; no model or codec work.

ROOT owns the only invocation. Entire original ZIP bytes are checked before one
uncompressed JSON member is copied byte-for-byte. Existing archives are never
modified. Quality/probability fractions are not evaluated by this extractor.
"""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import signal
import stat
import sys
import time
import zipfile

SCHEMA = "roundcontext-r2-focus-tree-extraction.v1"
LABELS = ("anchor", "lambda_1", "lambda_1_2", "lambda_1_4")
MODES = ("text", "image", "audio", "video")
EXTENSIONS = ("txt", "png", "wav", "avi")
TREE_SCHEMA = "neural-media-actual-tree-text-initial-memory-v1"
MAX_INPUT = 8 << 20
MAX_ZIP = 2 << 20
MAX_TREE = 2 << 20
MAX_OUTPUT = 8 << 20
WORK_CPU = 8.0
WORK_WALL = 15.0
PUBLISH_CPU = 10.0
PUBLISH_WALL = 20.0


class Limited(RuntimeError):
    pass


def fail_alarm(_signum, _frame):
    raise Limited("fixed publication wall limit")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":"),
                       ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def unique_object(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def parse_json(raw):
    return json.loads(raw.decode("utf-8", errors="strict"),
                      object_pairs_hook=unique_object,
                      parse_constant=lambda value: (_ for _ in ()).throw(
                          ValueError("non-finite JSON constant: " + value)))


def rational_spelling(value):
    return (type(value) is list and len(value) == 2
            and all(type(x) is str and len(x) <= 1024 for x in value)
            and re.fullmatch(r"-?(0|[1-9][0-9]*)", value[0]) is not None
            and re.fullmatch(r"[1-9][0-9]*", value[1]) is not None)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True)
    parser.add_argument("--input-sha256", required=True)
    args = parser.parse_args()
    started = time.monotonic()
    state = {"checks": 0, "read_calls": 0, "read_bytes": 0,
             "archive_bytes": 0, "tree_members_copied": 0,
             "output_bytes": 0, "publishing": False}
    output = None
    written = []
    completed = []

    def check():
        usage = resource.getrusage(resource.RUSAGE_SELF)
        cpu = usage.ru_utime + usage.ru_stime
        limit_cpu = PUBLISH_CPU if state["publishing"] else WORK_CPU
        limit_wall = PUBLISH_WALL if state["publishing"] else WORK_WALL
        if cpu > limit_cpu or time.monotonic() - started > limit_wall:
            raise Limited("fixed metadata work/publication limit")

    def need(condition, reason):
        state["checks"] += 1
        check()
        if not condition:
            raise ValueError(reason)

    def read_regular(path, expected_bytes, expected_sha, maximum):
        check()
        path = Path(path)
        before = path.lstat()
        need(stat.S_ISREG(before.st_mode) and not path.is_symlink(),
             "regular non-symlink input: " + str(path))
        need(before.st_size == expected_bytes and expected_bytes <= maximum,
             "input byte bound: " + str(path))
        with path.open("rb") as stream:
            raw = stream.read(maximum + 1)
            opened = os.fstat(stream.fileno())
        state["read_calls"] += 1
        state["read_bytes"] += len(raw)
        after = path.lstat()
        need((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns)
             == (opened.st_dev, opened.st_ino, opened.st_size, opened.st_mtime_ns)
             == (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns),
             "stable full input identity")
        need(len(raw) == expected_bytes and digest(raw) == expected_sha,
             "complete input SHA and bytes")
        need(state["read_bytes"] <= MAX_INPUT, "total metadata read cap")
        return raw

    def write_exclusive(name, raw):
        check()
        need(output is not None and "/" not in name and name not in ("", ".", ".."),
             "fixed flat output namespace")
        need(len(raw) <= MAX_TREE and state["output_bytes"] + len(raw) <= MAX_OUTPUT,
             "complete output byte caps")
        target = output / name
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        descriptor = os.open(target, flags, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        state["output_bytes"] += len(raw)
        pin = {"name": name, "bytes": len(raw), "sha256": digest(raw)}
        written.append(pin)
        return pin

    resource.setrlimit(resource.RLIMIT_CPU, (11, 12))
    signal.signal(signal.SIGALRM, fail_alarm)
    signal.signal(signal.SIGXCPU, fail_alarm)
    signal.setitimer(signal.ITIMER_REAL, PUBLISH_WALL)
    try:
        input_path = Path(args.input)
        info = input_path.lstat()
        need(stat.S_ISREG(info.st_mode) and not input_path.is_symlink()
             and info.st_size <= 65536, "bounded concrete input")
        raw_input = read_regular(input_path, info.st_size, args.input_sha256, 65536)
        spec = parse_json(raw_input)
        need(spec["schema"] == SCHEMA and spec["execute_by"] == "ROOT_ONLY",
             "fixed extraction schema/authority")
        source_pin = spec["source"]
        own = read_regular(Path(__file__), source_pin["bytes"],
                           source_pin["sha256"], 131072)
        need(digest(own) == source_pin["sha256"], "frozen exact source")
        need(spec["menu"]["context"] == 2 and spec["menu"]["video_id"] == "P14_03"
             and spec["menu"]["labels"] == list(LABELS)
             and spec["menu"]["archive_count"] == 4
             and spec["menu"]["member"] == "TREE.json",
             "four fixed existing context-2 members")
        expected_limits = {"work_cpu_seconds": WORK_CPU, "work_wall_seconds": WORK_WALL,
                           "publication_cpu_seconds": PUBLISH_CPU,
                           "publication_wall_seconds": PUBLISH_WALL,
                           "rlimit_cpu_soft_seconds": 11, "rlimit_cpu_hard_seconds": 12,
                           "max_total_read_bytes": MAX_INPUT, "max_archive_bytes": MAX_ZIP,
                           "max_tree_bytes": MAX_TREE, "max_total_output_bytes": MAX_OUTPUT}
        need(spec["limits"] == expected_limits, "unchanged metadata resource contract")
        archives = spec["archives"]
        need(len(archives) == 4 and [x["label"] for x in archives] == list(LABELS),
             "complete archive order")
        need(sum(x["bytes"] for x in archives) == 4414829,
             "original four archive byte total")
        output_path = Path(spec["output_root"])
        need(output_path.is_absolute() and output_path.name == "actual_one"
             and output_path.parent.name == "ndu-roundcontext-r2-focus-tree-extraction-v1",
             "new independent output root")
        need(output_path.parent.is_dir() and not output_path.parent.is_symlink(),
             "ROOT staged new metadata task root")
        need(all(output_path != Path(x["path"]) and output_path not in Path(x["path"]).parents
                 for x in archives), "output separate from all immutable inputs")
        output_path.mkdir(mode=0o700, exist_ok=False)
        output = output_path
        first_bindings = None
        for position, pin in enumerate(archives):
            check()
            need(pin["context"] == 2 and pin["label"] == LABELS[position],
                 "fixed context and label")
            raw_zip = read_regular(pin["path"], pin["bytes"], pin["sha256"], MAX_ZIP)
            state["archive_bytes"] += len(raw_zip)
            with zipfile.ZipFile(io.BytesIO(raw_zip), "r") as archive:
                entries = archive.infolist()
                names = [entry.filename for entry in entries]
                need(len(entries) == 78 and len(set(names)) == 78
                     and archive.comment == b"", "78 unique original archive members")
                need(sum(entry.file_size for entry in entries) <= MAX_ZIP,
                     "bounded stored archive content")
                for entry in entries:
                    member = PurePosixPath(entry.filename)
                    mode = entry.external_attr >> 16
                    need(not member.is_absolute() and ".." not in member.parts
                         and "\\" not in entry.filename and not entry.is_dir(),
                         "safe existing member namespace")
                    need(entry.compress_type == zipfile.ZIP_STORED
                         and entry.compress_size == entry.file_size
                         and entry.file_size <= MAX_TREE
                         and not (entry.flag_bits & 1)
                         and stat.S_ISREG(mode),
                         "plain uncompressed regular original member")
                need("TREE.json" in names and "CALLS.json" in names,
                     "original tree and call records present")
                raw_tree = archive.read("TREE.json")
                need(len(raw_tree) <= MAX_TREE, "complete TREE member cap")
                tree = parse_json(raw_tree)
                need(tree["schema"] == TREE_SCHEMA
                     and tree["decoder_route"] == "text-initial-memory-v1"
                     and tree["video_id"] == "P14_03"
                     and tree["checkpoint_sha256"] == pin["checkpoint"],
                     "exact original context/checkpoint")
                need(tree["requested_modalities"] == [True, True, True, True]
                     and tree["root_legal_actions"] == list(range(5))
                     and tree["payloads_fully_saved"] is True
                     and tree["all_canonical_paths_constructed"] is True,
                     "original complete four-output tree")
                need(len(tree["policy_nodes"]) == 9 and len(tree["payloads"]) == 76
                     and len(tree["payload_storage"]) == 76
                     and len(tree["leaves"]) == 73 and len(tree["first_branches"]) == 8,
                     "complete fixed physical indexing")
                for node in tree["policy_nodes"]:
                    need(re.fullmatch(r"[0-9a-f]{40}", node["policy_f32_hex"]) is not None
                         and node["legal_actions"] == list(range(5))
                         and len(node["normalized_represented_probabilities"]) == 5
                         and all(rational_spelling(x) for x in node["normalized_represented_probabilities"]),
                         "stored policy word/normalized-p fields present, no reconstruction")
                    need(len(node["integer_counts"]) == 5
                         and all(type(x) is int and 1 <= x <= 16 for x in node["integer_counts"])
                         and sum(node["integer_counts"]) == 16,
                         "stored five-action integer quota shape")
                media_names = []
                for index, (item, saved) in enumerate(zip(tree["payloads"], tree["payload_storage"])):
                    need(item["mode"] in MODES and rational_spelling(item["quality"]),
                         "stored exact modality quality field")
                    modality = MODES.index(item["mode"])
                    name = "media/" + str(index).zfill(3) + "." + EXTENSIONS[modality]
                    member = archive.getinfo(name)
                    need(saved["name"] == name and saved["bytes"] == item["bytes"] == member.file_size
                         and saved["sha256"] == item["sha256"]
                         and re.fullmatch(r"[0-9a-f]{64}", saved["sha256"]) is not None,
                         "complete media identity metadata, bytes not decoded")
                    media_names.append(name)
                need(set(names) == {"TREE.json", "CALLS.json"} | set(media_names),
                     "no extra archive namespace")
                for index, leaf in enumerate(tree["leaves"]):
                    ids = leaf["payload_ids"]
                    need(len(ids) == 4 and all(type(x) is int and 0 <= x < 76 for x in ids),
                         "complete leaf payload indices")
                    need(all(tree["payloads"][ids[m]]["mode"] == MODES[m] for m in range(4)),
                         "four modalities in original leaf order")
                    expected_depth = 0 if index == 0 else (1 if (index - 1) % 9 == 0 else 2)
                    need(leaf["depth"] == expected_depth
                         and type(leaf["count"]) is int and leaf["count"] >= 0,
                         "original 73-leaf depth/count schema")
                bindings = {key: tree[key] for key in ("video_id", "inputs_sha256", "targets_sha256")}
                if first_bindings is None:
                    first_bindings = bindings
                else:
                    need(bindings == first_bindings, "same original input/target across four checkpoints")
                output_pin = write_exclusive(pin["label"] + "_TREE.json", raw_tree)
                state["tree_members_copied"] += 1
                completed.append({"label": pin["label"], "context": 2, "checkpoint": pin["checkpoint"],
                                  "archive": pin, "original_member": "TREE.json", "output": output_pin,
                                  "payloads": 76, "physical_leaves": 73, "policy_nodes": 9,
                                  "decoded_media_calls": 0, "probability_quality_arithmetic_calls": 0})
            del raw_zip, raw_tree, tree
        need(state["tree_members_copied"] == 4 and state["archive_bytes"] == 4414829,
             "all four full members copied")
        state["publishing"] = True
        usage = resource.getrusage(resource.RUSAGE_SELF)
        report = {"schema": SCHEMA, "normal": True, "status": "COMPLETE_BYTE_ONLY_EXTRACTION",
                  "input_sha256": args.input_sha256, "source": source_pin,
                  "outputs": completed, "counts": dict(state),
                  "read_scope": "Four complete ZIP hashes; only TREE.json members parsed/copied.",
                  "not_performed": ["model", "VJP", "Gram", "LP", "codec decode",
                                    "quality recomputation", "probability reconstruction",
                                    "tie-margin computation", "new candidate", "Git ref update"],
                  "cpu_seconds": usage.ru_utime + usage.ru_stime,
                  "wall_seconds": time.monotonic() - started,
                  "maxrss_bytes_linux": usage.ru_maxrss * 1024}
        write_exclusive("RESULT.json", json_bytes(report))
        write_exclusive("MANIFEST.json", json_bytes({"schema": SCHEMA + ".manifest",
                        "normal": True, "files": list(written),
                        "payload_bytes": sum(x["bytes"] for x in written)}))
        print(json.dumps({"normal": True, "status": report["status"],
                          "tree_members": 4, "archive_bytes": state["archive_bytes"],
                          "checks": state["checks"]}, separators=(",", ":")))
        return 0
    except Exception as error:
        state["publishing"] = True
        failure = {"schema": SCHEMA, "normal": False, "status": "INCOMPLETE_BYTE_ONLY_EXTRACTION",
                   "error_type": type(error).__name__, "error": str(error),
                   "counts": dict(state), "completed": completed,
                   "no_new_scientific_execution": True}
        if output is not None:
            try:
                write_exclusive("FAILURE.json", json_bytes(failure))
            except Exception as publication_error:
                failure["publication_error"] = type(publication_error).__name__ + ": " + str(publication_error)
        print(json.dumps(failure, separators=(",", ":")), file=sys.stderr)
        return 1
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0.0)


if __name__ == "__main__":
    raise SystemExit(main())
