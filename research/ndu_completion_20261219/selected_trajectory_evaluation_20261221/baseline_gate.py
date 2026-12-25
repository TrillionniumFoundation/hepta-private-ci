"""Read the fixed, previously scored baseline arrays only after new export closes."""
import json
import numpy as np

from eval_common import (BASELINES, OLD_FREEZE, OLD_PUBLICATION, OLD_SCORE_MANIFEST,
    OLD_SCORE_RECEIPT, PLAN, SEEDS, TARGET_SHA, arrays, closed, identity, require)
from score_stats import METRICS, modes


def retained_scores(root, receipt_path, ids, labels):
    require(identity(receipt_path)["sha256"] == OLD_SCORE_RECEIPT, "Retained score receipt changed")
    receipt = json.loads(receipt_path.read_bytes())
    require(receipt["schema"] == "hepta.joint-low-cost-evaluation.score-exit.v1"
            and receipt["actual_exit_code"] == 0 and receipt["terminal_state"] == "succeeded"
            and all(receipt[n] is True for n in ("exit_confirmed", "output_complete", "output_durable"))
            and receipt["source_publication"] == OLD_PUBLICATION and receipt["source_freeze_sha256"] == OLD_FREEZE
            and receipt["score_manifest_sha256"] == OLD_SCORE_MANIFEST, "Retained scoring exit did not close")
    files = closed(root, OLD_SCORE_MANIFEST)
    require(len(files) == 104 and identity(root / "RESULT.json")["sha256"] == receipt["score_result_sha256"],
            "Retained result or member inventory changed")
    result = json.loads((root / "RESULT.json").read_bytes())
    expected = [f"{seed}_{policy}" for seed in SEEDS for policy in BASELINES]
    require(result["passed"] is True and result["exit_code"] == 0 and result["completed"] == expected
            and result["publication"] == OLD_PUBLICATION and result["source_freeze_sha256"] == OLD_FREEZE
            and result["input_ids"] == ids.tolist() and result["per_input_groups"] == 48
            and result["plan"]["fee"] == PLAN["fee"] and result["plan"]["budget"] == PLAN["budget"]
            and result["target_before"] == result["target_after"]
            and result["target_before"]["sha256"] == TARGET_SHA
            and result["model_executed"] is False and result["training_performed"] is False,
            "Retained evaluation contract differs")
    scores = {}
    for seed in SEEDS:
        for policy in BASELINES:
            for mode in modes(policy):
                name = f"per_input/{seed}_{policy}_{mode}.npz"
                data = arrays(root / name)
                require(set(data) == {"id", "label", *METRICS, "route_probability"}
                        and np.array_equal(data["id"], ids) and np.array_equal(data["label"], labels)
                        and data["id"].dtype == data["label"].dtype == np.int64, "Retained input/label order differs")
                values = {key: data[key] for key in (*METRICS, "route_probability")}
                require(all(v.dtype == np.float64 and np.isfinite(v).all()
                            and v.shape == ((359, 5) if k == "route_probability" else (359,))
                            for k, v in values.items()), "Invalid retained score array")
                require(np.array_equal(values["utility"], values["quality"]-PLAN["fee"]*values["macs"])
                        and ((values["macs"] >= 0) & (values["macs"] <= PLAN["budget"])).all()
                        and (values["route_probability"] >= 0).all()
                        and np.max(np.abs(values["route_probability"].sum(-1)-1)) <= PLAN["mass_atol"],
                        "Retained utility, route or budget contract differs")
                scores[(seed, policy, mode)] = values
    require(len(scores) == 48, "Retained comparison inventory incomplete")
    return scores, dict(receipt=receipt, raw_members=len(files), result=identity(root / "RESULT.json"),
        manifest=identity(root / "MANIFEST.json"), scored_groups=48, old_models_executed=0,
        training_context=identity(root / "training_context.json"),
        files={n: v for n, v in files.items() if n.startswith("per_input/")})
