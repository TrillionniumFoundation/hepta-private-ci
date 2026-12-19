"""Read one original teacher ZIP; no RNG, actor import, replay, or acceptance."""
import argparse
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback
import types

SUPPORT = {"policy_artifact_io": "7fb18ef98bdff95cc589e908c136f1c52496a390",
           "policy_artifact_numeric": "6d777e159841b9b33575dcd06ec3bb1a7b3db480"}
COUNTS = {"train": 512, "incumbent": 1024, "candidate": 1024, "static_stop": 16}
ACTIONS = ("TEXT", "AUDIO", "IMAGE", "VIDEO", "STOP")
COSTS = (2, 3, 3, 4)
PROFILE = {"budget": 14, "horizon": 4, "cost_init": 2, "cost_policy": 1,
           "cost_refine": [2, 3, 3, 4], "cost_decoder": 2,
           "price_init": 0.01, "price_policy": 0.01,
           "price_refine": [0.01] * 4, "price_decoder": 0.01, "gamma": 1.0}
CALLS = ("cached_encoder_calls", "policy_calls", "physical_parameter_calls",
         "reset_sample_calls", "reset_log_density_calls", "state_update_calls",
         "decoder_calls", "scalar_head_outputs")


def load_support():
    modules, pins = {}, {}
    for name, expected in SUPPORT.items():
        path = Path(__file__).resolve().with_name(name + ".py")
        raw = path.read_bytes()
        actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        if actual != expected:
            raise ValueError("posthoc support pin differs: " + name)
        module = types.ModuleType("_teacher_posthoc_" + name)
        module.__file__ = str(path)
        exec(compile(raw, str(path), "exec"), module.__dict__)
        modules[name], pins[name] = module, {"git_blob": actual, "bytes": len(raw),
                                            "sha256": hashlib.sha256(raw).hexdigest()}
    return modules["policy_artifact_io"], modules["policy_artifact_numeric"], pins


def array(archive, support, name, schema):
    return support.npz(archive.raw(support.EXPERIMENT + name, 8 * 1024**2), schema)


def integers(support, values, count, cap):
    support.need(type(values) is list and len(values) == count
                 and all(type(x) is int and 0 <= x <= cap for x in values), "integer vector domain")


def words(support, values, count):
    support.need(type(values) in (list, tuple) and len(values) == count
                 and all(type(x) in (int, float) and math.isfinite(x) for x in values),
                 "finite vector shape")


def ledger(support, observed, spent, reserve, remaining):
    support.need(type(observed) is dict and set(observed) == {"spent", "reserved", "remaining"}
                 and all(type(x) is int for x in observed.values())
                 and observed == {"spent": spent, "reserved": reserve, "remaining": remaining}
                 and min(spent, reserve, remaining) >= 0 and spent + reserve + remaining == 14,
                 "integer budget ledger")


