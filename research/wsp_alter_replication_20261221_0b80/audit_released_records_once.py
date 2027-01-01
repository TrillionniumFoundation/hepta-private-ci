"""Audit immutable ALTER records without a model, simulator, or network."""
import base64
from collections import Counter
import datetime
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import resource
import signal
import statistics
import struct
import sys
import time
import zlib

EVENT = "wsp0b80-alter-table2-record-audit-once-v1"
ROOT = Path("/tmp/wsp0b80-alter-table2-release-v1")
OUT = Path("/tmp/wsp0b80-alter-table2-audit-v1")
ARM_MAP = Path("/tmp/wsp0b80-alter-public-meta-v1/arm_map.json")
TIERS = ("new", "a", "b1", "b2", "c", "d")
PLAN_KEYS = ("episode_id", "task_key", "suite", "task_id", "tier", "cluster", "noise", "episode_seed", "split")
COUNTS = {"new": 300, "a": 100, "b1": 50, "b2": 50, "c": 50, "d": 50}
COMPACT_KEYS = (*PLAN_KEYS, "arm", "success", "steps", "obs0_sha256", "adapter_sha256", "render_offsamples")

def need(ok, label):
    if not ok:
        raise ValueError(label)

def finite_float(text):
    x = float(text)
    need(math.isfinite(x), "NONFINITE_JSON")
    return x

def no_constant(text):
    raise ValueError("NONFINITE_JSON:" + text)

def unique_object(pairs):
    out = {}
    for k, v in pairs:
        need(k not in out, "DUPLICATE_JSON_KEY:" + k)
        out[k] = v
    return out

def loads(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_float=finite_float, parse_constant=no_constant)

def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode()

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def read_bound(path, length, digest=None, git_blob=None):
    need(not path.is_symlink(), "SYMLINK_INPUT")
    with path.open("rb") as f:
        before = os.fstat(f.fileno())
        raw = f.read(length + 1)
        after = os.fstat(f.fileno())
    need(len(raw) == length, "INPUT_LENGTH:" + str(path))
    need((before.st_ino, before.st_mtime_ns, before.st_ctime_ns, before.st_size) ==
         (after.st_ino, after.st_mtime_ns, after.st_ctime_ns, after.st_size), "INPUT_CHANGED")
    if digest is not None:
        need(sha(raw) == digest, "INPUT_SHA256:" + str(path))
    if git_blob is not None:
        need(hashlib.sha1(b"blob " + str(length).encode() + b"\0" + raw).hexdigest() == git_blob,
             "INPUT_GIT_BLOB:" + str(path))
    return raw

def write_json(name, obj):
    raw = canonical(obj) + b"\n"
    need(len(raw) <= 2 * 1024 * 1024, "JSON_OUTPUT_LIMIT")
    with (OUT / name).open("xb") as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    return {"path": name, "bytes": len(raw), "sha256": sha(raw)}

def strict_summary(rows):
    def part(rs):
        checked = [r for r in rs if r.get("strict") is not None]
        acc = sum(r["strict"] for r in checked)
        drift = [r["eef_drift_mm"] for r in checked if r.get("eef_drift_mm") is not None]
        return {"successes": len(rs), "checked": len(checked), "accepted": acc,
            "acceptance": round(acc / len(checked), 4) if checked else None,
            "goal_lost": sum(not r["goal_holds"] for r in checked),
            "contact": sum(bool(r["contact"]) for r in checked),
            "contact_only": sum(bool(r["contact"]) and r["goal_holds"] for r in checked),
            "goal_not_at_restore": sum(not r.get("goal_at_restore", True) for r in checked),
            "errors": len(rs) - len(checked), "arm_held": sum(bool(r.get("arm_held")) for r in checked),
            "eef_drift_mm_median": round(float(statistics.median(drift)), 1) if drift else None,
            "eef_drift_mm_max": max(drift) if drift else None}
    return {"all": part(rows), "by_tier": {t: part([r for r in rows if r["tier"] == t])
                                          for t in sorted({r["tier"] for r in rows})}}

