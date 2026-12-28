"""Finite common-CB T6 policy algebra; no I/O, model, NumPy, or optimizer.

The caller supplies the unchanged pinned terminal_substitution module.  Original
root admission is separate.  Fractions are never approximated or epsilon-tested.
"""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from math import gcd

ACTIONS = (0, 4, 5)
LAWS = ("learned", "independent")
WORLDS = tuple(f"{s}_{i:02d}" for s in ("iid", "ood") for i in range(16))
GROUPS = ("iid/learned", "iid/independent", "ood/learned", "ood/independent")
ALPHA = F(1, 20)

class CapExceeded(RuntimeError):
    def __init__(self, name, observed, maximum):
        super().__init__(f"CAP:{name}:{observed}>{maximum}")
        self.name, self.observed, self.maximum = name, observed, maximum

def need(ok, message):
    if not ok:
        raise ValueError(message)

def bounded(value, name, maximum):
    if value > maximum:
        raise CapExceeded(name, value, maximum)
    return value

def frac(value, caps):
    need(type(value) is F, "exact Fraction required")
    bounded(abs(value.numerator).bit_length(), "fraction_numerator_bits",
            caps["fraction_numerator_bits"])
    bounded(value.denominator.bit_length(), "fraction_denominator_bits",
            caps["fraction_denominator_bits"])
    return value

def add(table, source, weight=F(1)):
    for payoff, mass in source.items():
        value = table.get(payoff, F(0)) + weight * mass
        need(value >= 0, "negative atom after exact original subtraction")
        if value:
            table[payoff] = value
        else:
            table.pop(payoff, None)

def risk(table, caps):
    need(type(table) is dict and table, "nonempty root probability measure")
    bounded(len(table), "root_atoms", caps["root_atoms"])
    for value, mass in table.items():
        frac(value, caps); frac(mass, caps)
        need(mass > 0, "positive retained atom")
    need(sum(table.values(), F(0)) == 1, "whole root mass, never conditional T6")
    remaining, tail = ALPHA, F(0)
    for value, mass in sorted(table.items()):
        take = min(remaining, mass)
        tail += value * take
        remaining -= take
        if remaining == 0:
            break
    need(remaining == 0, "complete exact lower tail")
    return {
        "cvar": frac(tail / ALPHA, caps),
        "negative_probability": frac(
            sum((p for y, p in table.items() if y < 0), F(0)), caps),
    }

