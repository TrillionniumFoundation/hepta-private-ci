"""Independent collector and direct rational oracle for downloaded shard bytes.

The oracle decodes binary64 itself, walks parent links, encloses each full-path
responsibility, and evaluates the directed tree DP without calling count/gap
helpers. Core verification is additional evidence, separately timed.
"""
import copy
from datetime import datetime, timezone
from fractions import Fraction as F
import json
from pathlib import Path
import resource
import struct
import sys
import time

sys.dont_write_bytecode = True
from wire import (admission, canonical, check_frozen, decode_counts, encode_counts,
                  fraction, loads, require, sha, unique_pairs, write_new)
from frozen_hpv1.arithmetic import Budget, Refusal
from frozen_hpv1.interval_statistics import (merge_interval_summaries,
    verify_interval_summary, interval_global_gap)


def checked_records(records, protocol, data, ids, directory):
    require(len(records) == len(protocol["shards"]) == 2, "exactly two shard records")
    hosts = [r["host"] for r in records]
    require(sorted(hosts) == sorted(protocol["shards"]), "exact-once hosts")
    output = []
    bundle_hash = sha((directory / "BUNDLE_MANIFEST.json").read_bytes())
    source_hash = sha((directory / "SOURCE_MANIFEST.json").read_bytes())
    protocol_hash = sha((directory / "PROTOCOL.json").read_bytes())
    for record in records:
        require(set(record) == {"schema", "host", "protocol_sha256",
                "bundle_manifest_sha256", "source_manifest_sha256", "original_train_ids",
                "summary"}, "raw record fields")
        require(record["schema"] == "hepta.two-host-digits.raw-counts.v1" and
                record["protocol_sha256"] == protocol_hash and
                record["bundle_manifest_sha256"] == bundle_hash and
                record["source_manifest_sha256"] == source_hash, "frozen source binding")
        expected = protocol["shards"][record["host"]]["positions"]
        require(record["summary"]["indices"] == expected and
                record["original_train_ids"] == [ids[i] for i in expected], "assigned exact-once IDs")
        summary = decode_counts(record["summary"], protocol)
        require(summary.dataset == data.identity and summary.weight == len(expected),
                "same full dataset and original raw W")
        output.append(summary)
    all_indices = [i for s in output for i in s.indices]
    require(sorted(all_indices) == list(range(protocol["rows"])) and
            len(all_indices) == len(set(all_indices)), "complete disjoint sample coverage")
    return tuple(output)


