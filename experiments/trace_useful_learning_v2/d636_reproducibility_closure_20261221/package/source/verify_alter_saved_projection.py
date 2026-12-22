"""Verify the recovered ALTER projection against pinned saved public records.
No scientific module is imported and no action/state is executed or re-evaluated.
"""
from collections import Counter
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time
import zlib

COMPACT_SHA = "86bd7396506e6d22b3da6c6551b506a5fdb5d2505a52926d1246a9fdc10f5487"
RAW_SHA = "4db179df498f0755bdf2e3f14540dccf7d65bc7b05b1164857c95d368a54f944"
DOWNLOAD_SHA = "9025f9902d1dee6e5f5603a0189588d61af1fa74acb2198b5f7a164e249bdc78"
MAPPING_SHA = "fff6505f7645c977c45cef0ccb4ec48afc6bf44a1809fa29d93c7e7c37cbb88a"
REVISION = "34349f603323864809f3b44d037432250d21ef9c"
PLAN_KEYS = ("episode_id", "task_key", "suite", "task_id", "tier", "cluster", "noise", "episode_seed", "split")
COMPACT_KEYS = (*PLAN_KEYS, "arm", "success", "steps", "obs0_sha256", "adapter_sha256", "render_offsamples")
FULL_KEYS = set(COMPACT_KEYS) | {"strict", "state_model_sha256", "source_line"}
COUNTS = {"new": 300, "a": 100, "b1": 50, "b2": 50, "c": 50, "d": 50}


def need(value, label):
    if not value:
        raise ValueError(label)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode()


def loads(body):
    def pairs(items):
        result = {}
        for key, value in items:
            need(key not in result, "duplicate JSON key: " + key)
            result[key] = value
        return result
    def finite(text):
        result = float(text)
        need(math.isfinite(result), "non-finite JSON number")
        return result
    def reject(text):
        raise ValueError("non-finite JSON constant: " + text)
    return json.loads(body, object_pairs_hook=pairs,
                      parse_float=finite, parse_constant=reject)


def read(path, length, digest, git_blob=None):
    path = Path(path)
    need(path.is_absolute() and ".." not in path.parts, "absolute input")
    for parent in (path, *path.parents):
        need(not parent.is_symlink(), "input symlink: " + str(parent))
    need(0 <= length <= 8 << 20, "input bound")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as handle:
        before = os.fstat(handle.fileno())
        need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular single-link input")
        body = handle.read(length + 1)
        after = os.fstat(handle.fileno())
    fields = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    need(fields(before) == fields(after), "input changed while reading")
    need(len(body) == length and sha(body) == digest, "input identity: " + str(path))
    if git_blob:
        actual = hashlib.sha1(b"blob " + str(length).encode() + b"\0" + body).hexdigest()
        need(actual == git_blob, "Git blob identity: " + str(path))
    return body


def write_json(path, value):
    body = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n"
    with Path(path).open("xb") as handle:
        handle.write(body)
        handle.flush()
        os.fsync(handle.fileno())
    return {"path": str(path), "bytes": len(body), "sha256": sha(body)}


