"""Freeze -> receiver replay qualification -> all decoder fits -> fresh readout."""

import argparse
import contextlib
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import re
import resource
import sys
import time
import traceback

import numpy as np
import scipy

import receiver as R
import trace_decoder as D

HERE = Path(__file__).resolve().parent
SEEDS = (65201, 65203, 65209, 65311, 65317, 65323)
SUFFIX = (201, 203, 209, 311, 317, 323)
FAMILIES = ("frozen", "program16_11")
POLICIES = ("dense", "periodic8", "rise1")
LAWS = ("wide", "late")
PHASE_SIZE = {"qualify": 32, "train": 1024, "valid": 256, "fresh": 1024}
SEED_BASE = {("qualify", "wide"): 407000, ("qualify", "late"): 408000,
             ("train", "wide"): 417000, ("valid", "wide"): 427000, ("fresh", "wide"): 437000,
             ("train", "late"): 447000, ("valid", "late"): 457000, ("fresh", "late"): 467000}
SOURCE_FILES = ("receiver.py", "trace_decoder.py", "run_study.py", "outer_run.py", "PROTOCOL.md", "PARENT.json")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, value):
    content = json.dumps(value, indent=2, allow_nan=False) + "\n"
    Path(path).write_text(content)


def identity():
    return {name: sha(HERE / name) for name in SOURCE_FILES}


