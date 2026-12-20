"""One frozen finite shared-policy scan, followed by separate full-model admission."""

import argparse
import copy
from fractions import Fraction as F
import math
from pathlib import Path
import resource
import struct
import time
import traceback

from boundary_proposals import inverse_candidates, proxy_targets
from boundary_support import Assets, Output, canonical, cohort, digest, need, parse, qualify_runtime, sources


ROOT = Path(__file__).resolve().parent
OFFSET, SIZE = 57088, 460
COORDINATES = (17, 39, 61, 83, 105)


class Ledger:
    def __init__(self, out, prefix):
        self.out, self.prefix, self.pending, self.part = out, prefix, [], 0

    def add(self, value):
        self.pending.append(canonical(value))
        if len(self.pending) == 40:
            self.flush()

    def flush(self, final=False):
        if self.pending:
            self.out.write(f"{self.prefix}_{self.part:03d}.jsonl", b"".join(self.pending), final=final)
            self.pending.clear()
            self.part += 1


def summarize(item):
    return {key: value for key, value in item.items() if key != "words"}


def law_metrics(helper, worker, trees, counts, node_counts):
    result = worker.cohort_metrics(helper.as_law_trees(trees, counts))
    for i, row in enumerate(result["contexts"]):
        nodes = node_counts[9 * i:9 * (i + 1)]
        need(helper.leaf_counts(nodes) == counts[73 * i:73 * (i + 1)], "metric law and node count binding")
        row["root_counts"], row["all_node_counts"] = nodes[0], nodes
    return result


def cache_law(helper, worker, trees, intervals, counts, node_counts, cache, floors):
    key = tuple(counts)
    if key not in cache:
        interval, _ = intervals.enclose(counts)
        metrics = law_metrics(helper, worker, trees, counts, node_counts)
        cache[key] = (interval, metrics, worker.law_floor_gate(metrics, floors))
    return cache[key]


