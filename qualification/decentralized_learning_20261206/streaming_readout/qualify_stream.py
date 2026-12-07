"""Numerical and cost qualification on sealed development arrays only."""

import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import resource
import sys
import time
import traceback

import numpy as np

from stream_readout import CompiledReadout, dense_record, stream_record

SEAL = "8b403bf9d62bf8dc7186c587a47ee0727970c9fb0cd1b5ce52221b31ac787f1e"
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
KEYS = ("seed", "family", "law", "policy", "view", "basis")
REPEATS = 5
HERE = Path(__file__).resolve().parent
SOURCES = ("stream_readout.py", "qualify_stream.py", "PROTOCOL.json", "DESIGN.zh-CN.md")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n")


def load_module(path, expected_blob, name):
    data = path.read_bytes()
    actual = hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()
    if actual != expected_blob:
        raise AssertionError("pinned comparison source changed: " + name)
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def seal(folder):
    if sha(folder / "CANDIDATES.json") != SEAL:
        raise AssertionError("fit seal changed")
    closure = json.loads((folder / "CANDIDATES.json").read_text())
    if set(closure) != {p.name for p in folder.iterdir() if p.is_file() and p.name != "CANDIDATES.json"}:
        raise AssertionError("fit member set changed")
    for name, digest in closure.items():
        if Path(name).name != name or sha(folder / name) != digest:
            raise AssertionError("fit member bytes changed: " + name)
    return len(closure)


def exact(left, right):
    return left.dtype == right.dtype and left.shape == right.shape and left.tobytes() == right.tobytes()


def deviation(reference, candidate):
    difference = candidate.astype(np.float64) - reference.astype(np.float64)
    return dict(max_absolute=float(np.max(abs(difference), initial=0.)),
                rms=float(np.sqrt(np.mean(difference * difference))),
                differing_fp32_outputs=int(np.count_nonzero(reference.view(np.uint32) != candidate.view(np.uint32))),
                empirical_tolerance_all=bool(np.all(abs(difference) <= 1e-4 + 1e-5 * abs(reference.astype(np.float64)))))


def paired_metrics(reference, candidate, target, query, helper):
    old, new = helper.scores(reference, target, query), helper.scores(candidate, target, query)
    bounds = {}
    for key, take in (("mse", np.ones(len(query), dtype=bool)), ("a_mse", query == -1), ("b_mse", query == 1)):
        difference = candidate[take].astype(np.float64) - reference[take].astype(np.float64)
        rms = float(np.sqrt(np.mean(difference * difference)))
        bound = 2 * np.sqrt(old[key]) * rms + rms * rms
        observed = abs(new[key] - old[key])
        if observed > bound * (1 + 1e-10) + 1e-14:
            raise ArithmeticError("paired finite-sample MSE identity failed")
        bounds[key] = dict(observed_absolute_change=observed, computed_bound=float(bound), delta_rms=rms)
    return dict(reference=old, streaming=new, paired_mse_bounds=bounds)


def fixture_tables(width):
    coordinates = np.arange(640).reshape(2, 320)
    center = ((coordinates % 11 - 5) / 32).astype(np.float32)
    scale = np.power(2., coordinates % 4 - 2).astype(np.float32)
    weights = ((np.arange(2 * (321 + width)).reshape(2, -1) % 7 - 3) / 64).astype(np.float32)
    projection = ((np.arange(320 * width).reshape(320, width) % 19 - 9) / 320).astype(np.float64)
    phase = np.arange(width, dtype=np.float64) / 64
    return center, scale, weights, projection, phase


def fixture_record():
    query = np.zeros((2, 40), dtype=np.float32)
    query[0, 30:], query[1, 30:] = -1, 1
    return dict(payload32=np.zeros((2, 40, 2, 3), dtype=np.float32),
                received=np.zeros((2, 40, 2), dtype=bool), local_query32=query)