def arrays(path):
    with np.load(path, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def save(output, name, values):
    start = time.perf_counter()
    with (output / name).open("xb") as stream:
        np.savez_compressed(stream, **values)
    return {"artifact": name, "sha256": sha(output / name),
            "bytes": (output / name).stat().st_size, "write_wall_seconds": time.perf_counter() - start}


def check_inputs(args, pins):
    for name, expected in pins["relative_sources"].items():
        if sha(HERE.parent / name) != expected:
            raise ValueError("pinned simulator source differs: " + name)
    if sha(args.parent_fit / "CANDIDATES.json") != pins["parent_closure_sha256"]:
        raise ValueError("parent closure differs")
    closure = json.loads((args.parent_fit / "CANDIDATES.json").read_text())
    for name, expected in pins["parent_artifacts"].items():
        if closure.get(name) != expected or sha(args.parent_fit / name) != expected:
            raise ValueError("pinned parent differs: " + name)
    upstream = json.loads((HERE.parent / "ingress_edit" / "UPSTREAM.json").read_text())
    for row in upstream["files"]:
        raw = (args.upstream / row["path"]).read_bytes()
        blob = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if hashlib.sha256(raw).hexdigest() != row["sha256"] or blob != row["git_blob"]:
            raise ValueError("upstream differs: " + row["path"])


def load_runtime(args):
    spec = importlib.util.spec_from_file_location("frozen_message_policy", HERE.parent / "event_message_quality" / "message_policy.py")
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    source = args.upstream / "qualification/hcsn_continuation_20261205/dynamic_network"
    sys.path[:0] = [str(source), str(source / "deployment_precision")]
    from backend import Network32
    return policy, Network32("hcsn")


def parent(args, seed, family):
    raw = arrays(args.parent_fit / f"{seed}_{family}.npz")
    return {key.removeprefix("param_"): value for key, value in raw.items() if key.startswith("param_")}


def dataset(policy, output, slot, law, role):
    seed = SEED_BASE[(role, law)] + SUFFIX[slot]
    value = policy.sample(seed, PHASE_SIZE[role], law)
    save(output, f"{SEEDS[slot]}_{law}_{role}_task.npz", value)
    return value, seed


def case_prefix(seed, family, law, policy):
    return f"{seed}_{family}_{law}_{policy}"


def checked_trace(args, message_policy, model, params, data, policy, prefix, canonical=False):
    wall, cpu = time.perf_counter(), time.process_time()
    record, observed = D.capture(message_policy, model, params, data["x"], policy)
    receiver_artifact = save(args.output, prefix + "_receiver.npz", record)
    local_artifact = save(args.output, prefix + "_local.npz", {
        key: observed[key] for key in ("drive32", "state32", "features32", "packets")})
    checks, replay_t, replay_u = D.replay_guard(model, params, record, observed)
    if canonical:
        original = message_policy.simulate(model, params, data["x"], policy, "fp32")
        D.COUNTS["canonical_forward32"] += 1
        D.COUNTS["canonical_episodes"] += len(data["x"])
        checks.update({"canonical_full_state": R.bits_equal(original["state32"], observed["full_state32"]),
                       "canonical_features": R.bits_equal(original["features32"], observed["features32"]),
                       "canonical_sent": R.bits_equal(original["sent"], record["received"]),
                       "canonical_packets": R.bits_equal(original["packets"], observed["packets"])})
    report = {"prefix": prefix, "checks": checks, "all_bitwise": all(checks.values()),
              "receiver": receiver_artifact, "local": local_artifact,
              "sink_step_sha256": [R.digest(observed["steps32"][:, t]) for t in range(40)],
              "original_invariants": observed["invariants"],
              "packets_mean": float(observed["packets"].mean()), "packets_max": int(observed["packets"].max()),
              "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu}
    write_json(args.output / (prefix + "_guard.json"), report)
    if not report["all_bitwise"]:
        failed = {"original_" + key: value for key, value in observed.items() if isinstance(value, np.ndarray)}
        failed.update({"transcript_" + key: value for key, value in replay_t.items()})
        failed.update({"drive_" + key: value for key, value in replay_u.items()})
        if canonical:
            failed["canonical_full_state32"] = original["state32"]
        save(args.output, prefix + "_FAILED_REPLAY.npz", failed)
        raise ArithmeticError("receiver-only exact replay failed: " + prefix)
    return D.views(record, observed), report


def checked_phase(folder, expected_sha, phase):
    if not re.fullmatch("[0-9a-f]{64}", expected_sha) or sha(folder / "CANDIDATES.json") != expected_sha:
        raise ValueError("published predecessor closure identity is required")
    for name, expected in json.loads((folder / "CANDIDATES.json").read_text()).items():
        if Path(name).name != name or sha(folder / name) != expected:
            raise ValueError("sealed predecessor member differs: " + name)
    source = json.loads((folder / "SOURCE.json").read_text())
    execution = json.loads((folder / "EXECUTION.json").read_text())
    if source["files"] != identity() or source["phase"] != phase or execution["status"] != "complete":
        raise ValueError("predecessor phase/source incomplete or changed")


def qualify(args, policy, model):
    reports = []
    by_name = {p["name"]: p for p in policy.POLICIES}
    for slot, seed in enumerate(SEEDS):
        for law in LAWS:
            data, data_seed = dataset(policy, args.output, slot, law, "qualify")
            for family in FAMILIES:
                params = parent(args, seed, family)
                for name in POLICIES:
                    prefix = case_prefix(seed, family, law, name)
                    _, report = checked_trace(args, policy, model, params, data, by_name[name], prefix, canonical=True)
                    report["data_seed"] = data_seed
                    reports.append(report)
            print(json.dumps({"qualified_seed": seed, "law": law, "cases": len(reports)}), flush=True)
    # Real record boundary rejection; no extra forward or fitting is performed.
    record = arrays(args.output / (reports[0]["prefix"] + "_receiver.npz"))
    rejection = {}
    for label, malformed in (("undeclared_source_metadata", {**record, "onsets": np.zeros(1)}),
                             ("unreceived_payload", {key: value.copy() for key, value in record.items()})):
        if label == "unreceived_payload":
            malformed["received"][0, 0, 0] = False
            malformed["payload32"][0, 0, 0, 0] = np.float32(1)
        try:
            R.validate(malformed)
        except ValueError:
            rejection[label] = True
        else:
            rejection[label] = False
    bad_params = {key: value.copy() for key, value in params.items()}
    bad_params["input"][7, 0] = np.float32(1)
    try:
        R.check_profile(model, bad_params)
    except ValueError:
        rejection["direct_source_value_bypass"] = True
    else:
        rejection["direct_source_value_bypass"] = False
    if len(reports) != 72 or not all(rejection.values()) or D.COUNTS["candidate_heads"]:
        raise ArithmeticError("qualification count or boundary guard differs")
    write_json(args.output / "QUALIFICATION.json", {"complete": True, "cases": reports, "rejected": rejection,
               "unique_task_episodes": 384, "counts": D.COUNTS, "fits": 0})


def fit(args, policy, model):
    checked_phase(args.qualification, args.qualification_manifest_sha256, "qualify")
    if not re.fullmatch("[0-9a-f]{40}", args.qualification_commit):
        raise ValueError("published qualification commit required before fit")
    by_name, candidates, selected = {p["name"]: p for p in policy.POLICIES}, [], []
    bases = {}
    for view, width in (("Z", 3), ("H", 28), ("U", 40), ("T", 320)):
        for basis in D.BASES:
            projection, phase = D.basis_parameters(width, basis)
            bases[(view, basis)] = projection, phase
            save(args.output, f"basis_{view}_{basis}.npz", {"projection64": projection, "phase64": phase})
    for slot, seed in enumerate(SEEDS):
        for law in LAWS:
            train, train_seed = dataset(policy, args.output, slot, law, "train")
            valid, valid_seed = dataset(policy, args.output, slot, law, "valid")
            for family in FAMILIES:
                params = parent(args, seed, family)
                for name in POLICIES:
                    prefix = case_prefix(seed, family, law, name)
                    xt, gt = checked_trace(args, policy, model, params, train, by_name[name], prefix + "_train")
                    xv, gv = checked_trace(args, policy, model, params, valid, by_name[name], prefix + "_valid")
                    for view in D.VIEWS:
                        center, scale = D.normalization(xt[view], train["query"])
                        for basis in D.BASES:
                            wall, cpu = time.perf_counter(), time.process_time()
                            projection, phase = bases[(view, basis)]
                            dt = D.design(xt[view], train["query"], center, scale, projection, phase)
                            dv = D.design(xv[view], valid["query"], center, scale, projection, phase)
                            w64, solved = D.fit_grid(dt, train["y"], train["query"])
                            w32 = w64.astype(np.float32)
                            pt = np.stack([D.predict(dt, train["query"], w) for w in w32])
                            pv = np.stack([D.predict(dv, valid["query"], w) for w in w32])
                            metrics = [D.metrics(p, valid["y"], valid["query"]) for p in pv]
                            choice = 0
                            for index in range(1, len(D.LAMBDAS)):
                                if metrics[index]["mse"] < metrics[choice]["mse"]:
                                    choice = index
                            artifact = save(args.output, prefix + f"_{view}_{basis}_heads.npz", {
                                "center32": center, "scale32": scale, "weights64": w64, "weights32": w32,
                                "train_prediction32": pt, "valid_prediction32": pv})
                            row = {"seed": seed, "family": family, "law": law, "policy": name,
                                   "view": view, "basis": basis, "train_seed": train_seed, "valid_seed": valid_seed,
                                   "raw_width": xt[view].shape[1], "parameters_per_head": int(w32[0].size),
                                   "head_solve": solved, "validation": metrics,
                                   "training": [D.metrics(p, train["y"], train["query"]) for p in pt],
                                   "train_trace": gt["prefix"], "valid_trace": gv["prefix"],
                                   "zero_valid": D.metrics(np.zeros(len(valid["y"])), valid["y"], valid["query"]),
                                   "lambda_index": choice, "lambda": D.LAMBDAS[choice],
                                   "wall_seconds": time.perf_counter() - wall, "cpu_seconds": time.process_time() - cpu,
                                   **artifact}
                            candidates.append(row)
                            selected.append({key: row[key] for key in
                                             ("seed", "family", "law", "policy", "view", "basis", "artifact", "sha256", "lambda_index", "lambda")})
                    write_json(args.output / "FIT.json", {"complete": False, "rows": candidates, "selected": selected})
            print(json.dumps({"fit_seed": seed, "law": law, "basis_fits": len(candidates)}), flush=True)
    if (len(candidates) != 576 or D.COUNTS["candidate_heads"] != 1728
            or D.COUNTS["svd_decompositions"] != 1152 or D.COUNTS["instrumented_episodes"] != 92160):
        raise ArithmeticError("predeclared development cardinality differs")
    checked_phase(args.qualification, args.qualification_manifest_sha256, "qualify")
    write_json(args.output / "FIT.json", {"complete": True, "rows": candidates, "selected": selected,
               "fresh_access": False, "unique_train_episodes": 12288, "unique_validation_episodes": 3072,
               "counts": D.COUNTS, "qualification_commit": args.qualification_commit})


def evaluate(args, policy, model):
    checked_phase(args.fit, args.fit_manifest_sha256, "fit")
    if not re.fullmatch("[0-9a-f]{40}", args.fit_commit):
        raise ValueError("published fit commit required before fresh generation")
    frozen = json.loads((args.fit / "FIT.json").read_text())
    if not frozen["complete"] or len(frozen["selected"]) != 576:
        raise ValueError("incomplete frozen fit")
    choices = {(r["seed"], r["family"], r["law"], r["policy"], r["view"], r["basis"]): r for r in frozen["selected"]}
    by_name, rows = {p["name"]: p for p in policy.POLICIES}, []
    for slot, seed in enumerate(SEEDS):
        for law in LAWS:
            fresh, fresh_seed = dataset(policy, args.output, slot, law, "fresh")
            for family in FAMILIES:
                params = parent(args, seed, family)
                for name in POLICIES:
                    prefix = case_prefix(seed, family, law, name)
                    xx, guard = checked_trace(args, policy, model, params, fresh, by_name[name], prefix + "_fresh")
                    for view in D.VIEWS:
                        for basis in D.BASES:
                            selected = choices[(seed, family, law, name, view, basis)]
                            artifact = args.fit / selected["artifact"]
                            if sha(artifact) != selected["sha256"]:
                                raise ValueError("selected fit artifact differs")
                            z = arrays(artifact)
                            frozen_basis = arrays(args.fit / f"basis_{view}_{basis}.npz")
                            wall, cpu = time.perf_counter(), time.process_time()
                            design = D.design(xx[view], fresh["query"], z["center32"], z["scale32"],
                                              frozen_basis["projection64"], frozen_basis["phase64"])
                            prediction = D.predict(design, fresh["query"], z["weights32"][selected["lambda_index"]])
                            row = {**selected, "fresh_seed": fresh_seed, "trace": guard["prefix"],
                                   "prediction_metrics": D.metrics(prediction, fresh["y"], fresh["query"]),
                                   "zero_reference": D.metrics(np.zeros(len(prediction)), fresh["y"], fresh["query"]),
                                   "prediction_wall_seconds": time.perf_counter() - wall,
                                   "prediction_cpu_seconds": time.process_time() - cpu,
                                   "packets_mean": guard["packets_mean"], "packets_max": guard["packets_max"]}
                            row["prediction_artifact"] = save(args.output, prefix + f"_{view}_{basis}_prediction.npz", {
                                "prediction32": prediction, "target64": fresh["y"], "query32": fresh["query"]})
                            rows.append(row)
            write_json(args.output / "EVALUATION.json", {"complete": False, "rows": rows})
            print(json.dumps({"fresh_seed": seed, "law": law, "prediction_rows": len(rows)}), flush=True)
    if (len(rows) != 576 or D.COUNTS["candidate_heads"] or D.COUNTS["svd_decompositions"]
            or D.COUNTS["instrumented_episodes"] != 73728):
        raise ArithmeticError("fresh count or no-fit boundary differs")
    checked_phase(args.fit, args.fit_manifest_sha256, "fit")
    write_json(args.output / "EVALUATION.json", {"complete": True, "rows": rows, "counts": D.COUNTS,
               "unique_fresh_episodes": 12288, "fits": 0, "fit_commit": args.fit_commit,
               "fit_manifest_sha256": args.fit_manifest_sha256, "fresh_used_for_selection": False})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("qualify", "fit", "evaluate"))
    for key in ("upstream", "parent-fit", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--source-commit", required=True)
    for key in ("qualification", "fit"):
        parser.add_argument("--" + key, type=Path)
        parser.add_argument("--" + key + "-commit", default="")
        parser.add_argument("--" + key + "-manifest-sha256", default="")
    args = parser.parse_args()
    if not re.fullmatch("[0-9a-f]{40}", args.source_commit):
        raise ValueError("published source identity required")
    args.output.mkdir(parents=True, exist_ok=False)
    wall, cpu, status, error, policy = time.perf_counter(), time.process_time(), "failed", None, None
    source = identity()
    pins = json.loads((HERE / "PARENT.json").read_text())
    with (args.output / "NUMPY_CONFIG.txt").open("x") as config_output:
        with contextlib.redirect_stdout(config_output):
            np.show_config()
    write_json(args.output / "SOURCE.json", {"source_commit": args.source_commit, "files": source,
               "phase": args.phase, "started_utc": datetime.now(timezone.utc).isoformat(),
               "python": sys.version, "numpy": np.__version__, "scipy": scipy.__version__, "platform": platform.platform()})
    try:
        runtime = pins["expected_runtime"]
        if (f"{sys.version_info.major}.{sys.version_info.minor}" != runtime["python_major_minor"]
                or np.__version__ != runtime["numpy"] or scipy.__version__ != runtime["scipy"]):
            raise ValueError("predeclared numerical runtime differs")
        check_inputs(args, pins)
        policy, model = load_runtime(args)
        {"qualify": qualify, "fit": fit, "evaluate": evaluate}[args.phase](args, policy, model)
        check_inputs(args, pins)
        if source != identity():
            raise ValueError("study source changed during execution")
        status = "complete"
    except BaseException:
        error = traceback.format_exc()
        raise
    finally:
        write_json(args.output / "EXECUTION.json", {"status": status, "error": error,
                   "wall_seconds_after_imports": time.perf_counter() - wall,
                   "cpu_seconds_after_imports": time.process_time() - cpu,
                   "max_rss_platform_units": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                   "counts": D.COUNTS, "original_policy_counts": policy.COUNTS if policy else None,
                   "inherited_parent_costs": pins["inherited_parent_costs"],
                   "backward_calls": 0, "hidden_parameter_edits": 0, "external_model_calls": 0, "gpu_used": False})
    if status == "complete":
        write_json(args.output / "CANDIDATES.json", {p.name: sha(p) for p in sorted(args.output.iterdir()) if p.is_file()})


if __name__ == "__main__":
    main()