def verify(args, output):
    compact = read(args.compact, 1047897, COMPACT_SHA)
    dec = zlib.decompressobj(31)
    raw = dec.decompress(compact, 8243224)
    need(dec.eof and not dec.unused_data and not dec.unconsumed_tail, "one complete bounded gzip member")
    need(len(raw) == 8243223 and sha(raw) == RAW_SHA, "expanded compact identity")
    compact_lines = raw.splitlines()
    need(len(compact_lines) == 15000 and raw.endswith(b"\n"), "exact compact record count")

    download_raw = read(Path(args.release) / "DOWNLOAD_RESULT.json", 11261, DOWNLOAD_SHA)
    download = loads(download_raw)
    need(download["status"] == "PASS" and download["errors"] == [], "saved download receipt status")
    pins = {item["path"]: item for item in download["files"]}
    need(len(pins) == len(download["files"]) == 51, "complete unique source namespace")
    need(sum(p["bytes"] for p in pins.values()) == 79139517, "complete source byte total")
    visited = set()
    verified_inputs = []
    def source(relative):
        need(relative in pins and relative not in visited, "each declared source is consumed once")
        p = Path(relative)
        need(not p.is_absolute() and all(c not in ("", ".", "..") for c in p.parts), "source relative path")
        item = pins[relative]
        body = read(Path(args.release) / relative, item["bytes"], item["sha256"], item["git_blob"])
        visited.add(relative)
        verified_inputs.append({**item,
            "actual_path": str(Path(args.release) / relative),
            "public_url": "https://huggingface.co/datasets/lzrbit/ALTER/resolve/" + REVISION + "/" + relative})
        return loads(body) if not relative.endswith(".jsonl") else body

    mapping_raw = read(args.mapping, 90360, MAPPING_SHA)
    mapping = loads(mapping_raw)
    table_rows = [row for row in mapping["rows"] if row["table"] == "II"]
    arms = {}
    for row in table_rows:
        for item in row["arms"]:
            key = item["record_arm"]
            need(key not in arms or arms[key] == item, "conflicting arm map")
            arms[key] = item
    need(len(table_rows) == 14 and len(arms) == 25, "fixed arm map namespace")
    plan = source("plans/ss0_heldout.json")
    need(plan["name"] == "ss0_heldout" and plan["split"] == "heldout" and plan["n_episodes"] == 600, "plan scope")
    need(sha(canonical(plan["episodes"])) == plan["episodes_sha256"], "plan episodes hash")
    episodes = {row["episode_id"]: row for row in plan["episodes"]}
    need(len(episodes) == len(plan["episodes"]) == 600, "unique episode namespace")
    need(Counter(row["tier"] for row in episodes.values()) == COUNTS, "tier roster")

    index = 0
    projected_digest = hashlib.sha256()
    projected_bytes = 0
    arm_results = []
    for arm, item in sorted(arms.items()):
        record_raw = source(item["records"])
        record_lines = record_raw.splitlines()
        need(len(record_lines) == 600, "source arm size")
        records = {}
        for line_number, line in enumerate(record_lines, 1):
            row = loads(line)
            eid = row["episode_id"]
            need(eid in episodes and eid not in records, "original unit namespace")
            need(all(row[key] == episodes[eid][key] for key in PLAN_KEYS), "original plan fields")
            need(row["arm"] == arm and row["plan_sha256"] == plan["episodes_sha256"], "arm and plan binding")
            need(row["adapter_sha256"] == item["adapter_model_sha256"], "adapter binding")
            need(type(row["success"]) is int and row["success"] in (0, 1), "saved outcome type")
            need(type(row["steps"]) is int and 0 <= row["steps"] <= 10000, "saved steps type")
            records[eid] = (row, line_number)
        need(set(records) == set(episodes), "complete 600 original units")
        strict = source(item["strict_recheck"])
        need(strict["arm"] == arm and strict["plan_sha256"] == plan["episodes_sha256"], "strict source binding")
        checked = {}
        for row in strict["rows"]:
            eid = row["episode_id"]
            need(eid in records and eid not in checked and records[eid][0]["success"] == 1, "strict unit namespace")
            need(type(row["strict"]) is int and row["strict"] in (0, 1), "saved strict type")
            checked[eid] = row
        need(set(checked) == {eid for eid, pair in records.items() if pair[0]["success"]}, "saved strict coverage")
        arm_digest = hashlib.sha256()
        for eid in episodes:
            row, line_number = records[eid]
            models = [row["strict_state"][role]["model"]
                      for role in ("success", "final") if row["strict_state"].get(role) is not None]
            need(models and all(model == models[0] for model in models), "saved state model identity")
            projected = {key: row[key] for key in COMPACT_KEYS}
            projected.update(strict=checked[eid]["strict"] if row["success"] else 0,
                             state_model_sha256=models[0], source_line=line_number)
            saved = loads(compact_lines[index])
            need(set(saved) == FULL_KEYS and saved == projected, "exact saved compact projection")
            encoded = canonical(projected) + b"\n"
            need(encoded == compact_lines[index] + b"\n", "exact canonical projection bytes")
            projected_digest.update(encoded)
            arm_digest.update(encoded)
            projected_bytes += len(encoded)
            index += 1
        arm_results.append({"arm": arm, "records": 600, "tier_counts": COUNTS,
                            "records_input": item["records"], "strict_input": item["strict_recheck"],
                            "projection_sha256": arm_digest.hexdigest()})
    need(visited == set(pins), "all 51 saved public inputs verified")
    need(index == 15000 and projected_bytes == 8243223 and projected_digest.hexdigest() == RAW_SHA,
         "entire compact projection identity")
    write_json(output / "VERIFIED_PUBLIC_INPUTS.json",
               {"dataset": "lzrbit/ALTER", "revision": REVISION, "files": verified_inputs,
                "count": len(verified_inputs), "total_bytes": sum(p["bytes"] for p in verified_inputs)})
    for name, body in [("DOWNLOAD_RESULT.json", download_raw), ("arm_map.json", mapping_raw)]:
        with (output / name).open("xb") as handle:
            handle.write(body); handle.flush(); os.fsync(handle.fileno())
    return {
        "completed": True, "status": "PASS", "scope": "saved artifact / direct record projection identity only",
        "compact": {"bytes": len(compact), "sha256": sha(compact),
                    "raw_bytes": len(raw), "raw_sha256": sha(raw),
                    "gzip_mtime": int.from_bytes(compact[4:8], "little"), "gzip_os_byte": compact[9]},
        "schema_keys": sorted(FULL_KEYS), "record_count": index, "arms": arm_results,
        "plan_episodes_sha256": plan["episodes_sha256"], "public_input_count": len(visited),
        "public_input_bytes": 79139517, "source_reconstruction_run": False,
        "recompression_run": False, "saved_row_projection_equal": True,
        "scientific_imports": 0, "new_bootstrap": 0, "model_forwards": 0, "robot_rollouts": 0,
        "action_or_state_decode": 0, "strict_outcome_re_evaluation": 0,
        "limits": "Checks saved byte provenance and projection. Does not independently replay simulator or judge original measured outcomes."
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--release", required=True)
    parser.add_argument("--compact", required=True)
    parser.add_argument("--mapping", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    if os.nice(0) < 15:
        os.nice(15 - os.nice(0))
    signal.alarm(60)
    os.umask(0o077)
    start, cpu = time.monotonic(), time.process_time()
    output = Path(args.output)
    output.mkdir(mode=0o700)
    write_json(output / "START.json", {"schema": "hepta.d636.alter-saved-projection-verify.v1",
        "source_sha256": sha(Path(__file__).read_bytes()), "python": sys.version,
        "args": vars(args), "scientific_events": 0})
    try:
        result = verify(args, output)
    except BaseException as error:
        result = {"completed": False, "status": "FAILED", "error_type": type(error).__name__, "error": str(error)}
    result["cpu_seconds_before_result"] = time.process_time() - cpu
    result["wall_seconds_before_result"] = time.monotonic() - start
    result["max_rss_kib_linux"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    receipt = write_json(output / "RESULT.json", result)
    print(json.dumps({"completed": result["completed"], "result": receipt,
        "cpu_seconds_post_fsync": time.process_time() - cpu,
        "wall_seconds_post_fsync": time.monotonic() - start}, sort_keys=True), flush=True)
    raise SystemExit(0 if result["completed"] else 1)


if __name__ == "__main__":
    main()
