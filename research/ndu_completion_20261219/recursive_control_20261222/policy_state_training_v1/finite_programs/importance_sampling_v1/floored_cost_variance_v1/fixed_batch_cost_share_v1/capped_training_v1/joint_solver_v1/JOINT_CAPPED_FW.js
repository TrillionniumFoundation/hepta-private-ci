"use strict";

/* Source dependencies: bounded arithmetic and JOINT_TRAINING_VALUE.js. */
function solveJointCappedTraining(input) {
  const R = createFlooredCvArithmetic();
  const {ZERO: Z, ONE: O, make, cmp, add, sub, mul, min, max, text, mid} = R;
  const hard = Object.freeze({iterations: 32, line_bisections: 16, history_bytes: 1048576});
  let limits = {iterations: 16, line_bisections: 12, history_bytes: 262144};
  const work = {
    accepted_history_evaluations: 0, value_attempts: 0, value_returns: 0,
    updates: 0, line_searches: 0, trial_attempts: 0, trial_returns: 0,
    bisections: 0, history_bytes: 0
  };
  const state = {
    domain_validated: false, input: null, baseline: null, candidate: null,
    lower_bound: null, upper_bound: null, last_complete: null,
    pending_evaluation: null, pending_step: null, history: []
  };
  let P = null, best = null, bestValue = Z, upper = null;
  class IterationStop extends Error {}
  const invariant = (yes, why) => { if (!yes) throw new Error(why); };
  const finish = (status, reason = null) => ({
    schema: "hepta.joint-capped-training-fw.v1", status, reason,
    solved: status === "optimal_within_tolerance", ...state,
    limits: {algorithm: {...limits}, hard, arithmetic: R.limits},
    work: {...work}, arithmetic_work: R.snapshot(),
    statistical_coverage_verified: false, model_calls: 0, RNG_calls: 0, H_calls: 0
  });
  function returnedValue(point) {
    work.value_attempts += 1;
    const value = P.evaluate(point);
    const packed = P.pack(value);
    work.value_returns += 1;
    return {value, packed};
  }
  function lineSearch(current, oracle, iteration) {
    work.line_searches += 1;
    state.pending_step = {
      from_iteration: iteration, chosen_vertex: oracle.chosen, status: "in_progress",
      bracket: {lower: "0", upper: "1", derivative_lower: text(oracle.gap),
        derivative_upper: null, root_bracketed: false},
      bisections: 0, current_trial: null, last_returned_trial: null
    };
    const direction = P.vertices[oracle.chosen].map((x, i) => sub(x, current.point[i]));
    function trial(gamma) {
      work.trial_attempts += 1;
      state.pending_step.current_trial = {gamma: text(gamma), stage: "constructing"};
      const point = current.point.map((x, i) => add(x, mul(gamma, direction[i])));
      const returned = returnedValue(point);
      state.pending_step.current_trial = {
        gamma: text(gamma), stage: "value_returned", value: returned.packed
      };
      const derivative = P.dot(returned.value.gradient, direction);
      const packed = {gamma: text(gamma), ...returned.packed,
        directional_derivative: text(derivative)};
      state.pending_step.last_returned_trial = packed;
      state.pending_step.current_trial = null;
      work.trial_returns += 1;
      return {gamma, value: returned.value, derivative};
    }
    let low = {gamma: Z, value: current, derivative: oracle.gap};
    let high = trial(O), kind;
    invariant(cmp(low.derivative, Z) > 0, "unsolved_point_has_ascent_direction");
    function recordBracket(rootBracketed) {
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
      cmp(chosen.item.value.Psi, standard.value.Psi) >= 0, "safeguarded_ascent");
    const step = {...state.pending_step, status: "complete", kind,
      initial_value: text(current.Psi), selected_from: chosen.tag,
      selected_gamma: text(chosen.item.gamma), selected_value: text(chosen.item.value.Psi),
      standard_gamma: text(standardGamma), standard_value: text(standard.value.Psi)};
    return {point: chosen.item.value.point, step};
  }

  try {
    const requested = input && input.limits !== undefined ? input.limits : {};
    if (requested === null || typeof requested !== "object" || Array.isArray(requested)) {
      throw new JointTrainingInvalid("limits_object");
    }
    for (const key of Object.keys(requested)) {
      if (!Object.hasOwn(hard, key) || !Number.isInteger(requested[key]) ||
          requested[key] < (key === "history_bytes" ? 1 : 0) || requested[key] > hard[key]) {
        throw new JointTrainingInvalid("limits_domain");
      }
    }
    limits = {...limits, ...requested};
    P = createJointTrainingProblem(input, R, (baseline, normalizedInput) => {
      state.domain_validated = true;
      state.input = normalizedInput;
      state.baseline = baseline;
      state.candidate = baseline;
      state.lower_bound = "0";
      best = baseline;
      bestValue = Z;
    });
    state.vertices = P.vertices.map((point, i) => ({
      ...P.vertexDescriptions[i], point: point.map(text)
    }));
    let point = P.initial, precedingStep = null;
    for (let iteration = 0; iteration <= limits.iterations; iteration += 1) {
      const returned = returnedValue(point);
      state.pending_evaluation = {
        iteration, value: returned.packed, preceding_step: precedingStep
      };
      const oracle = P.linearOracle(returned.value);
      const packedOracle = {
        chosen_vertex: oracle.chosen, scores: oracle.scores.map(text),
        linear_gap: text(oracle.gap), point_upper: text(oracle.upper)
      };
      state.pending_evaluation.linear = packedOracle;
      const comparison = cmp(returned.value.Psi, bestValue);
      const replaceBest = comparison > 0 || (comparison === 0 && best.evaluation !== "full");
      const nextBest = replaceBest ? returned.packed : best;
      const nextLower = replaceBest ? returned.value.Psi : bestValue;
      const nextUpper = upper === null ? oracle.upper : min(upper, oracle.upper);
      const gap = sub(nextUpper, nextLower);
      invariant(cmp(nextLower, Z) >= 0 && cmp(gap, Z) >= 0, "global_bounds_consistent");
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
      point = next.point;
      precedingStep = next.step;
      state.pending_step = next.step;
      work.updates += 1;
    }
    throw new Error("unreachable_iteration_exit");
  } catch (error) {
    if (error instanceof JointTrainingInvalid) return finish("invalid_input", error.message);
    if (error instanceof R.BudgetStop || error instanceof IterationStop) {
      return finish("budget_exhausted", error.reason || error.message);
    }
    return finish("internal_error", String(error.message || error).slice(0, 512));
  }
}
