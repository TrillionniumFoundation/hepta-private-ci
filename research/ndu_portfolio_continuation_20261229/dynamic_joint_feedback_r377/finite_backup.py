"""Complete finite-horizon joint-action backup, with outward rational bounds.
SOURCE_ONLY: this file contains no import-time model or risk evaluation.
"""
from dataclasses import dataclass, field
from fractions import Fraction as Q
from finite_joint_kernel import State, simplex_grid
from interval_h import HWork, exact, inverse_h, dyadic_outer
from simplex_reference import solve

MAX_BACKUPS = 4096

@dataclass(frozen=True)
class Profile:
    beta: Q
    delta: Q
    rho: Q
    lam: Q
    gamma: Q
    reward: Q
    box: Q

    def validate(self, kernel, stops):
        for value in (self.beta, self.delta, self.rho, self.lam,
                      self.gamma, self.reward, self.box):
            exact(value)
        m = 1+self.delta*(self.rho-self.lam)
        if self.beta < 0 or self.delta <= 0 or self.lam < 0:
            raise ValueError("risk/H profile")
        if self.gamma < 0 or m <= self.gamma or self.reward > 0:
            raise ValueError("common boxed contraction contract")
        if not 0 <= self.box <= 8:
            raise ValueError("reference H argument/box limit")
        cmax = kernel.action_constants()["fee_max"]
        if (m-self.gamma)*self.box < cmax-self.delta*self.reward:
            raise ValueError("common invariant box inequality")
        if any(exact(g) < -self.box or g > 0 for g in stops.values()):
            raise ValueError("complete STOP values outside common box")
        return m

@dataclass
class Work:
    backups_started: int = 0
    backups_completed: int = 0
    risk_started: int = 0
    risk_completed: int = 0
    completed_risk_isqrt_calls: int = 0
    risk_partial_work_unknown: bool = False
    atoms_formed: int = 0
    full_state_rows: int = 0
    current: object = None
    h: HWork = field(default_factory=HWork)

def state_key(state):
    return [state.context, list(state.progress), state.budget, state.remaining]

def _risk(p, y, profile, bits, work):
    work.risk_started += 1
    work.risk_partial_work_unknown = True
    result = solve(p, y, profile.beta, profile.delta, bits)
    work.risk_completed += 1
    work.completed_risk_isqrt_calls += result["isqrt_calls"]
    work.risk_partial_work_unknown = False
    raw_lo, raw_hi = map(Q, result["value"]["interval"])
    lo, hi = max(min(y), raw_lo), min(max(y), raw_hi)
    if lo > hi:
        raise ArithmeticError("risk constant-bound intersection is empty")
    return (lo, hi), result

