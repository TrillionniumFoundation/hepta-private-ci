"""Fixed 16 x 4 saved-point menu; no optimizer, Torch, sampling, or replay."""
from collections import Counter
import time

from protocol import (SEEDS, ARMS, RADIUS_POWERS, CONTEXTS, SCHEMA,
                      decode, pin, pair, wire, classify)
from radial_input import build_radial
from radial_network import encode_radial
from radial_saved import enclose_radial_saved


def validate_menu(inputs):
    public_bytes = inputs.read("PUBLIC_INPUT.original.json")
    menu_bytes = inputs.read("MENU.json")
    proposal_index_bytes = inputs.read("output/PROPOSAL_INDEX.json")
    public, menu, index = map(decode, (public_bytes, menu_bytes, proposal_index_bytes))
    contexts = public["contexts"]
    if ([c["id"] for c in contexts] != list(CONTEXTS)
            or [c["split"] for c in contexts] != ["train", "train", "eval", "eval"]
            or menu["seeds"] != list(SEEDS) or menu["arms"] != list(ARMS)
            or menu["radius_powers"] != list(RADIUS_POWERS)
            or menu["context_order"] != list(CONTEXTS)):
        raise ValueError("complete original context/seed/arm/radius order")
    expected_proposals = [(seed, arm, power) for seed in SEEDS for arm in ARMS
                          for power in RADIUS_POWERS]
    proposals, cases = menu["proposals"], menu["cases"]
    if len(proposals) != 16 or len(cases) != 64 or len(index["proposals"]) != 16:
        raise ValueError("fixed 16-proposal / 64-context input")
    indexed = {row["id"]: row for row in index["proposals"]}
    if len(indexed) != 16:
        raise ValueError("unique original proposal index")
    expected_names = {"PUBLIC_INPUT.original.json", "MENU.json", "output/PROPOSAL_INDEX.json",
                      "INPUT_ARCHIVE_INDEX.json"}
    for number, (proposal, identity) in enumerate(zip(proposals, expected_proposals)):
        seed, arm, power = identity
        identifier = "s" + str(seed) + "-" + arm + "-r" + str(power)
        if (proposal["index"] != number or proposal["id"] != identifier
                or (proposal["seed"], proposal["arm"], proposal["radius_power"]) != identity
                or proposal["record_file"] != "candidates/" + identifier + ".json"
                or proposal["parameter_file"] != "candidates/" + identifier + ".f64le"):
            raise ValueError("original proposal identity/order/path")
        for field, path in (("record", proposal["record_file"]),
                            ("parameters", proposal["parameter_file"])):
            name = "output/" + path
            entry = indexed[identifier][field]
            if (entry["relative"] != path or inputs.expected[name] !=
                    {"bytes": entry["bytes"], "sha256": entry["sha256"]}):
                raise ValueError("proposal-index original member pin")
            expected_names.add(name)
        for context_index, context in enumerate(contexts):
            case_index = 4 * number + context_index
            row = cases[case_index]
            case_id = identifier + "-" + context["id"]
            if (row["index"] != case_index or row["id"] != case_id
                    or row["proposal_id"] != identifier or row["context_index"] != context_index
                    or row["context_id"] != context["id"] or row["split"] != context["split"]
                    or (row["seed"], row["arm"], row["radius_power"]) != identity
                    or row["result_file"] != "cases/" + case_id + ".json"
                    or row["solve_file"] != "solves/" + case_id + ".json"):
                raise ValueError("original full context identity/order/path")
            expected_names.update({"output/" + row["result_file"], "output/" + row["solve_file"]})
    if set(inputs.expected) != expected_names:
        raise ValueError("menu must account for all 164 admitted members")
    return public, menu, {"public": pin(public_bytes), "menu": pin(menu_bytes),
                          "proposal_index": pin(proposal_index_bytes)}


