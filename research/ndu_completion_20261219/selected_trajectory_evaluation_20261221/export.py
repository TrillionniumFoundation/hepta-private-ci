"""Export nine fixed selected-training checkpoints before any target or old score access."""
import datetime
import gzip
import json
from pathlib import Path
import resource
import sys
import time
import traceback

import numpy as np

from checkpoint_gate import training_gate
from eval_common import (HERE, INPUT_SHA, PLAN, TRAIN_MANIFEST, TRAIN_TERMINAL, arrays, close_output, closed, dump, identity, npz,
                         parser, read_inputs, references, require, source_gate)
from laws import complete_law
from paths import check_path, run_path

ROUTES = ("STOP", "T", "TI", "I", "IT")


def export_model(args, config, data, reference, linear):
    key = f"{config['seed']}_{config['policy']}"
    output = args.output / key
    output.mkdir()
    actor = arrays(config["actor"])
    path_actor = None if config["static"] else (actor["weight"], actor["bias"])
    law_generator = reference.FrozenGenerator(config["generator"])
    path_generator = reference.FrozenGenerator(config["generator"])
    samples = dict(token=[], image=[], macs=[], route=[])
    info = dict(seed=config["seed"], policy=config["policy"], static=config["static"],
        generator_identity=identity(config["generator"]), actor_identity=identity(config["actor"]),
        law_batches=[], actual_paths=0, recorded_linear_calls=0, actor_decisions=0,
        coordinate_nodes=0, coordinate_greedy_action_differences=0, max_coordinate_probability_error=0.0,
        route_counts={name: 0 for name in ROUTES}, policy_macs=0)
    wall, cpu = time.monotonic(), time.process_time()
    with gzip.open(output / "paths.jsonl.gz", "xt", encoding="utf-8") as journal:
        def log(value):
            journal.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")
            journal.flush()
        for offset in range(0, len(data["id"]), PLAN["export_batch_size"]):
            stop = min(offset + PLAN["export_batch_size"], len(data["id"]))
            x, ids = data["x"][offset:stop], data["id"][offset:stop]
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                packed, tree, coordinate = complete_law(law_generator, actor, x, config["static"], reference, linear)
            name = f"law_{offset:04d}.npz"
            npz(output / name, dict(id=ids, **packed))
            info["law_batches"].append(dict(file=name, offset=offset, rows=len(ids), identity=identity(output / name)))
            info["coordinate_nodes"] += coordinate["nodes"]
            info["coordinate_greedy_action_differences"] += coordinate["greedy_action_differences"]
            info["max_coordinate_probability_error"] = max(info["max_coordinate_probability_error"],
                                                            coordinate["max_probability_error"])
            for row, input_id in enumerate(ids):
                log(dict(event="path_started", seed=config["seed"], policy=config["policy"],
                         input_id=int(input_id), index=offset + row))
                with np.errstate(over="raise", invalid="raise", divide="raise"):
                    observed, image = run_path(path_generator, path_actor, x[row], config["seed"],
                                               int(input_id), config["static"], reference)
                log(dict(event="path_returned", index=offset + row, observation=observed))
                require(observed["seed"] == config["seed"] and observed["input_id"] == int(input_id),
                        "Actual path identity changed")
                parity = check_path(observed, image, tree, packed, row, config["static"])
                log(dict(event="path_verified", index=offset + row, parity=parity))
                samples["token"].append(observed["token"])
                samples["image"].append(image.copy())
                samples["macs"].append(observed["macs"])
                samples["route"].append(ROUTES.index(observed["route"]))
                info["actual_paths"] += 1
                info["recorded_linear_calls"] += len(observed["linear_calls"])
                info["actor_decisions"] += len(observed["decisions"])
                info["route_counts"][observed["route"]] += 1
                info["policy_macs"] += observed["macs"]
    require(info["actual_paths"] == 359, "Incomplete policy path inventory")
    npz(output / "samples.npz", dict(id=data["id"], image=np.asarray(samples["image"], dtype=np.float64),
        **{n: np.asarray(samples[n], dtype=np.int64) for n in ("token", "macs", "route")}))
    info.update(passed=True, wall_seconds=time.monotonic() - wall, cpu_seconds=time.process_time() - cpu,
        timing_scope="complete-tree generation, coordinate diagnostics, actual paths, parity checks and persistence",
        full_tree_forward_logic_macs_per_input=37792 if config["static"] else 646432,
        additional_coordinate_audit_dot_macs_per_input=0 if config["static"] else 34560)
    dump(output / "RESULT.json", info)
    close_output(output)
    return info


