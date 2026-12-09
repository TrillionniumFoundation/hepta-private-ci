"""Full original artifact population and loss/path/optimizer receipt binding."""

import gzip
import json
import math

from common import read, require, sha, verify_inventory
from fixed_family import words
from plan import case, cases_for


def task(root, declared, reported):
    row = {key: value for key, value in reported.items() if key != "word_index"}
    require(read(root / "CASE.json") == declared and read(root / "TASK.json") == row,
            "The exact case or retained task receipt differs")
    require(sha(root / "LOSS.json.gz") == row["loss_receipt_sha256"]
            and sha(root / "TARGETS.json") == row["target_receipt_sha256"], "Original loss/target receipt changed")
    with gzip.open(root / "LOSS.json.gz", "rt") as handle:
        loss = json.load(handle)
    require(loss["complete_form_count"] == 8, "The original complete proper-loss family differs")
    for metric in ("joint", "marginal"):
        form = next(f for f in loss["new_forms"] if f["arm"] == metric and f["estimator"] == "target_text_rb")
        require(math.isfinite(row[metric]) and form["risk"]["actual_cpu_hex"] == row[metric].hex(),
                "Reported proper risk is not the original retained CPU value")
    require(len(row["paths"]) == 4 and [p["particle"] for p in row["paths"]] == [0, 1, 2, 3],
            "Four complete independent particle addresses are required")
    totals = {"core": 0, "actor": 0, "verify": 0}
    credits, path_cpu, path_wall = [], [], []
    filenames = {"image": "image.png", "audio": "audio.wav", "video": "video.apng", "text": "text.txt"}
    for particle in row["paths"]:
        directory = root / f"particle-{particle['particle']:02d}"
        path = read(directory / "PATH.json")
        require(sha(directory / "PATH.json") == particle["path_sha256"]
                and path["status"] == particle["status"] == "delivered"
                and path["observation_sha256"] == particle["observation_sha256"]
                and path["service_account"]["phase"] == "delivered"
                and 65 <= path["service_account"]["spent_service_credits"] <= 190,
                "The complete reserved-budget output path changed")
        require({key: sha(directory / "media" / filename) for key, filename in filenames.items()} == path["media_sha256"],
                "A real native media byte changed")
        if row["fixed_actions"] is not None:
            require([d["selected_action"] for d in path["decisions"]] == row["fixed_actions"]
                    and path["actual_actor_draws"] == 0, "A fixed baseline did not execute its exact word")
        require(path["information_profile"] == row["information_profile"], "The actor information profile changed")
        totals["core"] += path["actual_core_transitions"]
        totals["actor"] += path["actual_actor_draws"]
        totals["verify"] += path["actual_verification_decoder_calls"]
        credits.append(path["service_account"]["spent_service_credits"])
        path_cpu.append(path["cpu_seconds"])
        path_wall.append(path["wall_seconds"])
    require(totals == {"core": row["core_transitions"], "actor": row["stochastic_actor_draws"],
                       "verify": row["verification_decoder_calls"]}
            and credits == row["service_credits_each_path"]
            and math.fsum(credits) / 4 == row["mean_service_credits"]
            and math.fsum(path_cpu) / 4 == row["mean_path_cpu_seconds"]
            and math.fsum(path_wall) / 4 == row["mean_path_wall_seconds"], "Risk/cost/path aggregation differs")
    if row["differentiate"]:
        gradient = read(root / "GRADIENT.json")
        require(sha(root / "GRADIENT.json") == row["gradient_receipt_sha256"]
                and sha(root / "RAW_GRADIENT.npz") == gradient["raw_file_sha256"]
                and len(gradient["parameter_order"]) == len(set(gradient["parameter_order"])) == len(gradient["blocks"]) == 4
                and gradient["parameter_order"] == [b["parameter"] for b in gradient["blocks"]]
                and all(b["parameter"].startswith("actor.") and b["unused"] is False for b in gradient["blocks"]),
                "The complete original four-block actor derivative evidence differs")
        return gradient
    return None


