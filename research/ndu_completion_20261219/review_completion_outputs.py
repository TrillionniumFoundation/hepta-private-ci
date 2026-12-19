"""Independent data-only review of completion-constrained four-arm originals."""
import argparse
import hashlib
import json
import math
from fractions import Fraction as F
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--input-dir", type=Path, default=Path(__file__).resolve().parent)
args = parser.parse_args()
root = args.input_dir
checks = 0


def require(ok, why):
    global checks
    checks += 1
    if not ok:
        raise AssertionError(why)


def q(pair):
    return F(int(pair[0]), int(pair[1]))


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()


pins = {
    "completion_verification.json": ("a4bd652b738bf9d422a9ab3c5211ad55246b3dc2", "2d9dd58dce506625671057ee919a3b9994e9184bfa8cd1799e606df40de2e8c1"),
    "completion_parent_receipt.json": ("6c18065c9c753fc95e56330861d5b7ff32310333", "537b0dea82903418c5e1fe52319d1b1fbc4409da0619d59b0b10656cd98cfecd"),
    "completion_normal_STATUS.json": ("ccb47a9a5db86cf5886791d5a94e1c5e24cf5466", None),
    "completion_child_phase.json": (None, "e663b225be70fa7a9da8b15558480a7cf07cb4ca51a5fe45bb83ebf85642acf2"),
}
data, identities = {}, {}
for name, (blob, sha) in pins.items():
    raw = (root/name).read_bytes()
    actual_blob, actual_sha = git_blob(raw), hashlib.sha256(raw).hexdigest()
    require(blob is None or blob == actual_blob, "Git identity: " + name)
    require(sha is None or sha == actual_sha, "SHA identity: " + name)
    data[name] = json.loads(raw)
    identities[name] = {"bytes": len(raw), "git_blob": actual_blob, "sha256": actual_sha}

run = data["completion_verification.json"]
parent = data["completion_parent_receipt.json"]
phase = data["completion_child_phase.json"]
status = data["completion_normal_STATUS.json"]
require(status["state"] == "succeeded" and status["exit_code"] == 0
        and status["terminal_publication_confirmed"] and not status["timed_out"], "outer terminal")
require(parent["passed"] and parent["group_absent"] and parent["all_admitted_originals_after_verified"], "parent pass")
require(phase["complete"] and phase["exit_code"] == 0 and not phase["timeout"], "child result")
require(parent["child_result"]["verification"] == {
    "bytes": identities["completion_verification.json"]["bytes"],
    "sha256": identities["completion_verification.json"]["sha256"]}, "parent child identity")
require(run["completed"] and run["input_and_source_postcheck_passed"], "completed unchanged inputs")
require(run["proposal_count_required"] == run["proposal_count_completed"] == len(run["rounds"]) == 16,
        "exact proposal schedule")
require(run["content_gate_count"] == 16 and run["content_summary_count"] == 28, "content work")
require(run["actual_tree_count"] == 224 and run["actual_byte_decodes"] == 17024
        and run["actual_policy_calls"] == 2016 and run["strict_batch_count"] == 28,
        "tree and evaluation work")
require(run["full_checkpoint_count"] == 17 and run["trainable_parameters"] == 827123,
        "model and checkpoint count")

arms = ("joint_gated", "joint_ungated", "static_gated", "factorized_gated")
initial = run["initial_checkpoint"]["sha256"]
train_ids, path_digest, summaries = None, None, {}
for arm in arms:
    rounds = [r for r in run["rounds"] if r["arm"] == arm]
    require([r["round"] for r in rounds] == [1, 2, 3, 4], "ordered arm rounds")
    previous = initial
    for row in rounds:
        require(row["old_checkpoint_sha256"] == previous, "checkpoint chain")
        require(row["selection_used_evaluation_targets"] is False, "training target separation")
        gate, content = row["gate"], row["content_gate"]
        lower, margin = q(gate["new_minus_old_quantized_ce_lower"]), q(gate["required_unquantized_margin"])
        require(margin == F(1, 1 << 32), "fixed arithmetic margin")
        require(gate["strictly_accepted"] == (lower > margin), "CE direction")
        require(q(gate["unquantized_ce_gain_lower"]) == lower-margin, "unquantized lower bound")
        before, after, gains = [[q(p) for p in content[key]] for key in
                               ("quality_before", "quality_after", "quality_gain")]
        require(len(before) == len(after) == len(gains) == 4, "all four modalities")
        for a, b, difference in zip(before, after, gains):
            require(F(0) <= a <= 1 and F(0) <= b <= 1 and difference == b-a, "exact content difference")
        require(content["mu_denominator"] == 584 and q(content["strict_per_modality_threshold"]) == 0,
                "fixed measure and threshold")
        if train_ids is None:
            train_ids, path_digest = content["context_ids"], content["canonical_paths_sha256"]
        require(content["context_ids"] == train_ids and content["canonical_paths_sha256"] == path_digest,
                "fixed ordered training support")
        complete = content["candidate_incomplete_path_count"] == 0
        improved = all(v > 0 for v in gains)
        require(content["all_candidate_paths_complete"] == complete
                and content["all_modalities_strictly_improved"] == improved,
                "completion and componentwise tests")
        require(content["content_gate_passed"] == (complete and improved), "content conjunction")
        both = gate["strictly_accepted"] and content["content_gate_passed"]
        require(row["ndu_and_content_passed"] == both, "utility/content conjunction")
        require(row["ungated_control"] == (arm == "joint_ungated"), "control arm identity")
        require(row["committed"] == (arm == "joint_ungated" or both), "actual commit rule")
        selected = row["proposed_checkpoint_sha256"] if row["committed"] else previous
        require(row["retained_checkpoint_sha256"] == selected, "selected checkpoint")
        require(gains[0] == 0 and before[0] == after[0] == 0, "zero actual training text gain")
        previous = selected
    require(run["final_checkpoints"][arm]["sha256"] == previous, "final checkpoint chain")
    summaries[arm] = {"proposals": 4, "commits": sum(r["committed"] for r in rounds),
                      "CE_passes": sum(r["gate"]["strictly_accepted"] for r in rounds),
                      "content_passes": sum(r["content_gate"]["content_gate_passed"] for r in rounds),
                      "unique_candidates": len({r["proposed_checkpoint_sha256"] for r in rounds})}
    if arm != "joint_ungated":
        require(previous == initial, "gated holds preserve initial weights")

