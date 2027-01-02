"""Observe exactly two predeclared private attribution prefixes, once each.

No deployed producer import, prefix suffix, database, model or feature artifact
is opened.  Hash recoverability is not authenticated economic attribution.
"""
import time
ENTRY = time.monotonic()
import hashlib
import json
import math
import os
from pathlib import Path
import re
import resource
import stat
import sys

CLAIMS_SHA = "e8bfe54d1d28f326746d8c279880c67b42aa52dcb8a34dde41407485b34aa8bc"
EXTENTS = [198550, 748091]
PREFIX_SHAS = ["92f508f4e06ec524254259f9c091c35269c2f16e91930d38bd397d4f3a7b4a47",
               "53fd1f4dbc54d35abf6d5746ee93e50041ca332f0f92dc2c3e761d7a3e810a00"]
MAX_DATA = 946641
MAX_LINES = 16384
MAX_NODES = 524288
MAX_DEPTH = 64
MAX_DICTIONARIES = 16384
MAX_CANONICAL_BYTES = 64 * 1024 ** 2
MAX_SELECTED_FIELDS = 8192
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
FEATURE_KEY = re.compile(r"feature|embedding|pooled|hidden|representation", re.I)
IDENTITY_KEYS = {"request_id", "input_id", "forecast_id", "candidate_id", "open_command_id", "command_id"}
DESCRIPTIVE_KEYS = {"instrument", "symbol", "currency", "model_id", "behavior_model_id",
                    "producer_manifest_sha256", "action", "side", "direction", "quantity",
                    "kind", "status", "method", "head", "profile", "representation"}


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    # Exact original integrity.py definition: ensure_ascii remains True.
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def unique(pairs):
    out = {}
    for key, value in pairs:
        need(key not in out, "DUPLICATE_JSON_KEY")
        out[key] = value
    return out


def parse(raw):
    def bad(token):
        raise ValueError("NONFINITE_JSON_TOKEN:" + token)
    return json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=unique, parse_constant=bad)


def signature(s):
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns,
            s.st_mode, s.st_uid, s.st_gid, s.st_nlink]


def private_regular(s):
    return stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and s.st_uid == os.geteuid() and not (s.st_mode & 0o077)


def write_once(path, raw):
    with path.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    need(path.read_bytes() == raw, "RETAINED_OUTPUT_READBACK")
    return {"file": path.name, "bytes": len(raw), "sha256": sha(raw)}


def pointer(key):
    return str(key).replace("~", "~0").replace("/", "~1")


def walk(value, counters):
    # An explicit stack prevents recursive traversal from expanding the domain.
    stack = [("", value, 0)]
    nodes = []
    while stack:
        path, item, depth = stack.pop()
        counters["nodes"] += 1
        need(counters["nodes"] <= MAX_NODES and depth <= MAX_DEPTH, "JSON_WALK_BOUND")
        need(type(item) in (dict, list, str, int, float, bool, type(None)), "JSON_TYPE")
        if type(item) is float:
            need(math.isfinite(item), "NONFINITE_PARSED_FLOAT")
        if type(item) is int:
            need(item.bit_length() <= 4096, "JSON_INTEGER_BOUND")
        nodes.append((path, item))
        if type(item) is dict:
            for key, child in reversed(list(item.items())):
                stack.append((path + "/" + pointer(key), child, depth + 1))
        elif type(item) is list:
            for i in range(len(item) - 1, -1, -1):
                stack.append((path + "/" + str(i), item[i], depth + 1))
    return nodes


def scalar_summary(value):
    if type(value) is str:
        raw = value.encode("utf-8")
        return {"type": "str", "utf8_bytes": len(raw), "sha256": sha(raw)}
    if type(value) in (int, float, bool, type(None)):
        return {"type": type(value).__name__, "value": value}
    return {"type": type(value).__name__, "items": len(value)}


def timestamp_key(key):
    return key in {"timestamp", "time", "ts", "event_time", "created_at", "observed_at"} or key.endswith(("_ms", "_timestamp", "_time", "_at"))


