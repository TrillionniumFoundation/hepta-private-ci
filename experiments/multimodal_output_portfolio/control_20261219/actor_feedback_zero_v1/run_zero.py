"""One zero-residual forward qualification and four train-only backward probes."""

import argparse
from pathlib import Path
import resource
import struct
import time
import traceback

from feedback_actor import FeedbackActor, ROUTE, original_record_projection, tree_api
from frozen_boundary_support import Assets, Output, canonical, digest, need, parse, qualify_runtime, sources


ROOT = Path(__file__).resolve().parent
SOURCE_NAMES = ("INPUT_CONTRACT.json", "SOURCE_INPUT_CONTRACT.json", "frozen_boundary_support.py",
                "feedback_actor.py", "tree_builder.py", "run_zero.py", "PROTOCOL_ZH.md", "SOURCE_REUSE.json")


def tensor_from_hex(torch, value):
    raw = bytes.fromhex(value)
    return torch.tensor(struct.unpack("<" + "f" * (len(raw) // 4), raw), dtype=torch.float32, device="cpu")


def original_feedback(torch, record, node_index):
    branch = record["first_branches"][node_index - 1]
    action = branch["first_action"]
    payload = record["payloads"][record["leaves"][branch["stop_leaf"]]["payload_ids"][action]]
    observation = torch.tensor(struct.unpack("<16d", bytes.fromhex(payload["feedback_f64_hex"])),
                               dtype=torch.float32, device="cpu")
    return action, observation


def qualify_split(label, model, loaded, worker, assets, out, api, expected_ids):
    torch = model.torch
    split = "train" if label == "train" else "eval"
    original = [assets.json(f"{label}/current/tree_{i:02d}.json") for i in range(8)]
    need([r["video_id"] for r in original] == expected_ids, "fixed cohort order")
    packets, reads, receipt = worker.load_bank(assets.root / "bank", assets.contract["bank_manifest_sha256"],
                                              loaded["codec"], torch, split)
    first_frame = len(model.frames)
    raw_trees, records, interval, content = worker.fresh_batch(
        model, packets, "zero_" + label, out, api, loaded["interval"], loaded["codec"], text_memory=True)
    frames = model.frames[first_frame:]
    need(len(frames) == 72, "exactly nine real policies per regenerated context")
    for i, (record, old) in enumerate(zip(records, original, strict=True)):
        need(worker.comparable_record(original_record_projection(record)) == worker.comparable_record(old),
             "all original state/probability/count/payload/feedback/quality/fee fields unchanged")
        old_bundle = assets.read(f"{label}/current/tree_{i:02d}.payloads.bin")
        new_bundle = (out.root / record["payload_storage"]["bundle"]["name"]).read_bytes()
        need(new_bundle == old_bundle, "all 76 emitted media payload bytes unchanged")
        for j in range(9):
            frame, node = frames[9 * i + j], old["policy_nodes"][j]
            need(frame["state_f32_hex"] == node["state_f32_hex"]
                 and frame["policy_f32_hex"] == node["policy_f32_hex"], "actual F32 state and policy equality")
            if j == 0:
                need(frame["kind"] == "root_legacy_route" and frame["last_action"] is None, "direct legacy root")
            else:
                action, observation = original_feedback(torch, old, j)
                features = torch.cat((observation.new_tensor([int(k == action) for k in range(4)]), observation))
                need(frame["kind"] == "observed_public_refinement" and frame["last_action"] == action
                     and frame["feedback_f32_hex"] == model.words(observation).hex()
                     and frame["features_f32_hex"] == model.words(features).hex()
                     and all(value == 0 for value in struct.unpack("<5f", bytes.fromhex(frame["residual_f32_hex"]))),
                     "zero enabled residual consumes actual publicly available feedback")
    need(interval == assets.json(label + "/current/interval.json")
         and (out.root / ("zero_" + label + "/interval_input.json")).read_bytes()
         == assets.read(label + "/current/interval_input.json"), "identical pooled integer law and strict CE interval")
    need(content == assets.json(label + "/current/content.json"), "identical fixed-mu modality content")
    worker.unchanged(assets.root / "bank", reads)
    out.json("zero_" + label + "/bank_admission.json", {"receipt": receipt, "files": reads})
    out.json("zero_" + label + "/public_actor_frames.json", {"rows": frames, "actual_policy_calls": 72})
    del raw_trees
    return records, original, interval


def gradient_probes(model, record, contract, out):
    torch, rows = model.torch, []
    mask = torch.ones(4, dtype=torch.float32, device="cpu")
    need(contract["gradient_probe_train_context_index"] == 0
         and contract["gradient_probe_child_indices"] == [1, 3, 5, 7], "fixed four training-only probes")
    for node_index in contract["gradient_probe_child_indices"]:
        out.check()
        node = record["policy_nodes"][node_index]
        h = tensor_from_hex(torch, node["state_f32_hex"])
        action, observation = original_feedback(torch, record, node_index)
        with torch.enable_grad():
            probability = model.policy(h, 1, mask, action, observation)
            need(probability.requires_grad, "enabled zero-residual policy keeps autograd graph")
            gradient, = torch.autograd.grad(probability[0], model.residual,
                                           create_graph=False, allow_unused=False)
        gradient_pin = out.write(f"gradients/probe_{node_index:02d}.f32le", model.words(gradient))
        need(model.words(probability).hex() == node["policy_f32_hex"], "gradient-enabled forward words")
        trace = model.frames[-1]
        features = tensor_from_hex(torch, trace["features_f32_hex"])
        nonlinear = tensor_from_hex(torch, trace["tanh_f32_hex"])
        basis = probability.new_tensor([1, 0, 0, 0, 0])
        coefficient = probability[0] * (basis - probability) * 1.5 * (1 - nonlinear * nonlinear)
        analytic = coefficient[:, None] * features[None, :]
        maximum = float(gradient.abs().max())
        error = float((gradient - analytic).abs().max())
        need(tuple(gradient.shape) == (5, 20) and bool(torch.isfinite(gradient).all())
             and maximum > contract["gradient_required_max_abs"]
             and error <= contract["gradient_absolute_tolerance"],
             "nonzero finite continuous-softmax gradient agrees with local analytic Jacobian")
        need(model.words(model.residual) == bytes(400) and model.residual.grad is None
             and all(p.grad is None for p in model.base.parameters()), "backward probe makes no parameter update")
        rows.append({"video_id": record["video_id"], "node_index": node_index, "last_action": action,
                     "policy_f32_hex": model.words(probability).hex(),
                     "features_f32_hex": model.words(features).hex(),
                     "gradient_f32_hex": model.words(gradient).hex(), "gradient_original": gradient_pin,
                     "gradient_max_abs": maximum, "analytic_max_abs_error": error,
                     "nonzero_gradient_words": int(torch.count_nonzero(gradient))})
    need(len(rows) == 4 and [r["last_action"] for r in rows] == [0, 1, 2, 3], "all four public-action probes")
    return out.json("gradient_probes.json", {
        "schema": "hepta.public-feedback-zero-continuous-gradient.v1", "rows": rows,
        "objective": contract["gradient_objective"], "Hamilton_law_gradient_claimed": False,
        "optimizer_steps": 0, "parameter_updates": 0, "uses_development": False})


def run(args, contract, out, report):
    for role in ("source_contract", "frozen_support"):
        pin = contract[role]
        body = (ROOT / pin["name"]).read_bytes()
        need(len(body) == pin["bytes"] and digest(body) == pin["sha256"], "unchanged original reuse contract")
    source_contract = parse((ROOT / contract["source_contract"]["name"]).read_bytes())
    need(contract["residual_shape"] == [5, 20] and contract["residual_bias"] is False
         and contract["residual_word_hex"] == "00000000" and contract["tanh_multiplier"] == 1.5
         and contract["integer_denominator"] == 16 and contract["parameter_updates_allowed"] is False
         and contract["training_ids"] == source_contract["train_ids"]
         and contract["development_ids"] == source_contract["dev_ids"], "fixed zero-residual architecture and cohort")
    assets = Assets(args.assets, source_contract)
    need(not assets.root.is_relative_to(out.root) and not out.root.is_relative_to(assets.root),
         "disjoint read-only original inputs and new output")
    torch, report["runtime"] = qualify_runtime(contract)
    initial_rng = bytes(torch.get_rng_state().tolist())
    loaded, helper, worker = sources(assets, torch, out)
    report["fresh_work"], report["input_reads"] = worker.REPORT, assets.reads
    raw = assets.read("checkpoint/current.f32le")
    layout = assets.json("checkpoint/current.layout.json")
    need(digest(raw) == contract["base_checkpoint"] == source_contract["current_checkpoint"],
         "fixed accepted 677d comparison checkpoint")
    accepted = assets.json("train/accepted.json")
    need(accepted["committed"] is True and accepted["decision"] == "COMMIT"
         and accepted["retained"]["checkpoint_sha256"] == contract["base_checkpoint"]
         and accepted["retained"]["identity_sha256"] == contract["base_functional"], "fixed c836 functional model")
    floors = assets.json("train/floors.json")
    need(floors["checkpoint_sha256"] == contract["original_floor_checkpoint"]
         and floors["accepted_functional_identity"] == contract["original_floor_functional"], "original 95899 floors")
    base = loaded["legacy_model"].from_checkpoint(raw, layout)
    need(base.checkpoint() == (raw, layout), "original model loader round trip")
    model = FeedbackActor(base, torch, helper.tensor_words)
    report["model_calls"], report["public_frames"] = model.counts, model.frames
    need(model.words(model.residual) == bytes(400) and model.residual.requires_grad, "positive-zero learnable component")
    api = tree_api(loaded["tree"], ROOT / "tree_builder.py")
    train, old_train, train_interval = qualify_split(
        "train", model, loaded, worker, assets, out, api, contract["training_ids"])
    gate = worker.law_floor_gate(worker.cohort_metrics(train), floors)
    need(gate["passed"] and gate == worker.law_floor_gate(worker.cohort_metrics(old_train), floors),
         "all original 32 exact floors and original slack preserved")
    probe_pin = gradient_probes(model, old_train[0], contract, out)
    training_pin = out.json("TRAIN_QUALIFICATION.json", {
        "schema": "hepta.public-feedback-zero-training-qualification.v1", "complete": True,
        "base_checkpoint": contract["base_checkpoint"], "floor_gate": gate, "interval": train_interval,
        "gradient_probes": probe_pin, "development_opened_for_qualification": False,
        "optimizer_steps": 0, "candidate_proposals": 0, "parameter_updates": 0})
    report["training_saved_before_development"] = True
    report["training_qualification_sha256"] = training_pin["sha256"]
    report["development_used_for_compatibility_only"] = True
    qualify_split("dev", model, loaded, worker, assets, out, api, contract["development_ids"])
    need(dict(model.counts) == {"initial": 16, "head": 1216, "root_policy": 16,
                              "advance": 128, "successor_policy": 132}
         and len(model.frames) == 148, "exact complete forward and four backward work counts")
    need(worker.REPORT["actual_tree_count"] == 16 and worker.REPORT["canonical_tree_payloads_saved"] == 1216,
         "all sixteen complete trees and 1216 saved actual payloads")
    need(base.checkpoint() == (raw, layout) and model.words(model.residual) == bytes(400)
         and bytes(torch.get_rng_state().tolist()) == initial_rng, "base/component/RNG unchanged")
    need(all(p.grad is None and not p.requires_grad for p in base.parameters())
         and model.residual.grad is None, "only new residual is autograd-enabled and no accumulated update")
    for name in list(assets.reads):
        assets.read(name)
    for name, pin in report["files_at_start"].items():
        body = (ROOT / name).read_bytes()
        need(len(body) == pin["bytes"] and digest(body) == pin["sha256"], "executed source postcheck")
    zero_pin = out.write("qualified_zero_residual.f32le", model.words(model.residual))
    out.json("ZERO_COMPONENT.json", {
        "schema": "hepta.public-feedback-zero-component.v1", "base_checkpoint": contract["base_checkpoint"],
        "base_functional": contract["base_functional"], "weights": zero_pin, "shape": [5, 20], "bias": False,
        "actor_route": ROUTE, "feature_order": contract["feature_order"], "tanh_multiplier": 1.5,
        "integer_denominator": 16, "trained": False, "old_checkpoint_modified": False,
        "deployment_accepted": False})
    report.update(complete=True, decision="ZERO_INIT_QUALIFIED", forward_bit_equivalence_passed=True,
                  original_32_floors_preserved=True, enabled_continuous_backward_passed=True,
                  input_and_source_postcheck_passed=True, optimizer_steps=0, candidate_proposals=0,
                  parameter_updates=0, Hamilton_law_gradient_claimed=False, policy_improvement_claimed=False,
                  foundation_encoder_trained=False, generator_trained=False, deployment_accepted=False)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--frozen-commit", required=True)
    args = parser.parse_args()
    need(len(args.frozen_commit) == 40 and all(c in "0123456789abcdef" for c in args.frozen_commit),
         "canonical declared Git commit")
    contract = parse((ROOT / "INPUT_CONTRACT.json").read_bytes())
    need(contract["schema"] == "hepta.public-feedback-zero-qualification.inputs.v1", "frozen input contract")
    out = Output(args.output, contract["limits"])
    report = {"schema": "hepta.public-feedback-zero-qualification.result.v1",
              "declared_frozen_commit": args.frozen_commit, "git_identity_verified_in_program": False,
              "external_launcher_git_verification_required": True, "complete": False, "decision": "FAIL",
              "training_saved_before_development": False, "development_used_for_compatibility_only": False,
              "development_is_independent_final_test": False, "optimizer_steps": 0,
              "candidate_proposals": 0, "parameter_updates": 0, "deployment_accepted": False}
    code = 1
    try:
        report["files_at_start"] = {name: {"bytes": len(raw), "sha256": digest(raw)}
                                    for name in SOURCE_NAMES for raw in [(ROOT / name).read_bytes()]}
        run(args, contract, out, report)
        code = 0
    except BaseException as error:
        report.update(complete=False, decision="FAIL", partial_qualification_is_not_admission=True,
                      error={"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc(limit=12)})
    finally:
        try:
            frames = report.pop("public_frames", [])
            out.json("public_frames.json", {"rows": frames, "actual_policy_calls": len(frames)}, final=True)
            report.update(exit_code=code, wall_seconds=time.monotonic() - out.start,
                          cpu_seconds=time.process_time() - out.cpu,
                          peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024)
            out.json("RESULT.json", report, final=True)
            out.json("ARTIFACT_MANIFEST.json", {"complete": code == 0, "files": out.files,
                                               "manifest_excludes_itself": True}, final=True)
        except BaseException as publication:
            code = 2
            print(canonical({"publication_error": str(publication), "output": str(out.root)}).decode(), flush=True)
    print(canonical({"complete": code == 0, "decision": report["decision"], "exit_code": code,
                     "output": str(out.root)}).decode(), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
