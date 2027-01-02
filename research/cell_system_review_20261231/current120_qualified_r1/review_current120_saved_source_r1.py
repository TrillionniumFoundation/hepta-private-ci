#!/usr/bin/env python3
"""Read-only reconciliation of the saved Current120 R1 source observations.

No candidate imports, compilation, tests, network, repository fetch or subprocess.
Unchanged baseline contents are not present in this evidence ZIP: their complete
saved identity rows are compared, not misrepresented as a fresh checkout read.
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
import resource
import time
import zipfile

ARCHIVE_SIZE = 9_494_713
ARCHIVE_SHA = "b258465c9e2c4b12af8a38adfc2d003bfb2e77301dcc5fc9f236f35746ce2dc8"
CAPSULE_SIZE = 1_763_815
CAPSULE_SHA = "b1864a256d3bbf390c23c4ff63e9a24b9290c88b7b2377d0ef4cece12866bf88"
EXPECTED_SOURCE_DIGEST = "16f39fdb809b35bd8b79a3362b9e81d0d3638fd27a978080fa93e71388f8a555"
FIELDS = {"path", "bytes", "sha256", "git_blob", "mode"}

def require(condition, message):
    if not condition:
        raise AssertionError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def fingerprint(raw):
    return {
        "bytes": len(raw),
        "sha256": sha(raw),
        "git_blob": hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
    }

def row_map(rows, label):
    require(type(rows) is list, label + ": not a list")
    result = {}
    for row in rows:
        require(type(row) is dict and set(row) == FIELDS, label + ": row fields")
        path = row["path"]
        require(type(path) is str and path and not path.startswith("/")
                and ".." not in pathlib.PurePosixPath(path).parts, label + ": path")
        require(path not in result, label + ": duplicate path")
        require(type(row["bytes"]) is int and row["bytes"] >= 0, label + ": length")
        require(type(row["sha256"]) is str and re.fullmatch("[0-9a-f]{64}", row["sha256"]), label + ": SHA")
        require(type(row["git_blob"]) is str and re.fullmatch("[0-9a-f]{40}", row["git_blob"]), label + ": blob")
        require(row["mode"] in {"100644", "100755", "120000"}, label + ": mode")
        result[path] = row
    require(list(result) == sorted(result), label + ": row order")
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=pathlib.Path)
    parser.add_argument("capsule", type=pathlib.Path)
    parser.add_argument("result", type=pathlib.Path)
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024 * 1024,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (45, 50))
    started = time.monotonic()
    archive_raw = args.archive.read_bytes()
    capsule_raw = args.capsule.read_bytes()
    require(len(archive_raw) == ARCHIVE_SIZE and sha(archive_raw) == ARCHIVE_SHA, "archive identity")
    require(len(capsule_raw) == CAPSULE_SIZE and sha(capsule_raw) == CAPSULE_SHA, "capsule identity")
    capsule = json.loads(capsule_raw)
    require(capsule["fixed_source_commit"] == "da321d218b4bb5444322873aa05080b9a8cb50c5", "base commit")
    require(capsule["fixed_codex_tree"] == "bc6bfdf1f5be91ebd688dc77a025228402d74afb", "base codex tree")
    require(capsule["count"] == len(capsule["files"]) == 120, "capsule count")
    with zipfile.ZipFile(args.archive) as archive:
        infos = archive.infolist()
        names = [i.filename for i in infos]
        require(len(names) == len(set(names)) == 117, "ZIP member count or duplicate")
        require(all(not n.startswith("/") and ".." not in pathlib.PurePosixPath(n).parts for n in names), "unsafe ZIP name")
        require(archive.testzip() is None, "ZIP CRC")
        def raw(suffix):
            found = [n for n in names if n.endswith("/" + suffix)]
            require(len(found) == 1, "ambiguous or missing member: " + suffix)
            return archive.read(found[0])
        def obj(suffix):
            return json.loads(raw(suffix))
        baseline_rows = obj("SOURCE_BASELINE.json")
        expected_rows = obj("SOURCE_EXPECTED.json")
        baseline = row_map(baseline_rows, "baseline")
        expected = row_map(expected_rows, "expected")
        require(len(baseline) == 56_418 and len(expected) == 56_493, "source counts")
        rebuilt = dict(baseline)
        overlay_paths = set()
        changes = collections.Counter()
        overlay_byte_count = 0
        candidate_modes = collections.Counter()
        for entry in capsule["files"]:
            path = entry["path"]
            require(path not in overlay_paths and path.startswith("codex-rs/"), "overlay path")
            overlay_paths.add(path)
            content = entry["content"]
            require(type(content) is str, "overlay content")
            encoded = content.encode("utf-8")
            identity = fingerprint(encoded)
            candidate = entry["candidate"]
            require(set(candidate) == {"bytes", "sha256", "git_blob", "mode"}, "candidate identity fields")
            require(all(candidate[k] == identity[k] for k in identity), "candidate contents: " + path)
            require(candidate["mode"] in {"100644", "100755"}, "candidate mode")
            candidate_modes[candidate["mode"]] += 1
            overlay_byte_count += len(encoded)
            before = entry["before"]
            if before is None:
                require(entry["action"] == "add" and path not in baseline, "add before: " + path)
                changes["added"] += 1
            else:
                require(entry["action"] == "modify" and path in baseline, "modify before: " + path)
                require(before == {k: baseline[path][k] for k in ("bytes", "sha256", "git_blob", "mode")}, "exact before: " + path)
                changes["modified"] += 1
            rebuilt[path] = {"path": path, **candidate}
        require(rebuilt == expected, "complete baseline-plus-overlay identity map")
        require([rebuilt[p] for p in sorted(rebuilt)] == expected_rows, "complete ordered expected rows")
        unchanged = set(baseline) - overlay_paths
        require(all(baseline[p] == expected[p] for p in unchanged), "unlisted tracked path changed")
        require(not (set(baseline) - set(expected)), "baseline path removed")
        digest = sha(json.dumps(expected_rows, sort_keys=True).encode())
        require(digest == EXPECTED_SOURCE_DIGEST, "original source_guard serialization")
        source_records = sorted(n for n in names if n.endswith(".source.json"))
        require(source_records, "source records missing")
        observations = []
        for name in source_records:
            data = archive.read(name)
            observed = json.loads(data)
            require(observed == {"all_source_bytes_checked": True, "files": len(expected), "sha256": digest}, "source observation: " + name)
            observations.append({"name": pathlib.PurePosixPath(name).name, "bytes": len(data), "sha256": sha(data)})
        binding = obj("SOURCE_BINDING.json")
        require(binding["capsule_sha256"] == CAPSULE_SHA and binding["overlay_count"] == 120, "source binding overlay")
        require(binding["fixed_commit"] == capsule["fixed_source_commit"] and binding["fixed_codex_tree"] == capsule["fixed_codex_tree"], "source binding baseline")
        source_bytes = sum(r["bytes"] for r in expected_rows)
        require(binding["source_file_count"] == len(expected) and binding["source_bytes"] == source_bytes and binding["all_unlisted_tracked_paths_preserved"] is True, "source binding aggregate")

        listing_raw = raw("gate/list_neuron.stdout")
        listing = json.loads(listing_raw)
        selected, excluded, ignored = [], [], []
        all_cases = 0
        for binary_id, suite in sorted(listing["rust-suites"].items()):
            require(suite["binary-id"] == binary_id and suite["status"] == "listed", "listing suite")
            for name, case in sorted(suite["testcases"].items()):
                all_cases += 1
                item = {"binary_id": binary_id, "name": name}
                require(type(case["ignored"]) is bool, "ignored type")
                if case["ignored"]:
                    ignored.append(item)
                elif case["filter-match"]["status"] == "matches":
                    selected.append(item)
                else:
                    require(case["filter-match"] == {"status": "mismatch", "reason": "expression"}, "filter boundary")
                    excluded.append(item)
        require(listing["test-count"] == all_cases == 590, "complete Neuron listing")
        require((len(selected), len(excluded), len(ignored)) == (4, 585, 1), "Neuron listing classification")
        inventory = obj("gate/list_neuron.inventory.private.json")
        require(inventory["cases"] == selected and inventory["excluded_by_expression"] == excluded and inventory["ignored_by_nextest"] == ignored, "saved inventory matching")
        require(inventory["summary_skipped_count"] == len(excluded) + len(ignored), "skipped count")
        require(inventory["listing_bytes"] == len(listing_raw) and inventory["listing_sha256"] == sha(listing_raw), "listing identity")
        unit_raw = raw("UNIT.stdout").decode("utf-8")
        unit = dict(line.split("=", 1) for line in unit_raw.splitlines())
        require(unit["MemoryPeak"] == "[not set]" and unit["CPUUsageNSec"] == "[not set]", "unset unit measurements")
        outer = obj("OUTER_RESULT.json")
        require(outer["unit_properties"]["MemoryPeak"] == unit["MemoryPeak"] and outer["unit_properties"]["CPUUsageNSec"] == unit["CPUUsageNSec"], "unit original agreement")
        result = {
            "schema": "hepta.current120.r1.independent-saved-source-review.v1",
            "status": "passed",
            "archive": {"bytes": ARCHIVE_SIZE, "sha256": ARCHIVE_SHA, "members": len(infos), "all_crc_checked": True},
            "capsule": {"bytes": CAPSULE_SIZE, "sha256": CAPSULE_SHA, "content_files_rehashed": len(overlay_paths), "content_bytes_rehashed": overlay_byte_count, "candidate_modes": dict(candidate_modes)},
            "baseline_observed_files": len(baseline),
            "overlay_added": changes["added"],
            "overlay_modified": changes["modified"],
            "unlisted_baseline_rows_exactly_preserved": len(unchanged),
            "expected_files": len(expected),
            "expected_observed_bytes": source_bytes,
            "complete_identity_fields_compared": ["path", "bytes", "sha256", "git_blob", "mode"],
            "source_guard_serialization": "sha256(json.dumps(SOURCE_EXPECTED_rows, sort_keys=True).encode())",
            "source_guard_digest": digest,
            "source_observation_count_derived_from_original_members": len(observations),
            "source_observations": observations,
            "neuron_listing": {"all_cases": all_cases, "selected": len(selected), "filtered_by_expression": len(excluded), "ignored_by_nextest": ignored, "listing_is_not_execution": True},
            "measured_resources": {"MemoryPeak": None, "CPUUsageNSec": None, "original_values": {"MemoryPeak": unit["MemoryPeak"], "CPUUsageNSec": unit["CPUUsageNSec"]}},
            "scope": {
                "all_baseline_saved_rows_compared": True,
                "all_120_overlay_content_bytes_independently_rehashed": True,
                "unchanged_baseline_contents_present_in_zip": False,
                "fresh_checkout_or_baseline_content_rehash_claimed": False,
                "stderr_size_is_not_descendant_RSS": True,
                "new_candidate_imports": 0,
                "new_compiles": 0,
                "new_tests": 0,
                "new_native_calls": 0,
                "new_network_calls": 0,
                "junit_and_compile_gate_reexecution": False
            },
            "elapsed_seconds": time.monotonic() - started,
        }
    require(args.archive.stat().st_size == ARCHIVE_SIZE and sha(args.archive.read_bytes()) == ARCHIVE_SHA, "archive changed during read")
    require(args.capsule.stat().st_size == CAPSULE_SIZE and sha(args.capsule.read_bytes()) == CAPSULE_SHA, "capsule changed during read")
    result["inputs_unchanged_before_after"] = True
    raw_result = (json.dumps(result, sort_keys=True, indent=2) + "\n").encode()
    with args.result.open("xb") as stream:
        stream.write(raw_result)
        stream.flush()
        import os
        os.fsync(stream.fileno())
    print(json.dumps({"status": result["status"], "result": fingerprint(raw_result), "source_files": len(expected), "records": len(observations), "new_candidate_executions": 0}))

if __name__ == "__main__":
    main()