def build_ir(worlds, ops, caps, check=lambda: None):
    need([w["world"] for w in worlds] == list(WORLDS),
         "complete original ordered 32 worlds")
    bounded(len(worlds), "worlds", caps["worlds"])
    roots, active, terminal_classes = [], set(), set()
    positive_count = 0
    for w in worlds:
        check()
        states, masks, ids = w["states"], w["masks"], w["class_ids"]
        old = w["old"]["actions"]["A"]
        n = len(states)
        need(0 < n <= caps["states_per_world"] and
             len(masks) == len(ids) == len(old) == n, "whole world extent")
        need(set(w["laws"]) == set(LAWS), "two complete laws, no law selection")
        need(all(type(c) is int and c >= 0 for c in ids), "original class ordinals")
        for i, state in enumerate(states):
            if state["tick"] == 6:
                need(masks[i] == [True, False, False, False, True, True]
                     and type(old[i]) is int and old[i] in ACTIONS,
                     "exact original T6 terminal mask")
                terminal_classes.add(ids[i])
        for law in LAWS:
            check()
            data = w["laws"][law]
            need(all(len(data[name]) == n for name in
                     ("occupancy", "posteriors", "rewards")), "whole law extent")
            old_table = ops.checked_distribution(data["baseline_distribution"])
            base_risk = risk(old_table, caps)
            old_metrics = ops.metrics(old_table)
            need(base_risk["cvar"] == old_metrics["lower_CVaR_5_percent"]
                 and base_risk["negative_probability"] ==
                 old_metrics["negative_probability"], "independent baseline risk arithmetic")
            prefix, parts, occurrences = dict(old_table), {}, []
            old_primary = F(0)
            terminal_mass = F(0)
            for i, state in enumerate(states):
                if state["tick"] != 6:
                    continue
                check()
                mass = frac(ops.exact(data["occupancy"][i]), caps)
                need(0 <= mass <= 1, "original incoming probability domain")
                if mass == 0:
                    continue
                positive_count += 1
                bounded(positive_count, "positive_occurrences", caps["positive_occurrences"])
                cid, aold = ids[i], old[i]
                active.add(cid)
                bounded(len(active), "active_classes", caps["active_classes"])
                q = frac(ops.stored(data["posteriors"][i]), caps)
                charge = frac(ops.stored(state["charges"]), caps)
                need(0 <= q <= 1 and charge >= 0, "stored posterior and charge")
                rewards = data["rewards"][i]
                need(type(rewards) is list and len(rewards) == 6, "six stored rewards")
                selected_rewards = {a: frac(ops.stored(rewards[a]), caps) for a in ACTIONS}
                add(prefix, ops.atoms(aold, q, charge), -mass)
                old_primary += mass * selected_rewards[aold]
                terminal_mass += mass
                part = parts.setdefault(cid, {
                    "mass": F(0),
                    "actions": {a: {"atoms": {}, "primary": F(0)} for a in ACTIONS},
                })
                part["mass"] += mass
                for action in ACTIONS:
                    item = part["actions"][action]
                    add(item["atoms"], ops.atoms(action, q, charge), mass)
                    item["primary"] += mass * selected_rewards[action]
                occurrences.append({
                    "row": i, "class_id": cid, "incoming_probability": mass,
                    "posterior": q, "charge": charge, "old_action": aold,
                    "stored_rewards": selected_rewards,
                })
            need(sum(prefix.values(), F(0)) + terminal_mass == 1,
                 "fixed prefix plus all T6 incoming mass")
            support = set(prefix)
            for cid, part in parts.items():
                frac(part["mass"], caps)
                for action, item in part["actions"].items():
                    need(sum(item["atoms"].values(), F(0)) == part["mass"],
                         "class mass independent of terminal action")
                    item["primary"] = frac(item["primary"], caps)
                    item["negative_probability"] = frac(
                        sum((p for y, p in item["atoms"].items() if y < 0), F(0)), caps)
                    for y, p in item["atoms"].items():
                        frac(y, caps); frac(p, caps)
                    support.update(item["atoms"])
            # This is a resource refusal, not an added scientific infeasibility gate.
            bounded(len(support), "possible_root_atom_union", caps["root_atoms"])
            for y, p in prefix.items():
                frac(y, caps); frac(p, caps)
            group = ("iid" if w["world"].startswith("iid_") else "ood") + "/" + law
            roots.append({
                "id": w["world"] + "/" + law, "world": w["world"], "law": law,
                "group": GROUPS.index(group), "prefix": prefix,
                "baseline_table": old_table, "baseline_risk": base_risk,
                "old_T6_primary": frac(old_primary, caps),
                "classes": parts, "support": sorted(support),
                "positive_occurrences": occurrences,
            })
    need(len(roots) == 64, "complete original64 roots")
    bounded(len(roots), "roots", caps["roots"])
    need([sum(r["group"] == g for r in roots) for g in range(4)] == [16] * 4,
         "original four group denominators")
    return {"roots": roots, "active_classes": sorted(active),
            "terminal_classes": sorted(terminal_classes),
            "positive_occurrence_count": positive_count}

