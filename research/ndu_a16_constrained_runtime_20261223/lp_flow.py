"""Independent complete-path expansion; no solver.project or state-forward reuse."""
from fractions import Fraction as F
from a16_model_types import ACTIONS, Constraints, ProposalFiniteModel, need
from lp_policy import ContinuousPublicPolicy

def expand_paths(model, policy, max_paths=65536):
    need(type(model) is ProposalFiniteModel and type(policy) is ContinuousPublicPolicy,
         "Exact single-instance model and continuous policy types")
    policy.validate_for(model)
    need(type(max_paths) is int and 1 <= max_paths <= 65536, "Explicit path resource cap")
    nodes = {n.state_id: n for n in model.nodes}
    kernels = {(k.state_id, k.action): k for k in model.kernels}
    terminals = {t.key: t for t in model.terminals}
    probs = dict(policy.rows)
    counts = {}
    for sid in sorted(nodes, key=lambda s: (nodes[s].remaining, s)):
        counts[sid] = sum(1 if atom.terminal is not None else counts[atom.successor]
                         for action in ACTIONS for atom in kernels[sid, action].atoms)
        need(counts[sid] <= max_paths, "Declared complete path family exceeds resource cap")
    expected = sum(counts[sid] for sid, _ in model.roots)
    need(expected <= max_paths, "All roots' complete path family exceeds resource cap")
    visits = {s: F(0) for s in nodes}
    occupancy = {(s, a): F(0) for s in nodes for a in ACTIONS}
    masses = {k: F(0) for k in terminals}
    paths = []

    def walk(sid, probability, prefix, root):
        visits[sid] += probability
        for ai, action in enumerate(ACTIONS):
            selected = probability * probs[sid][ai]
            occupancy[sid, action] += selected
            for atom_index, atom in enumerate(kernels[sid, action].atoms):
                mass = selected * atom.mass
                step = (sid, action, atom_index, probs[sid][ai], atom.mass)
                if atom.terminal is not None:
                    masses[atom.terminal] += mass
                    paths.append({"root": root, "steps": prefix + (step,),
                                  "terminal": atom.terminal, "mass": mass})
                else:
                    need(nodes[atom.successor].remaining < nodes[sid].remaining,
                         "Physical budget strictly decreases")
                    walk(atom.successor, mass, prefix + (step,), root)

    for sid, root_mass in model.roots:
        walk(sid, root_mass, (), (sid, root_mass))
    need(len(paths) == expected and all(m > 0 for m in masses.values())
         and sum(masses.values(), F(0)) == 1 and sum(p["mass"] for p in paths) == 1,
         "Complete positive terminal coverage and unit terminal mass")
    need(all(visits[s] > 0 and sum(occupancy[s, a] for a in ACTIONS) == visits[s]
             for s in nodes), "Every declared public state is visited with exact local flow")
    terminal_mass = tuple(sorted(masses.items()))
    modal = tuple(sum((masses[k] * terminals[k].quality[j] for k in masses), F(0))
                  for j in range(4))
    failure = sum((masses[k] for k in masses if not terminals[k].completed), F(0))
    depths = tuple(sum((masses[k] for k in masses if terminals[k].depth == d), F(0))
                   for d in range(3))
    fee = sum((masses[k] * terminals[k].fee for k in masses), F(0))
    reward = sum((masses[k] * terminals[k].reward for k in masses), F(0))
    metrics = {"failure_mass": failure, "modal_means": modal,
               "joint_quality": reward + fee, "fee": fee, "reward": reward,
               "depth_masses": depths, "explicit_stop_mass": depths[0] + depths[1],
               "phase_compute_in_fee": False}
    return {"model_identity": model.identity, "policy": policy, "paths": tuple(paths),
            "path_count": expected, "state_visits": tuple(sorted(visits.items())),
            "action_occupancy": tuple((s, tuple(occupancy[s, a] for a in ACTIONS))
                                      for s in sorted(nodes)),
            "terminal_mass": terminal_mass, "metrics": metrics,
            "independent_method": "enumerate each full public conditional path, then fold",
            "hidden_source_trajectory_reconstructed": False}

def check_constraints(flow, constraints):
    need(type(constraints) is Constraints, "Exact global constraint type")
    metrics = flow["metrics"]
    checks = []
    if constraints.failure_budget is not None:
        checks.append(("failure_upper", metrics["failure_mass"] <= constraints.failure_budget))
    if constraints.modal_lower is not None:
        checks.extend(("modal_lower:" + ACTIONS[j], metrics["modal_means"][j] >= bound)
                      for j, bound in enumerate(constraints.modal_lower) if bound is not None)
    need(all(ok for _, ok in checks), "Independent physical metrics violate a global constraint")
    return tuple(checks)