def describe_selected(nodes, identity_values):
    identities, fields, times, features, arrays = [], [], [], [], []
    field_count = 0
    for path, node in nodes:
        if type(node) is list and len(node) == 768:
            arrays.append({"path": path, "length": 768,
                           "all_finite_json_numbers_excluding_bool": all(type(x) in (int, float) and
                               (type(x) is int or math.isfinite(x)) for x in node),
                           "canonical_sha256": sha(canonical(node)),
                           "qualified_frozen_Laya_feature_tensor": False})
        if type(node) is not dict:
            continue
        for key, value in node.items():
            here = path + "/" + pointer(key)
            if key in IDENTITY_KEYS and type(value) is str and value in identity_values.get(key, set()):
                identities.append({"path": here, "field": key, "value": value})
            if key in DESCRIPTIVE_KEYS and type(value) not in (dict, list):
                fields.append({"path": here, "field": key, "value": value, "type": type(value).__name__})
            if timestamp_key(key) and type(value) not in (dict, list):
                times.append({"path": here, "value": value, "type": type(value).__name__,
                              "semantics": "stored field only; not inferred execution or holding time"})
            if FEATURE_KEY.search(key):
                features.append({"path": here, "field": key, "value_summary": scalar_summary(value),
                                 "artifact_followed": False, "numerical_feature_profile_verified": False})
            field_count += int(key in DESCRIPTIVE_KEYS or key in IDENTITY_KEYS or timestamp_key(key) or bool(FEATURE_KEY.search(key)))
            need(field_count <= MAX_SELECTED_FIELDS, "SELECTED_FIELD_BOUND")
    return {"identity_matches": identities, "descriptive_fields": fields, "stored_time_fields": times,
            "feature_named_fields": features, "arrays_of_length_768": arrays}


def observe_prefix(target, raw, out, observed):
    need(raw.endswith(b"\n"), "PREFIX_FINAL_NEWLINE")
    need(sha(raw) == target["prefix"]["sha256"], "CLAIMED_PREFIX_SHA_MISMATCH")
    need(len(raw) == target["prefix"]["bytes"], "CLAIMED_PREFIX_EXTENT_MISMATCH")
    ids = {"request_id": {target["request_id"]}, "input_id": {target["input_id"]},
           "forecast_id": {target["forecast_id"]}, "candidate_id": {target["forecast_id"]},
           "open_command_id": {target["open_command_id"]}, "command_id": set(target["command_ids"])}
    counters = {"lines": 0, "nodes": 0, "dictionary_canonicalizations": 0, "canonical_bytes": 0}
    observed["parse_counters"] = counters
    observed["selected_records"] = []
    observed["all_record_index"] = []
    requests, forecasts = [], []
    forecast_bytes = None
    offset = 0
    for line in raw.splitlines(keepends=True):
        counters["lines"] += 1
        need(counters["lines"] <= MAX_LINES, "JSONL_LINE_BOUND")
        start, offset = offset, offset + len(line)
        record = parse(line)
        need(type(record) is dict, "JSONL_RECORD_NOT_OBJECT")
        nodes = walk(record, counters)
        root_can = canonical(record)
        record_pin = {"line": counters["lines"], "start": start, "end": offset,
                      "raw_line_sha256": sha(line), "canonical_record_sha256": sha(root_can),
                      "kind": scalar_summary(record.get("kind")), "top_level_fields": sorted(record)}
        observed["all_record_index"].append(record_pin)
        request_here = record.get("kind") == "REQUEST" and type(record.get("data")) is dict and record["data"].get("request_id") == target["request_id"]
        if request_here:
            requests.append((record_pin, record["data"]))
        matched_forecasts = []
        for path, node in nodes:
            if type(node) is not dict:
                continue
            blob = canonical(node)
            counters["dictionary_canonicalizations"] += 1
            counters["canonical_bytes"] += len(blob)
            need(counters["dictionary_canonicalizations"] <= MAX_DICTIONARIES and
                 counters["canonical_bytes"] <= MAX_CANONICAL_BYTES, "CANONICAL_SEARCH_BOUND")
            if sha(blob) == target["forecast_id"]:
                need(forecast_bytes is None or forecast_bytes == blob, "CONFLICTING_FORECAST_OBJECT_BYTES")
                forecast_bytes = blob
                match = {"line": counters["lines"], "path": path, "canonical_bytes": len(blob),
                         "canonical_sha256": sha(blob), "record_raw_sha256": record_pin["raw_line_sha256"]}
                forecasts.append(match)
                matched_forecasts.append(match)
        id_hit = any(type(node) is dict and any(key in ids and type(value) is str and value in ids[key]
                     for key, value in node.items()) for _, node in nodes)
        if request_here or matched_forecasts or id_hit:
            summary = describe_selected(nodes, ids)
            observed["selected_records"].append({**record_pin, "exact_request_match": request_here,
                "forecast_digest_occurrences": matched_forecasts, **summary})
    need(offset == len(raw), "JSONL_COVERAGE")
    observed["request"] = {"matching_record_count": len(requests), "exactly_one": len(requests) == 1,
                           "digest_matches_input_id": False, "prompt_matches_claimed_sha256": False,
                           "instrument_matches_episode": False, "model_id_matches_behavior_claim": False}
    if len(requests) == 1:
        rec_pin, request = requests[0]
        blob = canonical(request)
        prompt = request.get("prompt")
        q = observed["request"]
        q.update(record=rec_pin, recovered_object=write_once(out / (str(target["index"]) + ".REQUEST_OBJECT.private.json"), blob + b"\n"),
                 canonical_sha256=sha(blob), digest_matches_input_id=sha(blob) == target["input_id"],
                 prompt_matches_claimed_sha256=type(prompt) is str and sha(prompt.encode("utf-8")) == target["prompt_sha256"],
                 instrument=request.get("instrument"), instrument_matches_episode=request.get("instrument") == target["instrument"],
                 model_id_matches_behavior_claim=request.get("model_id") == target["behavior_model_id"],
                 actual_started_at_ms=request.get("started_at_ms"),
                 started_at_ms_is_integer=type(request.get("started_at_ms")) is int,
                 default_EUR_USD_profile_instrument_matches=request.get("instrument") == "EUR.USD")
    observed["forecast"] = {"matching_dict_occurrences": forecasts, "matching_dict_occurrence_count": len(forecasts),
                            "canonical_object_recovered": forecast_bytes is not None,
                            "search_domain": "All JSON dictionary nodes of all strict JSONL records in this one pinned prefix, within fixed structural bounds; no parsing embedded JSON strings.",
                            "absence_is_global_artifact_absence": False,
                            "producer_returned_object_semantics_or_signature_verified": False}
    if forecast_bytes is not None:
        observed["forecast"]["recovered_object"] = write_once(out / (str(target["index"]) + ".FORECAST_OBJECT.private.json"), forecast_bytes + b"\n")
    observed["data_interpretation_complete"] = True
    observed["input_content_bound_to_claim"] = all(observed["request"][k] for k in
        ("exactly_one", "digest_matches_input_id", "prompt_matches_claimed_sha256", "instrument_matches_episode", "model_id_matches_behavior_claim"))
    observed["qualified_768_feature_tensor_count"] = 0
    observed["profile_instrument_mismatch_preserved"] = target["instrument"] != "EUR.USD"
    observed["original_producer_helper_not_imported_or_reverified"] = True
    observed["authenticated_closed_episode_or_policy_effect_proven"] = False