def trace_row(row, label, index, replicas, bases, support, diagnostics):
    need = support.need
    need(type(row["prompt"]) is int and type(row["replica"]) is int
         and row["prompt"] == index // replicas and row["replica"] == index % replicas,
         "trace index/order")
    p, m = row["prompt"], row["replica"]
    words(support, row["emission"], 4)
    need(all(0 <= x <= 1 for x in row["emission"]), "emission bounds")
    history, static = row["history"], label == "static_stop"
    events, state = history["events"], history["state"]
    need(type(events) is list and len(events) <= 3 and (not static or not events), "paid decision count")
    need(history["budget"] == 14 and history["logical_work_is_not_measured_latency"] is True,
         "budget/work scope")
    words(support, state["gap"], 4)
    words(support, state["encoded"], 2)
    words(support, state["barriers"], 4)
    integers(support, state["count"], 4, 2**52)
    need(all(x > 0 for x in state["gap"]), "positive terminal gap")
    spent, reserve, remaining, refinements = 2, 2, 10, 0
    cumulative_log, physical_time = 0.0, 0.0
    previous = None
    exact_fee = Fraction.from_float(2 * 0.01) * 2
    for k, event in enumerate(events):
        need(event["decision_index"] == refinements == k and remaining >= 3, "paid decision guard")
        ledger(support, event["ledger_before_policy"], spent, reserve, remaining)
        before = event["state_before"]
        words(support, before["gap"], 4)
        integers(support, before["last_count"], 4, 2**52)
        need(all(x > 0 for x in before["gap"]), "positive current gap")
        if previous is None:
            need(before["last_count"] == [0, 0, 0, 0], "initial last count")
        else:
            need(support.same_words(before["gap"], previous["gap"])
                 and before["last_count"] == previous["last_count"], "state continuity")
        spent, remaining = spent + 1, remaining - 1
        ledger(support, event["ledger_after_policy"], spent, reserve, remaining)
        legal = [a for a, cost in enumerate(COSTS) if cost <= remaining] + [4]
        need(event["legal_indices"] == legal, "fixed-history legal mask")
        action = event["action_index"]
        need(type(action) is int and action in legal and event["action"] == ACTIONS[action],
             "canonical legal action")
        words(support, event["policy_features"], 16)
        words(support, event["policy_logits"], 5)
        words(support, event["legal_probabilities"], len(legal))
        need(support.same_words(event["policy_features"][:2], state["encoded"])
             and support.same_words(event["policy_features"][-2:], [remaining / 14, k / 4]),
             "stored feature encoder/budget/time words")
        need(all(abs(x) <= 1 for x in event["policy_features"])
             and all(abs(x) <= 1.5 for x in event["policy_logits"]), "bounded features/logits")
        if label in ("train", "incumbent"):
            need(all(x == 0 for x in event["policy_logits"]), "phi0 logits must be zero")
        probabilities = event["legal_probabilities"]
        need(all(0 < x <= 1 for x in probabilities), "positive legal probabilities")
        if label in ("train", "incumbent"):
            need(all(support.bits(x) == support.bits(probabilities[0]) for x in probabilities),
                 "equal represented probabilities for phi0 legal actions")
        offset = (p * replicas + m) * 4 + k
        need(support.bits(event["action_uniform"]) == support.bits(bases["action_uniform"]["values"][offset]),
             "stored common action-uniform word")
        represented = [Fraction.from_float(x) for x in probabilities]
        threshold = Fraction.from_float(event["action_uniform"]) * sum(represented, Fraction())
        position = legal.index(action)
        left = sum(represented[:position], Fraction())
        need(left <= threshold < left + represented[position], "exact represented-weight chooser branch")
        selected_log = event["selected_policy_log_density"]
        need(type(selected_log) is float and math.isfinite(selected_log) and selected_log <= 0,
             "selected policy log density")
        cumulative_log = cumulative_log + selected_log
        need(event["discount"] == 1.0 and support.bits(event["policy_fee"]) == support.bits(0.01),
             "policy discount/fee")
        expected_fee = 0.0 if action == 4 else COSTS[action] * 0.01
        need(support.bits(event["refine_fee"]) == support.bits(expected_fee), "refinement fee")
        exact_fee += Fraction.from_float(event["policy_fee"]) + Fraction.from_float(expected_fee)
        if action == 4:
            need(k == len(events) - 1 and event["reset"] is None and "state_after" not in event,
                 "STOP must end without reset")
            previous = before
        else:
            reset = event["reset"]
            words(support, reset["physical"], 5)
            sample = reset["sample"]
            need(type(sample["count"]) is int and 0 <= sample["count"] <= 2**52
                 and type(sample["gap"]) is float and math.isfinite(sample["gap"]) and sample["gap"] > 0,
                 "stored reset sample domain")
            need(support.bits(reset["physical"][0]) == support.bits(before["gap"][action])
                 and support.bits(reset["physical"][3]) == support.bits(state["barriers"][action])
                 and reset["physical"][2] > 0 and reset["physical"][4] > 0,
                 "selected reset physical input linkage")
            need(type(reset["log_density"]) is float and math.isfinite(reset["log_density"]),
                 "stored reset log density")
            next_gap, next_count = list(before["gap"]), list(before["last_count"])
            next_gap[action], next_count[action] = sample["gap"], sample["count"]
            previous = event["state_after"]
            need(support.same_words(previous["gap"], next_gap)
                 and previous["last_count"] == next_count, "only active channel changes; count overwrites")
            physical_time += reset["physical"][4]
            refinements, spent, remaining = refinements + 1, spent + COSTS[action], remaining - COSTS[action]
        ledger(support, event["ledger_after_action"], spent, reserve, remaining)
    reason = history["terminal_reason"]
    if static:
        need(reason == "static_stop" and state["count"] == [0, 0, 0, 0], "true static STOP")
    elif events and events[-1]["action_index"] == 4:
        need(reason == "stop", "explicit STOP reason")
    else:
        need((reason == "budget" and remaining < 3)
             or (reason == "horizon" and refinements == 4), "forced termination legality")
    if previous is not None:
        need(support.same_words(previous["gap"], state["gap"])
             and previous["last_count"] == state["count"], "terminal state linkage")
    need(history["terminal_step"] == refinements and row["policy_calls"] == len(events),
         "terminal/refinement/policy counts")
    need(support.bits(history["control_time"]) == support.bits(physical_time)
         and support.bits(row["policy_log_density"]) == support.bits(cumulative_log), "time/log accumulation")
    need(row["terminal_discount"] == 1.0 and support.bits(row["discounted_cost"]) == support.bits(history["cost"]),
         "terminal discount/cost identity")
    ledger(support, history["ledger"], spent + reserve, 0, remaining)
    expected_calls = dict(zip(CALLS, (1, len(events), refinements, refinements, refinements,
                                      refinements, 1, 4)))
    need(row["actual_reference_calls"] == expected_calls
         and all(type(x) is int for x in row["actual_reference_calls"].values()), "per-trajectory actual call counters")
    diagnostics.compare(label + "_cost_exact_sum_of_fee_words", row["discounted_cost"], float(exact_fee), [p, m])
    return expected_calls