for comparison in run["comparisons"]:
    require(comparison["evaluation_content_used_for_selection"] is False, "heldout target isolation")
    for field in ("evaluation_content_before", "evaluation_content_after"):
        content = comparison[field]
        require(content["denominator"] == 584 and content["contexts"] == 8 and content["paths_per_context"] == 73,
                "fixed evaluation measure")
        require(content["canonical_paths_sha256"] == path_digest and content["policy_counts_used_as_mu"] is False,
                "policy-independent evaluation support")
        require(set(content["context_ids"]).isdisjoint(train_ids), "disjoint train/eval contexts")
        require(content["incomplete_path_count"] == 0 and q(content["quality_means"][0]) == 0,
                "structural completion with zero heldout text quality")

manifest = {r["name"]: r for r in run["artifact_prefix"]}
prefix = "/home/qian-qi/HeptaRuntimeTasks/ndu-neural-media-completion-20261218-v1/run_01/calculation/"
texts = []
for name in ("completion_text_batch_0.json", "completion_text_batch_1.json"):
    transferred = json.loads((root/name).read_text())
    for item in transferred["files"]:
        raw = item["text"].encode("utf-8")
        relative = item["path"].removeprefix(prefix)
        require(relative in manifest and item["path"].startswith(prefix), "known representative")
        expected = manifest[relative]
        require(len(raw) == item["size"] == expected["bytes"], "complete raw text size")
        require(hashlib.sha256(raw).hexdigest() == item["sha256"] == expected["sha256"], "text bytes identity")
        require(1 <= len(raw) <= 63 and len(raw.decode("utf-8", "strict")) == 1, "nonempty scalar text")
        texts.append({"path": relative, "bytes": len(raw), "sha256": item["sha256"],
                      "unicode_scalar": "U+%04X" % ord(item["text"])})
require(len(texts) == len({x["path"] for x in texts}) == 32, "32 distinct representative paths")
for index in range(8):
    rows = [x for x in texts if f"packet_{index:02d}/" in x["path"]]
    require(len(rows) == 4 and len({x["sha256"] for x in rows}) == 1, "same representative bytes across arms")

last = next(r for r in run["rounds"] if r["arm"] == "joint_ungated" and r["round"] == 4)
audio_change = q(last["content_gate"]["quality_gain"][2])
require(audio_change == F(-4962233, 40130949686400000) and last["gate"]["strictly_accepted"],
        "positive global utility can accompany modality loss")
cost = run["actual_cost"]
require(math.isclose(cost["cpu_seconds"], cost["user_cpu_seconds"]+cost["system_cpu_seconds"], abs_tol=1e-9),
        "worker CPU accounting")
require(math.isclose(parent["aggregate_cpu_seconds"], sum(v["cpu_seconds"] for v in
        parent["usage_before_publication"].values()), abs_tol=1e-9), "parent aggregate CPU accounting")
require(0 < cost["wall_seconds"] < phase["elapsed_seconds"] < parent["elapsed_before_publication"] < 600,
        "observed nested wall boundaries")
require(cost["reported_process_peak_rss_bytes"] < parent["limits"]["memory_bytes"], "RSS below declared cap")

report = {"schema": "ndu-completion-data-review.ec2b.v1", "checks_passed": checks,
          "source_commit": "1063eed6c2eb384ea23bafc95152b5871bd1f3ff", "original_identities": identities,
          "original_job_id": status["job_id"], "new_model_calls": 0, "new_solver_calls": 0,
          "new_scientific_dispatches": 0, "full_490_outputs_received_here": False,
          "arms": summaries, "all_16_text_quality_gains_exactly_zero": True,
          "all_16_candidates_structurally_complete_on_declared_paths": True,
          "ungated_round4_audio_gain": [str(audio_change.numerator), str(audio_change.denominator)],
          "representative_texts": texts, "actual_child_cost": cost,
          "parent_aggregate_cpu_seconds": parent["aggregate_cpu_seconds"],
          "scientific_interpretation": "The content gate rejects unchanged text. Structure alone does not ensure semantic quality; proposal learning remains open.",
          "scope": "pinned original JSON plus actual readback of all 32 representative text payloads; no rescore of unsaved counterfactual media"}
(root/"completion_output_review.json").write_text(json.dumps(report, indent=2)+"\n")
print(json.dumps({"checks_passed": checks, "arms": summaries, "original_job": status["job_id"]}))
