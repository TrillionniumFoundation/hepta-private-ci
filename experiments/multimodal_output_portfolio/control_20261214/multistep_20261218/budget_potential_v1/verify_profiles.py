"""Float dynamic programming versus independent whole-path reference."""
from fractions import Fraction
import math
import mpmath as mp
import budget_potential as backend
from case_laws import build_tree, policies, profiles, serial_tree
from path_reference import evaluate


def atoms(edges):
    return [backend.Atom(e.probability, e.reward, e.discount, e.cost,
                         e.next_budget, e) for e in edges]


def backup_edges(spec, budget, eta, edges, child, shifted):
    return backend.backup(eta, budget, float(spec["rate"]), float(spec["lower"]),
                          atoms(edges), child, shifted=shifted)


def dynamic_value(spec, tree, policy, shifted):
    def continuation(edge, budget, eta):
        if edge.child is None:
            return backend.terminal_value(eta, budget, float(spec["rate"]),
                                          float(spec["lower"]), edge.quality,
                                          shifted=shifted)
        expected_budget, choices = tree["children"][edge.child]
        if budget != expected_budget:
            raise ValueError("Child budget identity changed")
        if policy is None:
            selected = (0, 1)
        else:
            selected = (policy[1] if edge.child.endswith("0") else policy[2],)
        return max(backup_edges(spec, budget, eta, choices[action], continuation, shifted)
                   for action in selected)
    root_actions = tree["root"] if policy is None else (policy[0],)
    return max(backup_edges(spec, spec["budget"], spec["eta"], tree["root"][name],
                            continuation, shifted) for name in root_actions)


def ce_from_u(eta, value):
    return value if eta == 0 else -math.log1p(-eta*value)/eta


def law_admission(spec, tree):
    groups = [(spec["budget"], edges) for edges in tree["root"].values()]
    for budget, actions in tree["children"].values():
        groups.extend((budget, edges) for edges in actions)
    for budget, edges in groups:
        if sum((e.probability for e in edges), Fraction(0)) != 1:
            raise ValueError("Joint action mass must be exactly one")
        for atom in atoms(edges):
            backend.validate_atom(atom, budget, float(spec["rate"]), float(spec["lower"]))
            if atom.next_state.child is None:
                backend.terminal_value(spec["eta"], atom.next_budget, float(spec["rate"]),
                                       float(spec["lower"]), atom.next_state.quality)
    return {"joint_laws": len(groups), "joint_atoms": sum(len(es) for _, es in groups),
            "law": serial_tree(spec, tree)}


def run_profile(spec, recorder):
    tree, roster = build_tree(spec), tuple(policies())
    recorder.emit("joint_law", str(spec["id"]), law_admission(spec, tree),
                  exact_checks={"eleven_laws": len(tree["root"])+
                                sum(len(v[1]) for v in tree["children"].values()) == 11})
    references, unshifted_values, shifted_values = [], [], []
    for index, policy in enumerate(roster):
        reference = evaluate(spec, tree, policy)
        old = dynamic_value(spec, tree, policy, False)
        changed = dynamic_value(spec, tree, policy, True)
        old_ce, new_ce = ce_from_u(spec["eta"], old), ce_from_u(spec["eta"], changed)
        affine = backend.transform_value(spec["eta"], spec["budget"], float(spec["rate"]),
                                         float(spec["lower"]), old)
        pairs = {"original_u": (old, reference["u"]),
                 "shifted_u": (changed, reference["shifted_u"]),
                 "original_ce": (old_ce, reference["ce"]),
                 "shifted_ce": (new_ce, reference["shifted_ce"]),
                 "affine_u": (affine, reference["shifted_u"]),
                 "ce_translation": (new_ce-old_ce, reference["potential"]),
                 "path_telescope": (reference["identity_error"], mp.mpf(0))}
        recorder.emit("policy_global", f'{spec["id"]}:{index}',
                      {"policy": policy, "original_u": old, "shifted_u": changed,
                       "original_ce": old_ce, "shifted_ce": new_ce,
                       "reference": {k: str(reference[k]) for k in
                                     ("u", "shifted_u", "ce", "shifted_ce", "potential")},
                       "paths": reference["paths"]}, pairs,
                      {"nonnegative_return": reference["minimum_shifted"] >= -recorder.tolerance,
                       "return_upper_bound": reference["maximum_shifted"] <=
                       reference["potential"]+1+recorder.tolerance})
        references.append(reference)
        unshifted_values.append(old)
        shifted_values.append(changed)
    best = max(range(9), key=lambda i: references[i]["u"])
    old_choice = max(range(9), key=unshifted_values.__getitem__)
    new_choice = max(range(9), key=shifted_values.__getitem__)
    old_regret = references[best]["ce"]-references[old_choice]["ce"]
    new_regret = references[best]["ce"]-references[new_choice]["ce"]
    recorder.emit("optimal_policy", str(spec["id"]),
                  {"reference_policy": roster[best], "original_choice": roster[old_choice],
                   "shifted_choice": roster[new_choice],
                   "original_true_ce_regret": str(old_regret),
                   "shifted_true_ce_regret": str(new_regret),
                   "different_choice": best != old_choice or best != new_choice},
                  {"optimal_original_u": (dynamic_value(spec, tree, None, False),
                                           references[best]["u"]),
                   "optimal_shifted_u": (dynamic_value(spec, tree, None, True),
                                          references[best]["shifted_u"]),
                   "original_choice_ce_regret": (old_regret, mp.mpf(0)),
                   "shifted_choice_ce_regret": (new_regret, mp.mpf(0))})
    nonexpansion(spec, tree, recorder)


def nonexpansion(spec, tree, recorder):
    def operator(constant):
        def child(edge, budget, eta):
            if edge.child is None:
                return backend.terminal_value(eta, budget, float(spec["rate"]),
                                               float(spec["lower"]), edge.quality)
            return constant
        return max(backup_edges(spec, spec["budget"], spec["eta"], es, child, True)
                   for es in tree["root"].values())
    before, after = operator(0.0), operator(0.125)
    beta, raw_weights, transformed_weights, discounts = math.exp(-spec["kappa"]), [], [], []
    for edges in tree["root"].values():
        for atom in atoms(edges):
            reward = backend.shifted_reward(atom, spec["budget"],
                                             float(spec["rate"]), float(spec["lower"]))
            raw_weights.append(atom.discount*math.exp(-spec["eta"]*atom.reward))
            transformed_weights.append(atom.discount*math.exp(-spec["eta"]*reward))
            discounts.append(atom.discount)
    max_gain, maximum_discount = max(transformed_weights), max(discounts)
    recorder.emit("nonexpansion", str(spec["id"]),
                  {"input_distance": 0.125, "output_distance": abs(after-before),
                   "beta": beta, "max_original_weight": max(raw_weights),
                   "max_shifted_weight": max_gain, "max_discount": maximum_discount,
                   "strict_beta_registered": spec["clock"] != "zero"},
                  exact_checks={"nonnegative": min(transformed_weights) >= 0,
                                "weights_no_larger_than_discount":
                                all(k <= d+recorder.tolerance for k, d in
                                    zip(transformed_weights, discounts)),
                                "discount_bound": maximum_discount <= beta+recorder.tolerance,
                                "operator_bound": abs(after-before) <=
                                beta*0.125+recorder.tolerance})


def run_profiles(recorder):
    with mp.workdps(70):
        for spec in profiles():
            run_profile(spec, recorder)