def comparison(seed, power, context_id, joint, omitted, work):
    if joint["comparison_binding"] != omitted["comparison_binding"]:
        raise ValueError("same initial eighty-vector / exact common nominal real radius")
    jl, ju = pair(joint["optimal_value_interval"])
    ol, ou = pair(omitted["optimal_value_interval"])
    low, high = jl - ou, ju - ol
    work.hit("owner_context_comparison", low, high)
    qjl, qju = pair(joint["feasible_value_interval"])
    qol, qou = pair(omitted["feasible_value_interval"])
    work.hit("owner_feasible_comparison", qjl - qou, qju - qol)
    return {"seed": seed, "radius_power": power, "context_id": context_id,
            "comparison_binding": joint["comparison_binding"],
            "joint": joint, "omitted_denominator": omitted,
            "optimal_value_difference": wire(low, high), "classification": classify(low, high),
            "saved_feasible_q_value_difference": wire(qjl - qou, qju - qol),
            "same_real_radius": True, "deployed_binary64_comparison": False}


def seed_comparisons(seed, summaries, work):
    context_rows, split_rows = [], []
    for power in RADIUS_POWERS:
        group = []
        for context in CONTEXTS:
            row = comparison(seed, power, context, summaries[(seed, "joint", power, context)],
                             summaries[(seed, "omitted_denominator", power, context)], work)
            context_rows.append(row)
            group.append(row)
        for split, subset in (("train", group[:2]), ("eval", group[2:])):
            pairs = [pair(row["optimal_value_difference"]) for row in subset]
            low, high = sum(row[0] for row in pairs), sum(row[1] for row in pairs)
            work.hit("owner_split_comparison", low, high)
            split_rows.append({"seed": seed, "radius_power": power, "split": split,
                               "context_ids": [row["context_id"] for row in subset],
                               "equal_weight_mean_difference": wire(low, high, 161),
                               "classification": classify(low, high),
                               "all_radii_retained": True, "adoption_performed": False})
    return {"seed": seed, "contexts": context_rows, "splits": split_rows}


