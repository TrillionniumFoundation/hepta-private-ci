"""Consume all twelve closed fits and their true execution receipt; never select a fit."""
import hashlib
import json

import numpy as np

from eval_common import (ACTOR_SHAPES, ARMS, GENERATOR_SHAPES, POLICIES, SEEDS, TRAIN_FREEZE,
                         TRAIN_PUBLICATION, arrays, closed, identity, require)


def parameters(generator_path, actor_path, expected):
    generator, actor = arrays(generator_path), arrays(actor_path)
    for values, shapes in ((generator, GENERATOR_SHAPES), (actor, ACTOR_SHAPES)):
        require(set(values) == set(shapes), "Checkpoint array inventory differs")
        require(all(values[n].shape == shape and values[n].dtype == np.float64
                    and np.isfinite(values[n]).all() for n, shape in shapes.items()), "Invalid F64 parameter")
    actual = {"theta." + n.replace(".", "__"): hashlib.sha256(v.tobytes()).hexdigest()
              for n, v in generator.items()}
    actual.update(alpha=hashlib.sha256(actor["standard_weight"].tobytes()).hexdigest(),
                  beta=hashlib.sha256(actor["standard_bias"].tobytes()).hexdigest())
    require(actual == expected, "Exported parameter bytes differ from training record")
    require((actor["scale"] >= 1e-3).all(), "Fixed normalizer floor changed")
    weight = actor["standard_weight"] / actor["scale"][:, None]
    bias = actor["standard_bias"] - actor["mean"] @ weight
    require(np.array_equal(actor["weight"], weight)
            and np.allclose(actor["bias"], bias, atol=2e-11, rtol=0), "Raw and standardized parameters differ")
    return actor


def training_gate(root, receipt_path, receipt_sha):
    require(identity(receipt_path)["sha256"] == receipt_sha, "Training execution receipt changed")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["schema"] == "hepta.joint-low-cost-training.training-exit.v1"
            and receipt["actual_exit_code"] == 0 and receipt["terminal_state"] == "succeeded"
            and all(receipt[n] is True for n in ("output_complete", "output_durable", "exit_confirmed"))
            and receipt["source_freeze_sha256"] == TRAIN_FREEZE
            and receipt["source_publication"] == TRAIN_PUBLICATION, "Actual complete training exit is required")
    files = closed(root, receipt["training_manifest_sha256"])
    require(identity(root / "RESULT.json")["sha256"] == receipt["training_result_sha256"], "Training result changed")
    result = json.loads((root / "RESULT.json").read_bytes())
    sequence = [[seed, arm] for seed in SEEDS for arm in ARMS]
    require(result["schema"] == "hepta.joint-low-cost-training.training.v1" and result["passed"] is True
            and result["exit_code"] == 0 and result["completed"] == sequence and result["attempted"] == sequence
            and result["not_started"] == [] and result["completed_optimizer_updates"] == 7200
            and result["publication"] == TRAIN_PUBLICATION and result["automatic_retry"] is False
            and result["identity_before"] == result["identity_after"]
            and result["identity_before"]["source_freeze_sha256"] == TRAIN_FREEZE,
            "Twelve unchanged, successful, fixed fits are required")
    require(result["plan"]["steps"] == 600 and result["plan"]["batch_size"] == 64
            and result["plan"]["seeds"] == list(SEEDS) and result["plan"]["arms"] == list(ARMS), "Fit plan changed")
    require(set(result["runs"]) == {f"{s}_{a}" for s, a in sequence}, "Incomplete fit records")
    validated, models = {}, []
    for seed in SEEDS:
        batches = arrays(root / f"{seed}_batches.npz")
        fixed_batches = np.random.default_rng(seed + 1200000).integers(1078, size=(600, 64))
        require(set(batches) == {"indices", "train_ids"} and np.array_equal(batches["indices"], fixed_batches)
                and batches["indices"].dtype == np.int64, "Predeclared training batch sequence changed")
        hashes = [hashlib.sha256(row.tobytes()).hexdigest() for row in fixed_batches]
        initial_parameters, initial_normalizer = None, None
        for arm in ARMS:
            key, fit = f"{seed}_{arm}", root / f"{seed}_{arm}"
            info = json.loads((fit / "RESULT.json").read_bytes())
            require(info == result["runs"][key] and info["completed_updates"] == 600
                    and info["seed"] == seed and info["arm"] == arm
                    and info["fixed_parameters_unchanged"] is True and info["buffers_unchanged"] is True,
                    "Fit result does not match closed training result")
            closed(fit, files[key + "/MANIFEST.json"]["sha256"])
            rows = [json.loads(line) for line in (fit / "updates.jsonl").read_text().splitlines()]
            events = [json.loads(line) for line in (fit / "attempts.jsonl").read_text().splitlines()]
            require(len(rows) == 600 and len(events) == 1800, "Update or attempt journal incomplete")
            for step, row in enumerate(rows, 1):
                require((row["seed"], row["arm"], row["step"]) == (seed, arm, step)
                        and row["batch_indices_sha256"] == hashes[step - 1], "Update identity differs")
                for j, event in enumerate(("update_started", "optimizer_entered", "update_completed_and_logged")):
                    require(events[3 * (step - 1) + j] == dict(event=event, seed=seed, arm=arm, step=step),
                            "Optimizer event chain differs")
            require(rows[-1]["parameter_after"] == info["parameter_after"], "Final update differs from export")
            before = parameters(fit / "initial_generator.npz", fit / "initial_actor.npz", info["parameter_before"])
            after = parameters(fit / "generator.npz", fit / "actor.npz", info["parameter_after"])
            require(all(np.array_equal(before[n], after[n]) for n in ("mean", "scale")), "Normalizer changed")
            if initial_parameters is None:
                initial_parameters, initial_normalizer = info["parameter_before"], before
            require(info["parameter_before"] == initial_parameters
                    and all(np.array_equal(before[n], initial_normalizer[n]) for n in ("mean", "scale")),
                    "The four arms do not start from the same parameters and coordinates")
            active = set(info["trainable_parameters"])
            require(set(info["changed_parameters"]).issubset(active)
                    and all(info["parameter_after"][n] == digest for n, digest in info["parameter_before"].items()
                            if n not in active), "Frozen parameter changed")
            validated[key] = dict(completed_updates=600, changed_parameters=info["changed_parameters"],
                initial_training=info["initial_training"], final_training=info["final_training"],
                wall_seconds=info["wall_seconds"], cpu_seconds=info["cpu_seconds"],
                trainable_parameters=info["trainable_parameters"])
        for policy in POLICIES:
            initial = policy.startswith("initial_")
            fit = root / f"{seed}_{'actor_only' if initial else policy}"
            prefix = "initial_" if initial else ""
            models.append(dict(seed=seed, policy=policy, static=policy in ("static_T", "initial_static_T"),
                generator=fit / (prefix + "generator.npz"), actor=fit / (prefix + "actor.npz")))
    return models, dict(receipt=receipt, raw_members=len(files), completed_updates=7200, fits=validated,
        checkpoint_files={str(p.relative_to(root)): identity(p) for m in models for p in (m["generator"], m["actor"])})
