"use strict";

/*
 * Dedicated floor-constrained C(S-M) solver.
 * Dependency: the exact, pinned createFlooredCvArithmetic implementation.
 * Defining this function does not run a solve.
 */
function solveFlooredCv(input, configuration = {}) {
  const R = createFlooredCvArithmetic();
  const {
    ZERO: Z, ONE: O, TWO: T, make, parseInput, cmp, add, sub, mul, div,
    square, min, max, abs, sum, text, mid, sqrtBounds, exactSqrt,
    iadd, isub, imul, intersect, outward, intervalText
  } = R;
  const hard = Object.freeze({
    N: 4, domainSteps: 64, outerSteps: 64, innerSteps: 48,
    precisionLevels: 4, inputPrecisionLevels: 4,
    traceEvents: 4096, traceBytes: 2097152, eventBytes: 65536
  });
  const precisions = [24, 40, 56, 72];
  const inputPrecisions = [0, 16, 32, 64];
  const state = {
    stage: "input", input: null, configuration: null,
    domain_qualified: false, baseline: null, candidate: null,
    certificate: null, domain_evidence: [], beta_domain: null,
    root_box: null, component_box: null, pending: null,
    trace: [], trace_bytes: 0,
    iterations: {domain: 0, outer: 0, inner: 0, input_precision: 0}
  };
  class InputError extends Error {}
  function need(ok, message) { if (!ok) throw new Error(message); }
  function valid(ok, message) { if (!ok) throw new InputError(message); }
  function finish(status, reason) {
    return {
      schema: "hepta.floored-cv-interval-root-result.v1",
      status, reason, domain_qualified: state.domain_qualified,
      input: state.input, configuration: state.configuration,
      baseline: state.baseline, candidate: state.candidate,
      certificate: state.certificate, domain_evidence: state.domain_evidence,
      beta_domain: state.beta_domain, root_box: state.root_box,
      component_box: state.component_box,
      completed_trace: state.trace, pending: state.pending,
      trace_bytes: state.trace_bytes, stage: state.stage,
      iterations: {...state.iterations}, work: R.snapshot(),
      limits: {algorithm: hard, arithmetic: R.limits},
      exact_policy_or_statistical_claim: false
    };
  }
  function begin(kind, data) {
    if (state.trace.length >= hard.traceEvents ||
        state.trace_bytes + hard.eventBytes > hard.traceBytes) {
      throw new R.BudgetStop("trace_capacity_before_operation");
    }
    need(state.pending === null, "unclosed_trace_event");
    state.pending = {index: state.trace.length, kind, ...data};
  }
  function commit(extra = {}) {
    need(state.pending !== null, "missing_trace_event");
    const event = {...state.pending, ...extra, work: R.snapshot()};
    const raw = JSON.stringify(event);
    need(raw.length <= hard.eventBytes, "trace_event_size_bound");
    state.trace.push(event);
    state.trace_bytes += raw.length;
    state.pending = null;
  }
  function positive(x) { return cmp(x, Z) > 0; }
  function width(x) { return sub(x[1], x[0]); }
  function publicValue(q, value) {
    return {q: q.map(text), C: text(value.C), S: text(value.S),
      V: text(value.V), Gamma: text(value.Gamma),
      mass: "1", floor_feasible: true};
  }
  let A, c, l, M, n, L, slack, cmin, cmax, u, cfg;
  let incumbentQ = null, incumbentValue = null, lower = null;
  let alphaBox = null, betaBox = null, alphaHigh = null;
  const tolerance = make(1n, 1048576n);
  const domainWidth = make(1n, 17179869184n);

  function checkQ(q) {
    need(q.length === n && cmp(sum(q), O) === 0, "candidate_mass");
    for (let i = 0; i < n; i += 1) {
      need(cmp(q[i], l[i]) >= 0 && cmp(q[i], u[i]) <= 0, "candidate_floor");
    }
  }
  function objective(q) {
    checkQ(q);
    const C = sum(q.map((x, i) => mul(c[i], x)));
    const S = sum(q.map((x, i) => A[i].n === 0n ? Z : div(A[i], x)));
    const V = sub(S, M);
    need(positive(C) && cmp(V, Z) >= 0, "qualified_objective_domain");
    return {C, S, V, Gamma: mul(C, V)};
  }
  function trial(alpha, beta, precision, kind) {
    begin(kind, {alpha: text(alpha), beta: text(beta), precision,
      components: []});
    const rows = [];
    for (let i = 0; i < n; i += 1) {
      let interval;
      if (A[i].n === 0n) interval = [l[i], l[i]];
      else {
        const denominator = add(alpha, mul(beta, c[i]));
        need(positive(denominator), "trial_positive_denominator");
        const s = sqrtBounds(div(A[i], denominator), precision);
        interval = [max(l[i], s[0]), max(l[i], s[1])];
      }
      rows.push(interval);
      state.pending.components.push(intervalText(interval));
    }
    const F = [sum(rows.map(x => x[0])), sum(rows.map(x => x[1]))];
    state.pending.F = intervalText(F);
    if (kind === "domain") return {F, h: null};
    const C = [sum(rows.map((x, i) => mul(c[i], x[0]))),
               sum(rows.map((x, i) => mul(c[i], x[1])))];
    const S = [sum(rows.map((x, i) => A[i].n === 0n ? Z : div(A[i], x[1]))),
               sum(rows.map((x, i) => A[i].n === 0n ? Z : div(A[i], x[0])))];
    const h = [sub(sub(S[0], M), mul(beta, C[1])),
               sub(sub(S[1], M), mul(beta, C[0]))];
    state.pending.h = intervalText(h);
    return {F, h};
  }

  function inputDomain() {
    begin("input_exact_roots", {roots: []});
    const exact = [];
    for (const a of A) {
      const e = exactSqrt(a);
      exact.push(e);
      state.pending.roots.push(e === null ? null : text(e));
    }
    commit();
    if (exact.every(x => x !== null)) {
      const total = sum(exact);
      const bound = square(total);
      state.domain_evidence.push({kind: "exact", A_sum: text(bound)});
      valid(cmp(M, bound) <= 0, "M_exceeds_squared_root_sum");
      state.domain_qualified = true;
      return {exact, upperSum: total, exactBound: bound};
    }
    for (let k = 0; k < cfg.inputPrecisionLevels; k += 1) {
      state.iterations.input_precision += 1;
      const precision = inputPrecisions[k];
      begin("input_domain_interval", {precision, roots: []});
      const intervals = [];
      for (let i = 0; i < n; i += 1) {
        const x = exact[i] === null ? sqrtBounds(A[i], precision) : [exact[i], exact[i]];
        intervals.push(x);
        state.pending.roots.push(intervalText(x));
      }
      const sums = [sum(intervals.map(x => x[0])), sum(intervals.map(x => x[1]))];
      const bounds = [square(sums[0]), square(sums[1])];
      const evidence = {precision, A_sum: intervalText(bounds)};
      const accepted = cmp(M, bounds[0]) <= 0;
      const rejected = cmp(M, bounds[1]) > 0;
      commit({A_sum: intervalText(bounds), accepted, rejected});
      state.domain_evidence.push(evidence);
      valid(!rejected, "M_exceeds_squared_root_sum");
      if (accepted) {
        state.domain_qualified = true;
        return {exact, upperSum: sums[1], exactBound: null};
      }
    }
    return null;
  }

  function initialBounds(domain) {
    begin("initial_root_bounds", {sqrt_A_over_c: []});
    const parts = [];
    for (let i = 0; i < n; i += 1) {
      const s = sqrtBounds(div(A[i], c[i]), 72);
      parts.push(s[1]);
      state.pending.sqrt_A_over_c.push(intervalText(s));
    }
    alphaHigh = R.gridCeil(square(div(domain.upperSum, slack)));
    const betaHigh = R.gridCeil(square(div(sum(parts), slack)));
    need(cmp(alphaHigh, M) >= 0 && positive(betaHigh), "initial_root_bounds");
    commit({alpha_high: text(alphaHigh), beta_high: text(betaHigh)});
    return betaHigh;
  }

  function findBetaDomain(betaHigh) {
    let box = [Z, betaHigh];
    state.beta_domain = intervalText(box);
    for (let d = 0; d < cfg.domainSteps; d += 1) {
      if (cmp(width(box), domainWidth) <= 0) break;
      state.iterations.domain += 1;
      const probe = mid(box[0], box[1]);
      need(positive(probe), "positive_domain_probe");
      let progressed = false;
      for (let p = 0; p < cfg.precisionLevels; p += 1) {
        const result = trial(M, probe, precisions[p], "domain");
        const old = box;
        let proposed = old;
        let method = "unresolved";
        if (cmp(result.F[0], O) > 0) {
          proposed = [probe, old[1]];
          method = "G_strict_positive";
        } else if (cmp(result.F[1], O) < 0) {
          proposed = [old[0], probe];
          method = "G_strict_negative";
        } else {
          const epsilon = max(abs(sub(result.F[0], O)), abs(sub(result.F[1], O)));
          if (cmp(epsilon, slack) < 0) {
            const denominator = add(M, mul(old[1], cmax));
            need(positive(denominator), "G_residual_denominator");
            const kappa = div(mul(cmin, sub(slack, epsilon)), mul(T, denominator));
            const radius = div(epsilon, kappa);
            proposed = intersect(old, [sub(probe, radius), add(probe, radius)]);
            method = "G_residual";
            state.pending.epsilon = text(epsilon);
            state.pending.kappa = text(kappa);
          }
        }
        box = intersect(old, outward(proposed));
        progressed = cmp(box[0], old[0]) > 0 || cmp(box[1], old[1]) < 0;
        commit({method, beta_domain: intervalText(box), progressed});
        state.beta_domain = intervalText(box);
        if (progressed) break;
      }
      if (!progressed) break;
    }
    return box;
  }

  function inner(beta) {
    const transported = iadd(alphaBox,
      imul([cmin, cmax], isub(betaBox, [beta, beta])));
    let [a, b] = intersect([M, alphaHigh], transported);
    const quarter = div(width(betaBox), make(4n, 1n));
    const middleProbe = cmp(beta, add(betaBox[0], quarter)) >= 0 &&
                        cmp(beta, sub(betaBox[1], quarter)) <= 0;
    const targetWidth = mul(cmin, quarter);
    let last = null;
    for (let iteration = 0; iteration < cfg.innerSteps; iteration += 1) {
      state.iterations.inner += 1;
      const probe = mid(a, b);
      let changed = false;
      for (let p = 0; p < cfg.precisionLevels; p += 1) {
        const result = trial(probe, beta, precisions[p], "inner");
        if (cmp(result.F[0], O) > 0) {
          changed = cmp(probe, a) > 0;
          a = probe;
        } else if (cmp(result.F[1], O) < 0) {
          changed = cmp(probe, b) < 0;
          b = probe;
        } else if (cmp(result.F[0], O) === 0 && cmp(result.F[1], O) === 0) {
          changed = cmp(a, b) !== 0;
          a = probe;
          b = probe;
        }
        const k = [add(a, mul(mul(T, beta), cmin)),
                   add(b, mul(mul(T, beta), cmax))];
        const H = iadd(result.h, imul(k, isub(result.F, [O, O])));
        const sign = cmp(H[0], Z) > 0 ? 1 : cmp(H[1], Z) < 0 ? -1 : 0;
        const narrow = cmp(width(H), targetWidth) <= 0;
        last = {H, alpha: [a, b], precision: precisions[p]};
        commit({alpha_bracket: intervalText([a, b]),
          k: intervalText(k), H: intervalText(H), sign, narrow});
        if (narrow || (sign !== 0 && middleProbe)) return last;
        if (changed) break;
      }
      if (!changed) return last;
    }
    return last;
  }

  function rootComponents() {
    begin("root_components", {
      alpha: intervalText(alphaBox), beta: intervalText(betaBox), components: []
    });
    const rows = [];
    for (let i = 0; i < n; i += 1) {
      let bounds;
      if (A[i].n === 0n) bounds = [l[i], l[i]];
      else {
        const rawLower = add(alphaBox[0], mul(betaBox[0], c[i]));
        const rootOnlyLower = div(A[i], square(u[i]));
        const dlo = max(rawLower, rootOnlyLower);
        const dhi = add(alphaBox[1], mul(betaBox[1], c[i]));
        need(positive(dlo) && cmp(dlo, dhi) <= 0, "root_denominator_box");
        const low = sqrtBounds(div(A[i], dhi), 72)[0];
        const high = sqrtBounds(div(A[i], dlo), 72)[1];
        bounds = [max(l[i], low), min(u[i], max(l[i], high))];
      }
      need(cmp(bounds[0], bounds[1]) <= 0, "root_component_order");
      rows.push(bounds);
      state.pending.components.push(intervalText(bounds));
    }
    const loMass = sum(rows.map(x => x[0]));
    const hiMass = sum(rows.map(x => x[1]));
    need(cmp(loMass, O) <= 0 && cmp(hiMass, O) >= 0, "root_mass_box");
    commit({mass: [text(loMass), text(hiMass)]});
    state.component_box = rows.map(intervalText);
    return rows;
  }

  function feasibleCandidate(rows) {
    begin("feasible_candidate", {components: rows.map(intervalText)});
    const lows = rows.map(x => x[0]);
    const deltas = rows.map(x => sub(x[1], x[0]));
    const rho = sub(O, sum(lows));
    const W = sum(deltas);
    need(cmp(rho, Z) >= 0 && cmp(rho, W) <= 0, "blend_mass_box");
    let q;
    if (W.n === 0n) {
      need(rho.n === 0n, "zero_width_requires_unit_mass");
      q = lows;
    } else {
      q = lows.map((x, i) => add(x, div(mul(rho, deltas[i]), W)));
    }
    for (let i = 0; i < n; i += 1) {
      need(cmp(q[i], rows[i][0]) >= 0 && cmp(q[i], rows[i][1]) <= 0,
           "blended_candidate_in_box");
    }
    const value = objective(q);
    const proposed = publicValue(q, value);
    state.pending.returned_candidate = proposed;
    const improved = cmp(value.Gamma, incumbentValue.Gamma) < 0;
    const selectedQ = improved ? q : incumbentQ;
    const selectedValue = improved ? value : incumbentValue;
    const Clo = max(cmin, sum(rows.map((x, i) => mul(c[i], x[0]))));
    const Slo = sum(rows.map((x, i) => A[i].n === 0n ? Z : div(A[i], x[1])));
    const rootLower = max(Z, max(mul(betaBox[0], square(Clo)),
      mul(Clo, max(Z, sub(Slo, M)))));
    const nextLower = max(lower, rootLower);
    need(cmp(nextLower, selectedValue.Gamma) <= 0, "lower_upper_order");
    const gap = sub(selectedValue.Gamma, nextLower);
    const certificate = {
      lowerGamma: text(nextLower), upperGamma: text(selectedValue.Gamma),
      gap: text(gap), tolerance: text(tolerance),
      lower_sources: {beta_C_squared: text(mul(betaBox[0], square(Clo))),
        C_S_minus_M: text(mul(Clo, max(Z, sub(Slo, M))))},
      exact_optimal_value: gap.n === 0n
    };
    commit({improved, root_lower: text(rootLower), certificate});
    incumbentQ = selectedQ;
    incumbentValue = selectedValue;
    lower = nextLower;
    state.candidate = publicValue(incumbentQ, incumbentValue);
    state.certificate = certificate;
    return cmp(gap, tolerance) <= 0;
  }

  try {
    valid(configuration !== null && typeof configuration === "object" &&
          !Array.isArray(configuration), "configuration_object");
    cfg = {
      domainSteps: 64, outerSteps: 64, innerSteps: 48,
      precisionLevels: 4, inputPrecisionLevels: 4
    };
    for (const key of Object.keys(configuration)) {
      valid(Object.prototype.hasOwnProperty.call(cfg, key), "unknown_configuration");
      const v = configuration[key];
      const lowerLimit = key === "precisionLevels" || key === "inputPrecisionLevels" ? 1 : 0;
      valid(Number.isInteger(v) && v >= lowerLimit && v <= hard[key],
            "configuration_cap");
      cfg[key] = v;
    }
    state.configuration = {...cfg, grid_bits: 40, target_gap: text(tolerance),
      domain_width: text(domainWidth),
      root_precisions: precisions.slice(0, cfg.precisionLevels),
      input_precisions: inputPrecisions.slice(0, cfg.inputPrecisionLevels)};
    valid(input !== null && typeof input === "object" && !Array.isArray(input),
          "input_object");
    valid(Object.keys(input).sort().join(",") === "A,M,c,l", "input_fields");
    valid(Array.isArray(input.A) && Array.isArray(input.c) && Array.isArray(input.l),
          "input_vectors");
    n = input.A.length;
    valid(n >= 1 && n <= hard.N && input.c.length === n && input.l.length === n,
          "input_dimension");
    A = input.A.map(parseInput);
    c = input.c.map(parseInput);
    l = input.l.map(parseInput);
    M = parseInput(input.M);
    valid(A.every(x => cmp(x, Z) >= 0) && A.some(positive), "nonzero_nonnegative_A");
    valid(c.every(positive) && l.every(positive) && cmp(M, Z) >= 0,
          "positive_c_floor_nonnegative_M");
    L = sum(l);
    valid(cmp(L, O) < 0, "floor_sum");
    slack = sub(O, L);
    cmin = c.reduce(min);
    cmax = c.reduce(max);
    u = l.map(x => add(x, slack));
    state.input = {A: A.map(text), c: c.map(text), l: l.map(text), M: text(M)};
    const q0 = l.map(x => add(x, div(slack, make(BigInt(n), 1n))));
    checkQ(q0);
    state.baseline = {q: q0.map(text), mass: "1", floor_feasible: true,
      domain_qualified: false, objective: null};

    state.stage = "input_domain";
    const domain = inputDomain();
    if (domain === null) return finish("domain_unresolved", "M_root_sum_interval");
    incumbentQ = q0;
    incumbentValue = objective(q0);
    lower = Z;
    state.baseline = {q: q0.map(text), mass: "1", floor_feasible: true,
      domain_qualified: true, objective: publicValue(q0, incumbentValue)};
    state.candidate = publicValue(q0, incumbentValue);
    state.certificate = {lowerGamma: "0", upperGamma: text(incumbentValue.Gamma),
      gap: text(incumbentValue.Gamma), tolerance: text(tolerance),
      lower_sources: {nonnegative_variance: "0"},
      exact_optimal_value: incumbentValue.Gamma.n === 0n};
    if (incumbentValue.Gamma.n === 0n) {
      return finish("value_enclosed", "feasible_zero_objective");
    }

    if (domain.exactBound !== null && cmp(M, domain.exactBound) === 0) {
      const total = sum(domain.exact);
      const q = domain.exact.map(x => div(x, total));
      if (q.every((x, i) => cmp(x, l[i]) >= 0)) {
        begin("exact_zero_variance", {q: q.map(text)});
        const value = objective(q);
        need(value.Gamma.n === 0n, "zero_variance_identity");
        commit({Gamma: "0"});
        incumbentQ = q;
        incumbentValue = value;
        state.candidate = publicValue(q, value);
        state.certificate = {lowerGamma: "0", upperGamma: "0", gap: "0",
          tolerance: text(tolerance), lower_sources: {nonnegative_variance: "0"},
          exact_optimal_value: true};
        state.beta_domain = ["0", "0"];
        state.root_box = {alpha: [text(M), text(M)], beta: ["0", "0"]};
        state.component_box = q.map(x => [text(x), text(x)]);
        return finish("value_enclosed", "exact_zero_variance");
      }
    }

    state.stage = "beta_domain";
    const betaHigh = initialBounds(domain);
    const betaDomain = findBetaDomain(betaHigh);
    alphaBox = [M, alphaHigh];
    betaBox = [Z, betaDomain[1]];
    state.root_box = {alpha: intervalText(alphaBox), beta: intervalText(betaBox)};
    state.stage = "root_candidate";
    if (feasibleCandidate(rootComponents())) return finish("value_enclosed", "value_gap");

    state.stage = "outer";
    for (let iteration = 0; iteration < cfg.outerSteps; iteration += 1) {
      state.iterations.outer += 1;
      const probe = min(mid(betaBox[0], betaBox[1]), betaDomain[0]);
      if (M.n === 0n && probe.n === 0n) {
        return finish("budget_exhausted", "normalization_domain_resolution");
      }
      const result = inner(probe);
      if (result === null) return finish("budget_exhausted", "inner_steps");
      begin("outer_update", {probe: text(probe), H: intervalText(result.H),
        alpha_at_probe: intervalText(result.alpha),
        old_alpha: intervalText(alphaBox), old_beta: intervalText(betaBox)});
      const reciprocal = [div(O, cmax), div(O, cmin)];
      const transportedBeta = iadd([probe, probe], imul(result.H, reciprocal));
      let nextBeta = intersect(betaBox, outward(transportedBeta));
      if (cmp(result.H[0], Z) > 0) {
        nextBeta = intersect(nextBeta, outward([probe, nextBeta[1]]));
      } else if (cmp(result.H[1], Z) < 0) {
        nextBeta = intersect(nextBeta, outward([nextBeta[0], probe]));
      }
      nextBeta = intersect(nextBeta, [Z, betaDomain[1]]);
      const transportedAlpha = isub(result.alpha,
        imul([cmin, cmax], isub(nextBeta, [probe, probe])));
      const nextAlpha = intersect(alphaBox, intersect([M, alphaHigh],
        outward(transportedAlpha)));
      const progressed = cmp(nextBeta[0], betaBox[0]) > 0 ||
        cmp(nextBeta[1], betaBox[1]) < 0 ||
        cmp(nextAlpha[0], alphaBox[0]) > 0 ||
        cmp(nextAlpha[1], alphaBox[1]) < 0;
      commit({next_alpha: intervalText(nextAlpha), next_beta: intervalText(nextBeta),
        progressed});
      alphaBox = nextAlpha;
      betaBox = nextBeta;
      state.root_box = {alpha: intervalText(alphaBox), beta: intervalText(betaBox)};
      if (feasibleCandidate(rootComponents())) return finish("value_enclosed", "value_gap");
      if (!progressed) return finish("budget_exhausted", "fixed_grid_or_precision_stagnation");
    }
    return finish("budget_exhausted", "outer_steps");
  } catch (error) {
    if (error instanceof R.BudgetStop) return finish("budget_exhausted", error.reason);
    if (error instanceof InputError || state.stage === "input") {
      return finish("invalid", error.message);
    }
    return finish("internal_error", error.message || "unclassified_error");
  }
}