def main():
    options = parser(__doc__)
    for name in ("training", "training-terminal", "inputs", "reference"):
        options.add_argument("--" + name, type=Path, required=True)
    args = options.parse_args()
    require(all(not args.output.resolve().is_relative_to(p.resolve())
                for p in (HERE, args.training, args.reference, args.inputs.parent)), "Output must be isolated")
    args.output.mkdir(parents=True, exist_ok=False)
    started, cpu, code = time.monotonic(), time.process_time(), 1
    record = dict(schema="hepta.selected-trajectory-evaluation.export.v1", publication=args.publication,
        source_freeze_sha256=args.freeze_sha256, started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        plan=PLAN, targets_opened=False, test_or_external_opened=False, automatic_retry=False,
        completed=[], policies={}, python=sys.version, numpy=np.__version__, executable=sys.executable)
    try:
        record["source_before"] = source_gate(args.freeze_sha256, args.reference)
        record["input_before"] = identity(args.inputs)
        models, record["training_gate"] = training_gate(args.training, args.training_terminal)
        record["training_terminal_before"] = identity(args.training_terminal)
        record["checkpoint_sources"] = [{n: str(v.relative_to(args.training)) if n in ("generator", "actor") else v
                                          for n, v in model.items()} for model in models]
        dump(args.output / "START.json", record)
        data = read_inputs(args.inputs)
        npz(args.output / "input_ids.npz", dict(id=data["id"]))
        reference, linear = references(args.reference)
        for config in models:
            key = f"{config['seed']}_{config['policy']}"
            record["policies"][key] = export_model(args, config, data, reference, linear)
            record["completed"].append(key)
            print(json.dumps(dict(completed_policy=key, actual_paths=359)), flush=True)
        require(len(record["completed"]) == 9
                and sum(len(v["law_batches"]) for v in record["policies"].values()) == 54
                and sum(v["actual_paths"] for v in record["policies"].values()) == PLAN["actual_paths"],
                "Incomplete predeclared evaluation inventory")
        code = 0
    except BaseException:
        record["failure"] = traceback.format_exc()
        print(record["failure"], file=sys.stderr, flush=True)
    try:
        record["source_after"] = source_gate(args.freeze_sha256, args.reference)
        record["input_after"] = identity(args.inputs)
        require(record["source_before"] == record["source_after"]
                and record["input_before"] == record["input_after"]
                and record["input_after"]["sha256"] == INPUT_SHA, "Evaluation source or input changed")
        closed(args.training, TRAIN_MANIFEST)
        record["training_terminal_after"] = identity(args.training_terminal)
        require(record["training_terminal_after"] == record["training_terminal_before"]
                and record["training_terminal_after"]["sha256"] == TRAIN_TERMINAL, "Training terminal changed")
        record["training_artifacts_unchanged"] = True
    except BaseException:
        code = 1
        record["identity_failure"] = traceback.format_exc()
    record.update(passed=code == 0, exit_code=code, elapsed_seconds=time.monotonic() - started,
        cpu_seconds=time.process_time() - cpu, process_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        ended_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
    dump(args.output / "RESULT.json", record)
    close_output(args.output)
    print(json.dumps(dict(passed=code == 0, exit_code=code, completed_policies=len(record["completed"]))), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