def backup(kernel, state, allocation, continuation, profile, precision, work, emit, phase):
    """One actual joint kernel and the full fixed-profile recursive backup.
    Requires the kernel/profile validation performed by plan.
    continuation is a complete earlier-clock map of rigorous value intervals.
    No allocation-weighted surrogate for the actual next state is used.
    """
    work.current = {"phase": phase, "state": state_key(state), "allocation": allocation}
    if work.backups_started >= MAX_BACKUPS:
        raise ValueError("fixed complete-backup cap exceeded")
    work.backups_started += 1
    atoms = kernel.atoms(state, allocation)
    work.atoms_formed += len(atoms)
    p = tuple(atom.probability for atom in atoms)
    ys_lo, ys_hi, joint = [], [], []
    for atom in atoms:
        v_lo, v_hi = continuation[atom.next_state]
        if not -profile.box <= v_lo <= v_hi <= 0:
            raise ArithmeticError("continuation outside common box")
        yl = profile.gamma*v_lo-atom.utility_cost
        yh = profile.gamma*v_hi-atom.utility_cost
        ys_lo.append(yl)
        ys_hi.append(yh)
        joint.append({"event": atom.event, "p": atom.probability,
                      "next_state": state_key(atom.next_state),
                      "cost": atom.utility_cost, "physical_charge": atom.physical_charge,
                      "continuation": (v_lo, v_hi), "y": (yl, yh)})
    low_bounds, low_record = _risk(p, tuple(ys_lo), profile, precision, work)
    high_bounds, high_record = _risk(p, tuple(ys_hi), profile, precision, work)
    rhs = (low_bounds[0]+profile.delta*profile.reward,
           high_bounds[1]+profile.delta*profile.reward)
    if rhs[0] > rhs[1] or rhs[1] > 0:
        raise ArithmeticError("invalid recursive RHS interval")
    # Outward rounding prevents denominator growth. The exact common box
    # plus (m-gamma)B >= Cmax-delta*reward bounds the true RHS below by -mB.
    rhs = dyadic_outer(rhs, precision)
    m = 1+profile.delta*(profile.rho-profile.lam)
    rhs = (max(rhs[0], -m*profile.box), min(rhs[1], Q(0)))
    if rhs[0] > rhs[1]:
        raise ArithmeticError("RHS/box intersection is empty")
    interval, h_record = inverse_h(rhs, profile.delta, profile.rho, profile.lam,
                                   Q(1, 1 << precision), work.h)
    rounded = dyadic_outer(interval, precision)
    value = (max(-profile.box, rounded[0]), min(Q(0), rounded[1]))
    if value[0] > value[1]:
        raise ArithmeticError("backup/box intersection is empty")
    work.backups_completed += 1
    emit({"type": "BACKUP", "phase": phase, "state": state_key(state),
          "allocation": allocation, "joint": joint,
          "risk_lower": low_record, "risk_upper": high_record,
          "rhs": rhs, "h": h_record, "value": value})
    return value

