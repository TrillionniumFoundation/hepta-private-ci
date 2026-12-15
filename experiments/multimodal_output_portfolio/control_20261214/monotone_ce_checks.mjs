// Self-contained expression module. Evaluate this exact text to obtain the runner.
// No filesystem, network, training, environment mutation, or external packages.
(function makeMonotoneCeRunner() {
  "use strict";
  const sum = xs => xs.reduce((a, b) => a + b, 0);
  const dot = (a, b) => sum(a.map((v, i) => v * b[i]));
  const maxAbs = xs => Math.max(0, ...xs.map(Math.abs));
  const softplus = x => Math.log1p(Math.exp(x));
  const sigmoid = x => 1 / (1 + Math.exp(-x));
  const softmax = (xs, stable) => {
    const shift = stable ? Math.max(...xs) : 0;
    const exps = xs.map(x => Math.exp(x - shift)), total = sum(exps);
    return exps.map(x => x / total);
  };
  function directValue(x) {
    return x.c - x.d * Math.log(sum(x.p.map((p, i) => p * Math.exp(-x.eta * x.u[i])))) / x.eta;
  }
  function stableCe(x) {
    const logs = x.p.map((p, i) => Math.log(p) - x.eta * x.u[i]);
    const peak = Math.max(...logs), exps = logs.map(v => Math.exp(v - peak)), mass = sum(exps);
    return {value: -(peak + Math.log(mass)) / x.eta, q: exps.map(v => v / mass)};
  }
  function model(context, theta, stable) {
    const shared = theta.slice(0, 4);
    const policy = softmax(context.policyBase.map((v, a) => v + dot(context.policyWeights[a], shared)), stable);
    const environment = context.environmentBase.map((row, a) =>
      softmax(row.map((v, o) => v + dot(context.environmentWeights[a][o], shared)), stable));
    const p = policy.flatMap((v, a) => environment[a].map(w => v * w));
    const u = context.utilityBase.map((v, i) => Math.tanh(v + dot(context.utilityWeights[i], shared)));
    const eta = 0.15 + softplus(theta[4] + 0.2 * theta[1]);
    const beta = softplus(theta[5] + 0.1 * theta[2]);
    const dt = 0.05 + 0.2 * softplus(theta[6] + 0.1 * theta[3]);
    const r = 0.4 * Math.tanh(context.runningBase + theta[7] + 0.1 * theta[0]);
    return {p, u, eta, beta, dt, r, c: r * dt, d: Math.exp(-beta * dt), policy, environment};
  }
  function analytic(context, theta, x) {
    const ce = stableCe(x), tiltedMean = dot(ce.q, x.u);
    const gradient = [], omitEta = [], omitProbability = [], scores = [];
    for (let k = 0; k < 8; k += 1) {
      const de = sigmoid(theta[4] + 0.2 * theta[1]) * (k === 4 ? 1 : k === 1 ? 0.2 : 0);
      const db = sigmoid(theta[5] + 0.1 * theta[2]) * (k === 5 ? 1 : k === 2 ? 0.1 : 0);
      const dh = 0.2 * sigmoid(theta[6] + 0.1 * theta[3]) * (k === 6 ? 1 : k === 3 ? 0.1 : 0);
      const t = Math.tanh(context.runningBase + theta[7] + 0.1 * theta[0]);
      const dr = 0.4 * (1 - t * t) * (k === 7 ? 1 : k === 0 ? 0.1 : 0);
      const dc = x.dt * dr + x.r * dh, dd = -x.d * (x.dt * db + x.beta * dh);
      const score = x.p.map((_, i) => {
        if (k >= 4) return 0;
        const a = Math.floor(i / 3), o = i % 3;
        return context.policyWeights[a][k] - dot(x.policy, context.policyWeights.map(row => row[k]))
          + context.environmentWeights[a][o][k]
          - dot(x.environment[a], context.environmentWeights[a].map(row => row[k]));
      });
      const du = x.u.map((v, i) => k < 4 ? (1 - v * v) * context.utilityWeights[i][k] : 0);
      const pathwise = dot(ce.q, du), likelihood = -dot(ce.q, score) / x.eta;
      const preference = (tiltedMean - ce.value) * de / x.eta;
      const outer = dc + ce.value * dd;
      gradient.push(outer + x.d * (pathwise + likelihood + preference));
      omitEta.push(outer + x.d * (pathwise + likelihood));
      omitProbability.push(outer + x.d * (pathwise + preference));
      scores.push(score);
    }
    return {value: x.c + x.d * ce.value, ce: ce.value, q: ce.q, gradient, omitEta, omitProbability, scores};
  }
  function checkContext(context, theta, protocol, random) {
    const x = model(context, theta, true), a = analytic(context, theta, x), h = protocol.difference_step;
    const fd = theta.map((_, k) => {
      const plus = theta.slice(), minus = theta.slice();
      plus[k] += h; minus[k] -= h;
      return (directValue(model(context, plus, false)) - directValue(model(context, minus, false))) / (2 * h);
    });
    const errors = {value_identity: Math.abs(a.value - directValue(model(context, theta, false))),
      full_gradient_fd: maxAbs(a.gradient.map((v, k) => v - fd[k])),
      direct_u_fd: 0, simplex_p_fd: 0, c_d_eta_fd: 0, probability_mass: Math.abs(sum(x.p) - 1),
      tilted_mass: Math.abs(sum(a.q) - 1), score_mass: maxAbs(a.scores.map(v => dot(x.p, v))),
      eta_kl_identity: 0, monotonicity_violation: 0, lipschitz_violation: 0,
      translation_error: 0, bound_violation: 0};
    for (let i = 0; i < 6; i += 1) {
      const up = x.u.slice(), down = x.u.slice();
      up[i] += h; down[i] -= h;
      const numerical = (directValue({...x, u: up}) - directValue({...x, u: down})) / (2 * h);
      errors.direct_u_fd = Math.max(errors.direct_u_fd, Math.abs(numerical - x.d * a.q[i]));
    }
    for (let i = 0; i < 5; i += 1) {
      const up = x.p.slice(), down = x.p.slice();
      up[i] += h; up[5] -= h; down[i] -= h; down[5] += h;
      if (Math.min(...up, ...down) <= 0) throw new Error("Simplex perturbation left its registered interior");
      const numerical = (directValue({...x, p: up}) - directValue({...x, p: down})) / (2 * h);
      const expected = -x.d / x.eta * (a.q[i] / x.p[i] - a.q[5] / x.p[5]);
      errors.simplex_p_fd = Math.max(errors.simplex_p_fd, Math.abs(numerical - expected));
    }
    const etaDerivative = (dot(a.q, x.u) - a.ce) / x.eta;
    const partials = {c: 1, d: a.ce, eta: x.d * etaDerivative};
    for (const key of ["c", "d", "eta"]) {
      const numerical = (directValue({...x, [key]: x[key] + h}) - directValue({...x, [key]: x[key] - h})) / (2 * h);
      errors.c_d_eta_fd = Math.max(errors.c_d_eta_fd, Math.abs(numerical - partials[key]));
    }
    const kl = dot(a.q, a.q.map((v, i) => Math.log(v / x.p[i])));
    errors.eta_kl_identity = Math.abs(etaDerivative + kl / (x.eta * x.eta));
    errors.bound_violation = Math.max(0, x.c + x.d * Math.min(...x.u) - a.value,
      a.value - x.c - x.d * Math.max(...x.u));
    for (let j = 0; j < protocol.pairs_per_context; j += 1) {
      const lifted = x.u.map(v => v + 0.05 + 0.45 * random());
      errors.monotonicity_violation = Math.max(errors.monotonicity_violation, a.value - directValue({...x, u: lifted}));
      const changed = x.u.map(v => v + random() - 0.5);
      const radius = maxAbs(changed.map((v, i) => v - x.u[i]));
      errors.lipschitz_violation = Math.max(errors.lipschitz_violation,
        Math.abs(directValue({...x, u: changed}) - a.value) - x.d * radius);
      const shift = random() - 0.5;
      errors.translation_error = Math.max(errors.translation_error,
        Math.abs(directValue({...x, u: x.u.map(v => v + shift)}) - a.value - x.d * shift));
    }
    const noEtaError = maxAbs(a.omitEta.map((v, k) => v - fd[k]));
    const noProbabilityError = maxAbs(a.omitProbability.map((v, k) => v - fd[k]));
    const pass = Object.entries(errors).every(([key, value]) => Number.isFinite(value) && value <= protocol.tolerances[key]);
    return {status: pass ? "PASS" : "FAIL", theta, probabilities: x.p, utility: x.u, eta: x.eta,
      beta: x.beta, dt: x.dt, c: x.c, d: x.d, value: a.value, ce: a.ce, tilted_probabilities: a.q,
      gradient: a.gradient, independent_definition_fd: fd, minimum_u_partial: Math.min(...a.q) * x.d,
      errors, negative_controls: {
        omit_eta_direct: {gradient: a.omitEta, maximum_error: noEtaError, detected: noEtaError > protocol.negative_threshold},
        omit_probability: {gradient: a.omitProbability, maximum_error: noProbabilityError, detected: noProbabilityError > protocol.negative_threshold}}};
  }
  return function runMonotoneCeChecks(protocol) {
    if (protocol.schema !== "hepta.monotone-ce.protocol.v1" || protocol.parameter_count !== 8
        || protocol.actions !== 2 || protocol.environment_outcomes !== 3) throw new Error("Unsupported frozen profile");
    let state = protocol.seed >>> 0;
    function random() {
      state = (state + 0x6D2B79F5) >>> 0;
      let t = state;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    }
    const vector = (n, scale) => Array.from({length: n}, () => (2 * random() - 1) * scale);
    const records = [];
    for (let index = 0; index < protocol.contexts; index += 1) {
      const context = {policyBase: vector(2, 0.3), policyWeights: [vector(4, 0.7), vector(4, 0.7)],
        environmentBase: [vector(3, 0.3), vector(3, 0.3)],
        environmentWeights: Array.from({length: 2}, () => Array.from({length: 3}, () => vector(4, 0.7))),
        utilityBase: vector(6, 0.4), utilityWeights: Array.from({length: 6}, () => vector(4, 0.7)),
        runningBase: vector(1, 0.3)[0]};
      const theta = vector(8, 0.5);
      try {
        records.push({context: index, ...checkContext(context, theta, protocol, random)});
      } catch (error) {
        records.push({context: index, status: "ERROR", error: String(error)});
      }
    }
    const completed = records.filter(row => row.errors);
    const maxima = Object.fromEntries(Object.keys(protocol.tolerances).map(key =>
      [key, completed.length ? Math.max(...completed.map(row => row.errors[key])) : null]));
    const counts = Object.fromEntries(["omit_eta_direct", "omit_probability"].map(key =>
      [key, completed.filter(row => row.negative_controls[key].detected).length]));
    const lottery = {p: [0.5, 0.5], u: [1, -1], eta: 0.8, c: 0, d: 1};
    const lotteryCe = directValue(lottery), incorrectAverage = 0;
    const lotteryGap = incorrectAverage - lotteryCe;
    const pass = records.every(row => row.status === "PASS") && Object.values(counts).every(n => n >= protocol.minimum_negative_detections)
      && lotteryGap > protocol.negative_threshold;
    return {schema: "hepta.monotone-ce.attempt.v1", status: pass ? "PASS" : "FAIL",
      execution: {runtime: "Pure JavaScript expression module", training_updates: 0, contexts: records.length,
        complete_contexts: completed.length, full_parameter_difference_pairs: completed.length * 8,
        direct_partial_difference_pairs: completed.length * 14, sorting_pairs: completed.length * protocol.pairs_per_context,
        lipschitz_pairs: completed.length * protocol.pairs_per_context, translation_pairs: completed.length * protocol.pairs_per_context},
      maximum_errors: maxima, negative_control_detections: counts, records,
      action_lottery_counterexample: {joint_ce: lotteryCe, incorrectly_averaged_action_ce: incorrectAverage,
        omitted_lottery_risk: lotteryGap, status: lotteryGap > protocol.negative_threshold ? "DETECTED" : "FAIL"},
      scope: "Local derivatives and finite scalar order checks only; no model training, media performance, eta=0 implementation, multi-step solver, or convergence proof."};
  };
})()
