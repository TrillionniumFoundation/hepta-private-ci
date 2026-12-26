"""Fixed saved-value graphs for the qualified exact raw-mass primitive.

Source preparation only. Calling build_fixed_graphs is new finite potential
construction and must be counted/admitted separately from source/metadata reads.
No original law normalisation, value recurrence, Actor or parameter selection.
"""
import hashlib
import struct
from rawmass_layout import HEADER_BYTES, MAX_N, MAX_EDGES, MAX_DEGREE, MODE_LOWER, MODE_UPPER, input_bytes, output_bytes
from rawmass_codec import encode
from saved_potential_math import (compile_bounds, stored_json_f64_word, f64_grid_integer,
                                  verify_terminal_saved_value, strict_negative_root_bound, count)
from saved_potential_binding import ARMS, LAWS, SELECTED, MODEL_SHA, CORE_SHA, KERNEL_SHA, QUALIFIED_PROTOCOL, canonical

TERMINAL = (0, 4, 5)
RAW_LAW_KEYS = {"posterior", "terminal_rewards", "edges", "probability_sum_error_max"}
MODES = (("lower", MODE_LOWER), ("upper", MODE_UPPER))

def need(ok, message):
    if not ok:
        raise ValueError(message)

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def digest_record(role, value):
    return hashlib.sha256(("hepta.saved-value-rawmass24.v1/" + role + "\0").encode() + canonical(value)).digest()

def checked_hex(text):
    need(type(text) is str and len(text) == 64 and all(c in "0123456789abcdef" for c in text),
         "canonical complete SHA256")
    return text

def _world_structure(world, n):
    need(type(world) is dict and type(world["states"]) is list and type(world["masks"]) is list
         and len(world["states"]) == len(world["masks"]) == n and 0 < n <= MAX_N,
         "original complete bounded state axis")
    ticks = []
    mask_words = []
    for state, mask in zip(world["states"], world["masks"]):
        need(type(state) is dict and type(state["tick"]) is int and 0 <= state["tick"] <= 6,
             "original fixed tick")
        need(type(mask) is list and len(mask) == 6 and all(type(v) is bool for v in mask) and any(mask),
             "original complete legal mask")
        ticks.append(state["tick"])
        mask_words.append(sum((1 << a) for a, legal in enumerate(mask) if legal))
    return ticks, mask_words

def _selected_original_rows(raw, ticks, mask_words, actions, rationals, cost):
    """Consume each selected source row once for the two potential modes.

    All original law bytes are bound by the caller. Only the fixed policy's
    selected row is serialized. Posterior/unused rewards and other actions are
    not recomputed and do not supply a replacement law.
    """
    n = len(ticks)
    need(type(raw) is dict and set(raw) == RAW_LAW_KEYS and len(actions) == len(rationals) == n,
         "original four-key raw law and selected policy/value axes")
    need(all(type(raw[k]) is list and len(raw[k]) == n
             for k in ("posterior", "terminal_rewards", "edges")),
         "complete original raw law extent")
    nodes = []
    edges = []
    terminal_count = 0
    continuation_count = 0
    max_degree = 0
    for i, a in enumerate(actions):
        need(type(a) is int and 0 <= a < 6 and ((mask_words[i] >> a) & 1) == 1,
             "fixed saved legal action")
        need(type(raw["terminal_rewards"][i]) is list and len(raw["terminal_rewards"][i]) == 6
             and type(raw["edges"][i]) is list and len(raw["edges"][i]) == 3,
             "original reward/action axes")
        start = len(edges)
        if a in TERMINAL:
            reward = stored_json_f64_word(raw["terminal_rewards"][i][a], cost)
            verify_terminal_saved_value(rationals[i], reward, cost)
            degree = 0
            terminal_count += 1
        else:
            reward = 0
            row = raw["edges"][i][a - 1]
            need(type(row) is list and 0 < len(row) <= MAX_DEGREE,
                 "complete original selected continuation row")
            positive = False
            for item in row:
                need(type(item) is list and len(item) == 3, "original mass/child/fee tuple")
                mass_raw, child, fee_raw = item
                need(type(child) is int and i < child < n and ticks[child] == ticks[i] + 1,
                     "original strict forward clock DAG")
                # This is the height premise, not a reconstruction of the graph.
                need(6 - ticks[i] >= (6 - ticks[child]) + 1, "common height decreases across every selected edge")
                mass = stored_json_f64_word(mass_raw, cost)
                fee = stored_json_f64_word(fee_raw, cost)
                mass_integer = f64_grid_integer(mass)
                fee_integer = f64_grid_integer(fee)
                need(mass_integer >= 0 and fee_integer >= 0, "original nonnegative raw mass and fee")
                positive |= mass_integer > 0
                edges.append((mass, fee, child))
                count(cost, "selected_original_edges_bound_once")
            need(positive, "strictly positive selected raw mass total without division")
            degree = len(row)
            continuation_count += 1
        max_degree = max(max_degree, degree)
        # Potential is added later. Unused reward in a continuation is exactly +0.
        nodes.append((reward, a, mask_words[i], ticks[i], start, degree, 0))
        count(cost, "selected_original_rows_bound_once")
    need(len(edges) <= MAX_EDGES, "qualified native edge extent")
    return nodes, edges, {"terminal_rows": terminal_count, "continuation_rows": continuation_count,
                           "max_degree": max_degree, "edges": len(edges)}