def boundaries(receiver, helper):
    results = []
    for width in (0, 64):
        tables = fixture_tables(width)
        model = CompiledReadout(*tables, "0" * 64)
        plain = fixture_record()
        zero_receipt = fixture_record()
        zero_receipt["received"][:, 0, 0] = True
        endpoints = fixture_record()
        for tick, port in ((0, 0), (0, 1), (29, 1), (30, 0), (39, 0), (39, 1)):
            endpoints["received"][:, tick, port] = True
            endpoints["payload32"][:, tick, port] = np.array([.25, -.5, 0], dtype=np.float32)
        predictions = []
        for label, record in (("zero_packets", plain), ("received_zero_payload", zero_receipt),
                              ("both_ports_and_time_endpoints", endpoints)):
            reference = dense_record(record, *tables, receiver, helper)
            predicted, cost = stream_record(record, model)
            check = deviation(reference, predicted)
            if not check["empirical_tolerance_all"]:
                raise AssertionError("declared fixture numerical tolerance failed")
            predictions.append(reference)
            results.append(dict(width=width, case=label, outcome="compared", deviation=check, cost=cost))
        if width == 0 and exact(predictions[0], predictions[1]):
            raise AssertionError("receipt was confused with absent zero payload")

        def state_at(tick):
            state = model.start(2, 7)
            for index in range(tick):
                state.step(index, model.generation, model.profile, 7, plain["local_query32"][:, index],
                           plain["payload32"][:, index], plain["received"][:, index])
            return state

        for label in ("out_of_order_tick", "duplicate_tick", "wrong_generation", "wrong_profile", "wrong_epoch",
                      "boolean_epoch", "floating_epoch",
                      "early_query", "missing_query", "changed_query", "nonzero_unreceived", "negative_zero_unreceived",
                      "nonfinite_payload", "wrong_payload_dtype", "premature_finish", "duplicate_finish", "undeclared_field"):
            tick = 31 if label == "changed_query" else 30 if label == "missing_query" else 0
            state = state_at(tick)
            generation, profile, epoch = model.generation, model.profile, 7
            query, payload, received = (plain[name][:, tick].copy() for name in ("local_query32", "payload32", "received"))
            if label == "out_of_order_tick":
                tick = 1
            elif label == "duplicate_tick":
                state = state_at(1)
            elif label == "wrong_generation":
                generation = "1" * 64
            elif label == "wrong_profile":
                profile = "1" * 64
            elif label == "wrong_epoch":
                epoch = 8
            elif label == "boolean_epoch":
                state, epoch = model.start(2, 1), True
            elif label == "floating_epoch":
                epoch = 7.0
            elif label == "early_query":
                query[:] = 1
            elif label == "missing_query":
                query[:] = 0
            elif label == "changed_query":
                query *= -1
            elif label == "nonzero_unreceived":
                payload[0, 0, 0] = 1
            elif label == "negative_zero_unreceived":
                payload[0, 0, 0] = np.float32(-0.)
            elif label == "nonfinite_payload":
                payload[0, 0, 0] = np.nan
            elif label == "wrong_payload_dtype":
                payload = payload.astype(np.float64)
            try:
                if label == "premature_finish":
                    state.finish()
                elif label == "duplicate_finish":
                    state = state_at(40)
                    state.finish()
                    state.finish()
                elif label == "undeclared_field":
                    stream_record({**plain, "onset": np.zeros(2)}, model)
                else:
                    state.step(tick, generation, profile, epoch, query, payload, received)
            except ValueError:
                results.append(dict(width=width, case=label, outcome="rejected"))
            else:
                raise AssertionError("boundary accepted: " + label)
    return results