def components(ir, caps):
    roots = ir["roots"]
    class_roots = {c: set() for c in ir["active_classes"]}
    for ri, root in enumerate(roots):
        for cid in root["classes"]:
            class_roots[cid].add(ri)
    remaining, out = set(class_roots), []
    while remaining:
        todo, cc, rr = [min(remaining)], set(), set()
        while todo:
            cid = todo.pop()
            if cid in cc:
                continue
            cc.add(cid); remaining.discard(cid)
            for ri in class_roots[cid]:
                if ri in rr:
                    continue
                rr.add(ri)
                todo.extend(set(roots[ri]["classes"]) - cc)
        out.append({"classes": sorted(cc), "roots": sorted(rr),
                    "tuples": 3 ** len(cc)})
    need(set().union(*(set(c["classes"]) for c in out)) == set(ir["active_classes"])
         if out else not ir["active_classes"], "all active classes in components")
    covered = [r for c in out for r in c["roots"]]
    need(len(covered) == len(set(covered)), "root cannot span components")
    total = sum(c["tuples"] for c in out)
    root_checks = sum(len(c["roots"]) * c["tuples"] for c in out)
    refusals = []
    for i, item in enumerate(out):
        if len(item["classes"]) > caps["classes_per_component"]:
            refusals.append({"cap": "classes_per_component", "component": i,
                             "observed": len(item["classes"]),
                             "maximum": caps["classes_per_component"]})
    for name, actual in (("total_local_ternary_tuples", total),
                         ("total_local_root_policy_checks", root_checks)):
        if actual > caps[name]:
            refusals.append({"cap": name, "observed": actual, "maximum": caps[name]})
    return {"status": "TOPOLOGY_CAP" if refusals else "TOPOLOGY_ADMITTED",
            "components": out, "total_local_tuples": total,
            "maximum_root_policy_checks": root_checks,
            "fixed_roots": [i for i, r in enumerate(roots) if not r["classes"]],
            "refusals": refusals, "policy_evaluations_started": 0}

def evaluate_root(root, actions, caps):
    table = dict(root["prefix"])
    delta = -root["old_T6_primary"]
    for cid, part in root["classes"].items():
        action = actions[cid]
        need(type(action) is int and action in ACTIONS, "one public legal action")
        item = part["actions"][action]
        add(table, item["atoms"])
        delta += item["primary"]
    got = risk(table, caps)
    cvar_pass = got["cvar"] >= root["baseline_risk"]["cvar"]
    loss_pass = (got["negative_probability"] <=
                 root["baseline_risk"]["negative_probability"])
    return {"delta": frac(delta, caps), "cvar": got["cvar"],
            "negative_probability": got["negative_probability"],
            "cvar_pass": cvar_pass, "loss_pass": loss_pass,
            "risk_pass": cvar_pass and loss_pass, "table": table}

def enumerate_components(ir, topology, caps, check=lambda: None, emit=None):
    need(topology["status"] == "TOPOLOGY_ADMITTED", "no enumeration after topology cap")
    result = []
    total_tuples = total_checks = 0
    for index, component in enumerate(topology["components"]):
        classes, root_ids = component["classes"], component["roots"]
        options, rejected = [], defaultdict(int)
        examined = root_checks = 0
        for ordinal, values in enumerate(product(ACTIONS, repeat=len(classes))):
            check()
            total_tuples += 1; examined += 1
            bounded(total_tuples, "total_local_ternary_tuples",
                    caps["total_local_ternary_tuples"])
            actions, group_delta = dict(zip(classes, values)), [F(0)] * 4
            feasible = True
            for ri in root_ids:
                check()
                total_checks += 1; root_checks += 1
                bounded(total_checks, "total_local_root_policy_checks",
                        caps["total_local_root_policy_checks"])
                root = ir["roots"][ri]
                got = evaluate_root(root, actions, caps)
                if not got["risk_pass"]:
                    if not got["cvar_pass"]:
                        rejected[root["id"] + ":CVaR"] += 1
                    if not got["loss_pass"]:
                        rejected[root["id"] + ":LOSS"] += 1
                    feasible = False
                    break
                group_delta[root["group"]] += got["delta"] / 16
            if feasible:
                # Never filter a local option by its group signs.
                group_delta = tuple(frac(x, caps) for x in group_delta)
                options.append({"ordinal": ordinal, "actions": tuple(values),
                                "group_deltas": group_delta,
                                "objective": frac(sum(group_delta, F(0)) / 4, caps)})
        need(examined == component["tuples"], "complete local ternary enumeration")
        row = {"index": index, "classes": list(classes), "roots": list(root_ids),
               "tuples_planned": component["tuples"], "tuples_examined": examined,
               "root_policy_checks": root_checks, "all_options_retained": True,
               "options": options, "first_rejection_counts": dict(rejected)}
        if emit is not None:
            emit(row)
        result.append(row)
    need(total_tuples == topology["total_local_tuples"], "all admitted components complete")
    return result, {"local_tuples_examined": total_tuples,
                    "local_root_policy_checks": total_checks}