def scientific_records(archive, support, report):
    need = support.need
    before, after = [archive.json(support.EXPERIMENT + x) for x in ("source_before.json", "source_after.json")]
    need(before == after, "entry before/after source records")
    expected_core = {}
    for row in archive.inner["sources"]:
        if row["role"] == "supervisor_snapshot_input" and not row["path"].endswith(("run_policy_only_round.py", "round_io.py")):
            expected_core[row["path"]] = {k: row[k] for k in ("bytes", "sha256", "git_blob")}
    need(before["core_and_contracts"] == expected_core, "complete11 core/contract source records")
    for row in archive.inner["sources"]:
        expected = {k: row[k] for k in ("bytes", "sha256", "git_blob")}
        need(archive.identities["source/" + row["repository_path"]] == expected, "inner source/outer pin")
        if row["role"] == "supervisor_snapshot_input":
            need(archive.identities.get("round/source_snapshot/" + row["path"]) == expected,
                 "actual inner source snapshot")
    for path, pin in before["core_and_contracts"].items():
        need(archive.identities.get("source/" + support.CONTROL + path) == pin, "core source record")
    for key, name in (("entry", "run_policy_only_round.py"), ("round_io", "round_io.py")):
        need(before[key] == archive.identities["source/" + support.PREFIX + name], "entry/helper source identity")
    result = archive.json(support.EXPERIMENT + "round_result.json")
    receipt = archive.json("round/receipt.json")
    report["original_status"] = {"result": result, "receipt_passed": receipt.get("passed"),
                                 "receipt_exit": receipt.get("exit_code"),
                                 "receipt_group_absent": receipt.get("group_absent")}
    need(receipt.get("passed") is True and receipt.get("exit_code") == 0
         and receipt.get("group_absent") is True and receipt.get("scientific_round_launch_attempts") == 1,
         "original round/group not complete")
    need(result.get("complete") is True and result.get("synthetic_training_round_complete") is True
         and result["counts"] == dict(COUNTS, updates=1), "original full cohort not complete")
    need(result["accepted"] is False and result["natural_media"] is False
         and result["global_optimum_claimed"] is False
         and result["acceptance_reason"] == "no_certified_paired_numeric_error_bound", "original scope changed")
    for comparison in result["comparisons"].values():
        need(comparison["accepted"] is False and comparison["paired_numeric_error_bound"] is None
             and comparison["one_sided_delta"] == 0.025, "fixed comparison scope")
    inventory = archive.json(support.EXPERIMENT + "artifact_inventory.json")
    need(result["artifact_inventory"] == archive.identities[support.EXPERIMENT + "artifact_inventory.json"],
         "inner experiment inventory link")
    actual_names = {name[len(support.EXPERIMENT):] for name in archive.entries if name.startswith(support.EXPERIMENT)}
    need(set(archive.inner["required_success_experiment_outputs"]).issubset(actual_names)
         and set(inventory["files"]) == actual_names - {"artifact_inventory.json", "round_result.json"},
         "complete original experiment inventory")
    need(inventory["bytes_before_inventory_and_result"] == sum(x["bytes"] for x in inventory["files"].values()),
         "experiment inventory total")
    for name, pin in inventory["files"].items():
        need(archive.identities.get(support.EXPERIMENT + name) == pin, "experiment original file link")
    all_artifacts = archive.json("round/all_artifacts.json")
    need(receipt["all_artifacts"] == archive.identities["round/all_artifacts.json"], "supervisor inventory link")
    round_names = {name[6:] for name in archive.entries if name.startswith("round/")}
    need(set(all_artifacts["files"]) == round_names - {"all_artifacts.json", "receipt.json"}, "full inner file inventory")
    for name, pin in all_artifacts["files"].items():
        actual = archive.identities["round/" + name]
        need(pin == {k: actual[k] for k in ("bytes", "sha256")}, "inner file identity")
    need(archive.identities["round/supervisor_snapshot.py"]["git_blob"] == "600328ef2a4ac5c56ddea23293495089f2047c48",
         "actual supervisor snapshot")
    report["source_and_original_completion_verified"] = True
    return result