def check_capture(cap):
    need(type(cap["n"]) is int and 1 <= cap["n"] <= 8192, "STATE_LENGTH_RANGE")
    compressed = base64.b64decode(cap["z"], validate=True)
    need(len(compressed) <= 65536, "STATE_COMPRESSED_LIMIT")
    dec = zlib.decompressobj()
    raw = dec.decompress(compressed, cap["n"] * 8 + 1)
    need(dec.eof and not dec.unconsumed_tail and not dec.unused_data, "STATE_COMPRESSION_FORMAT")
    need(len(raw) == cap["n"] * 8 and sha(raw) == cap["sha256"], "STATE_IDENTITY")
    need(all(math.isfinite(v[0]) for v in struct.iter_unpack("<d", raw)), "STATE_NONFINITE")
    return cap["model"], cap["mujoco"]

def audit(protocol):
    download = loads(read_bound(ROOT / "DOWNLOAD_RESULT.json", 11261,
        "9025f9902d1dee6e5f5603a0189588d61af1fa74acb2198b5f7a164e249bdc78"))
    need(download["status"] == "PASS" and not download["errors"], "DOWNLOAD_NOT_COMPLETE")
    pins = {x["path"]: x for x in download["files"]}
    need(len(pins) == 51 and sum(x["bytes"] for x in pins.values()) == 79139517, "DOWNLOAD_SCOPE")
    for item in protocol["files"]:
        pin = pins[item["path"]]
        need(pin["bytes"] == item["size"] and pin["git_blob"] == item["oid"], "DOWNLOAD_PIN")
    def read_input(path):
        pin = pins[path]
        return read_bound(ROOT / path, pin["bytes"], pin["sha256"], pin["git_blob"])
    mapping = loads(read_bound(ARM_MAP, 90360,
        "fff6505f7645c977c45cef0ccb4ec48afc6bf44a1809fa29d93c7e7c37cbb88a"))
    table_rows = [r for r in mapping["rows"] if r["table"] == "II"]
    arms = {}
    for row in table_rows:
        for item in row["arms"]:
            key = item["record_arm"]
            need(key not in arms or arms[key] == item, "ARM_MAP_CONFLICT")
            arms[key] = item
    need(len(table_rows) == 14 and len(arms) == 25, "TABLE_SCOPE")
    plan = loads(read_input("plans/ss0_heldout.json"))
    need(plan["name"] == "ss0_heldout" and plan["split"] == "heldout", "PLAN_ROLE")
    need(plan["n_episodes"] == 600 and sha(canonical(plan["episodes"])) == plan["episodes_sha256"], "PLAN_HASH")
    episodes = {e["episode_id"]: e for e in plan["episodes"]}
    need(len(episodes) == 600 and Counter(e["tier"] for e in episodes.values()) == COUNTS, "PLAN_UNITS")
    compact, by_arm, details = [], {}, {}
    state_count = chunk_count = strict_count = 0
    for arm, item in sorted(arms.items()):
        raw = read_input(item["records"])
        lines = raw.splitlines()
        need(len(lines) == 600 and all(len(line) <= 32768 for line in lines), "RECORD_COUNT_OR_LINE_LIMIT")
        records = {}
        captures, versions, devices, renders = {}, set(), Counter(), Counter()
        for line_no, line in enumerate(lines, 1):
            r = loads(line); eid = r["episode_id"]
            need(eid in episodes and eid not in records, "MISSING_OR_DUPLICATE_UNIT")
            need(not r.get("fake") and not r.get("synthetic"), "SYNTHETIC_RECORD")
            need(all(r[k] == episodes[eid][k] for k in PLAN_KEYS), "PLAN_FIELDS")
            need(r["arm"] == arm and r["plan_sha256"] == plan["episodes_sha256"], "ARM_OR_PLAN_IDENTITY")
            need(r["plan"] == plan["name"] and r["adapter_sha256"] == item["adapter_model_sha256"], "CHECKPOINT_IDENTITY")
            need(type(r["success"]) is int and r["success"] in (0, 1), "OUTCOME_TYPE")
            need(type(r["steps"]) is int and 0 <= r["steps"] <= 10000, "STEP_TYPE")
            shape = r["first_chunk_shape"]
            need(isinstance(shape, list) and 1 <= len(shape) <= 4 and
                all(type(n) is int and 1 <= n <= 4096 for n in shape) and math.prod(shape) <= 16384, "CHUNK_SHAPE")
            chunk = base64.b64decode(r["first_chunk_b64"], validate=True)
            need(len(chunk) == 4 * math.prod(shape) and sha(chunk) == r["first_chunk_sha256"], "CHUNK_IDENTITY")
            need(all(math.isfinite(v[0]) for v in struct.iter_unpack("<f", chunk)), "CHUNK_NONFINITE")
            chunk_count += 1
            st = r["strict_state"]
            need(st["v"] == 1 and bool(r["success"]) == (st["first_success_step"] is not None), "SUCCESS_CAPTURE_CONTRACT")
            need(st["final_step"] == r["steps"], "FINAL_STEP")
            if r["success"]:
                need(st["success"] is not None and st["first_success_step"] == r["steps"], "SUCCESS_STEP")
            for role in ("success", "final"):
                if st.get(role) is not None:
                    model, version = check_capture(st[role])
                    need(eid not in captures or captures[eid] == model, "STATE_MODEL_CHANGED")
                    captures[eid] = model; versions.add(version); state_count += 1
            need(eid in captures, "NO_STATE_CAPTURE")
            devices[str(r.get("gpu"))] += 1
            renders[str(r.get("render_offsamples"))] += 1
            r["source_line"] = line_no; records[eid] = r
        need(set(records) == set(episodes), "INCOMPLETE_PAIRING")
        strict = loads(read_input(item["strict_recheck"]))
        need(strict["arm"] == arm and strict["plan_sha256"] == plan["episodes_sha256"] and
            strict["plan_episodes"] == strict["episodes_found"] == 600, "STRICT_SCOPE")
        need(strict["steps"] == 10 and strict["strict_version"] == 1 and
            strict["action"] == [0., 0., 0., 0., 0., 0., -1.], "STRICT_PROTOCOL")
        checked = {}
        for r in strict["rows"]:
            eid = r["episode_id"]
            need(eid in records and eid not in checked and records[eid]["success"] == 1, "STRICT_UNIT")
            need(all(r[k] == records[eid][k] for k in (*PLAN_KEYS[:8], "arm", "steps")), "STRICT_FIELDS")
            need(r["error"] is None and type(r["strict"]) is int and r["strict"] in (0, 1), "STRICT_ERROR")
            need(r["recheck_steps"] == 10 and r["t"] == r["steps"] and
                r["strict"] == int(r["goal_holds"]), "STRICT_PREDICATE")
            checked[eid] = r
        need(set(checked) == {eid for eid, r in records.items() if r["success"]}, "STRICT_COVERAGE")
        rebuilt = strict_summary(strict["rows"])
        need(rebuilt == strict["summary"], "STRICT_SUMMARY")
        strict_count += len(checked)
        counts = {}
        for t in TIERS:
            group = [r for r in records.values() if r["tier"] == t]
            counts[t] = {"n": len(group), "success": sum(r["success"] for r in group),
                "strict": sum(checked[r["episode_id"]]["strict"] for r in group if r["success"])}
            need(abs(100 * counts[t]["success"] / counts[t]["n"] - item["rates"][t]) <= 0.000051,
                "ARM_MAP_RATE")
        for eid in episodes:
            r = records[eid]; c = {k: r[k] for k in COMPACT_KEYS}
            c.update(strict=checked[eid]["strict"] if r["success"] else 0,
                state_model_sha256=captures[eid], source_line=r["source_line"])
            compact.append(c)
        by_arm[arm] = {r["episode_id"]: r for r in compact[-600:]}
        details[arm] = {"counts": counts, "adapter_sha256": item["adapter_model_sha256"],
            "records": pins[item["records"]], "strict_report": pins[item["strict_recheck"]],
            "strict_summary_rebuilt": rebuilt, "strict_report_code_pins": strict["code"],
            "capture_mujoco_versions": sorted(versions), "gpus": dict(devices), "renders": dict(renders)}
    rows = []
    for row in table_rows:
        parts = [details[x["record_arm"]]["counts"] for x in row["arms"]]
        result = {"row": row["row"], "arms": [x["record_arm"] for x in row["arms"]], "paper": row["paper"]}
        for field in ("success", "strict"):
            rates = {t: statistics.mean(100 * a[t][field] / a[t]["n"] for a in parts) for t in TIERS}
            rates["old"] = statistics.mean(rates[t] for t in ("a", "b1", "b2", "c"))
            result[field] = rates
        result["paper_rounding_match"] = {k: abs(result["success"][k] - v) <= .051
            for k, v in row["paper"].items() if type(v) in (int, float)}
        rows.append(result)
    observations = {}
    for arm, rows_by_id in by_arm.items():
        observations[arm] = {key: sum(r[key] != by_arm["v044"][eid][key] for eid, r in rows_by_id.items())
            for key in ("obs0_sha256", "state_model_sha256", "render_offsamples")}
    raw = b"".join(canonical(r) + b"\n" for r in compact)
    need(len(raw) <= 16 * 1024 * 1024, "COMPACT_OUTPUT_LIMIT")
    compressed = gzip.compress(raw, compresslevel=6, mtime=0)
    with (OUT / "COMPACT_RECORDS.jsonl.gz").open("xb") as f:
        f.write(compressed); f.flush(); os.fsync(f.fileno())
    return {"status": "PASS", "rows": rows, "arms": details,
        "paired_observation_differences_vs_base": observations,
        "record_count": len(compact), "action_chunks_verified": chunk_count, "state_captures_verified": state_count,
        "strict_rows_verified": strict_count, "plan_identity": pins["plans/ss0_heldout.json"],
        "plan_episodes_sha256": plan["episodes_sha256"], "all_600_units_paired_each_arm": True,
        "compressed_records": {"path": "COMPACT_RECORDS.jsonl.gz", "bytes": len(compressed), "sha256": sha(compressed),
            "raw_bytes": len(raw), "raw_sha256": sha(raw)},
        "new_model_forwards": 0, "new_simulator_rollouts": 0, "new_gradient_steps": 0,
        "scope": "Released record integrity and arithmetic; no simulator replay or causal algorithm replication."}

