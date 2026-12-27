"""Compare four original processes with one shared-query native batch."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import time

import run_experiment as primary
import numpy as np

ROOT = Path(__file__).resolve().parent
STRATEGIES = ("four_sequential", "four_parallel", "shared_batch")
SEMANTIC_FIELDS = (
    "parameters_f64", "weights_q24", "bias_q24", "source_head_digest",
    "head_digest", "contract_digest", "sample_count", "query_action_scores_q24",
)


def prepare():
    provenance = json.loads((ROOT / "fixture_provenance.json").read_text())
    fixture = ROOT / "massive_fixture.npz"
    assert hashlib.sha256(fixture.read_bytes()).hexdigest() == provenance["fixture_sha256"]
    with np.load(fixture, allow_pickle=False) as archive:
        data = {name: archive[name] for name in archive.files}
    xq = np.rint(data["features_int8"].astype(float) / 31 * primary.Q24).astype(np.int64)
    queries = xq.tolist()
    train = np.flatnonzero((data["split"] == 0) & (data["support"] != 0))
    layouts = {
        "centralized": [np.arange(len(train))],
        "non_iid": [np.flatnonzero(data["language"][train] == j) for j in range(4)],
    }
    rows = [{
        "sample_id": primary.digest([provenance["panel_sha256"], int(data["source_id"][i]),
                                     str(data["locales"][data["language"][i]])]),
        "features_q24": queries[i], "label": int(data["labels"][i]),
    } for i in train]
    requests, expected = {}, {}
    for layout, shards in layouts.items():
        heads = []
        for block, (low, high) in enumerate(primary.BLOCKS):
            heads.append({
                "encoder_digest": primary.digest([provenance["encoder_source"], provenance["feature_axes"]]),
                "feature_schema_digest": primary.digest(["MASSIVE-m-frozen-PCA", 63]),
                "normalization_digest": primary.digest(["int8/31 -> Q24 nearest even", 1]),
                "target_units_digest": primary.digest("one-hot action utility in common score units"),
                "generation": 1, "feature_width": 63,
                "action_ids": data["action_ids"][low:high].tolist(), "lambda": 4.0,
                "prior_parameters": [0.0] * ((high - low) * 64),
                "cell_id": f"massive-block-{block}",
                "template_weights_q24": [0] * (63 * (high - low + 2)),
                "template_bias_q24": [0] * (high - low + 2), "abstain_threshold_q24": 0,
                "shards": [[{
                    "sample_id": rows[i]["sample_id"], "features_q24": rows[i]["features_q24"],
                    "targets_q24": [primary.Q24 * int(rows[i]["label"] == j) for j in range(low, high)],
                } for i in subset] for subset in shards],
            })
        requests[layout] = heads
        expected[layout] = [
            json.loads((ROOT / "results" / "native" / f"{layout}_{block}.json").read_text())["native"]
            for block in range(4)]
    return provenance, requests, expected, queries


def compare_once(strategy, heads, queries, binaries, reference):
    began = time.perf_counter_ns()
    tick = began
    if strategy == "shared_batch":
        requests = [json.dumps({"heads": heads, "query_features_q24": queries},
                               separators=(",", ":")).encode()]
    else:
        requests = [json.dumps(head | {"query_features_q24": queries},
                               separators=(",", ":")).encode() for head in heads]
    preparation_ns = time.perf_counter_ns() - tick
    binary = binaries["batch" if strategy == "shared_batch" else "single"]

    def invoke(payload):
        return subprocess.run([str(binary)], input=payload, capture_output=True, timeout=60, check=False)

    tick = time.perf_counter_ns()
    if strategy == "four_parallel":
        with ThreadPoolExecutor(max_workers=4) as workers:
            processes = list(workers.map(invoke, requests))
    else:
        processes = [invoke(payload) for payload in requests]
    process_ns = time.perf_counter_ns() - tick
    failed = [item for item in processes if item.returncode]
    if failed:
        return {
            "status": "failed", "strategy": strategy, "json_preparation_ns": preparation_ns,
            "process_wall_ns": process_ns,
            "errors": [{"returncode": item.returncode, "stderr": item.stderr.decode(errors="replace"),
                        "stdout": item.stdout.decode(errors="replace")} for item in failed],
        }, None
    tick = time.perf_counter_ns()
    try:
        replies = [json.loads(item.stdout) for item in processes]
    except ValueError as error:
        return {"status": "failed", "strategy": strategy, "error": str(error),
                "stdout": [item.stdout.decode(errors="replace") for item in processes]}, None
    parse_ns = time.perf_counter_ns() - tick
    combined_ns = time.perf_counter_ns() - began
    tick = time.perf_counter_ns()
    try:
        output_heads = replies[0]["heads"] if strategy == "shared_batch" else replies
        assert len(output_heads) == len(reference) == 4
        for head, old in zip(output_heads, reference):
            for key in SEMANTIC_FIELDS:
                assert head[key] == old[key], f"{strategy}: original primary mismatch in {key}"
        if strategy == "shared_batch":
            assert replies[0]["encoder_invocations"] == len(queries)
            assert replies[0]["head_evaluations"] == len(queries) * 4
    except (AssertionError, KeyError) as error:
        return {"status": "failed", "strategy": strategy, "error": str(error),
                "json_preparation_ns": preparation_ns, "process_wall_ns": process_ns,
                "json_parse_ns": parse_ns, "combined_wall_ns": combined_ns}, replies
    semantic = [{key: head[key] for key in SEMANTIC_FIELDS} for head in output_heads]
    record = {
        "status": "passed", "strategy": strategy, "processes": len(processes),
        "json_preparation_ns": preparation_ns, "process_wall_ns": process_ns,
        "json_parse_ns": parse_ns, "combined_wall_ns": combined_ns,
        "request_bytes": sum(map(len, requests)),
        "reply_bytes": sum(len(item.stdout) for item in processes),
        "request_sha256": [hashlib.sha256(payload).hexdigest() for payload in requests],
        "semantic_sha256": primary.digest(semantic), "original_primary_exact_match": True,
        "native_aggregation_ns": sum(head["aggregation_elapsed_nanos"] for head in output_heads),
        "native_fit_ns": sum(head["fit_elapsed_nanos"] for head in output_heads),
        "native_query_ns": (replies[0]["query_elapsed_nanos"] if strategy == "shared_batch"
                            else sum(head["query_elapsed_nanos"] for head in output_heads)),
        "encoder_invocations": (replies[0]["encoder_invocations"] if strategy == "shared_batch"
                                 else len(queries) * 4),
        "encoder_counter_basis": "instrumented batch counter" if strategy == "shared_batch"
                                  else "single CLI loop count; not an instrumented reply counter",
        "head_evaluations": len(queries) * 4,
        "qualification_ns": time.perf_counter_ns() - tick,
    }
    return record, replies


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--single", required=True, type=Path)
    parser.add_argument("--batch", required=True, type=Path)
    args = parser.parse_args()
    began = time.perf_counter_ns()
    binaries = {"single": args.single.resolve(), "batch": args.batch.resolve()}
    receipts = {key: {"name": value.name, "sha256": hashlib.sha256(value.read_bytes()).hexdigest()}
                for key, value in binaries.items()}
    provenance, requests, expected, queries = prepare()
    preparation_ns = time.perf_counter_ns() - began
    report = {
        "scope": "same-input local transport comparison; supplied frozen features",
        "protocol_sha256": hashlib.sha256((ROOT / "BATCH_PROTOCOL.md").read_bytes()).hexdigest(),
        "runner_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "fixture_sha256": provenance["fixture_sha256"], "binaries": receipts,
        "common_preparation_ns": preparation_ns, "queries": len(queries), "heads": 4,
        "warmups": [], "trials": [], "status": "running",
    }
    out = ROOT / "results"
    archive_dir = out / "batch_native"
    archive_dir.mkdir(parents=True, exist_ok=True)
    try:
        for layout, heads in requests.items():
            for strategy in STRATEGIES:
                record, replies = compare_once(strategy, heads, queries, binaries, expected[layout])
                record["layout"] = layout
                report["warmups"].append(record)
                raw = json.dumps({"record": record, "replies": replies}, separators=(",", ":"), allow_nan=False).encode()
                compressed = gzip.compress(raw, mtime=0)
                target = archive_dir / f"{layout}_{strategy}.json.gz"
                target.write_bytes(compressed)
                record["full_receipt"] = str(target.relative_to(ROOT))
                record["full_receipt_sha256"] = hashlib.sha256(compressed).hexdigest()
                assert record["status"] == "passed", "native warmup failed"
            for repetition in range(3):
                order = STRATEGIES[repetition:] + STRATEGIES[:repetition]
                for strategy in order:
                    record, replies = compare_once(strategy, heads, queries, binaries, expected[layout])
                    record.update(layout=layout, repetition=repetition)
                    report["trials"].append(record)
                    if record["status"] != "passed":
                        target = archive_dir / f"failed_{layout}_{strategy}_{repetition}.json.gz"
                        target.write_bytes(gzip.compress(json.dumps({"record": record, "replies": replies}).encode(), mtime=0))
                        record["full_receipt"] = str(target.relative_to(ROOT))
                    assert record["status"] == "passed", "native comparison failed"
                    primary.save(out / "batch_comparison.json", report)
        fields = ("json_preparation_ns", "process_wall_ns", "json_parse_ns", "combined_wall_ns",
                  "request_bytes", "reply_bytes", "native_aggregation_ns", "native_fit_ns", "native_query_ns")
        report["medians"] = {
            layout: {
                strategy: {
                    field: statistics.median(row[field] for row in report["trials"]
                                             if row["layout"] == layout and row["strategy"] == strategy)
                    for field in fields}
                for strategy in STRATEGIES}
            for layout in requests}
        report["status"] = "passed"
    except (AssertionError, KeyError, ValueError, OSError, subprocess.TimeoutExpired) as error:
        report["status"] = "failed"
        report["error"] = f"{type(error).__name__}: {error}"
    report["total_process_elapsed_ns"] = time.perf_counter_ns() - began
    primary.save(out / "batch_comparison.json", report)
    print(json.dumps({"status": report["status"], "medians": report.get("medians"), "error": report.get("error")}))
    if report["status"] != "passed":
        raise SystemExit("Batch comparison failed; retained completed measurements and failure record.")


if __name__ == "__main__":
    main()
