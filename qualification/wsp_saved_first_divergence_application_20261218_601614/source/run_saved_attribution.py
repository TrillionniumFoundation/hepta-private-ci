"""One source-bound saved A3/BP4 attribution; no new quality measurement."""
import argparse
import datetime
import gzip
import json
import os
import resource
import sys
import time
import traceback
from fractions import Fraction as F
from pathlib import Path

from fit53_saved_importer import Reader, LAWS, analyze_world, need, sha
from saved_policy_defect_decomposition import encoded


def save(path, value):
    raw = (json.dumps(encoded(value), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    if str(path).endswith(".gz"):
        raw = gzip.compress(raw, mtime=0)
    with path.open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    return {"path": path.name, "bytes": len(raw), "sha256": sha(raw)}


def aggregate(rows):
    by_law = {}
    for name in LAWS:
        root_changes = [row["laws"][name]["root_delta"] for row in rows]
        pair_sums, tick_sums = {}, {}
        negative, positive = F(0), F(0)
        frontier_count = 0
        for row in rows:
            for point in row["laws"][name]["frontier"]:
                contribution = point["root_contribution"]
                key = str(point["left_action"]) + "->" + str(point["right_action"])
                tick = str(point["tick"])
                pair_sums[key] = pair_sums.get(key, F(0)) + contribution
                tick_sums[tick] = tick_sums.get(tick, F(0)) + contribution
                negative += min(F(0), contribution)
                positive += max(F(0), contribution)
                frontier_count += 1
        total = sum(root_changes, F(0))
        need(sum(pair_sums.values(), F(0)) == total == negative + positive,
             "aggregate exact root decomposition")
        by_law[name] = {"worlds": len(rows), "negative_roots": sum(x < 0 for x in root_changes),
                        "equal_roots": sum(x == 0 for x in root_changes),
                        "positive_roots": sum(x > 0 for x in root_changes),
                        "root_sum_exact": total, "root_mean_exact": total / len(rows),
                        "frontier_state_records": frontier_count,
                        "negative_contribution_sum": negative, "positive_contribution_sum": positive,
                        "by_first_action_pair": pair_sums, "by_first_tick": tick_sums}
    return by_law


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", required=True)
    parser.add_argument("--protocol-sha256", required=True)
    args = parser.parse_args()
    raw = Path(args.protocol).read_bytes()
    need(sha(raw) == args.protocol_sha256, "frozen new protocol identity")
    protocol = json.loads(raw)
    need(protocol["schema"] == "hepta.fit53.saved-first-divergence-application.v1", "protocol schema")
    need(protocol["scope"] in ("iid45", "all161"), "fixed exposed design scope")
    source_root = Path(__file__).resolve().parent
    need(set(protocol["source_pins"]) == {"fit53_saved_importer.py", "saved_policy_defect_decomposition.py",
                                         "run_saved_attribution.py"}, "complete executable source closure")
    for name, pin in protocol["source_pins"].items():
        source = (source_root / name).read_bytes()
        need(len(source) == pin["bytes"] and sha(source) == pin["sha256"], "source identity " + name)
    original_root = Path(protocol["input_root"]).resolve()
    out = Path(protocol["output_root"]).resolve()
    need(not out.is_relative_to(original_root) and not original_root.is_relative_to(out),
         "separate immutable input and output roots")
    out.mkdir(parents=True, exist_ok=False)
    save(out / "CLAIM.json", {"protocol_sha256": args.protocol_sha256,
                              "utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
                              "scientific_actor_calls": 0, "entropy": 0})
    started, cpu = time.perf_counter(), time.process_time()
    reader, rows, pins = None, [], []
    counts = {"saved_argmax_checks": 0, "raw_graph_action_rows": 0, "raw_graph_edge_records": 0,
              "saved_bellman_substitutions": 0, "new_shared_prefix_mass_updates": 0,
              "new_Actor": 0, "new_head_forward": 0, "new_policy_value_DP": 0,
              "new_optimizer": 0, "new_solver": 0, "new_world_sampling": 0, "entropy": 0}
    try:
        reader = Reader(original_root, protocol["input_manifest"], protocol["input_manifest_sha256"])
        index = reader.obj("SANITIZED_WORLD_INDEX.json")
        items = index["worlds"]
        need(len(items) == 161 and sum(x["states"] for x in items) == 71433, "full exposed161 design index")
        need(len({x["key"] for x in items}) == len(items), "unique indexed world keys")
        if protocol["scope"] == "iid45":
            items = [x for x in items if x["key"] == "iid_45"]
            need(len(items) == 1 and items[0]["states"] == 206
                 and items[0]["stratum"] == "new128", "predeclared iid45 case")
        for item in items:
            need(time.perf_counter() - started < protocol["limits"]["wall_seconds"], "attribution wall budget")
            row = analyze_world(reader, item)
            rows.append(row)
            for key, value in row["counts"].items():
                counts[key] += value
            pins.append(save(out / (item["key"] + ".private.json.gz"), row))
        summary = {"status": "COMPLETE_SAVED_POLICY_ATTRIBUTION", "direction": "BP4 minus A3",
                   "scope": protocol["scope"], "worlds": len(rows), "states": sum(r["states"] for r in rows),
                   "laws": aggregate(rows), "counts": counts,
                   "interpretation": "Exact fixed-policy saved-value attribution, not new model quality or unique weight causation",
                   "iid45": next((r for r in rows if r["world"] == "iid_45"), None)}
        code = 0
    except BaseException as exc:
        summary = {"status": "FAILED_PRESERVED", "error": repr(exc), "traceback": traceback.format_exc(),
                   "scope": protocol["scope"], "completed_worlds": len(rows), "counts": counts}
        code = 1
    summary.update({"protocol_sha256": args.protocol_sha256,
                    "wall_seconds": time.perf_counter() - started,
                    "cpu_seconds": time.process_time() - cpu,
                    "maxrss_linux_KiB": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss})
    pins.append(save(out / "RESULT.json", summary))
    pins.append(save(out / "READ_LEDGER.json", {"files": [] if reader is None else reader.ledger,
                 "input_manifest_sha256": protocol["input_manifest_sha256"]}))
    save(out / "OUTPUT_MANIFEST.json", {"files": pins})
    print(json.dumps({"status": summary["status"], "worlds": len(rows), "counts": counts,
                      "wall_seconds": summary["wall_seconds"], "result_sha256": pins[-2]["sha256"]},
                     sort_keys=True), flush=True)
    return code


if __name__ == "__main__":
    sys.exit(main())