def scan(torch, helper, worker, trees, states, intervals, floors, baseline, out, report, logs):
    original = bytes.fromhex(baseline["policy_f32le_hex"])
    policy = helper.Policy(baseline["words"])
    mask = torch.ones(4, dtype=torch.float32)
    probes, best, seen, law_cache = [], baseline, {original: None}, {}
    for context, (tree, nodes) in enumerate(zip(trees, states, strict=True)):
        for node_index in range(1, 9):
            out.check()
            h, remaining, _legal = nodes[node_index]
            x = torch.cat((h, h.new_tensor([remaining / 2, (2 - remaining) / 2]), mask))
            activation = policy.linear("policy", x)
            logits = 1.5 * torch.tanh(activation)
            probabilities = torch.softmax(logits, dim=0)
            need(helper.tensor_words(probabilities).hex() == tree["policy_nodes"][node_index]["policy_f32_hex"],
                 "additional activation probe reproduces original policy words")
            report["proposal_activation_probes"] += 1
            probes.append({"context": context, "node": node_index,
                           "activation_f32le_hex": helper.tensor_words(activation).hex(),
                           "logits_f32le_hex": helper.tensor_words(logits).hex()})
            for action, coordinate in enumerate(COORDINATES):
                curve = proxy_targets(probabilities.tolist(), action,
                                      tree["policy_nodes"][node_index]["integer_counts"])
                boundaries = curve.pop("boundaries")
                curve.update({"context": context, "node": node_index, "action": action,
                              "coordinate": coordinate, "boundary_count": len(boundaries),
                              "boundaries_sha256": digest(canonical(boundaries))})
                old_word = original[4 * coordinate:4 * coordinate + 4]
                mappings = []
                for target in curve["targets"]:
                    mapping, neighbors = inverse_candidates(target, curve["origin"],
                        float(activation[action]), float(logits[action]), old_word)
                    mappings.append(mapping)
                    by_name = dict(neighbors)
                    for neighbor in ("nearest", "lower", "upper"):
                        index = report["nominal_slots_completed"]
                        record = {"index": index, "context": context, "node": node_index,
                                  "action": action, "coordinate": coordinate, "side": target["side"],
                                  "neighbor": neighbor, "old_f32le_hex": old_word.hex()}
                        new_word = by_name.get(neighbor)
                        record["status"] = mapping["status"]
                        if new_word is not None:
                            value = struct.unpack("<f", new_word)[0]
                            record["new_f32le_hex"] = new_word.hex()
                            proposed = original[:4 * coordinate] + new_word + original[4 * coordinate + 4:]
                            if not math.isfinite(value) or abs(value) > 4:
                                record["status"] = "outside_parameter_box"
                            elif proposed in seen:
                                record.update(status="duplicate_policy", first_slot=seen[proposed])
                            else:
                                seen[proposed] = index
                                words = helper.f32(proposed)
                                phex, counts, leaves = helper.replay(words, trees, states)
                                for i in range(8):
                                    need(phex[360 * i:360 * i + 40] == baseline["node_policy_f32le_hex"][360 * i:360 * i + 40]
                                         and counts[9 * i] == baseline["node_counts"][9 * i], "actual root invariance")
                                interval, metrics, floor = cache_law(helper, worker, trees, intervals,
                                                                   leaves, counts, law_cache, floors)
                                gain = helper.improvement(best["interval"], interval)
                                accepted = floor["passed"] and gain["strictly_accepted"]
                                record.update(status="evaluated", node_policy_f32le_hex=phex,
                                    node_counts=counts, all_584_leaf_counts_sha256=digest(canonical(leaves)),
                                    interval=interval, floor_passed=floor["passed"],
                                    floor_differences=[r["difference"] for r in floor["rows"]],
                                    versus_incumbent=gain, selected_at_this_slot=accepted)
                                report["unique_candidates_evaluated"] += 1
                                if accepted:
                                    best = {"index": index, "coordinate": coordinate, "words": words,
                                            "policy_f32le_hex": proposed.hex(), "node_policy_f32le_hex": phex,
                                            "node_counts": counts, "counts": leaves, "interval": interval,
                                            "metrics": metrics, "floor_gate": floor}
                        logs[0].add(record)
                        report["nominal_slots_completed"] += 1
                curve["inverse_mappings"] = mappings
                logs[1].add(curve)
    for log in logs:
        log.flush()
    need(report["nominal_slots_completed"] == 1920 and report["proposal_activation_probes"] == 64,
         "entire predeclared nominal family")
    out.json("activation_probes.json", {"rows": probes, "probe_count": 64})
    report["unique_count_laws_evaluated"] = len(law_cache)
    return best


def predicted_tree(helper, original, phex, counts):
    expected = copy.deepcopy(original)
    for i, node in enumerate(expected["policy_nodes"]):
        actual = phex[40 * i:40 * (i + 1)]
        k, normalized = helper.integer_policy(helper.f32(bytes.fromhex(actual)), (0, 1, 2, 3, 4))
        need(k == counts[i], "predicted actual policy/count binding")
        node.update(policy_f32_hex=actual, integer_counts=k, normalized_represented_probabilities=normalized)
    for leaf, count in zip(expected["leaves"], helper.leaf_counts(counts), strict=True):
        leaf["count"] = count
    expected["failure_probability_count"] = sum(l["count"] for l in expected["leaves"]
                                                 if not l["structural_complete"])
    return expected