def read_one(target, out, evidence):
    p = target["prefix"]
    record = {"index": target["index"], "original_path": p["path"], "expected_prefix": p,
              "read_bytes": 0, "before": None, "after_fd": None, "after_path": None,
              "stable_read_version": False, "original_suffix_read": False, "error": None}
    evidence.append(record)
    fd = None
    raw = bytearray()
    retained = out / (str(target["index"]) + ".PREFIX.private.jsonl")
    try:
        before = os.lstat(p["path"])
        record["before"] = signature(before)
        need(private_regular(before), "PRIVATE_REGULAR_UNIQUE_OWNER_FILE_REQUIRED")
        need(before.st_size >= p["bytes"], "FILE_SHORTER_THAN_PREFIX")
        fd = os.open(p["path"], os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
        need(signature(os.fstat(fd)) == signature(before), "OPEN_IDENTITY_CHANGED")
        with retained.open("xb") as saved:
            while len(raw) < p["bytes"]:
                block = os.read(fd, min(65536, p["bytes"] - len(raw)))
                need(bool(block), "SHORT_PREFIX_READ")
                raw.extend(block)
                record["read_bytes"] = len(raw)
                saved.write(block)
            saved.flush()
            os.fsync(saved.fileno())
        after_fd = os.fstat(fd)
        after_path = os.lstat(p["path"])
        record.update(after_fd=signature(after_fd), after_path=signature(after_path),
                      stable_read_version=signature(before) == signature(after_fd) == signature(after_path))
        need(record["stable_read_version"], "PREFIX_READ_VERSION_CHANGED")
    finally:
        if fd is not None:
            os.close(fd)
        record["read_bytes"] = len(raw)
        record["actual_prefix_sha256"] = sha(raw)
        record["complete_declared_length"] = len(raw) == p["bytes"]
        record["claimed_prefix_sha_matches"] = sha(raw) == p["sha256"]
        if retained.exists():
            data = retained.read_bytes()
            record["retained_raw_prefix"] = {"file": retained.name, "bytes": len(data), "sha256": sha(data)}
            need(data == bytes(raw), "RETAINED_PREFIX_READBACK")
    return bytes(raw), record


def main():
    if sys.flags.optimize != 0:
        raise RuntimeError("PYTHON_OPTIMIZE_FORBIDDEN")
    work = Path(__file__).resolve().parent
    out = work / "actual_v1" / "raw"
    result = {"schema": "hepta.fixed-declared-prefix-observation.v1", "status": "FAILED",
              "data_observation_complete": False, "read_evidence": [], "targets": [], "error": None,
              "original_source_data_paths_opened_maximum": 2, "atomic_cross_file_snapshot": False,
              "new_reward_or_DB_reads": 0, "models_loaded": 0, "forward_calls": 0, "training_calls": 0,
              "policy_DP_calls": 0, "producer_functions_called": 0, "feature_artifact_paths_followed": 0,
              "ACT40_join_performed": False, "economic_or_model_effect_certified": False}
    try:
        need(len(sys.argv) == 1, "NO_DYNAMIC_ARGUMENTS")
        need(out.is_dir() and not out.is_symlink() and not (out.stat().st_mode & 0o077), "OWNED_PRIVATE_OUTPUT_REQUIRED")
        claims_raw = (work / "CLAIMS.private.json").read_bytes()
        need(sha(claims_raw) == CLAIMS_SHA, "FIXED_CLAIMS_CHANGED")
        claims = parse(claims_raw)
        targets = claims["targets"]
        need(len(targets) == 2 and [x["index"] for x in targets] == [0, 1], "TWO_FIXED_TARGETS")
        need([x["prefix"]["bytes"] for x in targets] == EXTENTS and [x["prefix"]["sha256"] for x in targets] == PREFIX_SHAS,
             "FIXED_PREFIX_EXTENTS_OR_DIGESTS_CHANGED")
        need(sum(EXTENTS) == MAX_DATA and len({x["prefix"]["path"] for x in targets}) == 2, "FIXED_TOTAL")
        for target in targets:
            observed = {"index": target["index"], "reward_id": target["reward_id"], "episode_id": target["episode_id"],
                        "data_interpretation_complete": False, "error": None}
            result["targets"].append(observed)
            try:
                raw, record = read_one(target, out, result["read_evidence"])
                observe_prefix(target, raw, out, observed)
            except Exception as exc:
                observed["error"] = type(exc).__name__ + ":" + str(exc)
                if len(result["read_evidence"]) > target["index"]:
                    result["read_evidence"][target["index"]]["error"] = observed["error"]
        need(len(result["targets"]) == 2 and all(x["data_interpretation_complete"] and x["error"] is None for x in result["targets"]),
             "ONE_OR_MORE_FIXED_TARGET_OBSERVATIONS_INCOMPLETE")
        result["data_observation_complete"] = True
        result["status"] = "COMPLETE_BOUNDED_READONLY_OBSERVATION_NOT_EFFECT_CERTIFICATE"
    except BaseException as exc:
        result["error"] = type(exc).__name__ + ":" + str(exc)
    finally:
        for rec in result["read_evidence"]:
            try:
                sig = signature(os.lstat(rec["original_path"]))
                rec["final_independent_path_signature"] = sig
                rec["same_independent_version_at_end"] = sig == rec["before"]
            except OSError as exc:
                rec["same_independent_version_at_end"] = False
                rec["final_path_error"] = type(exc).__name__ + ":" + str(exc)
        result["total_original_prefix_bytes_read"] = sum(r["read_bytes"] for r in result["read_evidence"])
        result["all_independent_versions_stable"] = len(result["read_evidence"]) == 2 and all(
            r["stable_read_version"] and r.get("same_independent_version_at_end") for r in result["read_evidence"])
        result["source_sha256"] = sha(Path(__file__).read_bytes())
        result["claims_sha256"] = CLAIMS_SHA
        result["python"] = {"version": sys.version, "executable": sys.executable, "flags": str(sys.flags)}
        ru = resource.getrusage(resource.RUSAGE_SELF)
        result["prefix_self_CPU_seconds"] = ru.ru_utime + ru.ru_stime
        result["prefix_entry_wall_seconds"] = time.monotonic() - ENTRY
        print(json.dumps(result, ensure_ascii=True, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result["data_observation_complete"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