def _assignment(parts, chosen):
    actions, g = {}, [F(0)] * 4
    for part, option in zip(parts, chosen, strict=True):
        need(len(option["actions"]) == len(part["classes"]), "local option extent")
        need(option["objective"] == sum(option["group_deltas"], F(0)) / 4,
             "four group contribution identity")
        for cid, action in zip(part["classes"], option["actions"], strict=True):
            need(cid not in actions and type(action) is int and action in ACTIONS,
                 "disjoint components and legal actions")
            actions[cid] = action
        for i in range(4):
            g[i] += option["group_deltas"][i]
    return actions, tuple(g), sum(g, F(0)) / 4

def _tie(actions):
    return tuple((cid, actions[cid]) for cid in sorted(actions))

def master(parts, caps, check=lambda: None):
    need(all(p["all_options_retained"] and
             p["tuples_examined"] == p["tuples_planned"] for p in parts),
         "no global conclusion from incomplete local search")
    if any(not p["options"] for p in parts):
        return {"status": "NO_ROOT_RISK_FEASIBLE_COMMON_POLICY",
                "local_search_complete": True, "master_search_complete": True,
                "strict_improvement_possible": False, "weak_feasible": False,
                "policy_optimum": None, "upper_bound": None, "witness": None,
                "master_combinations_examined": 0, "independent_argmax_corner_checks": 0,
                "weight_representability": None}
    maxima = [max(o["objective"] for o in p["options"]) for p in parts]
    argmax = [[o for o in p["options"] if o["objective"] == value]
              for p, value in zip(parts, maxima, strict=True)]
    upper = frac(sum(maxima, F(0)), caps)
    first = [min(choices, key=lambda o: o["actions"]) for choices in argmax]
    actions, groups, value = _assignment(parts, first)
    need(value == upper, "independent local maximum upper bound")
    base = {"local_search_complete": True, "upper_bound": upper,
            "weight_representability": None, "master_combinations_examined": 0,
            "independent_argmax_corner_checks": 1}
    def solved(actions, groups, value, complete, mechanism):
        return {**base, "status": "EXACT_COMMON_POLICY_OPTIMUM",
                "master_search_complete": complete, "proof": mechanism,
                "strict_improvement_possible": value > 0,
                "development_gate": all(x >= 0 for x in groups) and value > 0,
                "weak_feasible": True, "policy_optimum": value,
                "witness": actions, "group_deltas": groups}
    if all(x >= 0 for x in groups):
        return solved(actions, groups, value, False, "FEASIBLE_SUM_OF_LOCAL_MAXIMA")
    if upper <= 0:
        return {**base, "status": "NO_STRICT_IMPROVEMENT_UPPER_BOUND",
                "master_search_complete": False, "weak_feasible": None,
                "strict_improvement_possible": False, "policy_optimum": None,
                "witness": None, "proof": "COMPLETE_LOCAL_MAXIMA_NONPOSITIVE"}
    total = 1
    tied_total = 1
    for p, tied in zip(parts, argmax, strict=True):
        total *= len(p["options"]); tied_total *= len(tied)
    base.update(all_option_combinations=total, argmax_combinations=tied_total)
    if total <= caps["master_combinations"]:
        choices, complete = [p["options"] for p in parts], True
    elif tied_total <= caps["master_combinations"]:
        choices, complete = argmax, False
    else:
        return {**base, "status": "MASTER_CAP_UNRESOLVED",
                "master_search_complete": False, "weak_feasible": None,
                "strict_improvement_possible": None, "policy_optimum": None,
                "witness": None}
    best = None
    for chosen in product(*choices):
        check()
        base["master_combinations_examined"] += 1
        bounded(base["master_combinations_examined"], "master_combinations",
                caps["master_combinations"])
        a, g, j = _assignment(parts, chosen)
        for x in (*g, j):
            frac(x, caps)
        if all(x >= 0 for x in g):
            if best is None or j > best[2] or (j == best[2] and _tie(a) < _tie(best[0])):
                best = (a, g, j)
    if best is not None:
        if not complete:
            need(best[2] == upper, "feasible tied-argmax combination attains upper bound")
        return solved(*best, complete,
                      "COMPLETE_FINITE_MASTER" if complete else "COMPLETE_ARGMAX_COMBINATION")
    if complete:
        return {**base, "status": "NO_FOUR_GROUP_FEASIBLE_COMMON_POLICY",
                "master_search_complete": True, "weak_feasible": False,
                "strict_improvement_possible": False, "policy_optimum": None,
                "witness": None}
    return {**base, "status": "MASTER_UNRESOLVED_LOCAL_MAXIMA_UNATTAINABLE",
            "master_search_complete": False, "weak_feasible": None,
            "strict_improvement_possible": None, "policy_optimum": None,
            "witness": None, "all_argmax_combinations_exhausted": True}