def independent_oracle(directory, protocol):
    manifest = loads((directory / "final.json").read_bytes())
    payload = (directory / "final.f64").read_bytes()
    require(sha(payload) == manifest["payload_sha256"], "oracle payload binding")
    children = manifest["children"]
    internal = [n for n, row in enumerate(children) if row]
    leaves = {token: n for n, token in enumerate(manifest["tokens"]) if token is not None}
    parents = {}
    for parent, row in enumerate(children):
        for edge, child in enumerate(row):
            require(child not in parents and child > parent, "oracle tree")
            parents[child] = (parent, edge)
    numbers = [F(value[0]) for value in struct.iter_unpack("<d", payload)]
    position, tables = 0, []
    for _ in range(protocol["components"]):
        table = {}
        for node in internal:
            arity = len(children[node])
            table[node] = tuple(numbers[position:position+arity])
            position += arity
            floor = fraction(manifest["deltas"][node])
            require(sum(table[node]) == 1 and min(table[node]) >= floor, "oracle node simplex")
        tables.append(table)
    require(position == len(numbers), "oracle complete binary64 payload")
    paths = []
    for component in tables:
        vector = []
        for token in range(protocol["tokens"]):
            node, probability = leaves[token], F(1)
            while node != 0:
                parent, edge = parents[node]
                probability *= component[parent][edge]
                node = parent
            vector.append(probability)
        require(sum(vector) == 1, "oracle full leaf simplex")
        paths.append(vector)
    rows = loads((directory / "train_data.json").read_bytes())["rows"]
    scale = 1 << protocol["count_bits"]
    shape = lambda: [[0]*protocol["components"] for _ in range(protocol["tokens"])]
    aggregates = {host: {kind: shape() for kind in ("lower", "producer", "upper")}
                  for host in protocol["shards"]}
    index_host = {i: host for host, shard in protocol["shards"].items()
                  for i in shard["positions"]}
    for index, (gates, token, raw_weight) in enumerate(rows):
        require(fraction(raw_weight) == 1, "oracle original unit weight")
        values = [F(g, 1 << protocol["gate_bits"])*paths[j][token]
                  for j, g in enumerate(gates)]
        denominator = sum(values)
        scaled = [value*scale/denominator for value in values]
        require(all(max(abs(v.numerator).bit_length(), v.denominator.bit_length()) <= 2048
                    for v in scaled), "oracle intermediate bound")
        lower = [v.numerator // v.denominator for v in scaled]
        upper = [-(-v.numerator // v.denominator) for v in scaled]
        remaining = scale - sum(lower)
        require(0 <= remaining < len(values), "oracle remainder bound")
        order = sorted(range(len(values)), key=lambda j: (-(scaled[j]-lower[j]), j))
        producer = list(lower)
        for j in order[:remaining]:
            producer[j] += 1
        require(sum(producer) == scale and all(a <= c <= b and a <= p <= b
                for a, b, c, p in zip(lower, upper, scaled, producer)), "oracle enclosure")
        for kind, counts in (("lower", lower), ("producer", producer), ("upper", upper)):
            target = aggregates[index_host[index]][kind][token]
            for j, value in enumerate(counts):
                target[j] += value
    combined = {kind: [[sum(a[kind][token][j] for a in aggregates.values())
                       for j in range(protocol["components"])]
                      for token in range(protocol["tokens"])]
                for kind in ("lower", "producer", "upper")}
    def rounded(value, up):
        value *= scale
        numerator = -(-value.numerator//value.denominator) if up else value.numerator//value.denominator
        return F(numerator, scale)
    def dp(counts, up):
        roots = F(0)
        for j in range(protocol["components"]):
            costs = {leaves[token]: rounded(-F(counts[token][j], scale)/paths[j][token], up)
                     for token in range(protocol["tokens"])}
            for node in reversed(internal):
                values = [costs[c] for c in children[node]]
                floor = fraction(manifest["deltas"][node])
                cost = floor*sum(values) + (1-len(values)*floor)*min(values)
                costs[node] = rounded(cost, up)
            roots += costs[0]
        return roots
    weight = F(len(rows))
    lower = max(F(0), -weight-dp(combined["lower"], True))
    upper = -weight-dp(combined["upper"], False)
    error = sum(max(combined["producer"][t][j]-combined["lower"][t][j],
                    combined["upper"][t][j]-combined["producer"][t][j])
                for t in range(protocol["tokens"]) for j in range(protocol["components"]))
    gap = {"status": "conditional_count_interval_gap", "raw_lower": str(lower),
           "raw_upper": str(upper), "mean_lower": str(lower/weight),
           "mean_upper": str(upper/weight), "raw_count_l1_error": str(F(error, scale)),
           "active_internal_nodes": len(internal), "rounding_precision": protocol["gap_bits"]}
    return aggregates, combined, gap


def rejection_controls(records, protocol, model, data, ids, directory):
    results = []
    def refused(name, candidate, full=False):
        try:
            summaries = checked_records(candidate, protocol, data, ids, directory)
            b = Budget(2_000_000)
            joined = merge_interval_summaries(model, data, summaries, b)
            if full:
                verify_interval_summary(model, data, joined, b)
        except (ValueError, Refusal) as error:
            results.append({"case": name, "status": "rejected", "reason": str(error)})
        else:
            raise AssertionError("negative control accepted: " + name)
    candidate = copy.deepcopy(records); candidate[0]["summary"]["parent"] = "0"*64
    refused("different_parent", candidate)
    refused("duplicate_shard", [records[0], records[0]])
    candidate = copy.deepcopy(records); candidate[0]["summary"]["indices"].pop()
    refused("missing_sample", candidate)
    candidate = copy.deepcopy(records); candidate[0]["summary"]["weight"] = "1"
    refused("wrong_raw_W", candidate)
    candidate = copy.deepcopy(records); candidate[0]["protocol_sha256"] = "0"*64
    refused("different_protocol", candidate)
    candidate = copy.deepcopy(records)
    for kind in ("lower", "producer", "upper"):
        row = candidate[0]["summary"][kind][0][1]
        row[0] = str(fraction(row[0]) + F(1, 1 << protocol["count_bits"]))
        row[1] = str(fraction(row[1]) - F(1, 1 << protocol["count_bits"]))
    refused("mass_preserving_one_grid_count_tamper", candidate, full=True)
    try:
        loads(b'{"a":1,"a":2}')
    except ValueError as error:
        results.append({"case": "duplicate_JSON_key", "status": "rejected", "reason": str(error)})
    else:
        raise AssertionError("duplicate key accepted")
    return results


def main():
    start, cpu_start = time.perf_counter(), time.process_time()
    start_utc = datetime.now(timezone.utc).isoformat()
    directory = Path(__file__).resolve().parent
    budget = Budget(2_000_000)
    protocol, bundle_digest, model, data, ids = admission(directory, budget)
    admission_done = time.perf_counter()
    records, receipts, byte_evidence = [], {}, {}
    for host in ("rog", "desktop"):
        path = directory / "collected" / host
        raw = (path / "raw_counts.json").read_bytes()
        record = loads(raw)
        receipt = json.loads((path / "shard_receipt.json").read_bytes(), object_pairs_hook=unique_pairs)
        require(receipt["host"] == host and receipt["status"] == "completed" and
                receipt["science_executions"] == 1 and receipt["raw_counts"] ==
                {"bytes": len(raw), "sha256": sha(raw)}, "raw download and receipt binding")
        require(record["host"] == host and receipt["protocol_sha256"] == record["protocol_sha256"]
                and receipt["bundle_manifest_sha256"] == bundle_digest, "host receipt binding")
        records.append(record); receipts[host] = receipt
        byte_evidence[host] = {"raw_bytes": len(raw), "sha256": sha(raw)}
    summaries = checked_records(records, protocol, data, ids, directory)
    merged = merge_interval_summaries(model, data, summaries, budget)
    merged_done, merge_ops = time.perf_counter(), budget.operations
    verify_interval_summary(model, data, merged, budget)
    verified_done = time.perf_counter()
    gap = interval_global_gap(model, merged, budget, precision=protocol["gap_bits"])
    gap = {k: str(v) if isinstance(v, F) else v for k, v in gap.items()}
    core_done = time.perf_counter()
    aggregates, combined, independent_gap = independent_oracle(directory, protocol)
    scale = 1 << protocol["count_bits"]
    for record in records:
        for kind in ("lower", "producer", "upper"):
            actual = {token: tuple(fraction(v) for v in row) for token, row in record["summary"][kind]}
            expected = {token: tuple(F(v, scale) for v in row)
                        for token, row in enumerate(aggregates[record["host"]][kind])}
            require(actual == expected, "independent per-host responsibility mismatch")
    require(gap == independent_gap == protocol["saved_final_gap"], "saved/core/independent exact gap")
    oracle_done = time.perf_counter()
    controls = rejection_controls(records, protocol, model, data, ids, directory)
    controls_done = time.perf_counter()
    check_frozen(directory)
    encoded = encode_counts(merged)
    merged_record = write_new(directory / "merged_counts.json", encoded)
    report = {"schema": "hepta.two-host-digits.collector-verification.v1", "status": "verified",
              "start_utc": start_utc, "end_utc": datetime.now(timezone.utc).isoformat(),
              "protocol_sha256": sha((directory / "PROTOCOL.json").read_bytes()),
              "bundle_manifest_sha256": bundle_digest, "parent": model.identity,
              "dataset": data.identity, "rows": len(data.rows), "raw_weight": str(merged.weight),
              "hosts": {host: {"rows": receipts[host]["rows_assigned"],
                               "raw_weight": receipts[host]["raw_weight"],
                               "hostname": receipts[host]["hostname"],
                               "cpu_model": receipts[host]["cpu_model"],
                               "python": receipts[host]["python"],
                               "budget": receipts[host]["budget"],
                               "science_cost": receipts[host]["cost"]} for host in receipts},
              "checks": {"same_parent": True, "same_frozen_sources": True,
                         "same_full_dataset": True, "complete_disjoint_coverage": True,
                         "original_training_IDs": True, "raw_W_337_plus_1010_equals_1347": True,
                         "no_average_of_local_means": True,
                         "core_full_recomputation": True, "independent_binary64_path_decode": True,
                         "independent_per_row_count_enclosure": True,
                         "independent_directed_gap_DP": True, "exact_saved_gap_equality": True},
              "negative_controls": controls, "gap": gap,
              "gap_mean_upper_float_display_only": float(fraction(gap["mean_upper"])),
              "epsilon_optimal": fraction(gap["mean_upper"]) <= F(1, 10),
              "downloaded_raw_counts": byte_evidence, "merged_counts": merged_record,
              "core_budget": budget.receipt(),
              "cost": {"admission_wall_seconds": admission_done-start,
                       "download_admission_and_merge_wall_seconds": merged_done-admission_done,
                       "full_core_recompute_wall_seconds": verified_done-merged_done,
                       "core_gap_wall_seconds": core_done-verified_done,
                       "independent_oracle_wall_seconds": oracle_done-core_done,
                       "negative_control_wall_seconds": controls_done-oracle_done,
                       "collector_wall_seconds_after_imports": time.perf_counter()-start,
                       "collector_cpu_seconds_after_imports": time.process_time()-cpu_start,
                       "admission_and_merge_operations": merge_ops,
                       "peak_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
              "limitations": ["Public fixed gates are disclosed to both hosts for shared dataset identity.",
                 "Verifier repeats all counting; this run qualifies correctness and does not prove speedup.",
                 "Heterogeneous CPU/Python execution; not GPU or native HIA.",
                 "Hashes bind retained bytes but are not hostile-host execution attestation."]}
    write_new(directory / "collector_verification.json", report)
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    main()
