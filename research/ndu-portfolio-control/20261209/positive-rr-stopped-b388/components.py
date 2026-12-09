"""Finite exact components for the new dynamic STOP/positive-RR profile."""

from fractions import Fraction as F
from itertools import product
import hashlib
import json
from pathlib import Path

from finite_worlds import (Model, ZERO, add, dual, enumerate_worlds, four_root_risk,
                          original_terminal_distribution, replace_terminal_values, scale)
from stopped_rr import (Edge, Profile, Transition, capped_mean, draw_potential_geometry,
                        factor_bindings, first_path, grow_actual_tree, inventory, require,
                        terminal_weights, tree_value, validate_potential_geometry)


POINTS = ((F(1, 3), F(1, 4), F(3, 4)), (F(2, 3), F(2, 5), F(1, 5)),
          (F(1, 2), F(1, 2), F(1, 2)))
TARGET = Model.target


def stringify(value):
    if isinstance(value, F):
        return str(value)
    if isinstance(value, dict):
        return {key: stringify(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [stringify(item) for item in value]
    return value


def independent_four_risk(mass_law):
    expected = dual(0)
    for entries in product(mass_law.items(), repeat=4):
        probability, measures = dual(1), []
        for mass, probability_mass in entries:
            probability *= probability_mass
            measures.append((mass, 1-mass))
        risk = four_root_risk(measures, TARGET)
        require(F(-1, 4) <= risk <= 2, "The true full-QQ native U4 range failed")
        expected += probability*risk
    return expected


def profile_components(point):
    model, expected = Model(point), dual(0)
    profile = model.profile
    worlds = enumerate_worlds(model)
    gradients = {name: ZERO for name in ("raw", "whole_child_baseline", "omit_STOP",
                                         "duplicate_prefix", "retain_child_topology_baseline")}
    measures, flat_measures, fixed_paths = {}, {}, {}
    expected_outputs = expected_core = expected_actor = expected_path_service = F()
    topology, baseline_exclusions = {}, 0
    for world in worlds:
        nodes, observations, counts = inventory(world.tree, profile)
        leaves = {address: model.terminal_inverse[row["terminal_label"]] for address, row in observations.items()}
        value = tree_value(world.tree, profile, leaves)
        expected += world.probability*value
        require(profile.envelopes()["active_sample_lower"][0] <= value <= profile.active_upper,
                "An actual RR root exceeded its stopped sample envelope")
        total_score = ZERO
        for event in world.events:
            total_score = add(total_score, event.score)
            entire = tree_value(world.tree, profile, leaves,
                                replacement=(event.address, profile.child_anchor(len(event.address))))
            retained = tree_value(world.tree, profile,
                                  replace_terminal_values(world.tree, event.address, F(3, 4), leaves))
            descendants = sum(address[:len(event.address)] == event.address for address in leaves)
            coefficients = {"raw": value, "whole_child_baseline": value-entire,
                            "omit_STOP": value*int(event.action != "stop"),
                            "duplicate_prefix": value*descendants,
                            "retain_child_topology_baseline": value-retained}
            for name, coefficient in coefficients.items():
                gradients[name] = add(gradients[name], scale(event.score, world.probability.value*coefficient))
            # Replacing the whole child reads none of its terminal payoff data.
            poisoned = dict(leaves)
            for address in leaves:
                if address[:len(event.address)] == event.address:
                    poisoned[address] = object()
            require(tree_value(world.tree, profile, poisoned,
                               replacement=(event.address, profile.child_anchor(len(event.address)))) == entire,
                    "A nominal outside-child baseline accessed its own outcome")
            baseline_exclusions += 1
        require(scale(total_score, world.probability.value) == world.probability.derivative,
                "Unique realized actor factors failed to differentiate complete world probability")
        expected_factors = factor_bindings(world.tree, profile, include_core=False, terminal_families=())
        require(len(expected_factors) == len(world.events) == counts["stochastic_actor_factors"],
                "STOP or a shared actor factor was omitted/duplicated")
        weights = terminal_weights(world.tree)
        mass0 = sum(weight for address, weight in weights.items() if observations[address]["terminal_label"] == 0)
        flat0 = F(sum(row["terminal_label"] == 0 for row in observations.values()), len(observations))
        leaf, path = first_path(world.tree)
        fixed0 = F(leaf.observation["terminal_label"] == 0)
        require(path and all(address == (0,)*len(address) for address in path), "The first path used an adaptive leaf selection")
        for population, mass in ((measures, mass0), (flat_measures, flat0), (fixed_paths, fixed0)):
            population[mass] = population.get(mass, dual(0))+world.probability
        expected_outputs += world.probability.value*counts["terminal_outputs"]
        expected_core += world.probability.value*counts["core_calls"]
        expected_actor += world.probability.value*counts["stochastic_actor_factors"]
        expected_path_service += world.probability.value*sum(weights[a]*row["abstract_service"] for a, row in observations.items())
        require(all(row["abstract_service"] <= 3 for row in observations.values()), "An original output exceeded its abstract budget")
        key = (counts["terminal_outputs"], counts["stochastic_actor_factors"], counts["core_calls"])
        topology[key] = topology.get(key, F())+world.probability.value
    population, law, service = model.population()
    closed_form = model.population(capped=True)[0]
    require(len(worlds) == 1806 and sum(world.probability.value for world in worlds) == 1,
            "A complete finite world was lost")
    require(expected == closed_form, "RR enumeration disagrees with the recursive capped conditional-mean identity")
    require(gradients["raw"] == gradients["whole_child_baseline"] == expected.derivative,
            "Whole-tree unique actor score or the legal baseline changed its exact first derivative")
    for name in ("omit_STOP", "duplicate_prefix", "retain_child_topology_baseline"):
        require(gradients[name] != expected.derivative, "A known incorrect actor-score construction escaped")
    require(all(value != 0 for value in expected.derivative), "A distinct live-state actor row was unused")
    require(expected.derivative != population.derivative, "Finite-capped and exact-population gradients were conflated")
    B = profile.envelopes()["root_bias_upper"]
    require(0 <= population.value-expected.value <= B, "One-sided dynamic RR truncation bound failed")
    law0 = sum(mass*probability for mass, probability in measures.items())
    first0 = sum(mass*probability for mass, probability in fixed_paths.items())
    flat0 = sum(mass*probability for mass, probability in flat_measures.items())
    require(law0 == first0 == law[0] and flat0 != law[0], "The stopped weighted/fixed-path law or flat-leaf counterexample failed")
    target_risk = 2*(law[0]-TARGET[0])**2
    cluster_risk = independent_four_risk(measures)
    first_risk = independent_four_risk(fixed_paths)
    flat_risk = independent_four_risk(flat_measures)
    require(cluster_risk == first_risk == target_risk and flat_risk != target_risk,
            "Four independent-root full-QQ proper risk or its actor derivative failed")
    costs = profile.cost()
    require(costs["expected_actual_leaf_lower"] <= expected_outputs <= costs["expected_actual_leaf_upper"]
            and expected_core <= costs["expected_actual_core_upper"]
            and expected_actor <= costs["expected_actual_active_action_upper"]
            and expected_path_service == service.value, "Actual tree work and original per-path feasibility were conflated")
    return {"policy_coordinates": point, "complete_worlds": len(worlds), "probability_total": "1",
            "finite_capped_tree_mean": expected.value, "recursive_capped_mean": closed_form.value,
            "population_NDU_inverse": population.value, "finite_capped_gradient": expected.derivative,
            "population_gradient": population.derivative, "gradient_variants": gradients,
            "population_minus_capped_mean": population.value-expected.value, "proved_uniform_bias_upper": B,
            "original_complete_output_law": original_terminal_distribution(model),
            "normalized_root_measure_mean": (law0.value, 1-law0.value),
            "fixed_first_path_mean": (first0.value, 1-first0.value),
            "incorrect_flat_leaf_mean": (flat0.value, 1-flat0.value),
            "population_proper_risk": target_risk.value, "proper_risk_gradient": target_risk.derivative,
            "four_independent_root_measure_risk_mean": cluster_risk.value,
            "four_independent_first_path_risk_mean": first_risk.value,
            "incorrect_flat_leaf_root_risk_mean": flat_risk.value,
            "expected_actual_outputs": expected_outputs, "expected_actual_core": expected_core,
            "expected_actual_actor_draws": expected_actor, "expected_original_path_service": expected_path_service,
            "poisoned_whole_child_baseline_exclusions": baseline_exclusions,
            "topology_mass": [{"outputs": key[0], "actor_draws": key[1], "core_calls": key[2], "probability": value}
                              for key, value in sorted(topology.items())],
            "wrong_score_or_law_variants_detected": 5}


def callback_components():
    profile = Profile()
    calls = []
    def coin(address, trial, probability):
        require(probability == F(1, 17), "A stopped profile reused the old fixed-shared geometric parameter")
        calls.append((address, trial))
        return True, {"mode": "forced_maximum_control_not_a_random_sample"}
    geometry = draw_potential_geometry(profile, coin)
    potential = validate_potential_geometry(geometry, profile)
    require(len(calls) == 124 and potential == {"potential_edges":155, "potential_terminal_positions":125,
                                               "auxiliary_coin_records":124}, "Potential capped geometry cost changed")
    def run(stop_immediately):
        seen = []
        def advance(state, depth, address):
            require(state == list(range(depth)), "A cloned full prefix was lost or future data leaked")
            state.append(depth)
            stopped = stop_immediately or depth == 2
            edge = Edge("stop" if stop_immediately else "advance", True, not stop_immediately,
                        not stop_immediately and depth == 2)
            seen.append(address)
            return Transition(state, edge, stopped)
        def deliver(state, address):
            return {"terminal_label": 0, "actual_state": tuple(state)}, {"address":address, "delivered":True}
        tree, receipts, counts = grow_actual_tree(profile, geometry, [], list, advance, deliver, tuple)
        require(len(receipts) == counts["terminal_outputs"] and len(seen) == counts["active_actions"],
                "Callback evidence counted an unexecuted branch")
        return tree, counts
    full, full_counts = run(False)
    stopped, stopped_counts = run(True)
    require(full_counts == {"active_actions":155, "stochastic_actor_factors":155, "core_calls":155,
                            "terminal_outputs":125, "forced_stop_calls":125}, "The declared hard bound is not attainable")
    require(stopped_counts == {"active_actions":5, "stochastic_actor_factors":5, "core_calls":0,
                               "terminal_outputs":5, "forced_stop_calls":0}, "STOP created fake later actions or deliveries")
    def roots_value(tree):
        return tree_value(tree, profile, {address:F(1) for address in inventory(tree, profile)[1]})
    require(roots_value(stopped) == F(16,17), "Immediate STOP retained future positive income")
    require(roots_value(full) < roots_value(stopped), "Nonlinear RR at a full control ignored descendant continuation")
    broken = dict(geometry)
    broken["address"] = (9,)
    callback_reads = []
    try:
        grow_actual_tree(profile, broken, [], list,
                         lambda *args: callback_reads.append(args), lambda *args: None, tuple)
    except ValueError:
        pass
    else:
        raise ValueError("Corrupt potential geometry was accepted")
    require(not callback_reads, "A malformed auxiliary population was detected only after scientific callbacks")
    wrong_clone_reads = []
    try:
        grow_actual_tree(profile, geometry, [], lambda state:[99],
                         lambda *args:wrong_clone_reads.append(args), lambda *args:None, tuple)
    except ValueError:
        pass
    else:
        raise ValueError("A changed clone was treated as a fresh copy of its parent")
    require(not wrong_clone_reads, "A wrong initial fork state reached its policy callback")
    wrong_stop_deliveries = []
    try:
        grow_actual_tree(profile, geometry, [], list,
                         lambda state,depth,address:Transition(state,Edge("stop",True,True),True),
                         lambda *args:wrong_stop_deliveries.append(args),tuple)
    except ValueError:
        pass
    else:
        raise ValueError("A STOP declared an impossible core execution")
    require(not wrong_stop_deliveries, "Malformed STOP metadata reached a delivery callback")
    # The four-atom diagonal PSD kernel attains the native finite U4 lower bound.
    distinct = tuple(tuple(F(i == j) for j in range(4)) for i in range(4))
    attaining = four_root_risk(distinct, (F(1,4),)*4)
    require(attaining == F(-1,4), "The claimed full-QQ lower bound is not attained")
    one = Profile(horizon=1, cap=1)
    correct = capped_mean(F(3,4), one)
    outside = (capped_mean(F(1,2), one)+capped_mean(F(1), one))/2
    require(correct != outside, "Sampling one action outside all RR child laws went undetected")
    leaked_count_mean = one.active_upper*(F(16,17)*1+F(1,17)*(1-F(1,2)**2))
    leaked_first_child_mean = F(16,17)*1+F(1,17)*F(1,2)
    wrong_same_law_formula = capped_mean(leaked_first_child_mean, one)
    require(leaked_count_mean != wrong_same_law_formula,
            "Giving the actor its own auxiliary child count escaped the conditional-law control")
    wrong_cap_total = sum((1-F(1,17))*F(1,17)**(n-1) for n in range(1,6))
    require(wrong_cap_total != 1, "A discarded geometric tail went undetected")
    return {"full_potential":potential, "all_continue_forced_final_STOP":full_counts,
            "all_immediate_STOP":stopped_counts, "all_potential_coins_drawn_before_model_callbacks":True,
            "malformed_geometry_model_calls":len(callback_reads), "four_atom_U4_lower_bound_attained":attaining,
            "wrong_clone_policy_calls":len(wrong_clone_reads), "wrong_STOP_delivery_calls":len(wrong_stop_deliveries),
            "correct_action_inside_each_child_mean":correct, "incorrect_one_action_outside_RR_mean":outside,
            "auxiliary_count_leak_actual_mean":leaked_count_mean,
            "auxiliary_count_leak_incorrect_IID_formula":wrong_same_law_formula,
            "incorrect_unfolded_last_cap_mass_total":wrong_cap_total,
            "old_fixed3_sample_upper":F(16,19), "new_immediate_STOP_root":roots_value(stopped),
            "old_fixed3_bound_inapplicable":roots_value(stopped)>F(16,19)}


def main():
    import sys
    destination = Path(sys.argv[1])
    rows = [profile_components(point) for point in POINTS]
    profile = Profile()
    result = {"schema":"hepta.dynamic-STOP.positive-RR.exact-components.v1", "status":"passed",
              "primary_profile":profile.specification(), "primary_envelopes":profile.envelopes(),
              "primary_cost":profile.cost(), "finite_profiles":rows, "callback_qualification":callback_components(),
              "complete_exact_worlds":sum(row["complete_worlds"] for row in rows),
              "full_fraction_arithmetic":True, "neural_instances":0, "random_draws":0,
              "optimizer_updates":0, "actual_Hepta_adapter_qualified":False,
              "existing_sealed_sources_changed":False}
    root = Path(__file__).resolve().parent
    result["source_sha256"] = {name:hashlib.sha256((root/name).read_bytes()).hexdigest()
                               for name in ("stopped_rr.py","finite_worlds.py","components.py")}
    with destination.open("x") as handle:
        json.dump(stringify(result), handle, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
        handle.write("\n")
    print(json.dumps({"status":result["status"],"complete_exact_worlds":result["complete_exact_worlds"],
                      "neural_instances":0,"root_bias_upper":str(profile.envelopes()["root_bias_upper"])}))


if __name__ == "__main__":
    main()