def main(protocol):
    resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.nice(15); os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    signal.alarm(30)
    start, cpu = time.monotonic(), time.process_time()
    source = sys.orig_argv[sys.orig_argv.index("-c") + 1].encode()
    need(sha(source) == protocol["source_sha256"] and protocol["event"] == EVENT, "SOURCE_OR_EVENT_PIN")
    OUT.mkdir(mode=0o700)
    write_json("PROTOCOL_FROZEN.json", protocol)
    write_json("START.json", {"event": EVENT, "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_sha256": sha(source), "python": sys.version, "affinity": sorted(os.sched_getaffinity(0)), "nice": os.nice(0)})
    try:
        result = audit(protocol)
    except BaseException as error:
        result = {"status": "FAILED", "error_type": type(error).__name__, "error": str(error)}
    result.update(event=EVENT, cpu_seconds_before_result=time.process_time() - cpu,
        wall_seconds_before_result=time.monotonic() - start, max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    identity = write_json("RESULT.json", result)
    output_bytes = sum(p.stat().st_size for p in OUT.iterdir() if p.is_file())
    need(output_bytes <= 20 * 1024 * 1024, "FINAL_ARTIFACT_LIMIT")
    print(json.dumps({"status": result["status"], "event": EVENT, "result": identity,
        "cpu_seconds_post_fsync": time.process_time() - cpu, "wall_seconds_post_fsync": time.monotonic() - start,
        "artifact_bytes": output_bytes, "error": result.get("error")}, sort_keys=True), flush=True)
    if result["status"] != "PASS":
        raise SystemExit(1)

if __name__ == "__main__":
    main(loads(sys.argv[1]))
