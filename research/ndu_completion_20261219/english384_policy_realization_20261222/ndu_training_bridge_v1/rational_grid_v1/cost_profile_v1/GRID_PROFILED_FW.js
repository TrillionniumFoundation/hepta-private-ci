"use strict";

/* Curved profile search. No numerical entry is invoked on source loading. */
function solveGridProfiledTraining(input) {
  const R = createFlooredCvArithmetic();
  const {ZERO: Z, ONE: O, make, cmp, add, sub, mul, min, text, mid} = R;
  const hard = Object.freeze({iterations: 8, line_bisections: 12, history_bytes: 1048576});
  let limits = {iterations: 8, line_bisections: 12, history_bytes: 262144};
  const work = {
    accepted_history_evaluations: 0, profile_attempts: 0, coordinates_returns: 0,
    joint_value_attempts: 0, joint_value_returns: 0, profile_returns: 0,
    initial_profile_attempts: 0, initial_profile_returns: 0,
    t_updates: 0, line_searches: 0, trial_attempts: 0, trial_returns: 0,
    bisections: 0, history_bytes: 0, trial_ledger_bytes: 0,
    cache_lookups: 0, cache_hits: 0, cache_misses: 0,
    cached_endpoint_reuses: 0, cache_stores: 0
  };
  const state = {
    domain_validated: false, input: null, baseline: null, candidate: null,
    lower_bound: null, upper_bound: null, last_complete: null,
    pending_profile: null, last_returned_profile: null,
    pending_evaluation: null, pending_step: null, history: [],
    trial_return_ledger: [], bracket_cache: null, cache_objective_key: null
  };
  let P = null, best = null, bestValue = Z, upper = null;
  let cache = null, objectiveKey = null;
  class IterationStop extends Error {}
  const invariant = (yes, why) => { if (!yes) throw new Error(why); };
  const finish = (status, reason = null) => ({
    schema: "hepta.grid-profiled-training-fw.v1", status, reason,
    solved: status === "optimal_within_tolerance", ...state,
    limits: {algorithm: {...limits}, hard, arithmetic: R.limits},
    work: {...work}, arithmetic_work: R.snapshot(),
    initial_eta_is_free_input: false, statistical_coverage_verified: false,
    objective_scope: "grid_corrected_conservative_guarantee_with_separate_no_op",
    selected_decision: state.candidate === null ? null : state.candidate.decision,
    actual_parameter_rounding_verified: false, coefficient_bounds_verified: false,
    model_calls: 0, RNG_calls: 0, H_calls: 0
  });
  function returnedProfile(t, context) {
    work.profile_attempts += 1;
    const initial = context.kind === "iteration" && context.iteration === 0;
    if (initial) work.initial_profile_attempts += 1;
    state.pending_profile = {context, stage: "coordinates_started", t: t.map(text)};
    const location = P.coordinates(t), packedLocation = P.packCoordinates(location);
    work.coordinates_returns += 1;
    state.pending_profile = {context, stage: "coordinates_returned", coordinates: packedLocation};
    work.joint_value_attempts += 1;
    const jointValue = P.evaluateJoint(location.point), packedJoint = P.packJoint(jointValue);
    work.joint_value_returns += 1;
    state.pending_profile = {context, stage: "joint_value_returned",
      coordinates: packedLocation, value: packedJoint};
    const rawValue = P.completeProfile(location, jointValue);
    const value = {...rawValue, profile_return_id: work.profile_returns + 1};
    const packed = {...P.pack(value), profile_return_id: value.profile_return_id};
    state.last_returned_profile = {context, value: packed};
    work.profile_returns += 1;
    if (initial) work.initial_profile_returns += 1;
    state.pending_profile = null;
    return {value, packed};
  }
  function packEndpoint(item) {
    return {gamma: text(item.gamma), ...P.pack(item.value),
      profile_return_id: item.value.profile_return_id,
      directional_derivative: text(item.derivative), origin: {...item.origin}};
  }
  function packCache(item) {
    if (item === null) return null;
    return {created_by_iteration: item.iteration,
      key: {objective_key: item.objective, t: item.t.map(text),
        chosen_vertex: item.chosen, vertex: item.vertex.map(text)},
      low: packEndpoint(item.low), high: packEndpoint(item.high)};
  }
  function cachedStart(current, oracle, iteration) {
    work.cache_lookups += 1;
    const report = {status: "started", source_iteration: cache === null ? null : cache.iteration};
    state.pending_step.cache_lookup = report;
    if (cache === null) {
      report.status = "miss";
      report.reason = "empty";
      work.cache_misses += 1;
      return null;
    }
    report.same_previous_step = cache.iteration === iteration - 1;
    report.same_objective = cache.objective === objectiveKey;
    report.same_point = cache.t.length === current.t.length &&
      cache.t.every((x, i) => cmp(x, current.t[i]) === 0);
    report.same_vertex = cache.chosen === oracle.chosen &&
      cache.vertex.every((x, i) => cmp(x, P.vertices[oracle.chosen][i]) === 0);
    if (!(report.same_previous_step && report.same_objective &&
        report.same_point && report.same_vertex)) {
      report.status = "miss";
      report.reason = "key_mismatch";
      work.cache_misses += 1;
      return null;
    }
    state.pending_step.starting_endpoint_records =
      {low: packEndpoint(cache.low), high: packEndpoint(cache.high)};
    report.status = "hit";
    work.cache_hits += 1;
    work.cached_endpoint_reuses += 2;
    return {low: cache.low, high: cache.high};
  }
  function lineSearch(current, oracle, iteration) {
    work.line_searches += 1;
    state.pending_step = {
      from_iteration: iteration, chosen_vertex: oracle.chosen, status: "in_progress",
      curve: "t_affine_z_reprofiled",
      cache_key: {objective_key: objectiveKey, t: current.t.map(text),
        chosen_vertex: oracle.chosen, vertex: P.vertices[oracle.chosen].map(text)},
      cache_lookup: null, starting_endpoint_records: null, endpoint_records: null,
      bracket: {lower: "0", upper: "1", derivative_lower: text(oracle.gap),
        derivative_upper: null, root_bracketed: false},
      bisections: 0, current_trial: null, last_returned_trial: null
    };
    const seed = cachedStart(current, oracle, iteration);
    const direction = P.vertices[oracle.chosen].map((x, i) => sub(x, current.t[i]));
    function trial(gamma) {
      work.trial_attempts += 1;
      state.pending_step.current_trial = {gamma: text(gamma), stage: "constructing"};
      const t = current.t.map((x, i) => add(x, mul(gamma, direction[i])));
      state.pending_step.current_trial = {gamma: text(gamma), stage: "t_returned", t: t.map(text)};
      const returned = returnedProfile(t, {kind: "trial", iteration, gamma: text(gamma)});
      state.pending_step.current_trial = {
        gamma: text(gamma), stage: "profile_returned", value: returned.packed
      };
      const derivative = P.dot(returned.value.profile_gradient, direction);
      const origin = {kind: "trial", iteration, trial_return_id: work.trial_returns + 1,
        profile_return_id: returned.value.profile_return_id};
      const packed = {gamma: text(gamma), ...returned.packed,
        directional_derivative: text(derivative), origin};
      state.pending_step.last_returned_trial = packed;
      state.pending_step.current_trial = null;
      const ledger = {trial_return_id: origin.trial_return_id,
        profile_return_id: origin.profile_return_id, iteration,
        chosen_vertex: oracle.chosen, gamma: text(gamma)};
      state.trial_return_ledger.push(ledger);
      work.trial_ledger_bytes += JSON.stringify(ledger).length + 1;
      work.trial_returns += 1;
      return {gamma, value: returned.value, derivative, origin};
    }
    let low = seed === null ? {gamma: Z, value: current, derivative: oracle.gap,
      origin: {kind: "accepted_iteration", iteration,
        profile_return_id: current.profile_return_id}} : seed.low;
    let high = seed === null ? trial(O) : seed.high, kind;
    state.pending_step.starting_endpoint_records =
      {low: packEndpoint(low), high: packEndpoint(high)};
    invariant(cmp(low.derivative, Z) > 0, "unsolved_profile_has_ascent_direction");
    function recordBracket(rootBracketed) {
      state.pending_step.endpoint_records = {low: packEndpoint(low), high: packEndpoint(high)};
      state.pending_step.bracket = {
        lower: text(low.gamma), upper: text(high.gamma),
        derivative_lower: text(low.derivative), derivative_upper: text(high.derivative),
        lower_value: text(low.value.Psi), upper_value: text(high.value.Psi),
        root_bracketed: rootBracketed
      };
    }
    if (cmp(high.derivative, Z) >= 0) {
      kind = "right_endpoint";
      recordBracket(false);
    } else {
      kind = "stationary_bracket";
      recordBracket(true);
      for (let j = 0; j < limits.line_bisections; j += 1) {
        const middle = trial(mid(low.gamma, high.gamma));
        const sign = cmp(middle.derivative, Z);
        if (sign === 0) { low = middle; high = middle; kind = "stationary_exact"; }
        else if (sign > 0) low = middle;
        else high = middle;
        work.bisections += 1;
        state.pending_step.bisections += 1;
        recordBracket(true);
        if (sign === 0) break;
      }
    }
    const standardGamma = make(2n, BigInt(iteration + 2));
    let standard;
    if (cmp(standardGamma, low.gamma) === 0) standard = low;
    else if (cmp(standardGamma, high.gamma) === 0) standard = high;
    else standard = trial(standardGamma);
    let chosen = {tag: "current", item: {gamma: Z, value: current}};
    for (const candidate of [
      {tag: "lower", item: low}, {tag: "upper", item: high}, {tag: "standard", item: standard}
    ]) {
      if (cmp(candidate.item.value.Psi, chosen.item.value.Psi) > 0) chosen = candidate;
    }
    invariant(cmp(chosen.item.value.Psi, current.Psi) >= 0 &&
      cmp(chosen.item.value.Psi, standard.value.Psi) >= 0, "profile_safeguarded_ascent");
    const retain = state.pending_step.bracket.root_bracketed &&
      cmp(low.gamma, high.gamma) < 0 && cmp(low.derivative, Z) > 0 &&
      cmp(high.derivative, Z) < 0;
    const nextCache = retain ? {iteration, objective: objectiveKey,
      t: current.t.slice(), chosen: oracle.chosen,
      vertex: P.vertices[oracle.chosen].slice(), low, high} : null;
    const packedCache = packCache(nextCache);
    const step = {...state.pending_step, status: "complete", kind,
      cache_write: packedCache,
      initial_value: text(current.Psi), selected_from: chosen.tag,
      selected_gamma: text(chosen.item.gamma), selected_value: text(chosen.item.value.Psi),
      standard_gamma: text(standardGamma), standard_value: text(standard.value.Psi)};
    cache = nextCache;
    state.bracket_cache = packedCache;
    if (cache !== null) work.cache_stores += 1;
    return {t: chosen.item.value.t, step};
  }

  try {
    const requested = input && input.limits !== undefined ? input.limits : {};
    if (requested === null || typeof requested !== "object" || Array.isArray(requested)) {
      throw new GridTrainingInvalid("limits_object");
    }
    for (const key of Object.keys(requested)) {
      if (!Object.hasOwn(hard, key) || !Number.isInteger(requested[key]) ||
          requested[key] < (key === "history_bytes" ? 1 : 0) || requested[key] > hard[key]) {
        throw new GridTrainingInvalid("limits_domain");
      }
    }
    limits = {...limits, ...requested};
    P = createGridProfiledTrainingProblem(input, R, (baseline, normalizedInput) => {
      state.domain_validated = true;
      state.input = normalizedInput;
      state.baseline = baseline;
      state.candidate = baseline;
      state.lower_bound = "0";
      best = baseline;
      bestValue = Z;
    });
    objectiveKey = JSON.stringify(P.publicInput);
    state.cache_objective_key = objectiveKey;
    state.vertices = P.vertices.map((t, i) => ({branch: i, t: t.map(text)}));
    state.joint_vertices = P.jointVertices.map(point => point.map(text));
    if (P.nonpositiveEffectiveGradient) {
      upper = Z;
      state.upper_bound = "0";
      state.no_op_proof = {
        reason: "nonpositive_effective_gradient",
        effective_gradient: P.publicInput.effective_gradient,
        rounding_penalty: P.publicInput.rounding_penalty,
        active_bound_upper: "0",
        scope: "No positive guarantee from this bound; no claim of task unlearnability."
      };
      state.last_complete = {kind: "analytic_no_op", iteration: null,
        lower_bound: "0", upper_bound: "0", gap: "0", candidate: best, current: null};
      return finish("optimal_within_tolerance", "no_positive_grid_bound");
    }
    let t = P.initial, precedingStep = null;
    for (let iteration = 0; iteration <= limits.iterations; iteration += 1) {
      const returned = returnedProfile(t, {kind: "iteration", iteration});
      state.pending_evaluation = {
        iteration, value: returned.packed, preceding_step: precedingStep
      };
      const oracle = P.linearOracle(returned.value);
      const packedOracle = {
        chosen_vertex: oracle.chosen, scores: oracle.scores.map(text),
        linear_gap: text(oracle.gap), active_upper: text(oracle.active_upper),
        point_upper: text(oracle.upper)
      };
      state.pending_evaluation.linear = packedOracle;
      const comparison = cmp(returned.value.Psi, bestValue);
      const replaceBest = comparison > 0;
      const nextBest = replaceBest ? returned.packed : best;
      const nextLower = replaceBest ? returned.value.Psi : bestValue;
      const nextUpper = upper === null ? oracle.upper : min(upper, oracle.upper);
      const gap = sub(nextUpper, nextLower);
      invariant(cmp(nextLower, Z) >= 0 && cmp(gap, Z) >= 0, "profile_global_bounds_consistent");
      state.pending_evaluation.proposed = {
        lower_bound: text(nextLower), upper_bound: text(nextUpper),
        gap: text(gap), candidate: nextBest
      };
      const entry = {
        iteration, current: returned.packed, linear: packedOracle,
        lower_bound: text(nextLower), upper_bound: text(nextUpper), gap: text(gap),
        preceding_step: precedingStep
      };
      const entryBytes = JSON.stringify(entry).length + 1;
      state.pending_evaluation.entry_bytes = entryBytes;
      if (work.history_bytes + entryBytes > limits.history_bytes) {
        throw new IterationStop("history_bytes");
      }
      const converged = cmp(gap, P.tolerance) <= 0;
      best = nextBest;
      bestValue = nextLower;
      upper = nextUpper;
      state.history.push(entry);
      work.history_bytes += entryBytes;
      work.accepted_history_evaluations += 1;
      state.candidate = best;
      state.lower_bound = text(bestValue);
      state.upper_bound = text(upper);
      state.last_complete = {
        iteration, lower_bound: text(bestValue), upper_bound: text(upper),
        gap: text(gap), candidate: best, current: returned.packed
      };
      state.pending_evaluation = null;
      state.pending_step = null;
      if (converged) return finish("optimal_within_tolerance");
      if (iteration === limits.iterations) return finish("budget_exhausted", "iterations");
      const next = lineSearch(returned.value, oracle, iteration);
      t = next.t;
      precedingStep = next.step;
      state.pending_step = next.step;
      work.t_updates += 1;
    }
    throw new Error("unreachable_profile_iteration_exit");
  } catch (error) {
    if (error instanceof GridTrainingInvalid) return finish("invalid_input", error.message);
    if (error instanceof R.BudgetStop || error instanceof IterationStop) {
      return finish("budget_exhausted", error.reason || error.message);
    }
    return finish("internal_error", String(error.message || error).slice(0, 512));
  }
}