def _commitments(admitted, record, arm, law, mode_name, potential_words,
                 protocol_sha256, run_contract_sha256, numeric_profile_sha256):
    pins = admitted["original_payload_pins"]
    cid = record["case_id"]
    action_pin = pins[record["actions"][arm]]
    value_pin = pins[record["values"][arm + "/" + law]]
    world_pin = pins[record["world_member"]]
    records = [
        ("source", {"case_id": cid, "ordinal": record["ordinal"], "world": world_pin,
                    "source_core_sha256": CORE_SHA, "subset_sha256": admitted["bundle_sha256"],
                    "subset_metadata_sha256": admitted["metadata_sha256"]}),
        ("policy", {"arm": arm, "model_sha256": MODEL_SHA[arm], "saved_actions": action_pin}),
        ("law", {"case_id": cid, "law": law, "common_not_candidate_own": True,
                 "original_world_sha256": world_pin["sha256"], "source_core_sha256": CORE_SHA}),
        ("saved_values", {"saved_values": value_pin,
                          "original_result": pins["provenance/original/work/scientific/RESULT.json"],
                          "prior_exact_residual_result": pins["provenance/CAUSAL_RESULT.json"]}),
        ("potential", {"mode": mode_name, "grid_k": 45, "height": "6 - original tick",
                       "bytes": len(potential_words), "sha256": sha(potential_words),
                       "exact_no_rounding_required": True}),
        ("native_implementation", {"elf_sha256": KERNEL_SHA,
                                   "original_functional_protocol_sha256": QUALIFIED_PROTOCOL}),
        ("new_protocol", {"protocol_sha256": protocol_sha256,
                          "run_contract_sha256": run_contract_sha256}),
        ("profile", {"numeric_profile_sha256": numeric_profile_sha256,
                     "scope": "source-bound common-law fixed saved policy potential checks only"}),
    ]
    return [digest_record(role, value) for role, value in records], [
        {"role": role, "payload": value, "sha256": digest_record(role, value).hex()} for role, value in records]