def jsonable(value):
    if type(value) is F:
        return str(value)
    if isinstance(value, (tuple, list)):
        return [jsonable(v) for v in value]
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    need(value is None or type(value) in (str, int, bool), "exact bounded JSON field")
    return value

def atom_rows(table):
    return [[str(y), str(p)] for y, p in sorted(table.items())]

def export_root(root):
    return {
        "id": root["id"], "world": root["world"], "law": root["law"],
        "group": GROUPS[root["group"]], "group_denominator": 16,
        "fixed_prefix_atoms": atom_rows(root["prefix"]),
        "baseline_atoms": atom_rows(root["baseline_table"]),
        "baseline_risk": jsonable(root["baseline_risk"]),
        "old_T6_primary": str(root["old_T6_primary"]),
        "possible_support": [str(y) for y in root["support"]],
        "classes": [{
            "class_id": cid, "mass": str(part["mass"]),
            "actions": [{
                "action": a, "weighted_atoms": atom_rows(part["actions"][a]["atoms"]),
                "stored_primary": str(part["actions"][a]["primary"]),
                "negative_probability": str(part["actions"][a]["negative_probability"]),
            } for a in ACTIONS],
        } for cid, part in sorted(root["classes"].items())],
        "positive_occurrences": jsonable(root["positive_occurrences"]),
    }


STATISTICS_LCM_BITS_CAP = 65536

