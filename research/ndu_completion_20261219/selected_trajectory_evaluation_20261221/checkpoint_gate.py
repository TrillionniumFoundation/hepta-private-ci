"""Bind nine final exports to real training exit, all artifacts and every Adam clock."""
import hashlib
import json
import numpy as np

from eval_common import (ACTOR_SHAPES, ARMS, GENERATOR_SHAPES, SEEDS, TRAIN_EXECUTION_FREEZE,
    TRAIN_FREEZE, TRAIN_INNER_MANIFEST, TRAIN_MANIFEST, TRAIN_PUBLICATION, TRAIN_RECEIPT,
    TRAIN_TERMINAL, arrays, closed, identity, require)


def parameter_identity(value):
    return dict(shape=list(value.shape), dtype=value.dtype.str,
                sha256=hashlib.sha256(value.tobytes(order="C")).hexdigest())


def parameters(folder, expected, initial):
    generator, actor = arrays(folder / "generator.npz"), arrays(folder / "actor.npz")
    for values, shapes in ((generator, GENERATOR_SHAPES), (actor, ACTOR_SHAPES)):
        require(set(values) == set(shapes), "Checkpoint array inventory differs")
        require(all(values[n].shape == shape and values[n].dtype == np.float64
                    and np.isfinite(values[n]).all() for n, shape in shapes.items()), "Invalid F64 parameter")
    actual = {"theta." + name.replace(".", "__"): parameter_identity(value)
              for name, value in generator.items()}
    actual.update(alpha=parameter_identity(actor["standard_weight"]), beta=parameter_identity(actor["standard_bias"]))
    require(set(expected) == set(actual) | {"mean", "scale", "costs"}
            and all(actual[name] == expected[name] for name in actual), "Final parameter bytes differ")
    require(all(parameter_identity(actor[n]) == expected[n] == initial[n] for n in ("mean", "scale"))
            and expected["costs"] == initial["costs"] and (actor["scale"] >= 1e-3).all(), "Fixed buffers changed")
    weight = actor["standard_weight"] / actor["scale"][:, None]
    bias = actor["standard_bias"] - actor["mean"] @ weight
    require(np.array_equal(actor["weight"], weight)
            and np.allclose(actor["bias"], bias, atol=2e-11, rtol=0), "Raw/standard coordinates differ")
    return set(actual)


def terminal_gate(path):
    require(identity(path)["sha256"] == TRAIN_TERMINAL, "Actual training tool terminal changed")
    raw = json.loads(path.read_bytes())
    require(raw.get("isError") is False and len(raw["content"]) == 1 and raw["content"][0]["type"] == "text",
            "Not the retained actual training tool reply")
    value = json.loads(raw["content"][0]["text"])
    require(value["job_id"] == "1a298a5edb8-d253-3841" and value["state"] == "succeeded"
            and value["exit_code"] == 0 and value["cancelled"] is False and value["timed_out"] is False
            and all(value[n] is True for n in ("output_complete", "output_durable", "terminal_publication_confirmed")),
            "Actual upstream training process did not complete")
    return dict(job_id=value["job_id"], terminal=identity(path), actual_exit_code=0)


