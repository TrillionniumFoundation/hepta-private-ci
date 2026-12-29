"""Independent stdlib readback of retained timing records; executes no model."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import time
import zipfile


EXPECTED_ARCHIVE = "dd0ad410733be780c62b23d898e37d3c1c6a08152dc9a2603703d74f6fdf8ce4"
EXPECTED_MANIFEST = "74895061324986379d43e5321970644b6f0f87fd8bcdd4306f99379a15e4f917"
EXPECTED_SUMMARY = "2892bba655a385024942ba8d7a08c217b582df1cab2b3123620b9befceaef2b6"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def independent_statistics(values):
    ordered = sorted(values)
    n = len(ordered)
    require(n > 0, "Empty timing group")
    middle = (ordered[(n-1)//2] + ordered[n//2])/2
    result = {"count": n, "minimum_ns": ordered[0], "maximum_ns": ordered[-1],
              "mean_ns": sum(ordered)/n, "median_ns": middle}
    for percentile in (90, 95, 99):
        rank = (percentile*n + 99)//100
        result[f"p{percentile}_ns"] = ordered[rank-1]
    return result


def verify(archive):
    require(digest(archive.read_bytes()) == EXPECTED_ARCHIVE, "Archive identity differs")
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        require(len(names) == len(set(names)), "Duplicate archive names")
        raw = z.read("MANIFEST.json")
        require(digest(raw) == EXPECTED_MANIFEST, "Manifest identity differs")
        manifest = json.loads(raw)
        require(set(names) == set(manifest["files"]) | {"MANIFEST.json"}, "Archive membership differs")
        verified_bytes = 0
        for name, expected in manifest["files"].items():
            data = z.read(name)
            require({"bytes": len(data), "sha256": digest(data)} == expected,
                    "Retained member identity differs: " + name)
            verified_bytes += len(data)
        raw_summary = z.read("COST_SUMMARY.json")
        require(digest(raw_summary) == EXPECTED_SUMMARY, "Summary identity differs")
        summary = json.loads(raw_summary)
        require(summary["complete"] is True, "Summary is incomplete")
        data_groups = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
        physical = {"native": Counter(), "python": Counter()}
        totals = Counter()
        qualification_count = 0
        panels = []
        fingerprints_checked = 0
        for name in sorted(n for n in names if n.startswith("measurement_first_v2/")
                           and n.endswith("/rows.jsonl")):
            panel = name.split("/")[1]
            native = panel == "native"
            qname = f"qualification_first_v2/{panel}/rows.jsonl"
            expected_cases = 2560 if native else 256
            qrows = {}
            with z.open(qname) as stream:
                for line in stream:
                    row = json.loads(line)
                    key = row["case_id"] if native else row["row"]
                    require(key not in qrows and row["phase"] == "qualify", "Invalid first qualification")
                    qrows[key] = row
                    qualification_count += 1
            require(set(qrows) == set(range(expected_cases)), "Incomplete first qualification")
            seen = set()
            panel_counts = Counter()
            with z.open(name) as stream:
                for line in stream:
                    row = json.loads(line)
                    case = row["case_id"] if native else row["row"]
                    sweep = row["sweep"]
                    require(type(sweep) is int and 0 <= sweep < 22, "Undeclared sweep")
                    require(type(case) is int and case in qrows, "Undeclared case")
                    require((sweep, case) not in seen, "Repeated measured case")
                    seen.add((sweep, case))
                    require(row["phase"] == "measure" and row["warmup"] is (sweep < 2),
                            "Timing split or phase differs")
                    first = qrows[case]
                    fields = ("result_sha256", "model", "mode", "row", "counts") if native else (
                        "model_result_sha256", "png_sha256", "token_sha256", "panel", "counts")
                    for field in fields:
                        require(row[field] == first[field], "First-result linkage differs: " + field)
                    fingerprints_checked += 1
                    kind = "warmup" if sweep < 2 else "measured"
                    totals["all_rows"] += 1
                    totals[kind + "_rows"] += 1
                    panel_counts[kind] += 1
                    family = "native" if native else "python"
                    for field, count in row["counts"].items():
                        require(type(count) is int and count >= 0, "Invalid physical count")
                        physical[family][field] += count
                    label = f"native_model{row['model']}_mode{row['mode']}" if native else panel
                    metrics = tuple(summary["groups"][label][kind])
                    require(all(type(row[k]) is int and row[k] >= 0 for k in metrics), "Invalid timer")
                    if native:
                        require(row["call_and_drop_ns"] == row["call_ns"] + row["drop_ns"],
                                "Native component addition differs")
                    else:
                        require(row["component_sum_ns"] == sum(row[k] for k in (
                            "model_ns", "encode_ns", "decode_ns", "token_format_ns", "drop_ns")),
                            "Python component addition differs")
                    for metric in metrics:
                        data_groups[label][kind][metric].append(row[metric])
            require(len(seen) == 22*expected_cases, "Incomplete sweep-case Cartesian product")
            panels.append({"panel": panel, "cases": expected_cases, "sweeps": 22,
                           "qualification_rows": len(qrows), **dict(panel_counts)})
        require(dict(totals) == summary["totals"], "Aggregate cardinalities differ")
        require({k: dict(v) for k, v in physical.items()} == summary["physical_counts_including_warmups"],
                "Physical count totals differ")
        require(set(data_groups) == set(summary["groups"]), "Declared timing groups differ")
        distributions = 0
        for label, phases in data_groups.items():
            for kind, metrics in phases.items():
                for metric, values in metrics.items():
                    actual = independent_statistics(values)
                    expected = summary["groups"][label][kind][metric]
                    require(actual == expected, f"Retained distribution differs: {label}/{kind}/{metric}")
                    distributions += 1
        require(qualification_count == 5632, "Qualification count differs")
        require(len(panels) == 13 and distributions == 316, "Protocol groups differ")
        return {"schema": "hepta.cost.root-retained-readback.v1", "status": "passed",
                "archive_sha256": EXPECTED_ARCHIVE, "manifest_sha256": EXPECTED_MANIFEST,
                "summary_sha256": EXPECTED_SUMMARY, "members_verified": len(manifest["files"]),
                "payload_bytes_verified": verified_bytes, "first_qualification_rows": qualification_count,
                "timing_totals": dict(totals), "first_result_linkages_checked": fingerprints_checked,
                "distributions_recomputed": distributions, "statistic_fields_per_distribution": 8,
                "physical_counts_including_warmups": {k: dict(v) for k, v in physical.items()},
                "panels": panels, "new_model_calls": 0, "new_codec_calls": 0,
                "new_tests_or_compiler_calls": 0, "scientific_module_imports": 0,
                "scope": ["Read retained archive bytes and all first qualification/timing rows.",
                          "Recompute counts, exact row membership, first-result hash linkage and descriptive statistics.",
                          "No independent reexecution of models, codecs, quality or hardware timing.",
                          "Complete original archive is owner Library material; tested binary retains build paths."]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.perf_counter()
    result = verify(args.archive)
    result["readback_wall_seconds"] = time.perf_counter()-started
    with args.output.open("x") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps({k: result[k] for k in ("status", "members_verified", "first_qualification_rows",
                     "timing_totals", "first_result_linkages_checked", "distributions_recomputed",
                     "new_model_calls", "readback_wall_seconds")}))


if __name__ == "__main__":
    main()