def block(root, job, expected_pins=None):
    inventory_hash = verify_inventory(root)
    require(read(root / "PLAN.json")["job"] == job, "Scientific job differs from its frozen registration")
    result = read(root / "RESULTS.json")
    require(result["job_id"] == job["job_id"] and (expected_pins is None or result["source_pins"] == expected_pins),
            "Scientific source or job identity differs")
    admitted = read(root / "ADMISSION.json")
    require(admitted["source_pins"] == result["source_pins"]
            and admitted["ancestor_frozen_generator_sha256"] == result["ancestor_frozen_generator_sha256"],
            "Frozen ancestor generator binding differs")
    tasks = []
    if job["role"] == "TRAIN":
        require(result["status"] == "complete_training_block" and result["actual_optimizer_updates"] == 15
                and result["completed_updates"] == 15 * (job["block"] + 1) and len(result["updates"]) == 15,
                "Incomplete registered training shard")
        initial, final, restored = [read(root / name) for name in ("INITIAL.json", "FINAL.json", "RESTORED.json")]
        for label, receipt in (("INITIAL", initial), ("FINAL", final)):
            require(sha(root / (label + ".json")) == result[label.lower() + "_receipt_sha256"]
                    and sha(root / (label + ".pt")) == receipt["sha256"] == result[label.lower() + "_checkpoint_sha256"],
                    "Complete model/Adam artifact differs")
        require(initial["completed_updates"] == 15 * job["block"] and final["completed_updates"] == result["completed_updates"]
                and len(final["optimizer_step_counts"]) == 4
                and set(final["optimizer_step_counts"].values()) == {result["completed_updates"]}
                and sha(root / "RESTORED.json") == result["restored_receipt_sha256"]
                and restored["same_actual_state"] and restored["optimizer_step_counts"] == final["optimizer_step_counts"],
                "Full actor optimizer counters or second-instance restoration differs")
        for declared, update in zip(cases_for(job), result["updates"], strict=True):
            destination = root / f"update-{declared['index']:03d}"
            full = read(destination / "UPDATE.json")
            require(update["case_id"] == full["case_id"] == declared["case_id"]
                    and sha(destination / "UPDATE.json") == update["receipt_sha256"], "Original update changed")
            gradient = task(destination / "task", declared, full["task"])
            before, after = full["optimizer_step_counts_before"], full["optimizer_step_counts_after"]
            require(set(before) == set(after) == set(gradient["parameter_order"])
                    and all(before[name] == declared["index"] and after[name] == declared["index"] + 1 for name in before),
                    "Each actual used actor parameter must advance once per registered update")
            tasks.append(full["task"])
    else:
        require(result["status"] == ("complete_fixed_FIT_block" if job["role"] == "FIT" else "complete_confirmation_block")
                and result["actual_optimizer_updates"] == result["actual_autograd_calls"] == 0,
                "Read-only complete role or actual operation differs")
        expected = [(word, declared) for word in (job["word_indices"] if job["role"] == "FIT" else [None])
                    for declared in cases_for(job)]
        require(len(result["cases"]) == len(expected), "Read-only case population incomplete")
        for (word, declared), row in zip(expected, result["cases"], strict=True):
            require(row["word_index"] == word, "Fixed candidate identity changed")
            parent = root if word is None else root / f"word-{word:03d}"
            task(parent / f"case-{declared['index']:03d}", declared, row)
            if word is not None:
                require(row["fixed_actions"] == words(190, 3)[word]["actions"], "Fixed candidate word changed")
            tasks.append(row)
    require(result["complete_student_paths"] == 4 * len(tasks) and result["media_files"] == 16 * len(tasks)
            and result["core_transitions"] == sum(row["core_transitions"] for row in tasks)
            and result["stochastic_actor_draws"] == sum(row["stochastic_actor_draws"] for row in tasks)
            and result["verification_decoder_calls"] == sum(row["verification_decoder_calls"] for row in tasks)
            and result["actual_service_credits"] == sum(sum(row["service_credits_each_path"]) for row in tasks)
            and sha(root / "OPERATIONS.jsonl") == result["operation_log_sha256"], "Complete actual operation totals differ")
    return result, tasks, inventory_hash
