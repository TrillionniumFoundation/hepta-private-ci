"""Compare snapshot overhead with the exact pre-cache source on caller-pinned packets.

Only existing statistics are replayed. No feature extraction, model-quality
evaluation, backbone training, network distribution or reward is measured.
"""

import argparse
from contextlib import contextmanager, redirect_stdout
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import platform
import sqlite3
import statistics
import tempfile
import time
import traceback
from unittest.mock import patch

import numpy as np

from . import pft_online_peer
from . import pft_statistics as current


PARENT_BLOB = "4d925307ba62634cdf70902288738fe2cac8f623"
LINEAR_BLOB = "04e8c40eab4d57145b059d0befc8b944cd1e39ec"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


def write(path, value):
    with path.open("xb") as stream:
        stream.write(current.canonical(value) + b"\n")


def parent_module(path):
    raw = path.read_bytes()
    if git_blob(raw) != PARENT_BLOB:
        raise ValueError("comparison requires the exact pre-cache statistics source")
    linear = Path(current.__file__).with_name("pft_linear.py").read_bytes()
    if git_blob(linear) != LINEAR_BLOB:
        raise ValueError("comparison requires the unchanged original solver")
    spec = importlib.util.spec_from_file_location(
        __package__ + "._pft_snapshot_parent", path
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fingerprint(value):
    candidate = value.get("candidate", value)
    result = dict(
        candidate_sha256=sha(current.canonical(candidate)),
        weight_sha256=candidate["weight_sha256"],
        head=candidate["head"],
        revision=candidate["revision"],
        count=candidate["count"],
    )
    if "candidate" in value:
        result["aggregates"] = {
            name: dict(
                dtype=value[name].dtype.str,
                shape=list(value[name].shape),
                bytes_sha256=sha(value[name].tobytes(order="C")),
            )
            for name in ("gram", "rhs", "yty")
        }
    return result


@contextmanager
def reader(module, path, contract, transport):
    if transport == "direct":
        ledger = module.StatisticsLedger(path, contract)
        yield ledger, ledger.snapshot
        return
    with patch.object(pft_online_peer, "StatisticsLedger", module.StatisticsLedger):
        service = pft_online_peer.PeerService(path, contract)
    address = service.start()
    try:
        yield (
            service.ledger,
            lambda: pft_online_peer.rpc(
                address, service.ledger.contract_hash, "snapshot", {}
            ),
        )
    finally:
        service.close()


def replay(module, contract, packets, repeats, transport, *, instrument=False):
    records = []
    with tempfile.TemporaryDirectory() as directory:
        with reader(module, Path(directory) / "ledger.db", contract, transport) as (
            ledger,
            snapshot,
        ):
            for action, packet in [("after_append", packet) for packet in packets] + [
                ("unchanged", None)
            ] * repeats:
                admission_seconds = 0.0
                if packet is not None:
                    started = time.perf_counter()
                    ledger.append(packet, ledger.state()["head"])
                    admission_seconds = time.perf_counter() - started
                if instrument:
                    with (
                        patch.object(
                            module, "validate_packet", wraps=module.validate_packet
                        ) as validated,
                        patch.object(
                            module, "solve_normal", wraps=module.solve_normal
                        ) as solved,
                    ):
                        value = snapshot()
                    details = dict(
                        packet_validation_calls=validated.call_count,
                        solve_calls=solved.call_count,
                    )
                else:
                    started = time.perf_counter()
                    value = snapshot()
                    details = dict(snapshot_seconds=time.perf_counter() - started)
                records.append(
                    dict(
                        action=action,
                        appended_batch_id=(
                            packet["body"]["batch_id"] if packet is not None else None
                        ),
                        admission_seconds=admission_seconds,
                        result=fingerprint(value),
                        **details,
                    )
                )
    return records


def compare(left, right):
    if len(left) != len(right) or any(
        a["result"] != b["result"] for a, b in zip(left, right, strict=True)
    ):
        raise ValueError("cached and original snapshot bytes differ")


def cache_paths(records):
    paths = dict(unchanged_hit=0, strict_prefix_hit=0, rebuilt=0)
    for record in records:
        checks, solves = (record["packet_validation_calls"], record["solve_calls"])
        revision = record["result"]["revision"]
        if checks == 0 and solves == 0:
            paths["unchanged_hit"] += 1
        elif checks == 1 and solves == 1 and revision > 1:
            paths["strict_prefix_hit"] += 1
        elif checks == revision and solves == 1:
            paths["rebuilt"] += 1
        else:
            raise ValueError("unexpected measured cache validation/solve counts")
    return paths


def summary(trials):
    result = {}
    for variant in ("parent", "cached"):
        values = [trial[variant] for trial in trials]
        append = [
            sum(r["snapshot_seconds"] for r in rows if r["action"] == "after_append")
            for rows in values
        ]
        unchanged = [
            r["snapshot_seconds"]
            for rows in values
            for r in rows
            if r["action"] == "unchanged"
        ]
        result[variant] = dict(
            append_sequence_snapshot_seconds=append,
            append_sequence_median_seconds=statistics.median(append),
            unchanged_median_seconds=statistics.median(unchanged),
            unchanged_min_seconds=min(unchanged),
            unchanged_max_seconds=max(unchanged),
            admission_seconds=sum(
                r["admission_seconds"] for rows in values for r in rows
            ),
        )
    result["parent_over_cached_ratio"] = {
        field: result["parent"][field] / result["cached"][field]
        for field in ("append_sequence_median_seconds", "unchanged_median_seconds")
    }
    return result


def main(args):
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[2]):
        raise ValueError("benchmark output must be outside the source checkout")
    args.output.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    result = dict(
        schema="pft-snapshot-cache-benchmark-v1",
        completed=False,
        benchmark_scope="existing statistics snapshot overhead only",
        runner_clock_boundary="main after output creation; imports and argument parsing excluded",
        transport=args.transport,
        trials=args.trials,
        unchanged_reads_per_trial=args.repeats,
        cases={},
        training_speedup_qualified=False,
        historical_runtime_equivalence_claimed=False,
        live_user_trajectory=False,
        final_use_verified=False,
        consensus_credit_authorized=False,
    )
    try:
        if not 1 <= args.trials <= 100 or not 1 <= args.repeats <= 1000:
            raise ValueError("trials/repeats exceed the bounded benchmark")
        if any(
            os.environ.get(key) != "1"
            for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS")
        ):
            raise ValueError("one declared BLAS/OMP thread is required")
        raw = args.packets.read_bytes()
        if len(raw) > 64 * 1024 * 1024:
            raise ValueError("packet input exceeds the benchmark byte bound")
        if sha(raw) != args.expected_packets_sha256:
            raise ValueError("packet bytes differ from the retained external pin")
        source = json.loads(raw)
        if source["schema"] != "pft-snapshot-cache-input-v1":
            raise ValueError("packet input schema differs")
        contract = current.checked_contract(source["contract"])
        packets = source["packets"]
        if not 2 <= len(packets) <= current.SNAPSHOT_CACHE_MAX_BATCHES:
            raise ValueError("at least two unique bounded batches are required")
        ids = [packet["body"]["batch_id"] for packet in packets]
        if len(set(ids)) != len(ids):
            raise ValueError("benchmark batch identities must be unique")
        for packet in packets:
            current.validate_packet(packet, contract)
        parent = parent_module(args.parent_source)
        with (args.output / "INPUT.json").open("xb") as stream:
            stream.write(raw)
        configuration = io.StringIO()
        with redirect_stdout(configuration):
            np.show_config()
        result.update(
            source=source.get("source"),
            input_sha256=sha(raw),
            contract_sha256=current.digest(contract),
            supplied_batch_ids=ids,
            supplied_payload_sha256=[p["payload_sha256"] for p in packets],
            sources_sha256={
                "benchmark": sha(Path(__file__).read_bytes()),
                "parent_statistics": sha(args.parent_source.read_bytes()),
                "cached_statistics": sha(Path(current.__file__).read_bytes()),
                "linear_solver": sha(
                    Path(current.__file__).with_name("pft_linear.py").read_bytes()
                ),
                "tcp_peer": sha(Path(pft_online_peer.__file__).read_bytes()),
            },
            runtime=dict(
                python=platform.python_version(),
                numpy=np.__version__,
                sqlite=sqlite3.sqlite_version,
                platform=platform.platform(),
                blas_threads=1,
                numpy_configuration=configuration.getvalue(),
            ),
            timing_boundary=(
                "snapshot() or complete loopback RPC; imports, input validation, "
                "database creation, admission and service startup/shutdown excluded; "
                "admission and runner main wall time reported separately"
            ),
            instrumentation=(
                "validation/solve counters use separate untimed replays; "
                "timed replays do not wrap numerical functions"
            ),
        )
        for name, ordered in (
            ("supplied", packets),
            ("reverse", list(reversed(packets))),
        ):
            audit = {
                variant: replay(
                    module,
                    contract,
                    ordered,
                    args.repeats,
                    args.transport,
                    instrument=True,
                )
                for variant, module in (("parent", parent), ("cached", current))
            }
            compare(audit["parent"], audit["cached"])
            case = dict(
                batch_ids=[packet["body"]["batch_id"] for packet in ordered],
                measured_cache_paths=cache_paths(audit["cached"]),
                counter_audit=audit,
                trials=[],
            )
            result["cases"][name] = case
            for trial in range(args.trials):
                variants = [("parent", parent), ("cached", current)]
                if trial % 2:
                    variants.reverse()
                record = dict(execution_order=[name for name, _ in variants])
                for variant, module in variants:
                    record[variant] = replay(
                        module, contract, ordered, args.repeats, args.transport
                    )
                compare(record["parent"], record["cached"])
                case["trials"].append(record)
            case["summary"] = summary(case["trials"])
        result["completed"] = True
    except BaseException:
        result["error"] = traceback.format_exc()
        raise
    finally:
        result["runner_main_wall_seconds"] = time.perf_counter() - started
        write(args.output / "RESULT.json", result)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--expected-packets-sha256", required=True)
    parser.add_argument("--parent-source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--transport", choices=("direct", "tcp"), default="direct")
    parser.add_argument("--trials", type=int, default=5)
    parser.add_argument("--repeats", type=int, default=10)
    main(parser.parse_args())
