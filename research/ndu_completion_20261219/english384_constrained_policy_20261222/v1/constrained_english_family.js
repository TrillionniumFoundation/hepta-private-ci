"use strict";

/*
 * Finite complete-policy selector. Pure exact arithmetic, not policy execution.
 * Bound/data/operator/resource provenance remains an external premise.
 * The original crediblePortfolioRule is neither imported nor called.
 */
function constrainedEnglishFamily(inputText) {
  const limits = Object.freeze({
    input_bytes: 65536, input_bits: 256, bits: 1024,
    guards: 50000, rational: 10000, integer: 50000,
    gcd: 50000, comparisons: 10000, prefix: 128
  });
  const work = {guards:0, rational:0, integer:0, gcd:0, comparisons:0,
    policies:0, laws:0, gain_cells:0, risk_cells:0,
    resource_cells:0, max_bits:0};
  const prefix = [];
  let phase = "admission";
  function need(ok, name) {
    work.guards++;
    if (work.guards > limits.guards) throw new Error("guard_budget");
    if (!ok) throw new Error(name);
  }
  function tick(name, amount=1) {
    work[name] += amount;
    need(work[name] <= limits[name], name + "_budget");
  }
  function bits(x) {
    const n = (x < 0n ? -x : x).toString(2).length;
    work.max_bits = Math.max(work.max_bits, n);
    need(n <= limits.bits, "integer_bit_budget");
    return n;
  }
  function multiply(a, b) {
    tick("integer");
    if (a === 0n || b === 0n) return 0n;
    need(bits(a) + bits(b) <= limits.bits, "multiply_bit_budget");
    const c = a * b;
    bits(c);
    return c;
  }
  function rational(n, d) {
    tick("rational");
    bits(n); bits(d);
    need(d > 0n, "positive_denominator");
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) {
      tick("gcd");
      const remainder = a % b;
      a = b; b = remainder;
    }
    tick("integer", 2);
    return {n:n/a, d:d/a};
  }
  function parse(value) {
    need(typeof value === "string" && value.length <= 160 &&
      /^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(value), "rational_string");
    const parts = value.split("/");
    const n = BigInt(parts[0]), d = parts.length === 2 ? BigInt(parts[1]) : 1n;
    need(bits(n) <= limits.input_bits && bits(d) <= limits.input_bits,
      "input_rational_bits");
    return rational(n, d);
  }
  function put(q) { return q.d === 1n ? q.n.toString() : q.n + "/" + q.d; }
  function cmp(a, b) {
    tick("comparisons");
    const left = multiply(a.n, b.d), right = multiply(b.n, a.d);
    return left < right ? -1 : left > right ? 1 : 0;
  }
  const Z = {n:0n,d:1n}, O = {n:1n,d:1n};
  const NEG = {n:-1n,d:1n}, LOW = {n:-4n,d:1n}, HIGH = {n:4n,d:1n};
  function bounded(q, lo, hi, name) {
    need(cmp(q, lo) >= 0 && cmp(q, hi) <= 0, name);
    return q;
  }
  function identifier(s) {
    need(typeof s === "string" && /^[A-Za-z0-9_.-]{1,96}$/.test(s), "identifier");
    return s;
  }
  function identifiers(xs, lower, upper, name) {
    need(Array.isArray(xs) && xs.length >= lower && xs.length <= upper, name);
    xs.forEach(identifier);
    need(new Set(xs).size === xs.length, "unique_" + name);
    return xs;
  }
  function u64(s) {
    need(typeof s === "string" && /^(0|[1-9][0-9]*)$/.test(s) &&
      s.length <= 20, "resource_integer_string");
    const x = BigInt(s);
    bits(x);
    need(x <= 18446744073709551615n, "resource_u64");
    return x;
  }
  function note(value) {
    need(prefix.length < limits.prefix, "prefix_budget");
    prefix.push(value);
  }
  try {
    need(typeof inputText === "string" && inputText.length <= limits.input_bytes, "input_size");
    need(!/[^\x00-\x7f]/.test(inputText), "ascii_json");
    const x = JSON.parse(inputText);
    need(x && typeof x === "object" && !Array.isArray(x), "input_object");
    need(x.schema === "hepta.english384.constrained-family.input.v1", "schema");
    need(x.mode === "deterministic_complete_family", "complete_policy_mode");
    identifier(x.family_id);
    identifier(x.objective_id); identifier(x.required_objective_id);
    need(x.objective_id === x.required_objective_id, "same_objective");
    identifier(x.baseline_program_id); identifier(x.required_baseline_program_id);
    need(x.baseline_program_id === x.required_baseline_program_id, "same_baseline_program");
    need(["original_cheap","common_paid"].includes(x.baseline_role) &&
      ["original_cheap","common_paid"].includes(x.required_baseline_role), "baseline_role");
    need(x.baseline_role === x.required_baseline_role, "same_baseline_role");
    need(x.information_profile === "complete_observable_history_programs", "information_profile");
    need(x.gain_profile === "same_law_complete_episode_lower_bounds", "gain_profile");
    need(x.complete_bounds === true, "complete_bound_matrix");
    need(["closed_nominal","failure_inclusive"].includes(x.execution_scope), "execution_scope");
    need(["exact_finite_law","independent_population"].includes(x.scope), "scope");
    if (x.scope === "exact_finite_law") {
      need(x.calibration_profile === "not_claimed", "finite_law_only");
      need(["exact_paired_full_law","uniform_paired_full_law_upper"].includes(x.risk_profile),
        "paired_finite_risk_profile");
    } else {
      need(x.calibration_profile === "fresh_independent_complete_vectors", "fresh_calibration_required");
      need(x.risk_profile === "simultaneous_paired_risk_upper", "simultaneous_risk_profile");
      need(x.execution_scope === "failure_inclusive", "population_failure_law_required");
    }
    const policies = identifiers(x.policy_ids, 1, 8, "policy_ids");
    const programs = identifiers(x.policy_program_ids, policies.length, policies.length, "policy_program_ids");
    need(policies[0] === "baseline" && programs[0] === x.baseline_program_id, "baseline_column_zero");
    const laws = identifiers(x.law_ids, 1, 4, "law_ids");
    const M = policies.length, K = laws.length;
    note({stage:"identity", family_id:x.family_id, baseline_program_id:x.baseline_program_id,
      baseline_role:x.baseline_role, objective_id:x.objective_id, laws:K, policies:M});

    phase = "resources";
    const resource = x.resource;
    need(resource && typeof resource === "object" && !Array.isArray(resource), "resource_object");
    need(resource.mode === "absolute_cap_B", "absolute_cap_B_only");
    need(resource.complete_structural_support === true, "structural_support_required");
    const coordinates = identifiers(resource.coordinates, 1, 16, "resource_coordinates");
    const D = coordinates.length;
    need(Array.isArray(resource.cap) && resource.cap.length === D, "resource_cap_shape");
    const cap = resource.cap.map(u64);
    need(Array.isArray(resource.upper_by_policy) && resource.upper_by_policy.length === M,
      "resource_policy_shape");
    const resourcePass = [];
    for (let m=0; m<M; m++) {
      const row = resource.upper_by_policy[m];
      need(Array.isArray(row) && row.length === D, "resource_row_shape");
      const upper = row.map(u64);
      let passed = true;
      for (let j=0; j<D; j++) {
        work.resource_cells++;
        if (upper[j] > cap[j]) passed = false;
      }
      resourcePass.push(passed);
      note({stage:"resource_policy", policy:m, within_absolute_cap:passed});
    }
    need(resourcePass[0], "baseline_absolute_cap");

    phase = "paired_bounds";
    need(Array.isArray(x.gain_lower) && x.gain_lower.length === K &&
      Array.isArray(x.risk_upper) && x.risk_upper.length === K, "law_matrix_shape");
    const G = [], U = [];
    for (let k=0; k<K; k++) {
      need(Array.isArray(x.gain_lower[k]) && x.gain_lower[k].length === M &&
        Array.isArray(x.risk_upper[k]) && x.risk_upper[k].length === M, "policy_matrix_shape");
      const g = [], u = [];
      for (let m=0; m<M; m++) {
        const gain = bounded(parse(x.gain_lower[k][m]), LOW, HIGH, "gain_range");
        work.gain_cells++;
        const row = x.risk_upper[k][m];
        need(Array.isArray(row) && row.length === 2, "two_output_risk_shape");
        const risk = row.map(v => bounded(parse(v), NEG, O, "risk_range"));
        work.risk_cells += 2;
        if (m === 0) need(cmp(gain,Z) === 0 && risk.every(q => cmp(q,Z) === 0),
          "baseline_structural_zero");
        g.push(gain); u.push(risk);
        note({stage:"paired_bound", law:k, policy:m, gain:put(gain), risk:risk.map(put)});
      }
      G.push(g); U.push(u); work.laws++;
    }

    phase = "selection";
    const reports = [];
    let selected = 0, best = Z;
    for (let m=0; m<M; m++) {
      let worst = G[0][m], gainPass = true, riskPass = true;
      for (let k=0; k<K; k++) {
        if (cmp(G[k][m], worst) < 0) worst = G[k][m];
        if (cmp(G[k][m], Z) <= 0) gainPass = false;
        for (let j=0; j<2; j++) if (cmp(U[k][m][j], Z) > 0) riskPass = false;
      }
      const eligible = m !== 0 && gainPass && riskPass && resourcePass[m];
      reports.push({policy:m, gain_pass:gainPass, risk_pass:riskPass,
        absolute_cap_pass:resourcePass[m], eligible, worst_same_law_gain_lower:put(worst)});
      work.policies++;
      if (eligible && (selected === 0 || cmp(worst,best) > 0)) {
        selected = m; best = worst;
      }
    }
    let parentRequest = null;
    if (selected !== 0) {
      // One-hot identity embedding; no seed is sampled and no calibration is repeated.
      // Positive gain weakening min(G,1) is a lower bound, not a utility rescaling.
      parentRequest = {
        schema:"hepta.credible-policy-rule.input.v1", kind:"mixture",
        policy_ids:["baseline",policies[selected]], law_ids:laws, outputs:2,
        seed_profile:"early_public_independent_affine_zero_flow",
        gain_profile:"same_law_complete_episode_lower_bounds", weights:["0","1"],
        risk_upper:U.map(row => [["0","0"],row[selected].map(put)]),
        gain_lower:G.map(row => ["0",put(cmp(row[selected],O) <= 0 ? row[selected] : O)])
      };
    }
    const result = {
      selected_index:selected, selected_policy_id:policies[selected],
      selected_program_id:programs[selected], baseline_program_id:x.baseline_program_id,
      baseline_role:x.baseline_role, objective_id:x.objective_id, law_ids:laws,
      worst_same_law_gain_lower:put(best), reports,
      conditional_arithmetic_quality:selected !== 0,
      decision:selected === 0 ? "baseline_retained" : "conditional_candidate_selected",
      resource_mode:"B", mode_A_no_more_cost_certified:false,
      data_or_value_bound_provenance_verified:false, physical_admission_verified:false,
      production_adopted:false, actual_policy_executed:false,
      population_confidence:x.scope === "independent_population" ?
        "conditional_on_original_simultaneous_gain_and_risk_event" : "not_claimed",
      credible_parent_request:parentRequest, credible_parent_reexecuted:false,
      parent_request_condition:"Preserve the original complete-family event and identities; no smaller-family recalibration.",
      scope:x.scope, execution_scope:x.execution_scope
    };
    note({stage:"selected", policy:selected, conditional_quality:selected !== 0});
    phase = "complete";
    return {schema:"hepta.english384.constrained-family.result.v1",
      complete:true, first_error:null, phase, limits, work, prefix, result};
  } catch (error) {
    return {schema:"hepta.english384.constrained-family.result.v1",
      complete:false, first_error:{message:String(error && error.message || error).slice(0,256),phase},
      phase, limits, work, prefix, result:null};
  }
}