def fresh_admission(model, loaded, helper, worker, assets, out, originals, chosen, split, reference):
    need(digest(assets.read("bank/BANK_MANIFEST.json")) == assets.contract["bank_manifest_sha256"],
         "fixed original complete bank manifest")
    packets, reads, receipt = worker.load_bank(assets.root / "bank", assets.contract["bank_manifest_sha256"],
                                              loaded["codec"], loaded["legacy_model"].torch, split)
    cohort_name = "train" if split == "train" else "dev"
    _trees, records, interval, content = worker.fresh_batch(model, packets, "fresh_" + cohort_name,
        out, loaded["tree"], loaded["interval"], loaded["codec"], text_memory=True)
    for i, (actual, original) in enumerate(zip(records, originals, strict=True)):
        expected = predicted_tree(helper, original, chosen["node_policy_f32le_hex"][360 * i:360 * (i + 1)],
                                  chosen["node_counts"][9 * i:9 * (i + 1)])
        need(worker.comparable_record(actual) == worker.comparable_record(expected),
             "independent full generator equals all predicted fields and payload identities")
    need(interval == reference, "fresh complete integer law equals selected exact CE reference")
    need(content == assets.json(cohort_name + "/current/content.json"), "fixed-mu content unchanged")
    worker.unchanged(assets.root / "bank", reads)
    out.json("fresh_" + cohort_name + "/bank_admission.json", {"receipt": receipt, "files": reads})
    return records, interval


