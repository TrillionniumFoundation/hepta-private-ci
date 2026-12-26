"use strict";
// Fixed analytic witnesses only. Not a PEN run, BSDE solver, or QVI convergence test.
function runJointQviFixedWitnessesV1(makeR, makeReference) {
  const R = makeR({integer_ops: 200000, gcd_steps: 100000, rational_ops: 20000,
    comparisons: 20000, input_rationals: 512, states: 0, actions: 0, atoms: 0,
    neural_units: 0, q32_products: 0, policies: 0});
  const K = makeReference(R), records = [], checks = [];
  const q = s => R.read(s);
  function expect(name, actual, wanted) {
    if (actual !== wanted) {
      const e = new Error("fixed_oracle:" + name);
      e.partial = {records, checks, book: {...K.book}, work: {...R.work}};
      throw e;
    }
    checks.push({name, actual, wanted});
  }
  function eq(name, actual, wanted) { expect(name, R.text(actual), wanted); }
  const base = {h: "1/4", r: "1/2", lambda: "1", c: "0", ay: "0", az: "1/4",
    au: "-1/2", j0: "0", j1: "1", ym: "0", yp: "1", w: "2"};
  const first = K.call(base); records.push({name: "mixed_jump", result: first});
  expect("mixed.status", first.status, "complete");
  expect("mixed.value", first.value, "3/4");
  expect("mixed.minus", first.partials[0], "3/8");
  expect("mixed.plus", first.partials[1], "1/2");
  expect("mixed.reset", first.partials[2], "1/8");
  expect("mixed.cfl", first.cfl, "1/4");
  expect("mixed.row", first.row_sum, "1");
  const second = K.call({...base, j1: "2", w: "1"});
  records.push({name: "reset_amplification", result: second});
  expect("reset.status", second.status, "complete");
  expect("reset.row", second.row_sum, "9/8");
  eq("reset.uniform_shift", R.mul(q(second.row_sum), q("1/8")), "9/64");

  const badJump = K.call({...base, az: "0", au: "-2"});
  records.push({name: "negative_jump_influence", result: badJump});
  expect("bad_jump.code", badJump.code, "jump_comparison");
  eq("bad_jump.ordered_counterexample", R.mul(q("1/4"), R.sub(q("1"), q("2"))), "-1/4");
  const badCfl = K.call({...base, lambda: "5", az: "0", au: "0"});
  records.push({name: "positive_intensity_cfl_failure", result: badCfl});
  expect("bad_cfl.code", badCfl.code, "cfl");
  eq("bad_cfl.base_coefficient", R.sub(q("1"), R.mul(q("1/4"), q("5"))), "-1/4");

  // X1+X2, each unit Brownian loading; variance rates 4/0/2.
  // Fixed eta=1/2 and duration=1/4: exact Gaussian CE=-eta*variance/2.
  const ce = rate => R.neg(R.div(R.mul(R.mul(q("1/2"), q("1/4")), q(rate)), q("2")));
  const shared = ce("4"), opposite = ce("0"), falselyIndependent = ce("2");
  records.push({name: "shared_noise", same: R.text(shared), opposite: R.text(opposite),
    independent: R.text(falselyIndependent)});
  eq("noise.same", shared, "-1/4");
  eq("noise.opposite", opposite, "0");
  eq("noise.independent", falselyIndependent, "-1/8");

  const shifted = q("3/8"), external = q("0");
  const td = R.sub(shifted, shifted), terminalError = R.abs(R.sub(shifted, external));
  records.push({name: "utility_anchor", reported: R.text(shifted), external: R.text(external),
    internal_td: R.text(td), terminal_error: R.text(terminalError)});
  eq("anchor.internal_td", td, "0");
  eq("anchor.terminal_error", terminalError, "3/8");
  eq("anchor.corrected_gain_lower", R.sub(shifted, terminalError), "0");

  const costs = ["1/2", "1/4", "1/8"].map(h => {
    const steps = R.div(q("1"), q(h));
    return {h, fixed_step_cost: R.text(steps), rate_scaled_cost: R.text(R.mul(steps, q(h)))};
  });
  records.push({name: "resource_scaling", rows: costs});
  expect("scaling.coarse_cost", costs[0].fixed_step_cost, "2");
  expect("scaling.mid_cost", costs[1].fixed_step_cost, "4");
  expect("scaling.fine_cost", costs[2].fixed_step_cost, "8");
  expect("scaling.rate_cost", costs[2].rate_scaled_cost, "1");

  let e = q("1/32");
  const path = [R.text(e)];
  for (let i = 0; i < 4; i++) { e = R.add(R.mul(q("9/8"), e), q("1/64")); path.push(R.text(e)); }
  const resetError = R.add(R.mul(q("2"), e), q("1/128"));
  records.push({name: "finite_error_recursion", path, after_reset: R.text(resetError)});
  eq("error.four_steps", e, "16421/131072");
  eq("error.after_reset", resetError, "16933/65536");
  expect("calls.total", K.book.calls, 4);
  expect("calls.complete", K.book.complete, 2);
  expect("calls.rejected", K.book.rejected, 2);
  return {schema: "hepta.ndu.joint-qvi-fixed-witnesses.v1", passed: true,
    scope: "fixed exact arithmetic witnesses; no model or QVI solution",
    records, checks, calls: {...K.book}, work: {...R.work}};
}
