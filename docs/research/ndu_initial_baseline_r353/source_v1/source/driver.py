"""R353: eight theta0 evaluations, with all 64 R350 outcomes read only."""
from collections import Counter
import time

from protocol import SEEDS, CONTEXTS, SCHEMA, pin
from radial_binding import words
from menu import validate_menu, preflight_initial_words
from prior_results import admit_result, read_seed
from initial_input import admit_initial
from initial_network import encode_initial
from initial_saved import enclose_initial_saved
from comparisons import seed_gains


def run(inputs, prior, evidence, blocks, progress):
    counts = {"initial_admission_attempts": 0, "initial_admission_returns": 0,
              "interval_nn_attempts": 0, "interval_nn_returns": 0,
              "saved_forward_attempts": 0, "saved_forward_returns": 0,
              "completed_root_enclosures": 0, "prior_cases_read": 0,
              "context_comparisons": 0, "split_comparisons": 0,
              "new_control_solves": 0, "new_root_searches": 0,
              "old_radial_NN_forward_replays": 0, "torch_forward_backward": 0,
              "sampling_training": 0}
    progress.update({"actual_calls": counts, "completed_initial_cases": [],
                     "completed_seeds": [], "current": None, "comparisons": [],
                     "scientific_menu_complete": False, "metadata_provenance": {},
                     "all_initial_words_preflight": {}, "parent_reuse": {}})
    point = None
    try:
        public, menu, pins = validate_menu(inputs)
        progress["metadata_provenance"] = pins
        preflight_initial_words(inputs, menu, progress["all_initial_words_preflight"])
        evidence.write_json("INITIAL_WORDS_PREFLIGHT.json", progress["all_initial_words_preflight"])
        prior_summary = admit_result(prior, inputs, menu, progress["parent_reuse"])
        progress["parent_reuse"]["complete"] = False
        progress["parent_reuse"]["summary_admission_complete"] = True
        anchors = [r for r in menu["cases"] if r["arm"] == "joint" and r["radius_power"] == 3]
        if len(anchors) != 8:
            raise ValueError("exactly eight fixed old joint/r3 anchors")
        new_menu = {"schema": SCHEMA + ".menu", "seeds": list(SEEDS),
                    "context_order": list(CONTEXTS), "anchors": anchors,
                    "all_original_proposals": menu["proposals"],
                    "all_original_cases": menu["cases"], "original_identity": pins,
                    "original_failure_retained": menu["original_failure_retained"],
                    "declared_counts": {"initial_admissions": 2, "initial_nn": 8,
                                        "saved_forward": 8, "root_enclosures": 40,
                                        "prior_cases_read": 64, "context_gains": 64,
                                        "split_gains": 32},
                    "anchor_selection": "same-seed old joint/radius_power=3, same context",
                    "outcome_based_selection": False, "adopt": False,
                    "public_eval_already_observed": True, "physical_costs_calibrated": False,
                    "gap_width_policy": "retain unresolved; no solve, center change or refinement"}
        evidence.write_json("MENU.json", new_menu)
        for seed in SEEDS:
            work = blocks.open(seed)
            point = None
            evidence.trace({"event": "seed_open", "seed": seed, "work": work.report()})
            previous = read_seed(prior, inputs, menu, seed, prior_summary, work,
                                 progress["parent_reuse"], progress)
            records = [(inputs.read("output/" + p["record_file"]),
                        inputs.read("output/" + p["parameter_file"]))
                       for p in menu["proposals"] if p["seed"] == seed]
            context_words = [words(c["public_observation"], work, size=3) for c in public["contexts"]]
            admission = {}
            progress["current"] = {"stage": "initial_admission", "seed": seed,
                                   "admission": admission}
            counts["initial_admission_attempts"] += 1
            point = admit_initial(records, seed, context_words, work, admission)
            counts["initial_admission_returns"] += 1
            evidence.write_json("initial/seed_" + str(seed) + ".json", admission)
            initial_summaries = {}
            seed_anchors = [r for r in anchors if r["seed"] == seed]
            for row, context, observed in zip(seed_anchors, public["contexts"], context_words):
                nn, control = {}, {}
                identifier = "s" + str(seed) + "-initial-" + context["id"]
                progress["current"] = {"stage": "saved_anchor_inputs", "id": identifier,
                                       "anchor": row, "nn": nn, "control": control}
                case_bytes = inputs.read("output/" + row["result_file"])
                solution_bytes = inputs.read("output/" + row["solve_file"])
                evidence.trace({"event": "initial_case_attempt", "id": identifier,
                                "anchor": row["id"], "work_calls": work.total})
                progress["current"]["stage"] = "interval_initial_nn"
                counts["interval_nn_attempts"] += 1
                encoding = encode_initial(point, observed, nn)
                counts["interval_nn_returns"] += 1
                progress["current"]["stage"] = "initial_saved_forward"
                counts["saved_forward_attempts"] += 1
                enclose_initial_saved(solution_bytes, case_bytes, context, encoding, control)
                counts["saved_forward_returns"] += 1
                counts["completed_root_enclosures"] += control["new_root_enclosures"]
                if not nn["complete"] or not control["complete"] or not encoding.consumption()["complete"]:
                    raise ValueError("complete same-initial NN/control consumption required")
                record = {"schema": SCHEMA + ".initial-case", "id": identifier,
                          "seed": seed, "context_id": context["id"], "split": context["split"],
                          "anchor": row, "complete": True, "first_error": None,
                          "nn": nn, "control": control,
                          "input_pins": {"case": pin(case_bytes), "solve": pin(solution_bytes)}}
                saved = evidence.write_json("cases/" + identifier + ".json", record)
                initial_summaries[context["id"]] = {
                    "case_id": identifier, "record": saved, "anchor": row["id"],
                    "parameter_binding": point.binding,
                    "feasible_value_interval": control["forward"]["value"],
                    "optimal_value_interval": control["optimal_value_interval"],
                    "full_support_gap": control["forward"]["full_support_gap"]}
                progress["completed_initial_cases"].append({"id": identifier, "record": saved})
            report = point.report()
            if len(report["contexts"]) != 4 or any(r["control_complete"] is not True
                                                  for r in report["contexts"]):
                raise ValueError("four complete initial contexts before comparisons")
            evidence.write_json("points/seed_" + str(seed) + ".json", report)
            comparisons = seed_gains(seed, previous, initial_summaries, work)
            evidence.write_json("comparisons/seed_" + str(seed) + ".json", comparisons)
            counts["context_comparisons"] += len(comparisons["contexts"])
            counts["split_comparisons"] += len(comparisons["splits"])
            progress["comparisons"].append(comparisons)
            evidence.write_json("blocks/seed_" + str(seed) + ".json",
                                {"seed": seed, "scientific_block_complete": True,
                                 "work": work.report(), "wall_observation": time.monotonic()})
            blocks.finish(seed)
            progress["completed_seeds"].append(seed)
            progress["current"] = None
        expected = (2, 2, 8, 8, 8, 8, 40, 64, 64, 32)
        keys = ("initial_admission_attempts", "initial_admission_returns", "interval_nn_attempts",
                "interval_nn_returns", "saved_forward_attempts", "saved_forward_returns",
                "completed_root_enclosures", "prior_cases_read", "context_comparisons",
                "split_comparisons")
        if tuple(counts[k] for k in keys) != expected:
            raise ValueError("complete fixed R353 menu counts")
        rows = [row for block in progress["comparisons"] for row in block["contexts"]]
        splits = [row for block in progress["comparisons"] for row in block["splits"]]
        progress["aggregate"] = {
            "context_classifications": dict(Counter(r["classification"] for r in rows)),
            "split_classifications": dict(Counter(r["classification"] for r in splits)),
            "all_negative_zero_unresolved_retained": True, "adopt": False,
            "public_eval_already_observed": True, "physical_costs_calibrated": False}
        progress["parent_reuse"]["complete"] = True
        evidence.write_json("PARENT_REUSE.json", progress["parent_reuse"])
        evidence.write_json("COMPARISONS.json", {"contexts": rows, "splits": splits,
                                                "aggregate": progress["aggregate"]})
        progress["scientific_menu_complete"] = True
        return {"scientific_menu_complete": True}
    except BaseException as error:
        blocks.fail(error, "fixed_initial_menu")
        evidence.record_error(error, "fixed_initial_menu")
        if point is not None:
            try:
                progress["failed_or_completed_point_prefix"] = point.report()
            except BaseException as cleanup:
                evidence.record_error(cleanup, "point-prefix-capture")
        try:
            evidence.write_json("FAILED_PREFIX.json", progress)
        except BaseException as cleanup:
            evidence.record_error(cleanup, "failed-prefix-publication")
        raise