def denominator_lcm(values):
    """Exact LCM while bounded; saturation is explicitly a lower bound, not zero."""
    current = 1
    for index, value in enumerate(values):
        denominator = value.denominator
        candidate = (current // gcd(current, denominator)) * denominator
        bits = candidate.bit_length()
        if bits > STATISTICS_LCM_BITS_CAP:
            return None, {"exact": False, "lower_bound_bits": bits,
                          "statistics_bit_cap": STATISTICS_LCM_BITS_CAP,
                          "processed_coefficients": index + 1,
                          "status": "STATISTIC_CAP_NOT_POLICY_INFEASIBILITY"}
        current = candidate
    return current, {"exact": True, "bits": current.bit_length(),
                     "dyadic": current & (current-1) == 0,
                     "statistics_bit_cap": STATISTICS_LCM_BITS_CAP}

def rational_statistics(ir, caps, check=lambda: None):
    """Magnitude statistics only. Never round, scale, or change solver coefficients."""
    domains, per_root = {}, []
    def record(domain, values):
        row = domains.setdefault(domain, {
            "coefficient_occurrences": 0, "max_numerator_bits": 0,
            "max_denominator_bits": 0, "non_dyadic_denominator_occurrences": 0})
        for value in values:
            frac(value, caps)
            row["coefficient_occurrences"] += 1
            row["max_numerator_bits"] = max(row["max_numerator_bits"],
                                             abs(value.numerator).bit_length())
            row["max_denominator_bits"] = max(row["max_denominator_bits"],
                                               value.denominator.bit_length())
            row["non_dyadic_denominator_occurrences"] += (
                value.denominator & (value.denominator-1) != 0)
    for root in ir["roots"]:
        check()
        primary = [-root["old_T6_primary"]]
        prefix_negative = sum((p for y,p in root["prefix"].items() if y < 0), F(0))
        loss = [prefix_negative - root["baseline_risk"]["negative_probability"]]
        masses = list(root["prefix"].values()) + list(root["baseline_table"].values())
        payoffs = list(root["support"]) + list(root["baseline_table"])
        raw_values = list(masses) + list(payoffs) + list(root["baseline_risk"].values())
        for occurrence in root["positive_occurrences"]:
            for name in ("incoming_probability", "posterior", "charge"):
                record("occurrence_" + name, [occurrence[name]])
                raw_values.append(occurrence[name])
            record("occurrence_stored_reward", occurrence["stored_rewards"].values())
            raw_values.extend(occurrence["stored_rewards"].values())
        for part in root["classes"].values():
            raw_values.append(part["mass"])
            for item in part["actions"].values():
                primary.append(item["primary"])
                loss.append(item["negative_probability"])
                masses.extend(item["atoms"].values())
                payoffs.extend(item["atoms"])
                raw_values.extend(item["atoms"].keys())
                raw_values.extend(item["atoms"].values())
                raw_values.extend((item["primary"], item["negative_probability"]))
        record("root_primary_constraint_coefficients", primary)
        record("root_negative_probability_constraint_coefficients", loss)
        record("root_atom_masses", masses)
        record("root_payoff_values", payoffs)
        record("root_baseline_risk_values", root["baseline_risk"].values())
        dm, mass_lcm = denominator_lcm(masses)
        dy, payoff_lcm = denominator_lcm(payoffs)
        _, primary_lcm = denominator_lcm(primary)
        _, loss_lcm = denominator_lcm(loss)
        _, all_lcm = denominator_lcm(raw_values + primary + loss)
        if dm is not None and dy is not None:
            product_scale = dm * dy
            kden = root["baseline_risk"]["cvar"].denominator
            sufficient = (product_scale // gcd(product_scale, kden)) * kden
            cvar = {
                "exact_safe_multiplier_bit_length": sufficient.bit_length(),
                "dyadic": sufficient & (sufficient-1) == 0,
                "formula": "lcm(D_atom_mass * D_payoff, denominator(baseline_CVaR))",
                "meaning": "Sufficient integer multiplier for every finite-threshold CVaR row at alpha=1/20; not the minimized expanded-row LCM",
                "actual_threshold_rows_expanded": False,
            }
        else:
            cvar = {"exact_safe_multiplier_bit_length": None,
                    "status": "STATISTICS_LCM_CAP", "actual_threshold_rows_expanded": False}
        per_root.append({
            "root": root["id"], "primary_coefficient_LCM": primary_lcm,
            "negative_probability_coefficient_LCM": loss_lcm,
            "atom_mass_LCM": mass_lcm, "payoff_LCM": payoff_lcm,
            "all_exported_rationals_LCM": all_lcm,
            "CVaR_all_threshold_safe_multiplier": cvar,
        })
    targets = {}
    for name, roots, divisor in [
        *[(g, [r for r in ir["roots"] if GROUPS[r["group"]] == g], 16) for g in GROUPS],
        ("equal_weight64_objective", ir["roots"], 64),
    ]:
        check()
        constant = -sum((r["old_T6_primary"] for r in roots), F(0)) / divisor
        combined = defaultdict(F)
        for root in roots:
            for cid, part in root["classes"].items():
                for action, item in part["actions"].items():
                    combined[(cid, action)] += item["primary"] / divisor
        values = [constant, *combined.values()]
        record("aggregated_target_" + name, values)
        _, lcm = denominator_lcm(values)
        targets[name] = {
            "coefficient_LCM_after_common_class_aggregation": lcm,
            "coefficient_count_including_constant": len(values),
            "denominator": divisor,
            "constant_and_common_class_action_coefficients_formed_exactly": True,
        }
    return {
        "schema": "hepta.wsp.r22.t6-ir-rational-magnitude.v1",
        "domains": domains, "per_root": per_root, "targets": targets,
        "counts_include_repeated_coefficients": True,
        "statistics_LCM_bit_cap": STATISTICS_LCM_BITS_CAP,
        "statistics_only_no_coefficient_scaling": True,
        "native_i64_or_dyadic_eligibility_claimed": False,
        "native_NDU_execution_claimed": False,
    }


