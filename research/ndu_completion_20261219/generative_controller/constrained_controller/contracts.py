"""Versioned source, label-role and serialized-weight contracts for the raw CLIs."""
import json
from decimal import Decimal
from fractions import Fraction as F
import math
from pathlib import Path

from freeze_decisions import HERE, need, read, sha
from .fitting import PLAN_SHA256
from .inference import ARITHMETIC

CORE = {"critic.py": "4fbdc5fc9f18a894a79d317f79db3c4708bb4a2816f08f3fbc091aa6d7369e8c",
    "constrained_controller/raw_validation.py": "7f4a51f5c656fa7bc107a99fcc2f9811294e5143e22b7479bbf515d8f9e520d4",
    "constrained_controller/inference.py": "67e1c4c1e494fb5308d43ec23d157a4cf03ff0a0de23fd86e4affd9319251754",
    "constrained_controller/fitting.py": "138c65e7174fe5ef5a58501ce9008f9869b7d5993e847526b90192a973802fa3",
    "constrained_controller/uncertainty_observation.py": "9fe88600acdd1442a33fbf2e68f05b1d70f7b2a3cdc440501410f91fc8cbc5ab"}
FIT_SOURCES = tuple(CORE) + ("freeze_decisions.py", "score_decisions.py", "critic_inference.py",
    "constrained_controller/artifact_io.py", "constrained_controller/tokenizer_evidence.py",
    "constrained_controller/data.py", "constrained_controller/contracts.py", "constrained_controller/fit.py")
PRIMARY = "ndu/uncertainty10/eta_1_256"


def source_identities(names=FIT_SOURCES):
    observed = {name: sha((HERE / name).read_bytes()) for name in names}
    need(all(observed.get(name, digest) == digest for name, digest in CORE.items()), "frozen raw core source identities")
    return observed


def read_plan():
    plan, identity = read(HERE / "constrained_controller/PLAN.json")
    need(identity["sha256"] == PLAN_SHA256, "frozen raw controller plan identity")
    return plan, identity


def read_labels(path, split, selection):
    need(split in ("train", "calibration", "sealed_test"), "known label role")
    role = "TARGETS_" + split + ".json"
    need(path.name == role and path.resolve().name == role, "label filename role")
    expected = next(item for item in selection["artifacts"] if item["name"] == "scoring_only/" + role)
    raw = path.read_bytes()
    identity = {"path": str(path.resolve()), "bytes": len(raw), "sha256": sha(raw)}
    need(all(identity[key] == expected[key] for key in ("bytes", "sha256")), "selected label byte identity before parsing")
    targets = json.loads(raw)
    need(targets["experimental_split"] == split, "label content role")
    return targets, identity


def export_gate(suite, critic_sha, plan):
    key = suite["selected"][PRIMARY]["candidate"]
    candidate = suite["candidates"][key]
    need(candidate["method"] == "ndu" and candidate["feature_family"] == "uncertainty10"
         and candidate["eta"] == "1/256" and candidate["variant"] == "raw", "predeclared primary family")
    return {"schema": "hepta.ndu.raw-constrained-online-gate.v1", "family": PRIMARY,
        "feature_family": "uncertainty10", "candidate": key, "critic_sha256": critic_sha,
        "critic_plan_sha256": PLAN_SHA256, "method": candidate["method"], "variant": "raw",
        "eta": candidate["eta"], "regularization": candidate["regularization"],
        "calibration_selection": suite["selected"][PRIMARY], "features": plan["feature_families"]["uncertainty10"],
        "heads": {head: {"weights": data["weights"]} for head, data in candidate["heads"].items()},
        "token_budget": plan["token_budget"], "refinement_reservation": plan["refinement_reservation"],
        "log_moment_clips": plan["log_moment_clips"], "tie_rule": "strict comparison; equality stops",
        "inference_source_sha256": CORE["constrained_controller/inference.py"],
        "uncertainty_source_sha256": CORE["constrained_controller/uncertainty_observation.py"],
        "arithmetic_contract": ARITHMETIC, "sealed_targets_read": False}


def load_frozen_critics(path, marker_path, admission, plan):
    suite, identity = read(path)
    marker, marker_id = read(marker_path)
    need(suite["schema"] == "hepta.ndu.fitted-constrained-raw-critics.v1", "raw critic schema")
    need(marker["critic_sha256"] == identity["sha256"] and marker["critic_plan_sha256"] == PLAN_SHA256
         and marker["sealed_targets_read"] is False and suite["sealed_targets_read"] is False, "critic freeze before test")
    need(suite["source_sha256"] == source_identities(), "fitted source identities")
    need(marker["candidate_count"] == len(suite["candidates"]) == 36
         and marker["selected_family_count"] == len(suite["selected"]) == 12, "all fitted candidates retained")
    expected = {"method": plan["objectives"], "feature_family": plan["feature_families"], "eta": plan["output_token_utility_rates"]}
    families = {method + "/" + family + "/eta_" + eta.replace("/", "_")
                for method in expected["method"] for family in expected["feature_family"] for eta in expected["eta"]}
    need(set(suite["selected"]) == families, "selected family coverage")
    all_candidates = {family + "/lambda_" + value.replace("/", "_") for family in families for value in plan["regularization_candidates"]}
    need(set(suite["candidates"]) == all_candidates, "complete fitted regularization grid")
    for family in families:
        method, feature_family, rate = family.split("/")
        keys = [family + "/lambda_" + value.replace("/", "_") for value in plan["regularization_candidates"]]
        for key in keys:
            candidate = suite["candidates"][key]
            need(candidate["method"] == method and candidate["feature_family"] == feature_family
                 and "eta_" + candidate["eta"].replace("/", "_") == rate and candidate["variant"] == "raw"
                 and key == family + "/lambda_" + candidate["regularization"].replace("/", "_"), "candidate family identity")
            need(set(candidate["heads"]) == {"stop", "refine"} and all(len(head["weights"]) == len(plan["feature_families"][feature_family])
                 and all(type(value) in (int, float) and math.isfinite(value) for value in head["weights"]) for head in candidate["heads"].values()), "finite serialized head dimensions")
        optimum = max(Decimal(suite["candidates"][key]["calibration_net_ce"]) for key in keys)
        tied = [key for key in keys if optimum - Decimal(suite["candidates"][key]["calibration_net_ce"]) <= Decimal("1e-12")]
        chosen = max(tied, key=lambda key: F(suite["candidates"][key]["regularization"]))
        need(suite["selected"][family] == {"candidate": chosen, "regularization": suite["candidates"][chosen]["regularization"],
             "calibration_net_ce": suite["candidates"][chosen]["calibration_net_ce"], "within_tolerance_candidates": tied}, "serialized calibration-only selection")
    gate_bytes = (json.dumps(export_gate(suite, identity["sha256"], plan), indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    need(marker["online_gate_sha256"] == sha(gate_bytes), "frozen primary gate matches selected weights")
    for name in ("original_manifest", "source_manifest", "controller_plan", "selection_manifest"):
        need(all(suite["input_artifacts"][name][key] == admission["input_artifacts"][name][key]
                 for key in ("sha256", "bytes")), "fit/current originals identity " + name)
    return suite, {"critics": identity, "critics_fixed": marker_id}, marker