def training_gate(root, terminal_path):
    terminal = terminal_gate(terminal_path)
    files = closed(root, TRAIN_MANIFEST)
    receipt_path = root / "TRAINING_EXIT.json"
    require(identity(receipt_path)["sha256"] == TRAIN_RECEIPT, "Training exit receipt changed")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["schema"] == "hepta.selected-trajectory-training.training-exit.v1"
            and receipt["actual_exit_code"] == receipt["scientific_driver_exit_code"] == 0
            and receipt["terminal_state"] == "succeeded" and receipt["timed_out"] is False
            and all(receipt[n] is True for n in ("output_complete", "output_durable", "exit_confirmed"))
            and receipt["source_freeze_sha256"] == TRAIN_FREEZE
            and receipt["publication"] == receipt["execution_publication"] == TRAIN_PUBLICATION
            and receipt["execution_freeze_sha256"] == TRAIN_EXECUTION_FREEZE
            and receipt["training_manifest_sha256"] == receipt["scientific_manifest_sha256"] == TRAIN_INNER_MANIFEST,
            "Wrong closed training execution chain")
    outer = json.loads((root / "RESULT.json").read_bytes())
    stage = json.loads((root / "stage/RESULT.json").read_bytes())
    require(outer["passed"] is True and outer["exit_code"] == outer["actual_wrapper_exit_code"] == 0
            and outer["collector_final_waitid"] == "ECHILD"
            and outer["identity_before"] == outer["identity_after"] == outer["final_identity"], "Collector did not close")
    require(stage["passed"] is True and stage["exit_code"] == stage["driver_exit_code"] == 0
            and stage["timed_out"] is False and stage["cleanup_incomplete"] is False
            and stage["descendant_cleanup"]["complete"] is True
            and stage["descendant_cleanup"]["final_waitid"] == "ECHILD"
            and stage["descendant_cleanup"]["observed"] == [] and stage["identity_before"] == stage["identity_after"],
            "Scientific driver or owned cleanup did not close")
    science = root / "stage/training"
    inner_files = closed(science, TRAIN_INNER_MANIFEST)
    result = json.loads((science / "RESULT.json").read_bytes())
    sequence = [[seed, arm] for seed in SEEDS for arm in ARMS]
    require(result["schema"] == "hepta.selected-trajectory-training.training.v1" and result["passed"] is True
            and result["exit_code"] == 0 and result["completed"] == result["attempted"] == sequence
            and result["not_started"] == [] and result["publication"] == TRAIN_PUBLICATION
            and result["automatic_retry"] is False and result["identity_before"] == result["identity_after"]
            and result["identity_before"]["source_freeze"]["sha256"] == TRAIN_FREEZE
            and result["evaluation_inputs_read"] is False and result["evaluation_targets_read"] is False,
            "Nine fixed train-only fits are required")
    require(result["plan"]["steps"] == 600 and result["plan"]["batch_size"] == 64
            and result["plan"]["replicas"] == 2 and result["plan"]["seeds"] == list(SEEDS)
            and result["plan"]["arms"] == list(ARMS) and result["returned_full_training_diagnostics"] == 12,
            "Fixed training or diagnostic inventory changed")
    for name in ("attempted_updates", "closed_updates", "backward_attempts", "backward_returned",
                 "optimizer_attempts", "optimizer_returned"):
        require(result["totals"][name] == 5400, "Incomplete training work: " + name)
    require(result["totals"]["completed_pi_paths"] == 691200
            and set(result["runs"]) == {f"{s}_{a}" for s, a in sequence}, "Incomplete fit/path inventory")
    models, validated, summed_macs = [], {}, dict(actual_training_forward_macs=0, logical_inference_macs=0)
    for seed in SEEDS:
        batches = arrays(science / f"{seed}_batches.npz")
        expected_batches = np.random.default_rng(seed + 1200000).integers(1078, size=(600, 64))
        require(set(batches) == {"indices", "train_ids"} and batches["indices"].dtype == np.int64
                and np.array_equal(batches["indices"], expected_batches), "Training batch sequence differs")
        initial = result["initials"][str(seed)]
        for arm in ARMS:
            key, folder = f"{seed}_{arm}", science / f"{seed}_{arm}"
            info = json.loads((folder / "RESULT.json").read_bytes())
            require(info == result["runs"][key] and (info["seed"], info["arm"]) == (seed, arm)
                    and info["fixed_buffers_unchanged"] is True and info["initial_reference"] == initial
                    and info["progress"]["closed_updates"] == 600
                    and info["progress"]["completed_pi_paths"] == 76800, "Fit closure or common initial state differs")
            closed(folder, inner_files[key + "/MANIFEST.json"]["sha256"])
            active = parameters(folder, info["parameter_after"], initial["state_identity"])
            require(set(info["trainable_parameters"]) == active and len(active) == 18
                    and set(info["changed_parameters"]).issubset(active), "Trainable parameter inventory differs")
            rows = [json.loads(line) for line in (folder / "updates.jsonl").read_text().splitlines()]
            events = [json.loads(line) for line in (folder / "attempts.jsonl").read_text().splitlines()]
            require(len(rows) == 600 and len(events) == 1800, "Update/attempt journal incomplete")
            previous = initial["state_identity"]
            fit_macs = {name: 0 for name in summed_macs}
            for step, row in enumerate(rows, 1):
                require((row["seed"], row["arm"], row["step"]) == (seed, arm, step)
                        and row["batch_indices_sha256"] == hashlib.sha256(expected_batches[step-1].tobytes()).hexdigest()
                        and row["parameter_before"] == previous, "Update identity or parameter chain differs")
                require(set(row["adam_steps"]) == active and all(v == step for v in row["adam_steps"].values()),
                        "Some Adam parameter clock was skipped")
                for j, event in enumerate(("update_started", "optimizer_entered", "update_completed_and_logged")):
                    require(events[3*(step-1)+j] == dict(event=event, seed=seed, arm=arm, step=step), "Event chain differs")
                previous = row["parameter_after"]
                for name in fit_macs:
                    fit_macs[name] += row[name]
            require(previous == info["parameter_after"]
                    and all(fit_macs[n] == info["progress"][n] for n in fit_macs), "Final export or MAC ledger differs")
            for name in summed_macs:
                summed_macs[name] += fit_macs[name]
            validated[key] = dict(completed_updates=600, changed_parameters=info["changed_parameters"],
                initial_training=initial["training_summary"], final_training=info["final_training"],
                timings=info["timings"], progress=info["progress"], trainable_parameters=info["trainable_parameters"])
            models.append(dict(seed=seed, policy=arm, static=False,
                               generator=folder / "generator.npz", actor=folder / "actor.npz"))
    require(all(summed_macs[n] == result["totals"][n] for n in summed_macs), "Global training MAC ledger differs")
    return models, dict(upstream_terminal=terminal, receipt=receipt, collector_members=len(files),
        inner_members=len(inner_files), completed_updates=5400, fits=validated, totals=result["totals"],
        initial_timings=result["initial_timings"], training_elapsed=result["elapsed_before_result_and_manifest"],
        diagnostic_forward_macs=result["returned_diagnostic_forward_macs"], backward_macs=None,
        checkpoint_files={str(p.relative_to(root)): identity(p) for m in models for p in (m["generator"], m["actor"])})