def run(args, contract, out, report, logs):
    assets = Assets(args.assets, contract)
    need(not assets.root.is_relative_to(out.root) and not out.root.is_relative_to(assets.root),
         "disjoint frozen inputs and new output")
    torch, report["runtime"] = qualify_runtime(contract)
    initial_rng = bytes(torch.get_rng_state().tolist())
    loaded, helper, worker = sources(assets, torch, out)
    report["helper_work"] = helper.R
    report["fresh_work"] = worker.REPORT
    raw = assets.read("checkpoint/current.f32le")
    layout = assets.json("checkpoint/current.layout.json")
    need(digest(raw) == contract["current_checkpoint"], "actual current 677d checkpoint")
    original_model = loaded["legacy_model"].from_checkpoint(raw, layout)
    need(original_model.checkpoint()[0] == raw, "actual original model loader round trip")
    accepted = assets.json("train/accepted.json")
    need(accepted["committed"] is True and accepted["decision"] == "COMMIT"
         and accepted["retained"]["checkpoint_sha256"] == contract["current_checkpoint"]
         and accepted["retained"]["identity_sha256"] == contract["current_functional"],
         "pinned prior accepted functional model")
    floors = assets.json("train/floors.json")
    need(floors["checkpoint_sha256"] == contract["floor_checkpoint"]
         and floors["accepted_functional_identity"] == contract["floor_functional"], "original 95899 floors")
    floor_trees, _ = cohort(assets, "train/floor_reference", contract["train_ids"], helper)
    equality = worker.law_floor_gate(worker.cohort_metrics(floor_trees), floors)
    need(equality["passed"] and all(F(*map(int, row["difference"])) == 0 for row in equality["rows"]),
         "all original 32 conditional floor equalities")
    trees, states = cohort(assets, "train/current", contract["train_ids"], helper)
    words = helper.f32(raw[OFFSET:OFFSET + SIZE])
    phex, counts, leaves = helper.replay(words, trees, states, baseline=True)
    intervals = helper.CachedIntervals(loaded["interval"], trees, leaves)
    interval, _ = intervals.enclose(leaves)
    original_law, reference = intervals.reference(leaves, interval)
    need(original_law == assets.read("train/current/interval_input.json")
         and reference == assets.json("train/current/interval.json"), "original current CE reference")
    metrics = worker.cohort_metrics(trees)
    floor = worker.law_floor_gate(metrics, floors)
    need(floor["passed"], "current incumbent satisfies original floors")
    baseline = {"index": None, "coordinate": None, "words": words,
                "policy_f32le_hex": raw[OFFSET:OFFSET + SIZE].hex(), "node_policy_f32le_hex": phex,
                "node_counts": counts, "counts": leaves, "interval": interval,
                "metrics": metrics, "floor_gate": floor}
    best = scan(torch, helper, worker, trees, states, intervals, floors, baseline, out, report, logs)
    selected_replay = helper.replay(best["words"], trees, states)
    need(selected_replay == (best["node_policy_f32le_hex"], best["node_counts"], best["counts"]),
         "selected training actor replay equals scan")
    _law, selected_reference = intervals.reference(best["counts"], best["interval"])
    if best["index"] is not None:
        need(best["floor_gate"]["passed"] and helper.improvement(interval, best["interval"])["strictly_accepted"],
             "selected candidate directly beats original current CE under all floors")
    selected = bytes.fromhex(best["policy_f32le_hex"])
    edited = [i for i in range(115) if raw[OFFSET + 4 * i:OFFSET + 4 * i + 4] != selected[4 * i:4 * i + 4]]
    need(edited == ([] if best["index"] is None else [best["coordinate"]])
         and all(i in COORDINATES for i in edited), "zero or one allowed actual F32 word edit")
    proposed = raw[:OFFSET] + selected + raw[OFFSET + SIZE:]
    distance = sum((F.from_float(a) - F.from_float(b)) ** 2 for a, b in
                   zip(struct.unpack("<115f", selected), struct.unpack("<115f", raw[OFFSET:OFFSET + SIZE])))
    need(distance <= 64 and len(proposed) == len(raw), "exact parameter R8 constraint")
    selection = {"schema": "hepta.actor-budget-boundary-selection.v1", "baseline": summarize(baseline),
                 "selected": summarize(best), "original_floor_equality": equality,
                 "selected_checkpoint_sha256": digest(proposed), "changed_coordinates": edited,
                 "squared_parameter_distance": helper.pair(distance), "evaluation_used": False,
                 "global_optimality_claimed": False, "actual_F32_cell_coverage_claimed": False,
                 "generator_parameters_changed": False, "strict_uniform_B_passed": False,
                 "selected_but_not_yet_admitted": bool(edited)}
    selection_pin = out.json("selection.json", selection)
    out.write("selected_unaccepted.f32le", proposed)
    report["selection_frozen"] = True
    report["selection_sha256"] = selection_pin["sha256"]
    # No dev media, scores, states or targets are opened before durable selection.json.
    dev_trees, dev_states = cohort(assets, "dev/current", contract["dev_ids"], helper)
    report["development_read_after_selection"] = True
    dp, dn, dc = helper.replay(words, dev_trees, dev_states, baseline=True)
    dev_intervals = helper.CachedIntervals(loaded["interval"], dev_trees, dc)
    di, _ = dev_intervals.enclose(dc)
    dev_law, dev_reference = dev_intervals.reference(dc, di)
    need(dev_law == assets.read("dev/current/interval_input.json")
         and dev_reference == assets.json("dev/current/interval.json"), "original dev reference")
    sp, sn, sc = helper.replay(best["words"], dev_trees, dev_states)
    si, _ = dev_intervals.enclose(sc)
    _slaw, selected_dev_reference = dev_intervals.reference(sc, si)
    selected_dev = {"node_policy_f32le_hex": sp, "node_counts": sn, "counts": sc, "interval": si}
    out.json("development_observation.json", {"selection_sha256": selection_pin["sha256"],
        "used_for_selection": False, "independent_final_test": False,
        "baseline": {"interval": di, "metrics": worker.cohort_metrics(dev_trees)},
        "selected": {**selected_dev, "metrics": law_metrics(helper, worker, dev_trees, sc, sn)},
        "strict_CE_change": helper.improvement(di, si), "population_improvement_claimed": False})
    if edited:
        candidate_layout = dict(layout, sha256=digest(proposed))
        model = loaded["legacy_model"].from_checkpoint(proposed, candidate_layout)
        fresh, fi = fresh_admission(model, loaded, helper, worker, assets, out, trees, best,
                                   "train", selected_reference)
        gate = worker.law_floor_gate(worker.cohort_metrics(fresh), floors)
        need(gate["passed"] and helper.improvement(reference, fi)["strictly_accepted"],
             "independent regenerated training CE and all 32 floors")
        fresh_admission(model, loaded, helper, worker, assets, out, dev_trees, selected_dev,
                        "eval", selected_dev_reference)
        need(model.checkpoint()[0] == proposed, "full model unchanged during final generation")
        report["fresh_full_model_admission_passed"] = True
    need(helper.R["actor_node_calls"] <= contract["limits"]["actor_replays"], "fixed actor work cap")
    need(worker.REPORT["actual_tree_count"] in (0, 16)
         and worker.REPORT["canonical_tree_payloads_saved"] in (0, 1216), "fixed full regeneration cap")
    need(bytes(torch.get_rng_state().tolist()) == initial_rng, "no RNG changes")
    for name in list(assets.reads):
        assets.read(name)
    for name, pin in report["files_at_start"].items():
        body = (ROOT / name).read_bytes()
        need(len(body) == pin["bytes"] and digest(body) == pin["sha256"], "executed source postcheck")
    report["source_postcheck_passed"] = True
    out.json("input_observations.json", {"files": assets.reads, "per_file_stable_not_atomic": True})
    final_identity = dict(accepted["retained"], checkpoint_sha256=digest(proposed))
    final_identity.pop("identity_sha256")
    final_identity["identity_sha256"] = digest(canonical(final_identity))
    need(edited or final_identity == accepted["retained"], "HOLD retains exact functional identity")
    report.update(complete=True, decision="COMMIT" if edited else "HOLD", accepted_new_checkpoint=bool(edited),
                  retained_functional_model=final_identity, generator_weights_changed=False,
                  foundation_encoder_trained=False, population_improvement_claimed=False,
                  full_neural_global_optimality_claimed=False, deployment_accepted=False)
    out.write("retained_checkpoint.f32le", proposed)
    out.json("retained_checkpoint.layout.json", dict(layout, sha256=digest(proposed)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--assets", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--frozen-commit", required=True)
    args = parser.parse_args()
    need(len(args.frozen_commit) == 40 and all(c in "0123456789abcdef" for c in args.frozen_commit),
         "canonical declared Git commit")
    contract = parse((ROOT / "INPUT_CONTRACT.json").read_bytes())
    need(contract["schema"] == "hepta.actor-budget-boundary-inputs.v1", "frozen input contract")
    out = Output(args.output, contract["limits"])
    logs = [Ledger(out, "candidates"), Ledger(out, "proxy_curves")]
    report = {"schema": "hepta.actor-budget-boundary-result.v1", "declared_frozen_commit": args.frozen_commit,
              "git_identity_verified_in_program": False, "external_launcher_git_verification_required": True,
              "complete": False, "decision": "FAIL",
              "accepted_new_checkpoint": False, "selection_frozen": False,
              "development_read_after_selection": False, "nominal_slots_completed": 0,
              "unique_candidates_evaluated": 0, "proposal_activation_probes": 0,
              "fresh_full_model_admission_passed": False}
    code = 1
    try:
        report["files_at_start"] = {p.name: {"bytes": p.stat().st_size, "sha256": digest(p.read_bytes())}
                                    for p in ROOT.iterdir() if p.name in (
                                        "run_boundary.py", "boundary_support.py", "boundary_proposals.py", "INPUT_CONTRACT.json")}
        run(args, contract, out, report, logs)
        code = 0
    except BaseException as error:
        report.update(complete=False, decision="FAIL", accepted_new_checkpoint=False,
                      partial_best_is_not_an_admitted_update=True,
                      error={"type": type(error).__name__, "message": str(error),
                             "traceback": traceback.format_exc(limit=12)})
    finally:
        try:
            for log in logs:
                log.flush(final=True)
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
                     "output": str(out.root), "nominal_slots_completed": report["nominal_slots_completed"]}).decode(), flush=True)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