def main():
    parser = argparse.ArgumentParser()
    for name in ("fit", "receiver", "helper", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    for name in ("source-commit", "fit-commit"):
        parser.add_argument("--" + name, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu = time.perf_counter(), time.process_time()
    source = {name: sha(HERE / name) for name in SOURCES}
    report = dict(schema="hepta.streaming-T.development-qualification.v1", status="failed", rows=[],
                  source_commit=args.source_commit, fit_commit=args.fit_commit, fit_seal=SEAL,
                  network_forwards=0, new_fits=0, new_svds=0, fresh_access=False, selection_changed=False,
                  counts=dict(dense_calls=0, stream_calls=0, dense_episodes=0, stream_episodes=0),
                  count_scope="Main development comparison and timing calls only; separate boundary executions and their time are retained.")
    write(args.output / "SOURCE.json", dict(files=source, started_utc=datetime.now(timezone.utc).isoformat(),
                                           python=sys.version, numpy=np.__version__, source_commit=args.source_commit))
    try:
        if (sys.version_info[:2] != (3, 12) or np.__version__ != "2.3.5"
                or any(os.environ.get(name) != "1" for name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"))
                or any(not re.fullmatch("[0-9a-f]{40}", value) for value in (args.source_commit, args.fit_commit))):
            raise AssertionError("runtime, thread limit or published identity differs")
        receiver = load_module(args.receiver, "a89ac7430d2bc5ce720962efc8c91a613ef556a4", "frozen_receiver_v0")
        helper = load_module(args.helper, "e86e9c676eee635389ea24491d05b4bee87fe4ee", "independent_fit_arithmetic")
        report["fit_members"] = seal(args.fit)
        boundary_rows = boundaries(receiver, helper)
        write(args.output / "BOUNDARIES.json", boundary_rows)
        report["boundary_execution"] = dict(cases=len(boundary_rows), complete_dense_calls=6,
                                             complete_stream_wrapper_calls=6, complete_wrapper_episodes_per_backend=12,
                                             additional_successful_manual_finishes=2, additional_manual_finished_episodes=4,
                                             rejected_stream_wrapper_calls=2, successful_batch_steps=444,
                                             successful_episode_steps=888,
                                             note="The duplicate-finish guards each first complete one manual two-episode state; their second finish is rejected. All boundary work is included in whole-process wall/CPU/RSS.")
        fit = json.loads((args.fit / "FIT.json").read_text())
        if not fit["complete"] or fit["fresh_access"]:
            raise AssertionError("fit was not a sealed development phase")
        choices = [row for row in fit["selected"] if row["view"] == "T"]
        expected = {(s, f, l, p, "T", b) for s in SEEDS for f in ("frozen", "program16_11")
                    for l in ("wide", "late") for p in ("dense", "periodic8", "rise1") for b in ("affine", "affine_rff64")}
        if len(choices) != 144 or {tuple(row[k] for k in KEYS) for row in choices} != expected:
            raise AssertionError("fixed T candidate set differs")
        record_cache, task_cache = {}, {}

        def timed(name, size, function):
            report["counts"][name + "_calls"] += 1
            report["counts"][name + "_episodes"] += size
            start = time.perf_counter_ns()
            value = function()
            return value, time.perf_counter_ns() - start

        for index, choice in enumerate(sorted(choices, key=lambda row: tuple(row[k] for k in KEYS))):
            seed, family, law, policy, _, basis = (choice[k] for k in KEYS)
            prefix = f"{seed}_{family}_{law}_{policy}"
            if prefix not in record_cache:
                record_cache[prefix] = helper.arrays(args.fit / (prefix + "_valid_receiver.npz"))
            if (seed, law) not in task_cache:
                task_cache[seed, law] = helper.arrays(args.fit / f"{seed}_{law}_valid_task.npz")
            record, task = record_cache[prefix], task_cache[seed, law]
            if receiver.validate(record) != 256 or not exact(record["local_query32"][:, -1], task["query"]):
                raise AssertionError("original validation task contract differs")
            if any(np.count_nonzero(task["query"] == sign) != 128 for sign in (-1, 1)):
                raise AssertionError("validation branch cardinality differs")
            head_path = args.fit / choice["artifact"]
            if sha(head_path) != choice["sha256"]:
                raise AssertionError("selected head changed")
            head = helper.arrays(head_path)
            basis_arrays = helper.arrays(args.fit / f"basis_T_{basis}.npz")
            selected = choice["lambda_index"]
            tables = (head["center32"], head["scale32"], head["weights32"][selected],
                      basis_arrays["projection64"], basis_arrays["phase64"])
            start = time.perf_counter_ns()
            model = CompiledReadout(*tables, choice["sha256"])
            compilation_ns = time.perf_counter_ns() - start
            dense = lambda r=record: dense_record(r, *tables, receiver, helper)
            streamed = lambda r=record: stream_record(r, model)
            reference, first_dense_ns = timed("dense", 256, dense)
            (prediction, cost), first_stream_ns = timed("stream", 256, streamed)
            if not exact(reference, head["valid_prediction32"][selected]):
                raise AssertionError("reference no longer equals sealed validation prediction")
            benchmark = dict(dense_ns=[], stream_ns=[], order="alternating by row index plus repetition")
            for repeat in range(REPEATS):
                for name, call in (("dense", dense), ("stream", streamed))[::1 if (index + repeat) % 2 == 0 else -1]:
                    value, elapsed = timed(name, 256, call)
                    observed = value if name == "dense" else value[0]
                    if not exact(observed, reference if name == "dense" else prediction):
                        raise AssertionError("same-backend timing repeat changed output")
                    benchmark[name + "_ns"].append(elapsed)
            singles = []
            positions = [int(position) for sign in (-1, 1) for position in np.flatnonzero(task["query"] == sign)[:4]]
            for position in positions:
                single = {name: value[position:position + 1] for name, value in record.items()}
                result = {}
                calls = (("dense", lambda: dense(single)), ("stream", lambda: streamed(single)))
                for name, call in calls[::1 if (index + position) % 2 == 0 else -1]:
                    value, elapsed = timed(name, 1, call)
                    result[name], result[name + "_ns"] = (value if name == "dense" else value[0]), elapsed
                singles.append(dict(index=position, query=int(task["query"][position]),
                                    dense_ns=result["dense_ns"], stream_ns=result["stream_ns"],
                                    deviation=deviation(result["dense"], result["stream"])))
            artifact = args.output / (prefix + "_" + basis + "_comparison.npz")
            with artifact.open("xb") as stream:
                np.savez_compressed(stream, reference32=reference, streaming32=prediction,
                                    target64=task["y"], query32=task["query"])
            row = dict(**choice, profile=model.profile, compile_ns=compilation_ns,
                       reference_matches_original_stored_bits=True, deviation=deviation(reference, prediction),
                       metrics=paired_metrics(reference, prediction, task["y"], task["query"], helper),
                       table_bytes=model.table_bytes(), compilation_terms=model.initialization_terms(), cost=cost,
                       first_dense_ns=first_dense_ns, first_stream_ns=first_stream_ns,
                       batch_timing=benchmark, single_timing=singles,
                       comparison_artifact=artifact.name, comparison_sha256=sha(artifact))
            report["rows"].append(row)
            if (index + 1) % 12 == 0:
                print(json.dumps(dict(completed=index + 1, expected=144, fits=0, fresh_access=False)), flush=True)
        if len(record_cache) != 72 or len(task_cache) != 12:
            raise AssertionError("development storage cardinality differs")
        seal(args.fit)
        if source != {name: sha(HERE / name) for name in SOURCES}:
            raise AssertionError("streaming study source changed")
        report.update(status="complete", fixed_candidate_rows=144, stored_validation_traces=72,
                      unique_development_episodes=3072, boundary_cases=len(boundary_rows),
                      empirical_tolerance_rows=sum(row["deviation"]["empirical_tolerance_all"] for row in report["rows"]),
                      interpretation="Development numerical/cost qualification only; no independent quality or all-input error proof.")
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        report.update(wall_seconds=time.perf_counter() - wall, cpu_seconds=time.process_time() - cpu,
                      max_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        write(args.output / "RESULTS.json", report)
        print(json.dumps({key: value for key, value in report.items() if key != "rows"}, sort_keys=True), flush=True)
    if report["status"] == "complete":
        write(args.output / "CANDIDATES.json", {p.name: sha(p) for p in sorted(args.output.iterdir()) if p.is_file()})


if __name__ == "__main__":
    main()
