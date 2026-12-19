"""Recompute data-only diagnostics from four pinned original JSON records.

This does not import the model, codec, solver, or produce any new trajectory.
"""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PINNED = {
    "parent_receipt.json": "ad6a4e36a29edb21b194dd6fa03369b746314967",
    "verification.json": "a10e18f7a65a0c369099dd43d66de9cee22f4c74",
    "tree_initial.json": "c9b3f818effdf4a1c7198a76eb8ce0619f84a572",
    "tree_round1.json": "2dd7adab66717a2f25e190e27e3714aae63c5a67",
}
checks = 0


def require(ok, why):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(why)


def fraction(pair):
    return F(int(pair[0]), int(pair[1]))


def exact(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "display_approximation": float(value)}


records, sources = {}, {}
for name, expected in PINNED.items():
    raw = (ROOT/name).read_bytes()
    observed = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    require(observed == expected, "exact Git blob identity: " + name)
    records[name] = json.loads(raw)
    sources[name] = {"git_blob": expected, "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest()}

parent, run = records["parent_receipt.json"], records["verification.json"]
require(parent["passed"] and parent["group_absent"] and parent["child_started"], "parent result")
require(run["completed"] and run["input_and_source_postcheck_passed"], "worker result")
require(run["proposal_count_completed"] == run["proposal_count_required"] == 16, "proposal count")
require(len(run["rounds"]) == 16, "decision count")
require(all(r["committed"] is True for r in run["rounds"]), "all proposals committed")
require(run["final_checkpoints"]["joint_gated"]["sha256"] ==
        run["final_checkpoints"]["joint_ungated"]["sha256"], "gated/ungated final identity")
representative_text = [x for x in run["artifact_prefix"]
                       if "/representatives/" in x["name"] and x["name"].endswith("text.txt")]
require(len(representative_text) == 32, "32 representative text paths")
require(all(x["bytes"] == 0 and x["sha256"] == hashlib.sha256(b"").hexdigest()
            for x in representative_text), "all representative text empty")

stats = []
for name in ("tree_initial.json", "tree_round1.json"):
    tree = records[name]
    require(tree["video_id"] == "P06_02", "one fixed training context")
    require(len(tree["leaves"]) == 73 and len(tree["payloads"]) == 76, "canonical shape")
    require(sum(x["count"] for x in tree["leaves"]) == 1024, "complete probability mass")
    require(all(sum(n["integer_counts"]) == 16 for n in tree["policy_nodes"]), "node count totals")
    expected_fee, expected_quality, expected_reward = F(0), F(0), F(0)
    fixed_mu = [F(0) for _ in range(4)]
    depth_mass = [0, 0, 0]
    for leaf in tree["leaves"]:
        require(type(leaf["count"]) is int and leaf["count"] > 0, "positive old-law count")
        payloads = [tree["payloads"][i] for i in leaf["payload_ids"]]
        qualities = [fraction(p["quality"]) for p in payloads]
        require([p["mode"] for p in payloads] == ["text", "image", "audio", "video"], "modality order")
        require(all(F(0) <= q <= F(1) for q in qualities), "quality domain")
        joint = sum(qualities)/8 + min(qualities)/2
        require(joint == fraction(leaf["quality"]), "joint quality reconstruction")
        charge = F(8 + 5*leaf["depth"] + 1 + (leaf["depth"] < 2), 64)
        require(charge == fraction(leaf["fee"]), "declared fee")
        reward = joint - charge
        require(reward == fraction(leaf["reward"]), "net reward reconstruction")
        require(abs(F(leaf["reward_q32_raw"], 1 << 32)-reward) <= F(1, 1 << 33), "Q32 rounding envelope")
        weight = F(leaf["count"], 1024)
        expected_fee += weight*charge
        expected_quality += weight*joint
        expected_reward += weight*reward
        depth_mass[leaf["depth"]] += leaf["count"]
        for mode, q in enumerate(qualities):
            fixed_mu[mode] += q/F(73)
    require(expected_reward == expected_quality-expected_fee, "linear expectation decomposition")
    stats.append({"expected_fee": expected_fee, "expected_quality": expected_quality,
                  "expected_reward": expected_reward, "fixed_mu": fixed_mu,
                  "depth_mass": depth_mass})

initial, final = records["tree_initial.json"], records["tree_round1.json"]
require(initial["targets_sha256"] == final["targets_sha256"], "unchanged target identities")
require([l["path"] for l in initial["leaves"]] == [l["path"] for l in final["leaves"]], "fixed path domain")
fee_reduction = stats[0]["expected_fee"]-stats[1]["expected_fee"]
quality_gain = stats[1]["expected_quality"]-stats[0]["expected_quality"]
require(fee_reduction == F(45, 4096), "exact first-context cost reduction")
require(quality_gain == F(1215730875233, 27020773136793600000), "exact first-context quality gain")
fixed_mu_gains = [b-a for a, b in zip(stats[0]["fixed_mu"], stats[1]["fixed_mu"])]
require(fixed_mu_gains[0] == 0, "no actual text quality improvement under fixed paths")
changes = {}
for mode in ("text", "image", "audio", "video"):
    a = [p for p in initial["payloads"] if p["mode"] == mode]
    b = [p for p in final["payloads"] if p["mode"] == mode]
    require(len(a) == len(b) == 19, "payload comparison count")
    changes[mode] = {"head_changed": sum(x["head_f32_sha256"] != y["head_f32_sha256"] for x,y in zip(a,b)),
                     "serialized_bytes_changed": sum(x["sha256"] != y["sha256"] for x,y in zip(a,b))}
require(changes["text"] == {"head_changed": 19, "serialized_bytes_changed": 0}, "hard text dead zone")

pairwise = run["final_arm_pairwise_comparisons"]
def bounds(a, b):
    return (fraction(pairwise[a][b]["unquantized_ce_gain_lower"]),
            -fraction(pairwise[b][a]["unquantized_ce_gain_lower"]))
factorized_bounds = bounds("factorized_gated", "joint_gated")
feedback_bounds = bounds("joint_gated", "static_gated")
require(0 < factorized_bounds[0] <= factorized_bounds[1], "factorized exceeds joint under saved finite-law bounds")
require(feedback_bounds[0] < 0 < feedback_bounds[1], "no certified feedback advantage")

report = {
    "schema": "ndu-independent-actual-output-review.ec2b5fce.v1", "checks_passed": checks,
    "source_commit": "67e13bb020d20175f796afa5e7bdf8af41a12e16", "originals": sources,
    "new_model_calls": 0, "new_codec_calls": 0, "new_solver_calls": 0, "new_scientific_dispatches": 0,
    "scope": "saved JSON identity, rational fields, source-stated payoff and serializations' saved hashes",
    "independent_rescoring_of_unstored_media": False,
    "all_490_outputs_received_here": False,
    "completed_original_proposals": 16, "empty_representative_texts": 32,
    "first_training_context": "P06_02",
    "first_context_fee_reduction": exact(fee_reduction),
    "first_context_expected_quality_gain": exact(quality_gain),
    "first_context_cost_fraction_of_expected_reward_gain": exact(fee_reduction/(fee_reduction+quality_gain)),
    "fixed_path_quality_gains": dict(zip(("text","image","audio","video"), map(exact, fixed_mu_gains))),
    "per_mode_payload_changes": changes,
    "factorized_minus_joint_finite_law_interval": list(map(exact, factorized_bounds)),
    "joint_minus_static_finite_law_interval": list(map(exact, feedback_bounds)),
    "cannot_extrapolate": ["single-context expectation split to full entropic objective causal attribution",
                           "finite-bank result to population quality", "frozen encoder to end-to-end encoder training"]
}
(ROOT/"actual_output_review.json").write_text(json.dumps(report, indent=2)+"\n")
print(json.dumps({"checks_passed": checks, "cost_fraction": float(fee_reduction/(fee_reduction+quality_gain)),
                  "empty_texts": 32, "path": str(ROOT/"actual_output_review.json")}))
