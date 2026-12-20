"""Open new labels only after the caller pins the complete candidate index."""

import json
import sqlite3

import numpy as np
from artifacts import (
    arrays,
    clock,
    elapsed,
    file_row,
    load,
    read,
    sha,
    sources,
    write_json,
)
from data import generate, metrics, panel_keys
from hepta_cells.component_types import StepContext, digest
from owner_support import BUDGET, partition


def evaluate(output, index_pin):
    start = clock()
    write_json(
        output / "EVALUATE_ATTEMPT.json",
        {"start": start, "external_index_pin": index_pin},
    )
    factory, readout_mac = None, 0
    try:
        p, index, factory, models = load(output, index_pin)
        observations = read(output / "OBSERVATIONS.json")
        expected = panel_keys(p, index["mode"])
        if {(r["task"], r["family"]) for r in observations} != set(expected) or len(
            observations
        ) != len(expected):
            raise ValueError("complete independent admission panels required")
        (output / "evaluation-data").mkdir()
        reports, stored_files = [], []
        with sqlite3.connect(
            (output / "owner.sqlite").resolve().as_uri() + "?mode=ro", uri=True
        ) as db:
            db.row_factory = sqlite3.Row
            planned = db.execute(
                "SELECT record FROM population_plan WHERE singleton=1"
            ).fetchone()
            current = db.execute(
                "SELECT identity FROM population_current WHERE cell_id=?",
                (p["cell_id"],),
            ).fetchone()
            if (
                json.loads(planned[0]) != index["population"]
                or digest(json.loads(current[0])) != models["source"].identity.digest
            ):
                raise ValueError("evaluation owner is not the prepared raw profile")
            for row in observations:
                task, family = row["task"], row["family"]
                part = partition(p["cell_id"])
                intent = db.execute(
                    "SELECT * FROM intents WHERE partition=? AND request=?",
                    (part.digest, row["request"]),
                ).fetchone()
                if intent is None or intent["status"] != "committed":
                    raise ValueError("source input intent is absent")
                payload, receipt = (
                    json.loads(intent["payload"]),
                    json.loads(intent["receipt"]),
                )
                if (
                    digest(payload) != row["payload_digest"]
                    or digest(receipt) != row["receipt_digest"]
                    or receipt["identity_digest"] != models["source"].identity.digest
                    or receipt["state_applied"] is not True
                    or set(payload) != {"inputs"}
                ):
                    raise ValueError("source input receipt differs")
                with np.load(output / row["file"], allow_pickle=False) as saved:
                    inputs = saved["episodes"]
                if not np.array_equal(inputs, payload["inputs"]):
                    raise ValueError(
                        "retained source input differs from the actual owner intent"
                    )
                regenerated, labels = generate(
                    p, index["mode"], index["source"], task, family, reveal=True
                )
                if not np.array_equal(inputs, regenerated):
                    raise ValueError(
                        "post-seal label generation changed the retained input"
                    )
                predictions, scores = {}, {}
                for name, model in models.items():
                    context = StepContext(
                        partition(p["cell_id"], "evaluation:" + name),
                        "panel",
                        model.identity,
                        None,
                        BUDGET,
                    )
                    result = model.step(payload, model.initial_state(), context)
                    readout_mac += 2 * len(inputs)
                    predictions[name] = np.array(result.output["logits"])
                    scores[name] = metrics(predictions[name], labels)
                if not np.allclose(
                    predictions["source"],
                    receipt["output"]["logits"],
                    rtol=1e-12,
                    atol=1e-12,
                ):
                    raise ValueError(
                        "cold source forward differs from the prepared owner output"
                    )
                path = output / "evaluation-data" / f"task{task}-family{family}.npz"
                arrays(path, labels=labels, **predictions)
                stored_files.append(file_row(output, path))
                reports.append(
                    {
                        "task": task,
                        "family": family,
                        "rows": len(labels),
                        "scores": scores,
                    }
                )
        means = {
            name: float(np.mean([r["scores"][name]["nll"] for r in reports]))
            for name in models
        }
        rule = p["admission"]
        decisions = {}
        for name in ("candidate", "uniform"):
            checks = [
                {
                    "task": r["task"],
                    "family": r["family"],
                    "not_worse_than_source": r["scores"][name]["nll"]
                    <= r["scores"]["source"]["nll"],
                    "better_than_uniform": r["scores"][name]["nll"]
                    <= float(np.log(2)) - rule["per_panel_better_than_uniform_by"],
                }
                for r in reports
            ]
            improved = (
                means[name]
                <= means["source"] - rule["mean_improvement_over_source_at_least"]
            )
            decisions[name] = {
                "accepted": bool(
                    improved
                    and all(
                        c["not_worse_than_source"] and c["better_than_uniform"]
                        for c in checks
                    )
                ),
                "mean_improved": bool(improved),
                "panels": checks,
            }
        if sources() != read(output / "SOURCE.json"):
            raise ValueError("evaluation source changed")
        result = {
            "schema": "hepta.calibrated-owner-evaluation.v1",
            "index_sha256": index_pin,
            "evaluation_profile": index["evaluation_profile"],
            "dataset_digest": index["dataset_digest"],
            "source_identity": models["source"].identity.digest,
            "candidate_identities": {
                name: models[name].identity.digest for name in decisions
            },
            "decisions": decisions,
            "mean_nll": means,
            "panels": reports,
            "files": stored_files,
            "source_forward_costs": factory.costs,
            "completed_readout_dense_mac": readout_mac,
            "new_labels_generated": sum(r["rows"] for r in reports),
            "no_alpha_fit_or_fallback": True,
            "raw_old_guard_inherited": False,
            "timing": elapsed(start),
        }
        write_json(output / "EVALUATION.json", result)
        return {
            "status": "EVALUATED",
            "evaluation_sha256": sha(output / "EVALUATION.json"),
            "decisions": decisions,
        }
    except Exception as error:
        write_json(
            output / "FAILED_evaluate.json",
            {
                "error": f"{type(error).__name__}: {error}",
                "timing": elapsed(start),
                "source_forward_costs": {} if factory is None else factory.costs,
                "completed_readout_dense_mac": readout_mac,
            },
        )
        raise
