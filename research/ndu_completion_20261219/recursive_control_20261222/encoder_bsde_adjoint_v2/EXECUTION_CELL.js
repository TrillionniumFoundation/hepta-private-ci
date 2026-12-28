function runEncoderBsdeExactReference() {
  "use strict";
  const cap = Object.freeze({
    wall_ms: 3000, fraction_ops: 50000, raw_ops: 200000, gcd_steps: 200000,
    raw_bits: 512, normalized_bits: 256, assertions: 450, rows: 36,
    output_ascii_bytes: 262144
  });
  const begun = Date.now();
  const stats = { fraction_ops: 0, raw_ops: 0, gcd_steps: 0,
    max_raw_bits: 0, max_normalized_bits: 0 };
  const out = {
    schema: "hepta.encoder-bsde.analytic-exact-reference.v1",
    status: "started", scope: "fixed-beta Brownian analytic profile at sigma=phase=0",
    caps: cap, declarations_only_not_runtime_admission: true,
    H: 0, RNG: 0, model: 0, BSDE_numerical_solver: 0, exp_sin_calls: 0,
    old_585: 0, old_201_replay: 0, checks: [], rows: [],
    negative_witnesses: { missing_encoder_seed: 0, primal_Z_for_state_q: 0,
      missing_Gamma_covariation: 0 }, first_error: null
  };
  function time() {
    if (Date.now() - begun > cap.wall_ms) throw Error("budget:wall");
  }
  function bits(n) { return (n < 0n ? -n : n).toString(2).length; }
  function raw(n) {
    time();
    stats.raw_ops += 1;
    if (stats.raw_ops > cap.raw_ops) throw Error("budget:raw_ops");
    const b = bits(n); stats.max_raw_bits = Math.max(stats.max_raw_bits, b);
    if (b > cap.raw_bits) throw Error("budget:raw_bits");
    return n;
  }
  function mulI(a, b) {
    if (bits(a) + bits(b) > cap.raw_bits) throw Error("budget:mul_preflight");
    return raw(a * b);
  }
  function addI(a, b) {
    if (Math.max(bits(a), bits(b)) + 1 > cap.raw_bits) throw Error("budget:add_preflight");
    return raw(a + b);
  }
  function gcd(a, b) {
    a = a < 0n ? -a : a; b = b < 0n ? -b : b;
    while (b !== 0n) {
      time(); stats.gcd_steps += 1;
      if (stats.gcd_steps > cap.gcd_steps) throw Error("budget:gcd");
      const r = a % b; a = b; b = r;
    }
    return a;
  }
  function Q(n, d = 1n) {
    time(); stats.fraction_ops += 1;
    if (stats.fraction_ops > cap.fraction_ops) throw Error("budget:fraction_ops");
    raw(n); raw(d);
    if (d === 0n) throw Error("fraction:zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    const k = gcd(n, d); n /= k; d /= k;
    const b = Math.max(bits(n), bits(d));
    stats.max_normalized_bits = Math.max(stats.max_normalized_bits, b);
    if (b > cap.normalized_bits) throw Error("budget:normalized_bits");
    return Object.freeze({ n, d });
  }
  function add(a, b) { return Q(addI(mulI(a.n, b.d), mulI(b.n, a.d)), mulI(a.d, b.d)); }
  function mul(a, b) { return Q(mulI(a.n, b.n), mulI(a.d, b.d)); }
  function neg(a) { return Q(-a.n, a.d); }
  function sub(a, b) { return add(a, neg(b)); }
  function eq(a, b) { return a.n === b.n && a.d === b.d; }
  function zero(a) { return a.n === 0n; }
  function str(a) { return a.n.toString() + "/" + a.d.toString(); }
  function check(id, passed) {
    time();
    if (out.checks.length >= cap.assertions) throw Error("budget:assertions");
    out.checks.push({ id, passed: !!passed });
    if (!passed) throw Error("assertion:" + id);
  }
  function admit(p) {
    if (p.scope !== "analytic_bsde_reference" || !p.brownian_mrp
      || !p.constant_beta || !p.fixed_input_law || !p.fixed_public_filtration
      || p.base_sigma !== "0"
      || p.base_terminal_phase !== "0" || p.canonical_claim) {
      throw Error("unsupported_profile");
    }
  }
  function rejectProfile(id, p) {
    let rejected = false;
    try { admit(p); }
    catch (e) {
      if (e.message !== "unsupported_profile") throw e;
      rejected = true;
    }
    check(id, rejected);
  }
  try {
    const z = Q(0n);
    const profile = Object.freeze({
      scope: "analytic_bsde_reference", brownian_mrp: true, constant_beta: true,
      fixed_input_law: true, fixed_public_filtration: true,
      base_sigma: "0", base_terminal_phase: "0",
      canonical_claim: false
    });
    admit(profile); check("declared_reference_profile", true);
    for (const [name, value] of [
      ["brownian_mrp", false], ["constant_beta", false], ["fixed_input_law", false],
      ["fixed_public_filtration", false], ["base_sigma", "1"],
      ["base_terminal_phase", "1"], ["canonical_claim", true]
    ]) rejectProfile("reject:" + name, { ...profile, [name]: value });

    // A polynomial here is c + tcoef*t + wcoef*W_t; no simulation occurs.
    function affine(c, tcoef, wcoef) { return { c, tcoef, wcoef }; }
    function atTime(p, t) { return { c: add(p.c, mul(p.tcoef, t)), w: p.wcoef }; }
    // Ito for Gamma*p, divided by Gamma, when dGamma=beta*Gamma*dW.
    function gammaProductDrift(p, beta) { return add(p.tcoef, mul(beta, p.wcoef)); }
    const times = [[1n, 2n], [1n, 1n], [2n, 1n]];
    const betas = [[-1n, 1n], [0n, 1n], [3n, 2n]];
    const directions = [[1n, 0n, 0n], [0n, 1n, 0n], [0n, 0n, 1n], [1n, -1n, 2n]];
    for (let ti = 0; ti < times.length; ti++) {
      for (let bi = 0; bi < betas.length; bi++) {
        for (let vi = 0; vi < directions.length; vi++) {
          time();
          if (out.rows.length >= cap.rows) throw Error("budget:rows");
          const id = "T" + ti + "-beta" + bi + "-v" + vi;
          const row = { id, complete: false };
          out.rows.push(row);
          const T = Q(...times[ti]), beta = Q(...betas[bi]);
          const [ve, vb, vs] = directions[vi].map(n => Q(n));
          row.T = str(T); row.beta = str(beta);
          row.v = [str(ve), str(vb), str(vs)];
          const bt = mul(beta, T);
          const seed = ve, drift = mul(vb, T), diffusion = mul(vs, bt);
          // Differentiating the displayed closed form at sigma=phase=0:
          const A = affine(add(add(ve, drift), diffusion), neg(mul(vs, beta)), vs);
          const R = affine(ve, vb, vs);
          const terminal = atTime(R, T), tangentTerminal = atTime(A, T);
          // E[Gamma_T]=1, E[Gamma_T W_T]=beta*T under the stated Brownian law.
          const weightedTerminal = add(terminal.c, mul(terminal.w, bt));
          const gradient8 = add(seed, add(drift, diffusion));
          const primal = affine(Q(-2n), z, z);
          row.A0 = str(A.c); row.weighted_terminal = str(weightedTerminal);
          row.encoder_term = str(seed); row.drift_term = str(drift);
          row.diffusion_q_term = str(diffusion); row.primal_Z = str(primal.wcoef);
          row.tangent_Z = str(A.wcoef); row.gradient8 = str(gradient8);

          check(id + ":weighted_terminal", eq(weightedTerminal, A.c));
          check(id + ":terminal", eq(tangentTerminal.c, terminal.c) && eq(tangentTerminal.w, terminal.w));
          check(id + ":BSDE_drift", eq(A.tcoef, neg(mul(beta, A.wcoef))));
          check(id + ":tangent_Z", eq(A.wcoef, vs));
          check(id + ":Gamma_cross_cancel", zero(gammaProductDrift(A, beta)));
          check(id + ":pR_drift", eq(gammaProductDrift(R, beta), add(vb, mul(beta, vs))));
          check(id + ":adjoint8", eq(gradient8, A.c));
          check(id + ":primal_Z_zero", zero(primal.wcoef));

          const noSeed = add(drift, diffusion);
          const badZ = add(seed, add(drift, mul(primal.wcoef, mul(T, vs))));
          const noCov = A.tcoef;
          const seedWitness = !eq(noSeed, A.c);
          const zWitness = !eq(badZ, A.c);
          const covWitness = !zero(noCov);
          check(id + ":wrong_missing_seed", seedWitness === !zero(ve));
          check(id + ":wrong_Z_for_q", zWitness === !zero(diffusion));
          check(id + ":wrong_missing_cov", covWitness === !zero(mul(beta, vs)));
          if (seedWitness) out.negative_witnesses.missing_encoder_seed += 1;
          if (zWitness) out.negative_witnesses.primal_Z_for_state_q += 1;
          if (covWitness) out.negative_witnesses.missing_Gamma_covariation += 1;
          row.complete = true;
        }
      }
    }
    if (out.rows.length !== 36 || out.checks.length !== 404) throw Error("fixed_layout");
    if (out.negative_witnesses.missing_encoder_seed !== 18
      || out.negative_witnesses.primal_Z_for_state_q !== 12
      || out.negative_witnesses.missing_Gamma_covariation !== 12) throw Error("negative_witness_layout");
    out.status = "passed";
  } catch (error) {
    out.status = "failed";
    out.first_error = { name: String(error.name).slice(0, 80),
      message: String(error.message).slice(0, 512) };
  }
  out.stats = stats; out.elapsed_ms = Date.now() - begun;
  out.passed = out.status === "passed";
  out.actual_assertions = out.checks.length;
  out.actual_complete_rows = out.rows.filter(r => r.complete).length;
  const bytes = JSON.stringify(out).length; // all generated output strings are ASCII
  out.serialized_ascii_bytes_before_count = bytes;
  if (bytes > cap.output_ascii_bytes) {
    out.status = "failed"; out.passed = false;
    out.first_error = out.first_error || { name: "Error", message: "budget:output" };
  }
  return out;
}


// Root may execute this complete frozen cell once after source review.
const referenceKey = "encoder_bsde_exact_reference_v1/9eebb057314afd2a8facec4c68f10e27e7567d5b9ab754c3f9f3f47c2db0dedb/";
if (load(referenceKey + "RUN_STARTED") !== undefined) throw Error("reference_already_started");
store(referenceKey + "RUN_STARTED", {
  schema: "hepta.encoder-bsde.analytic-exact-start.v1",
  body: {"bytes":8778,"sha256":"9eebb057314afd2a8facec4c68f10e27e7567d5b9ab754c3f9f3f47c2db0dedb"}, started_unix_ms: Date.now(),
  expected_rows: 36, expected_recorded_checks: 404,
  H: 0, RNG: 0, model: 0, old_585: 0, old_201_replay: 0
});
let referenceResult;
try {
  referenceResult = runEncoderBsdeExactReference();
} catch (error) {
  referenceResult = { schema: "hepta.encoder-bsde.analytic-exact-unhandled.v1",
    passed: false, status: "failed", body: {"bytes":8778,"sha256":"9eebb057314afd2a8facec4c68f10e27e7567d5b9ab754c3f9f3f47c2db0dedb"},
    first_error: { name: String(error.name).slice(0, 80), message: String(error.message).slice(0, 512) } };
}
store(referenceKey + "RESULT", referenceResult);
text(referenceResult);
