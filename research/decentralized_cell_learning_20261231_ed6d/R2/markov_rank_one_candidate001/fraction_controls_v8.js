(() => {
  "use strict";
  // Factory construction does not execute a scientific control.
  // The single-run guard belongs to this instance, not every V8 isolate.
  const LIMITS = Object.freeze({
    dimension: 3, groups: 7, semanticSteps: 200000,
    normalizedBits: 512, intermediateBits: 1024, gcdIterations: 2048,
    softwareWallMs: 5000, groupRecordBytes: 8192, outputBytes: 65536
  });
  const SCHEMA = "hepta.markov-rank-one.fraction-v8-results.v1";
  let used = false;
  function run() {
    if (used) return {
      schema: SCHEMA, passed: false, status: "rejected_reuse",
      reason: "This factory instance has consumed its one run.",
      new_scientific_groups_started: 0, automatic_retries: 0
    };
    used = true;
    const started = Date.now();
    let lastClock = started;
    const C = {
      semantic_steps: 0, clock_reads: 1, rational_constructions: 0,
      rational_add_calls: 0, rational_subtract_calls: 0,
      rational_multiply_calls: 0, rational_divide_calls: 0,
      rational_comparisons: 0, gcd_iterations: 0, bigint_bound_checks: 0,
      vector_dots: 0, matrix_products: 0, row_matrix_products: 0,
      baseline_preparations: 0, inverse_identity_checks: 0,
      interval_derivations: 0, irreducibility_checks: 0,
      candidate_calls: 0, candidate_admissions: 0, candidate_failures: 0,
      stationary_oracle_calls: 0, stationary_oracle_successes: 0,
      stationary_oracle_singular_rejections: 0,
      gauss_jordan_pivots: 0, gauss_jordan_eliminations: 0,
      reward_evaluations: 0, quadratic_optimizations: 0,
      holding_rate_evaluations: 0, holding_residual_bound_checks: 0,
      reachability_queries: 0, assertions: 0, expected_rejections: 0,
      groups_started: 0, groups_passed: 0
    };
    const records = [];
    let failed = null;
    let activeObservations = null, activeContext = null;
    function fault(code, message, details) {
      const e = new Error(message);
      e.code = code; e.details = details === undefined ? null : details;
      return e;
    }
    function clock() {
      const now = Date.now(); C.clock_reads += 1;
      if (!Number.isFinite(now) || now < lastClock)
        throw fault("clock_not_monotone", "Date.now moved backwards or became non-finite.");
      lastClock = now;
      if (now - started > LIMITS.softwareWallMs)
        throw fault("software_wall_limit", "Observed software wall limit exceeded.",
          { elapsed_ms: now - started, limit_ms: LIMITS.softwareWallMs });
      return now;
    }
    function step() {
      C.semantic_steps += 1;
      if (C.semantic_steps > LIMITS.semanticSteps)
        throw fault("semantic_step_limit", "Instrumented semantic-step limit exceeded.");
      if ((C.semantic_steps & 63) === 0) clock();
    }
    function check(ok, label, details) {
      step(); C.assertions += 1;
      if (!ok) throw fault("assertion_failed", label, details);
    }
    function bound(n, limit) {
      step(); C.bigint_bound_checks += 1;
      const a = n < 0n ? -n : n;
      if (a.toString(2).length > limit)
        throw fault("bigint_size_limit", "BigInt exceeded its software bit limit.", { limit_bits: limit });
    }
    function integer(n) {
      if (typeof n === "bigint") return n;
      if (typeof n === "number" && Number.isSafeInteger(n)) return BigInt(n);
      throw fault("invalid_integer", "Only BigInt or safe integer literals are admitted.");
    }
    function R(n, d = 1) {
      step(); C.rational_constructions += 1;
      n = integer(n); d = integer(d);
      bound(n, LIMITS.intermediateBits); bound(d, LIMITS.intermediateBits);
      if (d === 0n) throw fault("division_by_zero", "Rational denominator is zero.");
      if (d < 0n) { n = -n; d = -d; }
      if (n === 0n) return Object.freeze({ n: 0n, d: 1n });
      let a = n < 0n ? -n : n, b = d, done = false;
      for (let i = 0; i < LIMITS.gcdIterations; i += 1) {
        step(); C.gcd_iterations += 1;
        if (b === 0n) { done = true; break; }
        const rem = a % b; a = b; b = rem;
      }
      if (!done) throw fault("gcd_iteration_limit", "Bounded Euclidean loop did not finish.");
      n /= a; d /= a;
      bound(n, LIMITS.normalizedBits); bound(d, LIMITS.normalizedBits);
      return Object.freeze({ n, d });
    }
    function add(a, b) {
      step(); C.rational_add_calls += 1;
      return R(a.n * b.d + b.n * a.d, a.d * b.d);
    }
    function sub(a, b) {
      step(); C.rational_subtract_calls += 1;
      return R(a.n * b.d - b.n * a.d, a.d * b.d);
    }
    function mul(a, b) {
      step(); C.rational_multiply_calls += 1;
      return R(a.n * b.n, a.d * b.d);
    }
    function div(a, b) {
      step(); C.rational_divide_calls += 1;
      if (b.n === 0n) throw fault("division_by_zero", "Division by a zero rational.");
      return R(a.n * b.d, a.d * b.n);
    }
    function neg(a) { return R(-a.n, a.d); }
    function cmp(a, b) {
      step(); C.rational_comparisons += 1;
      const l = a.n * b.d, r = b.n * a.d;
      bound(l, LIMITS.intermediateBits); bound(r, LIMITS.intermediateBits);
      return l < r ? -1 : l > r ? 1 : 0;
    }
    function eq(a, b) {
      step(); C.rational_comparisons += 1;
      return a.n === b.n && a.d === b.d;
    }
    function fmt(a) { return a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d); }
    function sv(a) { return a.map(fmt); }
    function sm(a) { return a.map(sv); }
    function V(pairs) {
      return Object.freeze(pairs.map(p => Array.isArray(p) ? R(p[0], p[1]) : R(p)));
    }
    function Mat(rows) { return Object.freeze(rows.map(V)); }
    const ZERO = Object.freeze({ n: 0n, d: 1n });
    const ONE = Object.freeze({ n: 1n, d: 1n });
    const TWO = Object.freeze({ n: 2n, d: 1n });
    function vector(a, n) {
      check(Array.isArray(a) && a.length === n && n >= 1 && n <= LIMITS.dimension, "vector_dimension");
    }
    function square(a) {
      check(Array.isArray(a) && a.length >= 2 && a.length <= LIMITS.dimension, "matrix_dimension");
      const n = a.length;
      for (let i = 0; i < n; i += 1) vector(a[i], n);
      return n;
    }
    function sum(a) {
      let x = ZERO;
      for (let i = 0; i < a.length; i += 1) { step(); x = add(x, a[i]); }
      return x;
    }
    function dot(a, b) {
      step(); C.vector_dots += 1; vector(a, b.length);
      let x = ZERO;
      for (let i = 0; i < a.length; i += 1) { step(); x = add(x, mul(a[i], b[i])); }
      return x;
    }
    function rowTimes(a, M) {
      step(); C.row_matrix_products += 1;
      const n = square(M); vector(a, n);
      const out = [];
      for (let j = 0; j < n; j += 1) {
        step(); let x = ZERO;
        for (let i = 0; i < n; i += 1) x = add(x, mul(a[i], M[i][j]));
        out.push(x);
      }
      return out;
    }
    function identity(n) {
      return Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => i === j ? ONE : ZERO));
    }
    function product(A, B) {
      step(); C.matrix_products += 1;
      const n = square(A); check(square(B) === n, "matrix_product_dimension");
      const out = [];
      for (let i = 0; i < n; i += 1) out.push(rowTimes(A[i], B));
      return out;
    }
    function veq(actual, expected, label) {
      check(actual.length === expected.length, label + "_length");
      for (let i = 0; i < actual.length; i += 1)
        check(eq(actual[i], expected[i]), label,
          { coordinate: i, actual: fmt(actual[i]), expected: fmt(expected[i]) });
    }
    function meq(actual, expected, label) {
      check(actual.length === expected.length, label + "_rows");
      for (let i = 0; i < actual.length; i += 1) veq(actual[i], expected[i], label + "_row_" + i);
    }
    function nonnegative(Q) {
      const n = square(Q);
      for (let i = 0; i < n; i += 1)
        for (let j = 0; j < n; j += 1) if (cmp(Q[i][j], ZERO) < 0) return false;
      return true;
    }
    function positive(Q) {
      const n = square(Q);
      for (let i = 0; i < n; i += 1)
        for (let j = 0; j < n; j += 1) if (cmp(Q[i][j], ZERO) <= 0) return false;
      return true;
    }
    function rowSums(Q) {
      const n = square(Q);
      for (let i = 0; i < n; i += 1) check(eq(sum(Q[i]), ONE), "row_sum_is_one", { row: i });
    }
    function irreducible(Q) {
      step(); C.irreducibility_checks += 1;
      const n = square(Q);
      const reach = Array.from({ length: n }, (_, i) =>
        Array.from({ length: n }, (_, j) => i === j || cmp(Q[i][j], ZERO) > 0));
      for (let k = 0; k < n; k += 1)
        for (let i = 0; i < n; i += 1)
          for (let j = 0; j < n; j += 1) {
            step(); reach[i][j] = reach[i][j] || (reach[i][k] && reach[k][j]);
          }
      for (let i = 0; i < n; i += 1)
        for (let j = 0; j < n; j += 1) if (!reach[i][j]) return false;
      return true;
    }
    function prepare(Q, pi, Z, u, v) {
      step(); C.baseline_preparations += 1;
      const n = square(Q);
      vector(pi, n); vector(u, n); vector(v, n);
      activeContext = { call: "baseline_prepare", dimension: n, u: sv(u), v: sv(v) };
      check(square(Z) === n, "fundamental_dimension");
      rowSums(Q); check(positive(Q), "baseline_strictly_positive");
      check(eq(sum(pi), ONE), "baseline_pi_normalized");
      for (let i = 0; i < n; i += 1) check(cmp(pi[i], ZERO) > 0, "baseline_pi_positive");
      veq(rowTimes(pi, Q), pi, "baseline_pi_stationary");
      if (!eq(sum(v), ZERO)) throw fault("direction_row_sum", "v must sum to zero.");
      const M = [];
      for (let i = 0; i < n; i += 1) {
        const row = [];
        for (let j = 0; j < n; j += 1)
          row.push(add(sub(i === j ? ONE : ZERO, Q[i][j]), pi[j]));
        M.push(row);
      }
      C.inverse_identity_checks += 1;
      meq(product(M, Z), identity(n), "M_times_Z");
      C.inverse_identity_checks += 1;
      meq(product(Z, M), identity(n), "Z_times_M");
      const h = rowTimes(v, Z), a0 = dot(pi, u), alpha = dot(h, u);
      check(eq(sum(h), ZERO), "h_zero_mass");
      return { Q, pi, Z, u, v, n, h, a0, alpha };
    }
    function edited(M, t) {
      const out = [];
      for (let i = 0; i < M.n; i += 1) {
        const row = [];
        for (let j = 0; j < M.n; j += 1)
          row.push(add(M.Q[i][j], mul(t, mul(M.u[i], M.v[j]))));
        out.push(row);
      }
      return out;
    }
    function denominator(M, t) { return sub(ONE, mul(M.alpha, t)); }
    function zFromT(M, t) { return div(t, denominator(M, t)); }
    function tFromZ(M, z) { return div(z, add(ONE, mul(M.alpha, z))); }
    function feasibleInterval(M) {
      step(); C.interval_derivations += 1;
      let lo = null, hi = null;
      for (let i = 0; i < M.n; i += 1) {
        for (let j = 0; j < M.n; j += 1) {
          const e = mul(M.u[i], M.v[j]);
          const sign = cmp(e, ZERO);
          if (sign === 0) continue;
          const endpoint = div(neg(M.Q[i][j]), e);
          if (sign > 0 && (lo === null || cmp(endpoint, lo) > 0)) lo = endpoint;
          if (sign < 0 && (hi === null || cmp(endpoint, hi) < 0)) hi = endpoint;
        }
      }
      return { lo, hi }; // null denotes an unbounded endpoint, never numeric infinity.
    }
    function safeDomain(M, lo, hi) {
      check(cmp(lo, ZERO) <= 0 && cmp(hi, ZERO) >= 0 && cmp(lo, hi) <= 0, "safe_domain_contains_zero");
      check(positive(edited(M, lo)) && positive(edited(M, hi)), "safe_domain_strict_positive_endpoints");
      const dl = denominator(M, lo), dh = denominator(M, hi);
      check(cmp(dl, ZERO) > 0 && cmp(dh, ZERO) > 0, "safe_domain_denominator");
      return { lo: zFromT(M, lo), hi: zFromT(M, hi), tlo: lo, thi: hi,
        denominator_min: cmp(dl, dh) < 0 ? dl : dh };
    }
    // Candidate path: only the frozen baseline pi/Z and the rank-one formula.
    function candidate(M, t) {
      activeContext = { call: "candidate_formula", dimension: M.n, t: fmt(t), alpha: fmt(M.alpha) };
      step(); C.candidate_calls += 1;
      try {
        const Qt = edited(M, t);
        if (!nonnegative(Qt)) throw fault("negative_transition", "Edited kernel contains a negative entry.");
        rowSums(Qt);
        if (!irreducible(Qt)) throw fault("reducible_kernel", "Edited nonnegative kernel is reducible.");
        const d = denominator(M, t);
        if (cmp(d, ZERO) <= 0) throw fault("nonpositive_denominator", "Rank-one denominator is not positive.");
        const z = div(t, d), scale = mul(M.a0, z);
        const pi = M.pi.map((x, i) => add(x, mul(scale, M.h[i])));
        check(eq(sum(pi), ONE), "candidate_normalization");
        for (let i = 0; i < M.n; i += 1) check(cmp(pi[i], ZERO) > 0, "candidate_positive");
        const residual = rowTimes(pi, Qt).map((x, i) => sub(x, pi[i]));
        veq(residual, Array.from({ length: M.n }, () => ZERO), "candidate_stationary_residual");
        C.candidate_admissions += 1;
        return { Qt, pi, d, z, t, residual };
      } catch (e) { C.candidate_failures += 1; throw e; }
    }
    // Independent oracle: solve a fresh transposed stationary system plus mass=1.
    // This function does not receive Z, u, v, t, or the candidate stationary row.
    function stationaryOracle(Q) {
      step(); C.stationary_oracle_calls += 1;
      const n = square(Q), A = [];
      activeContext = { call: "independent_stationary_oracle", kernel: sm(Q) };
      for (let i = 0; i < n - 1; i += 1) {
        const row = [];
        for (let j = 0; j < n; j += 1) row.push(sub(Q[j][i], i === j ? ONE : ZERO));
        row.push(ZERO); A.push(row);
      }
      A.push(Array.from({ length: n + 1 }, () => ONE));
      for (let col = 0; col < n; col += 1) {
        let pivot = -1;
        for (let row = col; row < n; row += 1) {
          step(); if (!eq(A[row][col], ZERO)) { pivot = row; break; }
        }
        if (pivot < 0) {
          C.stationary_oracle_singular_rejections += 1;
          throw fault("stationary_system_singular", "Independent stationary system is singular.", { column: col });
        }
        C.gauss_jordan_pivots += 1;
        const tmp = A[col]; A[col] = A[pivot]; A[pivot] = tmp;
        const scale = A[col][col];
        for (let j = col; j <= n; j += 1) A[col][j] = div(A[col][j], scale);
        for (let row = 0; row < n; row += 1) {
          if (row === col || eq(A[row][col], ZERO)) continue;
          C.gauss_jordan_eliminations += 1;
          const factor = A[row][col];
          for (let j = col; j <= n; j += 1) A[row][j] = sub(A[row][j], mul(factor, A[col][j]));
        }
      }
      const pi = A.map(row => row[n]);
      check(eq(sum(pi), ONE), "oracle_normalized");
      veq(rowTimes(pi, Q), pi, "oracle_stationary");
      C.stationary_oracle_successes += 1;
      return pi;
    }
    function audited(M, t) {
      const got = candidate(M, t);
      const direct = stationaryOracle(got.Qt);
      veq(got.pi, direct, "candidate_vs_independent_oracle");
      observe("candidate_oracle_agreement", {
        t: fmt(t), alpha: fmt(M.alpha), kernel: sm(got.Qt),
        pi: sv(got.pi), oracle_pi: sv(direct), denominator: fmt(got.d),
        stationary_residual: sv(got.residual)
      });
      return got;
    }
    function reward(pi, f) {
      step(); C.reward_evaluations += 1; return dot(pi, f);
    }
    function expectReject(code, action) {
      let captured = null;
      try { action(); } catch (e) { captured = e; }
      if (captured === null) throw fault("expected_rejection_missing", "Expected rejection did not occur.", { expected: code });
      if (captured.code !== code) throw captured;
      C.expected_rejections += 1;
      check(true, "expected_rejection_" + code);
      observe("expected_rejection", { code, context: activeContext, details: captured.details });
      return { rejected: true, code };
    }
    function coefficients(M, f) {
      return { base: reward(M.pi, f), slope: mul(M.a0, dot(M.h, f)) };
    }
    function targetReachability(M, rewards, targets, domain) {
      step(); C.reachability_queries += 1;
      check(rewards.length === targets.length && rewards.length <= 3, "target_dimensions");
      let common = null;
      const required = [];
      for (let k = 0; k < rewards.length; k += 1) {
        const c = coefficients(M, rewards[k]), delta = sub(targets[k], c.base);
        if (eq(c.slope, ZERO)) {
          if (!eq(delta, ZERO))
            return { reachable: false, reason: "zero_response_target", coordinate: k, required };
          required.push("any");
          continue;
        }
        const z = div(delta, c.slope); required.push(fmt(z));
        if (common !== null && !eq(z, common))
          return { reachable: false, reason: "inconsistent_scalar_targets", coordinate: k, required };
        common = z;
      }
      if (common === null) common = ZERO;
      const within = cmp(common, domain.lo) >= 0 && cmp(common, domain.hi) <= 0;
      return { reachable: within, reason: within ? "reachable" : "outside_safe_interval",
        z: fmt(common), required };
    }
    // Diagonal nonnegative weights are the fixed finite subset exercised here.
    function quadratic(M, rewards, targets, weights, lambda, domain) {
      step(); C.quadratic_optimizations += 1;
      const m = rewards.length;
      check(m >= 1 && m <= 3 && targets.length === m && weights.length === m, "quadratic_dimensions");
      check(cmp(lambda, ZERO) >= 0, "quadratic_lambda_nonnegative");
      const coeff = rewards.map(f => coefficients(M, f));
      let A = lambda, B = ZERO;
      for (let k = 0; k < m; k += 1) {
        check(cmp(weights[k], ZERO) >= 0, "quadratic_weight_nonnegative");
        A = add(A, mul(weights[k], mul(coeff[k].slope, coeff[k].slope)));
        B = add(B, mul(weights[k], mul(coeff[k].slope, sub(targets[k], coeff[k].base))));
      }
      let z = ZERO, status = "constant_objective";
      if (!eq(A, ZERO)) {
        z = div(B, A); status = "quadratic_optimum";
        if (cmp(z, domain.lo) < 0) z = domain.lo;
        if (cmp(z, domain.hi) > 0) z = domain.hi;
      } else check(eq(B, ZERO), "zero_curvature_has_zero_linear_term");
      const gradient = sub(mul(A, z), B);
      if (eq(domain.lo, domain.hi)) check(eq(z, domain.lo), "singleton_domain");
      else if (eq(z, domain.lo)) check(cmp(gradient, ZERO) >= 0, "lower_bound_KKT");
      else if (eq(z, domain.hi)) check(cmp(gradient, ZERO) <= 0, "upper_bound_KKT");
      else check(eq(gradient, ZERO), "interior_KKT");
      function objective(at) {
        let out = div(mul(lambda, mul(at, at)), TWO);
        for (let k = 0; k < m; k += 1) {
          const residual = sub(add(coeff[k].base, mul(coeff[k].slope, at)), targets[k]);
          out = add(out, div(mul(weights[k], mul(residual, residual)), TWO));
        }
        return out;
      }
      const loss = objective(z), noUpdateLoss = objective(ZERO);
      check(cmp(loss, noUpdateLoss) <= 0, "same_objective_not_worse_than_no_update");
      // Independent stationary oracle is used for the final selected parameter.
      const got = audited(M, tFromZ(M, z));
      let directLoss = div(mul(lambda, mul(z, z)), TWO);
      for (let k = 0; k < m; k += 1) {
        const residual = sub(reward(got.pi, rewards[k]), targets[k]);
        directLoss = add(directLoss, div(mul(weights[k], mul(residual, residual)), TWO));
      }
      check(eq(loss, directLoss), "quadratic_objective_matches_direct_stationary_reward");
      return { z, t: got.t, pi: got.pi, A, B, gradient, loss, noUpdateLoss, status };
    }
    function qSummary(q) {
      return { status: q.status, z: fmt(q.z), t: fmt(q.t), pi: sv(q.pi),
        curvature: fmt(q.A), linear: fmt(q.B), kkt_gradient: fmt(q.gradient),
        objective: fmt(q.loss), no_update_objective: fmt(q.noUpdateLoss) };
    }
    function baseA(u) {
      return prepare(Mat([[[3,4],[1,4]],[[1,2],[1,2]]]),
        V([[2,3],[1,3]]), Mat([[[10,9],[-1,9]],[[-2,9],[11,9]]]),
        u || V([1,0]), V([-1,1]));
    }
    function baseB(u) {
      return prepare(Mat([[[1,2],[1,2]],[[1,2],[1,2]]]),
        V([[1,2],[1,2]]), Mat([[1,0],[0,1]]),
        u || V([1,0]), V([-1,1]));
    }
    function baseC() {
      return prepare(Mat([[[1,3],[1,3],[1,3]],[[1,3],[1,3],[1,3]],[[1,3],[1,3],[1,3]]]),
        V([[1,3],[1,3],[1,3]]), Mat([[1,0,0],[0,1,0],[0,0,1]]),
        V([1,0,0]), V([-1,1,0]));
    }
    function group1() {
      const M = baseA(), f = V([0,1]), interval = feasibleInterval(M);
      check(eq(interval.lo, R(-1,4)) && eq(interval.hi, R(3,4)), "exact_nonnegative_interval_A");
      const domain = safeDomain(M, R(-1,8), R(1,2));
      check(eq(domain.lo, R(-3,20)) && eq(domain.hi, R(3,10)), "exact_z_interval_A");
      check(eq(domain.denominator_min, R(5,6)), "exact_denominator_margin_A");
      const points = V([[-1,8],0,[3,14],[1,4],[1,2]]), rows = [];
      for (let i = 0; i < points.length; i += 1) {
        const got = audited(M, points[i]), eta = reward(got.pi, f);
        const directTwoState = div(add(R(1,4), points[i]), add(R(3,4), points[i]));
        check(eq(eta, directTwoState), "two_state_closed_form_crosscheck");
        rows.push({ t: fmt(got.t), z: fmt(got.z), denominator: fmt(got.d),
          pi: sv(got.pi), eta: fmt(eta), stationary_residual: sv(got.residual) });
      }
      const exact = quadratic(M, [f], V([[1,2]]), V([1]), ZERO, domain);
      check(eq(exact.z, R(3,16)) && eq(exact.t, R(1,4)), "exact_target_solution");
      const regularized = quadratic(M, [f], V([[1,2]]), V([1]), R(8,81), domain);
      check(eq(regularized.z, R(1,6)) && eq(regularized.t, R(3,14)), "regularized_solution");
      check(eq(reward(regularized.pi, f), R(13,27)), "regularized_reward");
      const clipped = quadratic(M, [f], V([[3,4]]), V([1]), ZERO, domain);
      check(eq(clipped.t, R(1,2)) && eq(reward(clipped.pi, f), R(3,5)), "unreachable_target_clipped");
      return { nonnegative_t_interval: [fmt(interval.lo),fmt(interval.hi)],
        safe_z_interval: [fmt(domain.lo),fmt(domain.hi)],
        denominator_min: fmt(domain.denominator_min), rows,
        exact_target: qSummary(exact), regularized: qSummary(regularized),
        unreachable_target: qSummary(clipped) };
    }
    function group2() {
      const M = baseA(), domain = safeDomain(M, R(-1,8), R(1,2));
      const rewards = [V([0,1]), V([1,3])], targets = V([[1,2],2]);
      const reach = targetReachability(M, rewards, targets, domain);
      check(reach.reachable && reach.z === "3/16", "same_chain_two_target_reachability");
      const optimum = quadratic(M, rewards, targets, V([1,1]), ZERO, domain);
      check(eq(optimum.t, R(1,4)) && eq(optimum.loss, ZERO), "same_chain_multitask_zero_loss");
      const negative = targetReachability(M, [V([1,0]),V([0,1])], V([[3,4],[1,2]]), domain);
      check(!negative.reachable && negative.reason === "inconsistent_scalar_targets", "incompatible_multitask_targets_rejected");
      return { reachable: reach, optimum: qSummary(optimum),
        incompatible_targets: negative, reason_scope: "one fixed direction on one fixed chain" };
    }
    function group3() {
      const M = baseA(V([1,-2]));
      check(eq(M.a0, ZERO) && eq(M.alpha, R(-4)), "zero_average_response_coefficients");
      const interval = feasibleInterval(M);
      check(eq(interval.lo, R(-1,4)) && eq(interval.hi, R(1,4)), "zero_response_interval");
      const rows = [];
      for (const t of V([[-1,8],0,[1,8]])) {
        const got = audited(M, t); veq(got.pi, V([[2,3],[1,3]]), "unchanged_stationary_row");
        rows.push({ t: fmt(t), pi: sv(got.pi), one_step_1_to_2: fmt(got.Qt[0][1]) });
      }
      const changed = edited(M, R(1,8));
      check(eq(changed[0][1], R(3,8)) && !eq(changed[0][1], M.Q[0][1]), "transient_change_without_average_change");
      const boundaryT = R(-1,4), boundary = edited(M, boundaryT);
      meq(boundary, Mat([[1,0],[0,1]]), "singular_boundary_is_identity");
      check(nonnegative(boundary) && !irreducible(boundary), "singular_boundary_reducible");
      check(eq(denominator(M, boundaryT), ZERO), "singular_boundary_denominator_zero");
      const rejected = expectReject("reducible_kernel", () => candidate(M, boundaryT));
      const oracleRejected = expectReject("stationary_system_singular", () => stationaryOracle(boundary));
      const z = zFromT(M, R(-1,8)), az = mul(M.alpha, z), onePlus = add(ONE, az);
      const squareOnePlus = mul(onePlus, onePlus);
      const curvature = div(sub(ONE, mul(TWO, az)), mul(squareOnePlus, squareOnePlus));
      check(eq(z, R(-1,4)) && eq(curvature, R(-1,16)), "physical_t_penalty_is_nonconvex_in_z");
      const tPenalty = div(mul(R(-1,8),R(-1,8)),TWO), zPenalty = div(mul(z,z),TWO);
      check(eq(tPenalty,R(1,128)) && eq(zPenalty,R(1,32)) && !eq(tPenalty,zPenalty), "penalties_not_interchangeable");
      const domain = safeDomain(M, R(-1,8), R(1,8));
      const constant = quadratic(M, [V([0,1])], V([[3,4]]), V([1]), ZERO, domain);
      check(constant.status === "constant_objective" && eq(constant.t,ZERO), "constant_objective_keeps_no_update");
      return { rows, singular_boundary: sm(boundary), rejected, oracle_rejected: oracleRejected,
        z:fmt(z), physical_t_penalty_second_derivative:fmt(curvature),
        t_penalty:fmt(tPenalty), z_penalty:fmt(zPenalty), constant_objective:qSummary(constant) };
    }
    function group4() {
      const A = baseA(), B = baseB(), f = V([0,1]), t = R(1,4);
      safeDomain(A,R(-1,8),t); safeDomain(B,R(-1,8),t);
      const ca = coefficients(A,f), cb = coefficients(B,f);
      check(!eq(A.alpha,B.alpha) && !eq(ca.slope,ZERO) && !eq(cb.slope,ZERO), "distinct_nonconstant_denominators");
      const ga = audited(A,t), gb = audited(B,t);
      const truth = reward(gb.pi,f);
      const wrong = add(cb.base,mul(cb.slope,ga.z));
      const corrected = add(cb.base,div(mul(cb.slope,ga.z),
        add(ONE,mul(sub(A.alpha,B.alpha),ga.z))));
      check(eq(truth,R(3,5)) && eq(wrong,R(19,32)), "different_context_wrong_shared_z_values");
      check(eq(sub(truth,wrong),R(1,160)) && eq(corrected,truth), "different_context_mobius_correction");
      return { shared_t:fmt(t), alpha_A:fmt(A.alpha), alpha_B:fmt(B.alpha),
        z_A:fmt(ga.z), z_B:fmt(gb.z), true_eta_B:fmt(truth),
        incorrect_shared_z_eta_B:fmt(wrong), exact_difference:fmt(sub(truth,wrong)),
        corrected_eta_B:fmt(corrected), common_linear_z_admitted:false };
    }
    function group5() {
      const M = baseC(), interval = feasibleInterval(M);
      check(eq(interval.lo,R(-1,3)) && eq(interval.hi,R(1,3)), "three_state_interval");
      const domain = safeDomain(M,R(-1,4),R(1,4));
      const got = audited(M,R(1,5));
      veq(got.pi,V([[5,18],[7,18],[1,3]]),"three_state_stationary_row");
      const rewards = [V([0,1,0]),V([1,2,0])], targets = V([[7,18],[19,18]]);
      const reach = targetReachability(M,rewards,targets,domain);
      check(reach.reachable && reach.z === "1/6","three_state_compatible_targets");
      for (let k=0;k<2;k+=1) check(eq(reward(got.pi,rewards[k]),targets[k]),"three_state_actual_reward");
      const bad = targetReachability(M,[V([0,1,0]),V([0,0,1])],V([[2,5],[2,5]]),domain);
      check(!bad.reachable && bad.reason === "zero_response_target","three_state_unreachable_but_normalizable_target");
      const feasibleTargetDistribution = V([[1,5],[2,5],[2,5]]);
      check(eq(sum(feasibleTargetDistribution),ONE),"negative_target_is_a_valid_distribution");
      for (const x of feasibleTargetDistribution) check(cmp(x,ZERO)>0,"negative_target_distribution_positive");
      const endpoints = [];
      for (const t of [interval.lo,interval.hi]) {
        const edge = audited(M,t);
        check(nonnegative(edge.Qt) && !positive(edge.Qt),"three_state_endpoint_has_zero_entry");
        endpoints.push({t:fmt(t),pi:sv(edge.pi),denominator:fmt(edge.d)});
      }
      return {t:fmt(got.t),z:fmt(got.z),pi:sv(got.pi),positive_targets:reach,
        unreachable_targets:bad,valid_target_distribution:sv(feasibleTargetDistribution),endpoints};
    }
    function group6() {
      const P = baseB(V([1,-1])), edge = audited(P,R(1,2));
      meq(edge.Qt,Mat([[0,1],[1,0]]),"periodic_endpoint_swap_matrix");
      check(eq(edge.d,R(2)) && !positive(edge.Qt),"periodic_endpoint_denominator");
      const mu0=V([1,0]),mu1=rowTimes(mu0,edge.Qt),mu2=rowTimes(mu1,edge.Qt);
      veq(mu1,V([0,1]),"periodic_odd_distribution"); veq(mu2,mu0,"periodic_even_distribution");
      check(!eq(mu1[0],mu2[0]),"instantaneous_distribution_does_not_converge_in_this_cycle");
      const average=mu0.map((x,i)=>div(add(x,mu1[i]),TWO));
      veq(average,edge.pi,"two_step_cesaro_average");
      const A=baseA(),left=R(-1,4),reducible=edited(A,left);
      check(nonnegative(reducible) && !irreducible(reducible),"reducible_nonzero_denominator_endpoint");
      check(eq(denominator(A,left),R(2,3)),"reducible_endpoint_denominator_not_necessarily_zero");
      const leftRejected=expectReject("reducible_kernel",()=>candidate(A,left));
      veq(stationaryOracle(reducible),V([1,0]),"reducible_endpoint_can_have_unique_stationary_row");
      const right=audited(A,R(3,4));
      check(eq(reward(right.pi,V([0,1])),R(2,3)),"full_irreducible_range_reward_maximum");
      const outside=expectReject("negative_transition",()=>candidate(A,ONE));
      const badDirection=expectReject("direction_row_sum",()=>
        prepare(A.Q,A.pi,A.Z,A.u,V([1,1])));
      return {periodic_kernel:sm(edge.Qt),stationary:sv(edge.pi),
        denominator:fmt(edge.d),odd:sv(mu1),even:sv(mu2),two_step_average:sv(average),
        instantaneous_convergence_claim:false,reducible_nonzero_denominator:leftRejected,
        negative_transition:outside,bad_row_sum_direction:badDirection};
    }
    function minimum(values) {
      check(values.length>0 && values.length<=18,"bounded_minimum_input");
      let x=values[0];
      for(let i=1;i<values.length;i+=1) if(cmp(values[i],x)<0) x=values[i];
      return x;
    }
    function maximum(values) {
      check(values.length>0 && values.length<=18,"bounded_maximum_input");
      let x=values[0];
      for(let i=1;i<values.length;i+=1) if(cmp(values[i],x)>0) x=values[i];
      return x;
    }
    function span(values) { return sub(maximum(values),minimum(values)); }
    function l1(values) { return sum(values.map(x=>cmp(x,ZERO)<0?neg(x):x)); }
    function rateRatio(pi,r,tau) {
      step(); C.holding_rate_evaluations+=1;
      vector(r,pi.length); vector(tau,pi.length);
      if(!eq(sum(pi),ONE) || pi.some(x=>cmp(x,ZERO)<0))
        throw fault("invalid_probability_row","Rate estimate requires a normalized nonnegative row.");
      if(tau.some(x=>cmp(x,ZERO)<=0))
        throw fault("nonpositive_holding_time","Every fixed holding time must be positive.");
      return div(reward(pi,r),reward(pi,tau));
    }
    function holdingResponse(M,r,tau) {
      const rc=coefficients(M,r),tc=coefficients(M,tau);
      const eta0=rateRatio(M.pi,r,tau),beta=div(tc.slope,tc.base);
      const k=div(sub(rc.slope,mul(eta0,tc.slope)),tc.base);
      return {r0:rc.base,s0:tc.base,cr:rc.slope,cs:tc.slope,eta0,beta,k,
        alpha:sub(M.alpha,beta)};
    }
    function rateErrorBound(Q,piHat,r,tau,epsilon) {
      step(); C.holding_residual_bound_checks+=1;
      const n=square(Q);
      rowSums(Q);
      rateRatio(piHat,r,tau);
      check(cmp(epsilon,ZERO)>0 && cmp(mul(R(n),epsilon),ONE)<=0,"positive_epsilon_contract");
      for(let i=0;i<n;i+=1)
        for(let j=0;j<n;j+=1) check(cmp(Q[i][j],epsilon)>=0,"actual_entries_above_epsilon");
      const ratios=r.map((x,i)=>div(x,tau[i]));
      const rhoLo=minimum(ratios),rhoHi=maximum(ratios);
      const lowSpan=span(r.map((x,i)=>sub(x,mul(rhoLo,tau[i]))));
      const highSpan=span(r.map((x,i)=>sub(x,mul(rhoHi,tau[i]))));
      const Mbound=maximum([lowSpan,highSpan]),tauMin=minimum(tau);
      const residual=rowTimes(piHat,Q).map((x,i)=>sub(x,piHat[i]));
      const residualNorm=l1(residual);
      const limit=div(mul(Mbound,residualNorm),mul(TWO,mul(tauMin,mul(R(n),epsilon))));
      return {rhoLo,rhoHi,lowSpan,highSpan,Mbound,tauMin,residual,residualNorm,limit};
    }
    function group7() {
      const M=baseA(),r=V([0,1]),tau=V([1,2]);
      const H=holdingResponse(M,r,tau);
      check(eq(H.r0,R(1,3)) && eq(H.s0,R(4,3)),"holding_baseline_totals");
      check(eq(H.cr,R(8,9)) && eq(H.cs,R(8,9)),"holding_response_totals");
      check(eq(H.eta0,R(1,4)) && eq(H.beta,R(2,3)) &&
        eq(H.alpha,R(-2)) && eq(H.k,R(1,2)),"holding_mobius_coefficients");
      const domain=safeDomain(M,R(-1,8),R(1,2));
      const rows=[];
      let middle=null;
      for(const t of V([[-1,8],[1,4],[1,2]])) {
        const got=audited(M,t);
        const w=div(t,sub(ONE,mul(H.alpha,t)));
        const composed=div(got.z,add(ONE,mul(H.beta,got.z)));
        const truth=rateRatio(got.pi,r,tau),formula=add(H.eta0,mul(H.k,w));
        check(eq(w,composed) && eq(truth,formula),"holding_rate_matches_composed_coordinate");
        check(cmp(sub(ONE,mul(H.alpha,t)),ZERO)>0,"holding_denominator_positive");
        rows.push({t:fmt(t),z:fmt(got.z),w:fmt(w),per_step:fmt(reward(got.pi,r)),
          mean_holding:fmt(reward(got.pi,tau)),per_unit_time:fmt(truth)});
        if(eq(t,R(1,4))) middle=got;
      }
      check(middle!==null,"holding_middle_case_recorded");
      const wLo=div(domain.tlo,sub(ONE,mul(H.alpha,domain.tlo)));
      const wHi=div(domain.thi,sub(ONE,mul(H.alpha,domain.thi)));
      check(eq(wLo,R(-1,6)) && eq(wHi,R(1,4)),"holding_safe_w_interval");
      const targetW=div(sub(R(1,3),H.eta0),H.k);
      const targetT=div(targetW,add(ONE,mul(H.alpha,targetW)));
      check(eq(targetW,R(1,6)) && eq(targetT,R(1,4)),"holding_exact_target");
      const impossibleW=div(sub(R(1,2),H.eta0),H.k);
      check(cmp(impossibleW,wHi)>0,"holding_target_outside_safe_interval");
      const piHat=V([[2,3],[1,3]]);
      const endpointValues=edited(M,domain.tlo).flat().concat(edited(M,domain.thi).flat());
      const commonEpsilon=minimum(endpointValues);
      check(eq(commonEpsilon,R(1,8)),"holding_uniform_epsilon_from_safe_endpoints");
      const cert=rateErrorBound(middle.Qt,piHat,r,tau,commonEpsilon);
      const exactEta=rateRatio(middle.pi,r,tau),estimatedEta=rateRatio(piHat,r,tau);
      const actualError=l1([sub(estimatedEta,exactEta)]);
      check(eq(exactEta,R(1,3)) && eq(estimatedEta,R(1,4)) &&
        eq(actualError,R(1,12)),"holding_actual_rate_error");
      check(eq(cert.Mbound,ONE) && eq(cert.residualNorm,R(1,3)) &&
        eq(cert.limit,R(2,3)) && cmp(actualError,cert.limit)<=0,"holding_uniform_rate_error_certificate");
      const pointCert=rateErrorBound(middle.Qt,piHat,r,tau,R(1,2));
      check(eq(pointCert.limit,R(1,6)) && cmp(actualError,pointCert.limit)<=0,"holding_uniform_rows_endpoint_of_contraction_formula");
      const trueCentered=span(r.map((x,i)=>sub(x,mul(exactEta,tau[i]))));
      const directCenteredBound=div(mul(trueCentered,l1(piHat.map((x,i)=>sub(x,middle.pi[i])))),
        mul(TWO,reward(piHat,tau)));
      check(eq(directCenteredBound,R(1,12)) && eq(directCenteredBound,actualError),"holding_centered_error_bound_tight_control");
      const proportional=V([2,4]),proportionalH=holdingResponse(M,proportional,tau);
      const zeroCert=rateErrorBound(middle.Qt,piHat,proportional,tau,commonEpsilon);
      check(eq(proportionalH.k,ZERO) && eq(zeroCert.Mbound,ZERO) &&
        eq(zeroCert.limit,ZERO),"holding_proportional_rewards_zero_response");
      check(eq(rateRatio(middle.pi,proportional,tau),TWO) &&
        eq(rateRatio(piHat,proportional,tau),TWO),"holding_proportional_rewards_exact_rate");
      const badTau=expectReject("nonpositive_holding_time",()=>rateRatio(piHat,r,V([0,2])));
      const badMass=expectReject("invalid_probability_row",()=>rateRatio(V([1,1]),r,tau));
      return {fixed_reward:sv(r),fixed_holding_times:sv(tau),rows,
        eta0:fmt(H.eta0),k:fmt(H.k),effective_alpha:fmt(H.alpha),
        safe_w_interval:[fmt(wLo),fmt(wHi)],exact_target_t:fmt(targetT),
        unreachable_target_w:fmt(impossibleW),pi_hat:sv(piHat),
        exact_rate:fmt(exactEta),estimated_rate:fmt(estimatedEta),actual_error:fmt(actualError),
        common_epsilon:fmt(commonEpsilon),residual:sv(cert.residual),
        residual_l1:fmt(cert.residualNorm),rho_interval:[fmt(cert.rhoLo),fmt(cert.rhoHi)],
        endpoint_spans:[fmt(cert.lowSpan),fmt(cert.highSpan)],M:fmt(cert.Mbound),
        uniform_rate_error_bound:fmt(cert.limit),point_rate_error_bound:fmt(pointCert.limit),
        tight_centered_bound:fmt(directCenteredBound),proportional_bound:fmt(zeroCert.limit),
        rejected_nonpositive_holding:badTau,rejected_bad_mass:badMass};
    }
    function bytes(text) {
      // Bounded UTF-8 size accounting; this is not an address-space guarantee.
      let n=0;
      for(let i=0;i<text.length;i+=1) {
        const c=text.charCodeAt(i);
        if(c<128) n+=1;
        else if(c<2048) n+=2;
        else if(c>=0xd800 && c<=0xdbff && i+1<text.length &&
          text.charCodeAt(i+1)>=0xdc00 && text.charCodeAt(i+1)<=0xdfff) {n+=4;i+=1;}
        else n+=3;
      }
      return n;
    }
    function observe(label,data) {
      if(activeObservations===null) return;
      if(activeObservations.length>=16)
        throw fault("observation_count_limit","Per-group observation limit exceeded.");
      const row={label,data};
      if(bytes(JSON.stringify(row))>2048)
        throw fault("observation_size_limit","A bounded observation exceeded its output allocation.");
      if(bytes(JSON.stringify(activeObservations.concat([row])))>4096)
        throw fault("observation_total_limit","Per-group observation payload exceeded 4096 bytes.");
      activeObservations.push(row);
    }
    function errorRecord(e) {
      const message=String(e && e.message!==undefined?e.message:e);
      const out={code:e && e.code?String(e.code):"unexpected_exception",
        message:message.slice(0,512),message_truncated:message.length>512,
        details:e && e.details!==undefined?e.details:null};
      if(bytes(JSON.stringify(out))>2048)
        return {code:out.code,message:out.message,message_truncated:out.message_truncated,
          details_omitted_due_to_limit:true};
      return out;
    }
    const groups=[
      ["baseline_rank_one_and_quadratic",group1],
      ["same_chain_multitask_reachability",group2],
      ["zero_response_singular_boundary_penalties",group3],
      ["different_context_denominators",group4],
      ["three_state_multitask_reachability",group5],
      ["periodic_and_reducible_endpoints",group6],
      ["fixed_holding_time_rate_and_error_bound",group7]
    ];
    function deltaCounters(before) {
      return {
        semantic_steps:C.semantic_steps-before.semantic_steps,
        assertions:C.assertions-before.assertions,
        candidate_calls:C.candidate_calls-before.candidate_calls,
        candidate_admissions:C.candidate_admissions-before.candidate_admissions,
        stationary_oracle_calls:C.stationary_oracle_calls-before.stationary_oracle_calls,
        expected_rejections:C.expected_rejections-before.expected_rejections
      };
    }
    try {
      check(Number.isFinite(started),"initial_clock_is_finite");
      clock();
      check(groups.length===LIMITS.groups,"fixed_group_count");
      for(let index=0;index<LIMITS.groups;index+=1) {
        const name=groups[index][0],before={...C};
        C.groups_started+=1;
        activeObservations=[];activeContext={group:name};
        try {
          clock();
          const data=groups[index][1]();
          clock();
          const row={name,passed:true,data,observations:activeObservations,
            counter_delta:deltaCounters(before)};
          const encodedBytes=bytes(JSON.stringify(row));
          if(encodedBytes>LIMITS.groupRecordBytes)
            throw fault("group_output_limit","Group receipt exceeded its fixed output budget.",
              {bytes:encodedBytes,limit:LIMITS.groupRecordBytes});
          records.push(row);
          C.groups_passed+=1;
        } catch(e) {
          const row={name,passed:false,error:errorRecord(e),context:activeContext,
            observations:activeObservations,counter_delta:deltaCounters(before)};
          if(bytes(JSON.stringify(row))>LIMITS.groupRecordBytes) {
            row.observations_omitted_due_to_limit=true;
            row.observation_count=activeObservations.length;
            delete row.observations;
          }
          records.push(row);
          failed={group:name,error:row.error};
          break; // First unexpected failure ends this fixed run.
        }
      }
      clock();
    } catch(e) {
      if(failed===null) failed={group:"run_preflight_or_finalization",error:errorRecord(e)};
    }
    const ended=Date.now();
    C.clock_reads+=1;
    if(!Number.isFinite(ended) || ended<lastClock || ended-started>LIMITS.softwareWallMs) {
      if(failed===null) failed={group:"final_clock",error:{
        code:"final_wall_clock_guard",
        message:"Final Date.now checkpoint violated the declared software clock contract."
      }};
    }
    const result={
      schema:SCHEMA,
      passed:failed===null && C.groups_passed===LIMITS.groups,
      status:failed===null && C.groups_passed===LIMITS.groups?"passed":"failed",
      groups_planned:LIMITS.groups,groups_started:C.groups_started,groups_passed:C.groups_passed,
      first_unexpected_failure:failed,records,
      semantic_counters:{...C},limits:{...LIMITS},
      timing:{clock:"Date.now",start_unix_ms:started,end_unix_ms:ended,
        measured_wall_ms:ended-started,
        scope:"run entry through final report checkpoint; excludes source parsing and external rendering",
        cpu_measurement:null,peak_memory_measurement:null},
      controls:{single_factory_run_consumed:true,automatic_retries:0,random_seeds:0,
        source_or_protocol_changes:0,real_users:0,model_runs:0,training_runs:0,
        model_run_definition:"external, neural or production model calls; finite matrices counted separately",
        native_compilations:0,network_calls:0,file_accesses:0},
      qualifications:{
        arithmetic:"bounded BigInt rational software controls",
        matrix_dimension_max:3,
        oracle:"fresh Gauss-Jordan stationary equations; no candidate pi or Z input",
        diagonal_weights_only:true,
        source_factory_single_use_is_not_global_exactly_once:true,
        linux_cpu_or_address_space_guarantee:false,native_qualification:false,
        actual_R19_kernel_executed:false,owner_or_adoption_authority:false,
        cpu_or_general_training_speedup_claim:false}
    };
    const completeBytes=bytes(JSON.stringify(result));
    if(completeBytes>LIMITS.outputBytes) {
      // Preserve a bounded failure receipt. This is never relabeled as a pass.
      return {
        schema:SCHEMA,passed:false,status:"failed",groups_planned:LIMITS.groups,
        groups_started:C.groups_started,groups_passed:C.groups_passed,
        first_unexpected_failure:failed,
        output_guard_failure:{code:"total_output_limit",bytes:completeBytes,limit:LIMITS.outputBytes},
        group_statuses:records.map(x=>({name:x.name,passed:x.passed,error:x.error||null})),
        omitted_oversized_payload:true,semantic_counters:{...C},automatic_retries:0,
        timing:{clock:"Date.now",start_unix_ms:started,end_unix_ms:ended,measured_wall_ms:ended-started},
        native_qualification:false
      };
    }
    return result;
  }
  return Object.freeze({run});
})()