def build_fixed_graphs(admitted, protocol_sha256, run_contract_sha256, numeric_profile_sha256, cost):
    """Exactly 12 saved-V vectors (6484 rationals) and 24 lower/upper graphs.

    Returns all literal wires and original fixed root endpoints. The root
    inequality is deliberately deferred until actual full graph gates exist.
    """
    for digest in (protocol_sha256, run_contract_sha256, numeric_profile_sha256):
        checked_hex(digest)
    expected_graphs = admitted["metadata"]["graphs"]
    need(len(expected_graphs) == 24 and len(admitted["selected_records"]) == 3, "fixed 24-graph contract")
    graph_results = []
    potential_results = []
    roots = {}
    total_rows = total_edges = wire_bytes = one_output_set = 0
    for record, (ordinal, cid, n) in zip(admitted["selected_records"], SELECTED):
        need(record["case_id"] == cid and record["ordinal"] == ordinal and record["states"] == n,
             "immutable subset order")
        world = admitted["worlds"][cid]
        ticks, mask_words = _world_structure(world, n)
        for law in LAWS:
            for arm in ARMS:
                values = admitted["values"][cid][arm + "/" + law]
                bounds = compile_bounds(values, ticks, cost)
                base_nodes, edges, shape = _selected_original_rows(
                    world["raw_laws"][law], ticks, mask_words, admitted["actions"][cid][arm],
                    bounds["rationals"], cost)
                root = record["root"]
                need(type(root) is int and 0 <= root < n, "original root index")
                roots[(cid, law, arm)] = {
                    "lower_grid": bounds["lower_grid"][root], "upper_grid": bounds["upper_grid"][root],
                    "root": root, "model_sha256": MODEL_SHA[arm], "graph_ordinals": []}
                for mode_name, mode in MODES:
                    ordinal_graph = len(graph_results)
                    actual_shape = {"case_id": cid, "case_ordinal": ordinal, "law": law, "arm": arm,
                                    "mode": mode_name, "states": n, **shape,
                                    "wire_bytes": input_bytes(n, len(edges)), "trusted_header_bytes": HEADER_BYTES,
                                    "expected_output_bytes": output_bytes(n), "actual_output_bytes": output_bytes(n)}
                    need(actual_shape == expected_graphs[ordinal_graph], "complete independently frozen graph shape/order")
                    words = bounds[mode_name + "_words"]
                    need(len(words) == n * 8, "complete literal potential vector")
                    # Uses the retained codec. No float multiplication or value recurrence occurs.
                    nodes = [(int.from_bytes(words[8*i:8*i+8], "little"),) + base_nodes[i] for i in range(n)]
                    commitments, commitment_records = _commitments(
                        admitted, record, arm, law, mode_name, words,
                        protocol_sha256, run_contract_sha256, numeric_profile_sha256)
                    wire = encode(nodes, edges, mode, commitments)
                    need(len(wire) == actual_shape["wire_bytes"] and len(wire) <= 1 << 20
                         and actual_shape["actual_output_bytes"] <= 1 << 20, "qualified individual buffer extent")
                    stem = "%02d_%s_%s_%s_%s" % (ordinal_graph, cid, law, arm, mode_name)
                    graph_results.append({
                        "ordinal": ordinal_graph, "stem": stem, "shape": actual_shape,
                        "wire": wire, "trusted_header": wire[:HEADER_BYTES], "output_bytes": output_bytes(n),
                        "binding": {"commitments": commitment_records,
                                    "wire_sha256": sha(wire), "trusted_header_sha256": sha(wire[:HEADER_BYTES]),
                                    "potential_sha256": sha(words),
                                    "source_qualification_is_host_responsibility": True,
                                    "native_source_whole_DAG_NDU_production_flags_expected_zero": True}})
                    potential_results.append({"stem": stem, "raw": words, "sha256": sha(words)})
                    roots[(cid, law, arm)]["graph_ordinals"].append(ordinal_graph)
                    total_rows += n
                    total_edges += len(edges)
                    wire_bytes += len(wire)
                    one_output_set += output_bytes(n)
                    count(cost, "literal_graphs_encoded")
    need(len(graph_results) == len(potential_results) == 24, "all and only fixed graphs constructed")
    need((total_rows, total_edges, wire_bytes, one_output_set) == (12968, 6676, 999392, 7527168),
         "same complete evidence extent as source-only metadata admission")
    need(cost.get("saved_rational_parses") == cost.get("fixed_floor_ceil_pairs") == 6484
         and cost.get("exact_potential_words") == 12968
         and cost.get("selected_original_rows_bound_once") == 6484
         and cost.get("selected_original_edges_bound_once") == 3338,
         "one source/potential construction per fixed saved value and edge")
    pairs = []
    for _, cid, _ in SELECTED:
        for law in LAWS:
            r3 = roots[(cid, law, "reference_r3")]
            r1 = roots[(cid, law, "native_final")]
            pairs.append({"case_id": cid, "law": law, "root": r3["root"],
                          "r3_lower_grid": r3["lower_grid"], "r1_upper_grid": r1["upper_grid"],
                          "required_graph_ordinals": r3["graph_ordinals"] + r1["graph_ordinals"]})
    return {"graphs": graph_results, "potentials": potential_results, "root_pairs": pairs,
            "graph_count": 24, "native_rows_if_all_called": total_rows, "native_edges_if_all_called": total_edges,
            "input_plus_expected_and_actual_bytes": wire_bytes + 24*HEADER_BYTES + 2*one_output_set,
            "potential_vector_bytes": total_rows*8,
            "evaluation_law_claimed_candidate_own": False,
            "all_previous_46686_and_177_outcomes_unchanged": True}

def finalize_fixed_root_bounds(root_pairs, actual_graph_results, cost):
    """At most six comparisons; no new eta or candidate if an interval fails.

    The caller must supply its actual source/native/reference/readonly/canary
    outcomes. Header commitments alone cannot make any of these booleans true.
    """
    need(len(root_pairs) == 6, "six fixed root/law pairs")
    need(len(actual_graph_results) == 24, "all 24 actual graph outcomes before interpretation")
    for i, result in enumerate(actual_graph_results):
        need(result["ordinal"] == i, "actual graph result order")
    required = ("source_binding_passed", "native_return_zero", "all_rows_passed",
                "complete_output_reference_equal", "readonly_and_canaries_passed",
                "host_environment_restored")
    report = []
    for pair in root_pairs:
        allowed = all(all(actual_graph_results[i].get(k) is True for k in required)
                      for i in pair["required_graph_ordinals"])
        if allowed:
            bound = strict_negative_root_bound(pair["r3_lower_grid"], pair["r1_upper_grid"], cost)
            bound["root_comparison_evaluated"] = True
        else:
            bound = {"strict_loss_enclosure": False, "root_comparison_evaluated": False,
                     "reason": "one or more required complete source/native/reference gates did not pass"}
        report.append({"case_id": pair["case_id"], "law": pair["law"], "root": pair["root"],
                       "required_graph_ordinals": pair["required_graph_ordinals"],
                       "common_law_not_candidate_own": True, **bound,
                       "new_model_quality_or_deployment_admission": False})
    return report