def run(inputs, evidence, blocks, progress):
    counts = {"radial_attempts": 0, "radial_returns": 0, "interval_nn_attempts": 0,
              "interval_nn_returns": 0, "saved_forward_attempts": 0,
              "saved_forward_returns": 0, "completed_root_enclosures": 0,
              "context_comparisons": 0, "split_comparisons": 0,
              "new_control_solves": 0, "new_root_searches": 0,
              "torch_forward_backward": 0, "sampling_training": 0}
    progress.update({"actual_calls": counts, "completed_proposals": [], "completed_cases": [],
                     "completed_seeds": [], "current": None, "comparisons": [],
                     "scientific_menu_complete": False, "metadata_provenance": {}})
    summaries = {}
    public, menu, pins = validate_menu(inputs)
    progress["metadata_provenance"] = pins
    new_menu = {"schema": SCHEMA + ".menu", "seeds": list(SEEDS), "arms": list(ARMS),
                "radius_powers": list(RADIUS_POWERS), "context_order": list(CONTEXTS),
                "proposals": menu["proposals"], "cases": menu["cases"],
                "original_identity": pins, "original_failure_retained": menu["original_failure_retained"],
                "declared_counts": {"radial": 16, "interval_nn": 64, "saved_forward": 64,
                                    "root_enclosures": 320, "context_comparisons": 32,
                                    "split_comparisons": 16},
                "new_initial_baseline_enclosures": 0, "outcome_based_selection": False,
                "old_initial_gains_are_not_new_real_nn_bounds": True,
                "old_optimizer_calls_are_not_replayed": True}
    evidence.write_json("MENU.json", new_menu)
    try:
        for seed in SEEDS:
            work = blocks.open(seed)
            evidence.trace({"event": "seed_open", "seed": seed, "work": work.report()})
            for proposal in (p for p in menu["proposals"] if p["seed"] == seed):
                identity = proposal["id"]
                construction = {}
                progress["current"] = {"stage": "radial", "proposal_id": identity,
                                       "construction": construction, "nn": None, "control": None}
                raw = inputs.read("output/" + proposal["record_file"])
                parameters = inputs.read("output/" + proposal["parameter_file"])
                counts["radial_attempts"] += 1
                ray = build_radial(raw, work, construction, max_contexts=4)
                counts["radial_returns"] += 1
                if ray.source_pin() != pin(raw) or ray.candidate_parameter_pin() != pin(parameters):
                    raise ValueError("complete old proposal/endpoint byte binding")
                evidence.write_json("radial/" + identity + ".json", construction)
                cases = menu["cases"][4 * proposal["index"]:4 * proposal["index"] + 4]
                for row, context in zip(cases, public["contexts"]):
                    nn, control = {}, {}
                    progress["current"] = {"stage": "saved_inputs", "case": row,
                                           "construction": construction, "nn": nn, "control": control}
                    case_bytes = inputs.read("output/" + row["result_file"])
                    solution_bytes = inputs.read("output/" + row["solve_file"])
                    original_case = decode(case_bytes)
                    evidence.trace({"event": "case_attempt", "id": row["id"],
                                    "work_calls": work.total})
                    progress["current"]["stage"] = "interval_nn"
                    counts["interval_nn_attempts"] += 1
                    encoding = encode_radial(ray, original_case["input_observation_words"], nn)
                    counts["interval_nn_returns"] += 1
                    progress["current"]["stage"] = "saved_forward"
                    counts["saved_forward_attempts"] += 1
                    enclose_radial_saved(solution_bytes, case_bytes, context, encoding, control)
                    counts["saved_forward_returns"] += 1
                    counts["completed_root_enclosures"] += control["new_root_enclosures"]
                    if not nn["complete"] or not control["complete"] or not encoding.consumption()["complete"]:
                        raise ValueError("full same-ray NN / saved-control completion")
                    record = {"schema": SCHEMA + ".case", "case": row, "complete": True,
                              "first_error": None, "nn": nn, "control": control,
                              "input_pins": {"case": pin(case_bytes), "solve": pin(solution_bytes)}}
                    saved = evidence.write_json("cases/" + row["id"] + ".json", record)
                    summary = {"case_id": row["id"], "record": saved,
                               "parameter_binding": ray.binding,
                               "comparison_binding": ray.comparison_binding,
                               "feasible_value_interval": control["forward"]["value"],
                               "optimal_value_interval": control["optimal_value_interval"],
                               "full_support_gap": control["forward"]["full_support_gap"]}
                    key = (seed, proposal["arm"], proposal["radius_power"], context["id"])
                    summaries[key] = summary
                    progress["completed_cases"].append({"id": row["id"], "record": saved})
                report = ray.report()
                evidence.write_json("rays/" + identity + ".json", report)
                progress["completed_proposals"].append(identity)
                progress["current"] = None
            comparisons = seed_comparisons(seed, summaries, work)
            evidence.write_json("comparisons/seed_" + str(seed) + ".json", comparisons)
            counts["context_comparisons"] += len(comparisons["contexts"])
            counts["split_comparisons"] += len(comparisons["splits"])
            progress["comparisons"].append(comparisons)
            evidence.write_json("blocks/seed_" + str(seed) + ".json",
                                {"seed": seed, "scientific_block_complete": True,
                                 "work": work.report(), "wall_observation": time.monotonic()})
            blocks.finish(seed)
            progress["completed_seeds"].append(seed)
        expected = (16, 16, 64, 64, 64, 64, 320, 32, 16)
        keys = ("radial_attempts", "radial_returns", "interval_nn_attempts", "interval_nn_returns",
                "saved_forward_attempts", "saved_forward_returns", "completed_root_enclosures",
                "context_comparisons", "split_comparisons")
        if tuple(counts[k] for k in keys) != expected:
            raise ValueError("complete fixed-menu counts")
        rows = [row for block in progress["comparisons"] for row in block["contexts"]]
        splits = [row for block in progress["comparisons"] for row in block["splits"]]
        progress["aggregate"] = {
            "context_classifications": dict(Counter(r["classification"] for r in rows)),
            "split_classifications": dict(Counter(r["classification"] for r in splits)),
            "negative_and_unresolved_retained": True, "adoption_performed": False}
        evidence.write_json("COMPARISONS.json", {"contexts": rows, "splits": splits,
                                                "aggregate": progress["aggregate"]})
        progress["scientific_menu_complete"] = True
        return {"scientific_menu_complete": True}
    except BaseException as error:
        blocks.fail(error, "fixed_menu")
        evidence.record_error(error, "fixed_menu")
        try:
            evidence.write_json("FAILED_PREFIX.json", progress)
        except BaseException as cleanup:
            evidence.record_error(cleanup, "failed-prefix-publication")
        raise