def inspect(archive, support, numeric, report):
    need, ex = support.need, support.EXPERIMENT
    report["provenance"] = archive.provenance
    report["observed_trace_rows"] = {}
    rows = {}
    for label in COUNTS:
        name = ex + label + ".trace.jsonl"
        rows[label] = []
        report["observed_trace_rows"][label] = 0
        if name in archive.entries:
            for row in archive.trace(name):
                rows[label].append(row)
                report["observed_trace_rows"][label] += 1
                need(len(rows[label]) <= COUNTS[label], "extra trace rows")
    result = scientific_records(archive, support, report)
    need(report["observed_trace_rows"] == COUNTS, "missing/truncated cohort")
    contract = archive.json(ex + "task_contract.json")
    need(contract["profile"] == PROFILE and contract["mode"] == "joint_root"
         and contract["eta"] == 0.7 and contract["center"] == 0.0 and contract["learning_rate"] == 1.0
         and contract["train_worlds"] == 512 and contract["heldout_worlds_per_stochastic_arm"] == 1024
         and contract["task"] == "fixed_quadrant_teacher_four_feature_control"
         and contract["natural_media"] is False, "task contract differs")
    expected_bounds = (-2 * 0.01 - 4 * (0.01 + 4 * 0.01) - 2 * 0.01, 1.0)
    need(support.same_words(contract["bounds"], expected_bounds), "fixed return bounds")
    task = array(archive, support, "task.npz", {name: ((16, dim), "<f8")
        for name, dim in (("train_prompt", 2), ("train_target", 4), ("heldout_prompt", 2), ("heldout_target", 4))})
    for prefix, values in (("train", (-0.75, -0.25, 0.25, 0.75)),
                           ("heldout", (-0.875, -0.375, 0.375, 0.875))):
        prompts = [(a, b) for a in values for b in values]
        targets = [float(j == 2 * int(a > 0) + int(b > 0)) for a, b in prompts for j in range(4)]
        need(support.same_words(task[prefix + "_prompt"]["values"], [x for pair in prompts for x in pair])
             and support.same_words(task[prefix + "_target"]["values"], targets), "fixed prompt/target grid")
    for name, item in task.items():
        need(contract["data"][name] == dict(support.identity(item["payload"]), shape=list(item["shape"]),
                                            dtype="float64"), "task array identity")
    initial = array(archive, support, "initial_parameters.npz",
                    {"theta": ((147,), "<f8"), "frozen_mask": ((147,), "|b1")})
    theta = [0.0] * 147
    theta[0], theta[3] = 1.0, 1.0
    for j in range(4):
        theta[127 + 4 * j + 3], theta[143 + j] = 4.0, -2.0
    frozen = [not (42 <= k < 127) for k in range(147)]
    need(support.same_words(initial["theta"]["values"], theta)
         and list(initial["frozen_mask"]["values"]) == [int(x) for x in frozen], "initial/frozen parameters")
    proposal = array(archive, support, "proposal.npz", {
        "candidate": ((147,), "<f8"), "incumbent": ((147,), "<f8"), "gradient": ((85,), "<f8"),
        "loss": ((), "<f8"), "quality": ((16, 32), "<f8"), "return_value": ((16, 32), "<f8"),
        "prompt_utility": ((16,), "<f8")})
    candidate, gradient = proposal["candidate"]["values"], proposal["gradient"]["values"]
    need(support.same_words(proposal["incumbent"]["values"], theta), "incumbent unchanged")
    need(support.same_words(candidate[:42], theta[:42]) and support.same_words(candidate[127:], theta[127:]),
         "all62 frozen parameters unchanged")
    need(support.same_words(candidate[42:127], [0.0 - 1.0 * g for g in gradient]), "exact single fixed-LR update")
    freeze = archive.json(ex + "candidate_frozen_before_evaluation.json")
    need(freeze["candidate"] == support.identity(proposal["candidate"]["payload"])
         and freeze["incumbent"] == support.identity(proposal["incumbent"]["payload"])
         and freeze["updates"] == 1 and freeze["frozen_62_equal"] is True
         and freeze["nonzero_policy_loss_gradient_coordinates"] == sum(g != 0 for g in gradient),
         "candidate freeze evidence")
    frozen_bytes = b"".join(support.bits(x) for x, keep in zip(theta, frozen) if keep)
    need(contract["frozen_psi"] == support.identity(frozen_bytes), "frozen psi identity")
    bases = {}
    for label, replicas, seed in (("train", 32, 2026121701), ("heldout", 64, 2026121702)):
        bases[label] = array(archive, support, label + ".bases.npz",
                            {key: ((16, replicas, 4), "<f8") for key in ("action_uniform", "normal", "exponential")})
        rng = archive.json(ex + label + ".rng.json")
        need(rng["seed"] == seed and rng["bit_generator"] == "PCG64", "RNG declaration")
        need(rng["state_before"]["bit_generator"] == "PCG64" and rng["state_after"]["bit_generator"] == "PCG64",
             "RNG state family")
        for key, item in bases[label].items():
            need(rng["arrays"][key] == dict(support.identity(item["payload"]),
                 shape=list(item["shape"]), dtype="float64"), "original RNG array identity")
        need(all(0 < x < 1 for x in bases[label]["action_uniform"]["values"])
             and all(x > 0 for x in bases[label]["exponential"]["values"]), "original base domain")
    diagnostics = numeric.Diagnostics()
    evaluation, accounting = {}, {}
    state_constants = {}
    for label, cohort in rows.items():
        replicas = 32 if label == "train" else 1 if label == "static_stop" else 64
        if label != "train":
            evaluation[label] = array(archive, support, label + ".scores.npz", {
                key: ((16, replicas, 4) if key == "emission" else (16, replicas),
                      "<i8" if key == "policy_calls" else "<f8")
                for key in ("emission", "quality", "return_value", "utility", "partition",
                            "discounted_cost", "terminal_discount", "policy_calls", "policy_log_density")})
        totals = dict.fromkeys(CALLS, 0)
        for index, row in enumerate(cohort):
            counters = trace_row(row, label, index, replicas, None if label == "static_stop"
                else bases["train" if label == "train" else "heldout"], support, diagnostics)
            for key in CALLS:
                totals[key] += counters[key]
            state = row["history"]["state"]
            constant_key = ("train" if label == "train" else "heldout", row["prompt"])
            gap = row["history"]["events"][0]["state_before"]["gap"] if row["history"]["events"] else state["gap"]
            observed = (tuple(state["encoded"]), tuple(state["barriers"]), tuple(gap))
            if constant_key in state_constants:
                need(all(support.same_words(a, b) for a, b in zip(state_constants[constant_key], observed)),
                     "frozen encoder/barrier/initial gap across same-prompt calls")
            else:
                state_constants[constant_key] = observed
            if label != "train":
                saved = evaluation[label]
                need(support.same_words(saved["emission"]["values"][4 * index:4 * index + 4], row["emission"]),
                     "trace/NPZ emitted words")
                for key in ("discounted_cost", "terminal_discount", "policy_log_density"):
                    need(support.bits(saved[key]["values"][index]) == support.bits(row[key]), "trace/NPZ scalar")
                need(saved["policy_calls"]["values"][index] == row["policy_calls"], "trace/NPZ call count")
        collection = archive.json(ex + label + ".collection.json")
        need(collection["trajectories"] == COUNTS[label] and collection["actual_reference_calls"] == totals
             and collection["identity"]["actual_reference_calls"] == totals
             and collection["identity"]["frozen_psi_sha256"] == contract["frozen_psi"]["sha256"]
             and collection["identity"]["no_encoder_cache_across_trajectories"] is True
             and collection["identity"]["environment_id"] == "hepta.held_clock.count_gap.39a098.v1",
             "collection call accounting/provenance")
        if label != "train":
            summary = archive.json(ex + label + ".summary.json")
            need(summary == result["summaries"][label] and summary["worlds"] == COUNTS[label]
                 and summary["policy_calls"] == totals["policy_calls"]
                 and summary["actual_reference_calls"] == totals, "original summary accounting")
        arrays = proposal if label == "train" else evaluation[label]
        need(all(0 <= x <= 1 for x in arrays["quality"]["values"])
             and all(expected_bounds[0] <= x <= expected_bounds[1] for x in arrays["return_value"]["values"]),
             "recorded quality/return bounds")
        numeric.values(label, cohort, arrays, task["train_target" if label == "train" else "heldout_target"], diagnostics)
        numeric.policy(cohort, candidate if label == "candidate" else theta, label, diagnostics)
        accounting[label] = {"trajectories": len(cohort), "actual_reference_calls": totals}
    report.update(structural_checks_passed=True, accounting=accounting,
                  total_original_actor_calls=sum(COUNTS.values()), frozen_parameter_count=62,
                  changed_parameter_block=[42, 127], update_count=1)
    report["gradient"] = numeric.gradient(rows["train"], proposal, diagnostics)
    differences = array(archive, support, "paired_differences.npz",
                        {key: ((16, 64), "<f8") for key in ("incumbent", "static_stop")})
    report["evaluation"] = numeric.summaries(archive, evaluation, differences, result, diagnostics)
    report["numeric_diagnostics"] = diagnostics.report()
    report["observation_limits"] = [
        "event normal/exponential inputs were not saved; physical samples are not replayed or independently reconstructed",
        "original per-world training utility/backward words are missing; gradient uses a new scalar expm1 reference",
        "saved seeds/states do not prove IID; candidate-freeze-before-RNG order is source-grounded, not independently timed",
        "fee arithmetic diagnostic uses exact sums of saved fee words, not a claim of reproducing Python3.12 sum on3.9",
        "structural consistency is not task improvement, ideal-law validity, or a numerical error bound"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--zip-sha256", required=True)
    parser.add_argument("--zip-bytes", type=int, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--artifact-id", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if sys.flags.optimize != 0 or sys.flags.isolated != 1:
        raise ValueError("isolated unoptimized read-only verifier required")
    support, numeric, pins = load_support()
    support.need(sys.float_info.radix == 2 and sys.float_info.mant_dig == 53, "binary64 Python float required")
    args.output.mkdir(mode=0o700, parents=False, exist_ok=False)
    report = {"schema": "hepta.teacher-posthoc-readonly.v1", "structural_checks_passed": False,
              "review_complete": False, "accepted": False, "training_rerun": False,
              "trajectory_replay": False, "rng_calls": 0, "original_module_imports": 0,
              "validator_python": sys.version, "validator_platform": sys.platform,
              "validator_sources": pins, "original_training_environment_not_replaced": True}
    own = Path(__file__).resolve()
    report["validator_entry"] = support.identity(own.read_bytes())
    archive = None
    try:
        archive = support.Archive(args.zip, args.zip_sha256, args.zip_bytes, args.run_id, args.artifact_id)
        inspect(archive, support, numeric, report)
        report["review_complete"] = True
    except Exception:
        report["failure"] = traceback.format_exc()
    finally:
        if archive is not None:
            try:
                archive.unchanged()
                report["original_zip_unchanged"] = True
            except Exception:
                report.update(review_complete=False, structural_checks_passed=False,
                              original_zip_unchanged=False, finalization_failure=traceback.format_exc())
            archive.close()
        try:
            support.need(support.identity(own.read_bytes()) == report["validator_entry"], "validator entry changed")
            for name, pin in pins.items():
                support.need(support.identity(own.with_name(name + ".py").read_bytes()) == pin, "validator support changed")
            report["validator_sources_unchanged"] = True
        except Exception:
            report.update(review_complete=False, structural_checks_passed=False,
                          validator_sources_unchanged=False, validator_source_failure=traceback.format_exc())
        raw = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode()
        support.need(len(raw) <= 2 * 1024**2, "posthoc report cap")
        with (args.output / "artifact_review.json").open("xb") as stream:
            stream.write(raw)
    print(json.dumps({"review_complete": report["review_complete"],
                      "structural_checks_passed": report["structural_checks_passed"], "accepted": False}))
    return 0 if report["review_complete"] and report["structural_checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
