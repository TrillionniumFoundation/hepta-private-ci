"""Immutable source -> boundary qualification -> fit -> prepare -> predict -> grade."""
import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time
import traceback
import numpy as np

import data as D
import heads as H
import messages as M

HERE = Path(__file__).resolve().parent
SOURCE_FILES = ("PROTOCOL.md", "data.py", "messages.py", "heads.py",
                "original_policy.py", "run_study.py", "outer_run.py")
PAIRS = tuple(itertools.combinations(range(7), 2))


def identity():
    return {name: D.digest(HERE / name) for name in SOURCE_FILES}


def runtime():
    if sys.version_info[:2] != (3, 9) or np.__version__ != "2.0.2":
        raise ValueError("new frozen Mac runtime requires Python3.9 and NumPy2.0.2")
    env = {key: os.environ.get(key) for key in
           ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS")}
    if set(env.values()) != {"1"}:
        raise ValueError("single-thread environment required")
    return {"python": sys.version, "executable": sys.executable, "numpy": np.__version__,
            "platform": platform.platform(), "thread_environment": env}


def checked_phase(folder, expected, phase):
    if len(expected) != 64 or D.digest(folder / "CLOSURE.json") != expected:
        raise ValueError("exact predecessor closure required")
    closure = json.loads((folder / "CLOSURE.json").read_text())
    if closure["phase"] != phase or closure["source"] != identity():
        raise ValueError("predecessor phase or source changed")
    for name, expected_file in closure["files"].items():
        if Path(name).name != name or D.digest(folder / name) != expected_file:
            raise ValueError("predecessor bytes changed: " + name)
    execution = json.loads((folder / "EXECUTION.json").read_text())
    if execution["status"] != "complete":
        raise ValueError("predecessor did not complete")
    return closure


def seal(output, phase):
    closure = {"schema": "hepta.research.sparse-circuit-closure.v1", "phase": phase,
               "source": identity(),
               "files": {p.name: D.digest(p) for p in sorted(output.iterdir()) if p.is_file()}}
    D.write_json(output / "CLOSURE.json", closure)
    print(json.dumps({"phase": phase, "closure_sha256": D.digest(output / "CLOSURE.json")}), flush=True)


def qualify(args):
    refusals = M.qualify_packet_boundary()
    reports = []
    for law in D.LAWS:
        record = D.generate(args.output, D.TEMPLATES[0], "qualify", law)
        observed, query = D.source_only(args.output / record["source"])
        for program in M.PROGRAMS:
            emitted, flags = M.local_traces(observed, program)
            for policy in M.POLICIES:
                for fault in M.FAULTS:
                    for pair in ((0, 6), (2, 5)):
                        _, counts, _ = M.wire_view(emitted, flags, program, policy, pair, fault,
                                                  bytes.fromhex(record["source_sha256"]))
                        reports.append({"law": law, "program": program[0], "policy": policy,
                                        "fault": fault, "pair": pair, **counts})
        if law == "wide":
            mutations = {
                "extra_metadata": {"source_q24": observed, "local_query": query, "target": np.zeros(len(query))},
                "wrong_dtype": {"source_q24": observed.astype(np.float32), "local_query": query},
                "wrong_query": {"source_q24": observed, "local_query": np.zeros_like(query)},
            }
            invalid_marker = observed.copy()
            invalid_marker[0, 0, 0, 1] = 2
            mutations["wrong_marker"] = {"source_q24": invalid_marker, "local_query": query}
            for label, value in mutations.items():
                path = args.output / (label + ".npz")
                D.save_npz(path, **value)
                try:
                    D.source_only(path)
                except ValueError as exc:
                    refusals[label] = str(exc)
                else:
                    raise AssertionError("unrefused source: " + label)
    probe = np.zeros((1, 40, 7, 2), dtype=np.int32)
    probe[:, 36:38, 0] = [1234567, D.Q]
    trace, flags = M.local_traces(probe, M.PROGRAMS[-1])
    assert np.array_equal(trace[0, 37:, 0], np.tile([1234567, D.Q], (3, 1)))
    state, _ = M.offline_view(trace, flags, "rise1_retry", "drop_first_event")
    assert state[0, 0].tolist() == [1234567, D.Q]
    late, _ = M.offline_view(trace, flags, "rise1_retry", "delay3")
    assert late[0, 0].tolist() == [0, 0]
    D.write_json(args.output / "QUALIFICATION.json",
                 {"packet_and_source_refusals": refusals, "views": reports,
                  "all_views_bitwise": all(r["all_receiver_coordinates_bitwise_equal"] for r in reports),
                  "latest_onset_hold_retry_drop_passed": True,
                  "latest_onset_delay3_zero_information_confirmed": True})


def selection(records):
    eligible = [x for x in records if max(x["validation_mse"]) <= .02]
    if eligible:
        key = lambda x: (x["validation_mean_bytes"], max(x["validation_mse"]), x["id"])
        chosen = min(eligible, key=key)
        return chosen, True
    return min(records, key=lambda x: (max(x["validation_mse"]), x["id"])), False


def fit(args):
    checked_phase(args.predecessor, args.predecessor_sha, "qualify")
    selected = {}
    data_records = []
    for template in D.TEMPLATES:
        dataset = {}
        for role in ("train", "valid"):
            for law in D.LAWS:
                record = D.generate(args.output, template, role, law)
                observed, query = D.source_only(args.output / record["source"])
                target = D.load_npz(args.output / record["labels"])["target"]
                dataset[(role, law)] = (observed, query, target)
                data_records.append(record)
        all_records, all_heads = [], []
        for program in M.PROGRAMS:
            traces = {key: M.local_traces(value[0], program) for key, value in dataset.items()}
            for policy in M.POLICIES:
                training = [M.offline_view(*traces[("train", law)], policy, "normal")[0] for law in D.LAWS]
                validation = [(law, fault,
                    *M.offline_view(*traces[("valid", law)], policy, fault))
                    for law in D.LAWS for fault in ("normal", "drop_first_event")]
                train_query = np.concatenate([dataset[("train", law)][1] for law in D.LAWS])
                train_target = np.concatenate([dataset[("train", law)][2] for law in D.LAWS])
                for pair in PAIRS:
                    train_x = np.concatenate([x[:, pair, :].reshape(len(x), 4) for x in training])
                    valid_views = [(law, fault, x[:, pair, :].reshape(len(x), 4),
                                    int(counts[:, pair].sum()) / len(x) * M.PACKET_BYTES)
                                   for law, fault, x, counts in validation]
                    for ridge in H.LAMBDAS:
                        head = H.fit(train_x, train_query, train_target, ridge)
                        errors = []
                        for law, fault, x, _ in valid_views:
                            _, query, target = dataset[("valid", law)]
                            errors.append(H.mse(H.predict(head, x, query), target))
                        candidate_id = "{}:{}:{}-{}:{:.8g}".format(program[0], policy, *pair, ridge)
                        row = {"id": candidate_id, "program": list(program), "policy": policy,
                               "pair": list(pair), "ridge": ridge, "head_index": len(all_heads),
                               "validation_mse": errors,
                               "validation_mean_bytes": float(np.mean([v[3] for v in valid_views]))}
                        all_records.append(row)
                        all_heads.append(head)
        weights_name = "{}_all_heads.npz".format(template)
        D.save_npz(args.output / weights_name, heads=np.stack(all_heads))
        D.write_json(args.output / "{}_all_candidates.json".format(template), all_records)
        main, ok = selection(all_records)
        roles = {"main": {"candidate": main, "validation_eligible": ok}}
        for policy in M.POLICIES:
            chosen, eligible = selection([x for x in all_records if x["policy"] == policy])
            roles[policy] = {"candidate": chosen, "validation_eligible": eligible}
        selected[str(template)] = {"weights": weights_name, "roles": roles}
        print(json.dumps({"template": template, "candidate_count": len(all_records),
                          "selected": main["id"], "validation_eligible": ok,
                          "worst_validation_mse": max(main["validation_mse"])}), flush=True)
    D.write_json(args.output / "DATASETS.json", data_records)
    D.write_json(args.output / "SELECTION.json", selected)


def prepare(args):
    checked_phase(args.predecessor, args.predecessor_sha, "fit")
    records = [D.generate(args.output, template, "fresh", law)
               for template in D.TEMPLATES for law in D.LAWS]
    D.write_json(args.output / "DATASETS.json", records)
    D.write_json(args.output / "FIT_BINDING.json", {"fit_sha256": args.predecessor_sha})


def predict(args):
    checked_phase(args.predecessor, args.predecessor_sha, "fit")
    checked_phase(args.dataset, args.dataset_sha, "prepare")
    if json.loads((args.dataset / "FIT_BINDING.json").read_text())["fit_sha256"] != args.predecessor_sha:
        raise ValueError("fresh data prepared for different fit closure")
    selected = json.loads((args.predecessor / "SELECTION.json").read_text())
    datasets = json.loads((args.dataset / "DATASETS.json").read_text())
    reports = []
    for record in datasets:
        observed, query = D.source_only(args.dataset / record["source"])
        choice = selected[str(record["template"])]
        coefficients = D.load_npz(args.predecessor / choice["weights"])["heads"]
        unique = {row["candidate"]["id"]: row["candidate"] for row in choice["roles"].values()}
        for candidate in unique.values():
            program, pair = tuple(candidate["program"]), tuple(candidate["pair"])
            emitted, flags = M.local_traces(observed, program)
            for fault in M.FAULTS:
                begin_wall, begin_cpu = time.perf_counter(), time.process_time()
                x, counts, canaries = M.wire_view(emitted, flags, program, candidate["policy"], pair, fault,
                                                bytes.fromhex(record["source_sha256"]))
                codec_wall = time.perf_counter() - begin_wall
                codec_cpu = time.process_time() - begin_cpu
                prediction = H.predict(coefficients[candidate["head_index"]], x, query)
                name = "{}_{}_{}.npz".format(record["prefix"], candidate["head_index"], fault)
                D.save_npz(args.output / name, prediction=prediction, receiver_q24=x)
                canary_name = name.removesuffix(".npz") + "_wire_canary.json"
                D.write_json(args.output / canary_name, canaries)
                roles = [role for role, item in choice["roles"].items()
                         if item["candidate"]["id"] == candidate["id"]]
                reports.append({"dataset": record["prefix"], "template": record["template"],
                                "law": record["law"], "fault": fault, "candidate": candidate,
                                "roles": roles, "prediction": name, "source_sha256": record["source_sha256"],
                                "episodes": len(query), "codec_wall_seconds": codec_wall,
                                "codec_cpu_seconds": codec_cpu, **counts})
        print(json.dumps({"fresh_predicted": record["prefix"], "unique_candidates": len(unique),
                          "labels_read": False}), flush=True)
    D.write_json(args.output / "PREDICTIONS.json", reports)
    D.write_json(args.output / "BINDING.json", {"fit_sha256": args.predecessor_sha,
                 "dataset_sha256": args.dataset_sha, "fresh_labels_read": False})


def grade(args):
    checked_phase(args.predecessor, args.predecessor_sha, "predict")
    checked_phase(args.dataset, args.dataset_sha, "prepare")
    binding = json.loads((args.predecessor / "BINDING.json").read_text())
    if binding["dataset_sha256"] != args.dataset_sha:
        raise ValueError("prediction used different fresh inputs")
    datasets = {r["prefix"]: r for r in json.loads((args.dataset / "DATASETS.json").read_text())}
    predictions = json.loads((args.predecessor / "PREDICTIONS.json").read_text())
    results = []
    for row in predictions:
        original = datasets[row["dataset"]]
        target = D.load_npz(args.dataset / original["labels"])["target"]
        owner = json.loads((args.dataset / original["owner_metadata"]).read_text())
        prediction = D.load_npz(args.predecessor / row["prediction"])["prediction"]
        error = H.mse(prediction, target)
        results.append({**row, "mse": error, "maximum_absolute_error": float(abs(prediction-target).max()),
                        "correct_relevant_pair": set(row["candidate"]["pair"]) == set(owner["hidden_roles"][:2]),
                        "encoded_bytes_per_episode": row["encoded_bytes"] / len(target),
                        "quality_pass_mse_005": error <= .05})
    primary = [r for r in results if "main" in r["roles"] and r["fault"] != "delay3"]
    stress = [r for r in results if "main" in r["roles"] and r["fault"] == "delay3"]
    D.write_json(args.output / "RESULTS.json", results)
    D.write_json(args.output / "SUMMARY.json",
                 {"primary_groups": len(primary), "primary_passed": sum(x["quality_pass_mse_005"] for x in primary),
                  "stress_groups": len(stress), "stress_passed": sum(x["quality_pass_mse_005"] for x in stress),
                  "primary_worst_mse": max(x["mse"] for x in primary),
                  "primary_all_correct_pairs": all(x["correct_relevant_pair"] for x in primary),
                  "fresh_unique_episodes": 12288, "fresh_group_episode_reuses_are_not_independent": True,
                  "actual_encoded_bytes_all_preselected_views": sum(x["encoded_bytes"] for x in results),
                  "actual_codec_wall_seconds_all_views": sum(x["codec_wall_seconds"] for x in results),
                  "physical_network": False, "native_cell": False, "pouw": False,
                  "backward_calls": 0, "external_model_calls": 0})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("qualify", "fit", "prepare", "predict", "grade"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--predecessor", type=Path)
    parser.add_argument("--predecessor-sha")
    parser.add_argument("--dataset", type=Path)
    parser.add_argument("--dataset-sha")
    args = parser.parse_args()
    args.output.mkdir(parents=False, exist_ok=False)
    started_wall, started_cpu = time.perf_counter(), time.process_time()
    report = {"phase": args.phase, "started_utc": datetime.now(timezone.utc).isoformat(),
              "source": identity(), "status": "started"}
    code = 0
    try:
        report["runtime"] = runtime()
        globals()[args.phase](args)
        report["status"] = "complete"
    except Exception as exc:
        code = 1
        report.update(status="failed", error_type=type(exc).__name__, error=str(exc))
        traceback.print_exc()
    report.update(finished_utc=datetime.now(timezone.utc).isoformat(),
                  wall_seconds_after_imports=time.perf_counter()-started_wall,
                  cpu_seconds_after_imports=time.process_time()-started_cpu,
                  maximum_rss_platform_units=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  affine_head_fits=H.COUNTS["affine_head_fits"], backward_calls=0,
                  external_model_calls=0, gpu_used=False)
    D.write_json(args.output / "EXECUTION.json", report)
    if code == 0:
        seal(args.output, args.phase)
    raise SystemExit(code)


if __name__ == "__main__":
    main()