def plan(kernel, stop_values, profile, denominator, precision, initial, emit, work):
    """Enumerate the complete grid; also evaluate the chosen feedback policy.
    Returns rigorous bounds in this declared finite model, not a fitted-model
    or real-decoder guarantee. emit must retain every completed record.
    """
    if not callable(emit) or not isinstance(work, Work):
        raise TypeError("explicit recorder and work object required")
    if type(precision) is not int or not 16 <= precision <= 96:
        raise ValueError("frozen reference precision range")
    kernel.validate()
    states = tuple(sorted(kernel.states(), key=lambda s:
                          (s.remaining, s.context, s.progress, s.budget)))
    if not isinstance(stop_values, dict) or set(stop_values) != set(states):
        raise ValueError("STOP table must cover the entire exact finite state space")
    for state in stop_values:
        kernel.validate_state(state)
    stops = {s: exact(stop_values[s]) for s in states}
    m = profile.validate(kernel, stops)
    actions = simplex_grid(kernel.modalities, denominator)
    continuing = sum(kernel.can_continue(s) for s in states)
    maximum_backups = continuing*(len(actions)+1)
    if maximum_backups > MAX_BACKUPS:
        raise ValueError("complete grid/policy enumeration exceeds fixed cap")
    if not isinstance(initial, tuple) or not initial:
        raise ValueError("explicit finite initial conditional mean required")
    if any(not isinstance(pair, tuple) or len(pair) != 2 for pair in initial):
        raise ValueError("initial law shape")
    for s, weight in initial:
        kernel.validate_state(s)
        if exact(weight) < 0:
            raise ValueError("negative initial weight")
    if sum((weight for _, weight in initial), Q(0)) != 1:
        raise ValueError("initial weights must normalize")
    constants = kernel.action_constants()
    diameter = profile.gamma*profile.box+constants["fee_max"]
    tv_constant = diameter+profile.beta*diameter*diameter/2
    action_lipschitz = (tv_constant*constants["law_tv_l1"]+constants["fee_l1"])/m
    radius = min(Q(2), Q(kernel.modalities, denominator))
    cover_per_step, contraction = action_lipschitz*radius, profile.gamma/m
    covers = [Q(0)]
    for _ in range(kernel.horizon):
        covers.append(cover_per_step+contraction*covers[-1])
    emit({"type": "PREFLIGHT", "states": len(states), "grid_actions": len(actions),
          "max_joint_atoms": 2**kernel.modalities*len(kernel.weights[0]),
          "maximum_backups": maximum_backups, "maximum_risk_calls": 2*maximum_backups,
          "initial": [(state_key(s), w) for s, w in initial],
          "profile": vars(profile), "constants": constants, "box": profile.box,
          "action_lipschitz": action_lipschitz, "grid_l1_radius": radius,
          "original_stage_full_box_sufficient_condition": profile.beta*diameter <= 1,
          "original_free_density_lower_bound": 1-profile.beta*diameter,
          "continuous_grid_cover_by_remaining": covers,
          "normal_provider_observation": "EXTERNAL_OWNER_REQUIRED",
          "native_decoder_calls": 0, "neural_forward_calls": 0, "neural_training_calls": 0})
    grid_bounds, policy_bounds, choices = {}, {}, {}
    for s in states:
        stop = stops[s]
        candidates = [(None, (stop, stop))]
        if kernel.can_continue(s):
            for action in actions:
                value = backup(kernel, s, action, grid_bounds, profile,
                               precision, work, emit, "GRID_OPTIMUM")
                candidates.append((action, value))
        chosen_index = max(range(len(candidates)), key=lambda j: (candidates[j][1][0], -j))
        chosen, selected_interval = candidates[chosen_index]
        grid = (max(v[0] for _, v in candidates), max(v[1] for _, v in candidates))
        if chosen is None:
            actual_policy = (stop, stop)
        else:
            actual_policy = backup(kernel, s, chosen, policy_bounds, profile,
                                   precision, work, emit, "FIXED_POLICY")
        if not -profile.box <= actual_policy[0] <= actual_policy[1] <= 0:
            raise ArithmeticError("fixed-policy value box")
        if actual_policy[0] > grid[1]:
            raise ArithmeticError("policy lower exceeds grid optimum upper")
        continuous_upper = min(Q(0), grid[1]+covers[s.remaining])
        row = {"type": "STATE", "state": state_key(s), "stop": stop,
               "chosen": "STOP" if chosen is None else chosen, "grid_value": grid,
               "selected_with_optimal_continuation": selected_interval,
               "fixed_policy_value": actual_policy,
               "local_interval_greedy_gap": grid[1]-selected_interval[0],
               "continuous_optimum_upper": continuous_upper,
               "true_model_policy_gap_upper": continuous_upper-actual_policy[0]}
        grid_bounds[s], policy_bounds[s], choices[s] = grid, actual_policy, chosen
        work.full_state_rows += 1
        emit(row)
    initial_policy = (
        sum((w*policy_bounds[s][0] for s, w in initial), Q(0)),
        sum((w*policy_bounds[s][1] for s, w in initial), Q(0)))
    initial_upper = sum((w*min(Q(0), grid_bounds[s][1]+covers[s.remaining])
                         for s, w in initial), Q(0))
    work.current = {"phase": "COMPLETE"}
    return {"schema": "finite-joint-recursive-ndu-reference-v1",
            "status": "COMPLETE_FINITE_MODEL_BOUNDS",
            "objective": "initial mean of per-node recursive monotone NDU/H",
            "initial_policy_interval": initial_policy,
            "initial_continuous_optimum_upper": initial_upper,
            "initial_policy_gap_upper": initial_upper-initial_policy[0],
            "policy": [{"state": state_key(s),
                        "action": "STOP" if choices[s] is None else choices[s]} for s in states],
            "states": len(states), "grid_actions": len(actions),
            "full_state_rows": work.full_state_rows,
            "maximum_backups": maximum_backups,
            "encoder_population_error": "NOT_ESTABLISHED",
            "real_decoder_joint_law_error": "NOT_ESTABLISHED",
            "actual_planning_cost": "NOT_MEASURED_OR_INCLUDED",
            "original_recursive_objective_equal_by_full_box_condition": profile.beta*diameter <= 1,
            "whole_episode_single_risk_equivalence": False,
            "global_neural_parameter_optimality": False}
