"use strict";
// Fixed synthetic fixtures only. No imports, host I/O, model, RNG, exp/log or old-kernel calls.
function runConditionalBudgetFixturesV1() {
  const caps = { integer_math: 100000, rational: 10000, gcd_steps: 20000,
    policy_maps: 32, action_checks: 128, budget_tuples: 32, lottery_points: 16,
    roundings: 128, assertions: 128, path_checks: 32 };
  const work = Object.fromEntries(Object.keys(caps).map(k => [k, 0]));
  const records = [];
  const LIM = 1n << 60n, RAW = 1n << 124n;
  let active = null;
  function take(k) {
    if (!(k in caps) || work[k] >= caps[k]) throw Error("work_limit:" + k);
    work[k]++;
  }
  function im(op, a, b = 0n) {
    take("integer_math");
    let r;
    if (op === "+") r = a + b;
    else if (op === "-") r = a - b;
    else if (op === "*") r = a * b;
    else if (op === "/") { if (b === 0n) throw Error("zero_divisor"); r = a / b; }
    else if (op === "%") { if (b === 0n) throw Error("zero_divisor"); r = a % b; }
    else if (op === "neg") r = -a;
    else if (op === "cmp") r = a < b ? -1n : a > b ? 1n : 0n;
    else throw Error("integer_opcode");
    if (r < -RAW || r > RAW) throw Error("raw_integer_profile");
    return r;
  }
  function q(n, d = 1n) {
    take("rational");
    if (typeof n !== "bigint" || typeof d !== "bigint" || d <= 0n ||
        n < -RAW || n > RAW || d > RAW) throw Error("fraction_input");
    let a = n < 0n ? im("neg", n) : n, b = d, count = 0;
    while (b !== 0n) {
      if (count++ >= 256) throw Error("gcd_bound");
      take("gcd_steps");
      const r = im("%", a, b); a = b; b = r;
    }
    const nn = im("/", n, a), dd = im("/", d, a);
    if (nn < -LIM || nn > LIM || dd > LIM) throw Error("reduced_fraction_profile");
    return { n: nn, d: dd };
  }
  function add(a, b) { return q(im("+", im("*", a.n, b.d), im("*", b.n, a.d)), im("*", a.d, b.d)); }
  function sub(a, b) { return q(im("-", im("*", a.n, b.d), im("*", b.n, a.d)), im("*", a.d, b.d)); }
  function mul(a, b) { return q(im("*", a.n, b.n), im("*", a.d, b.d)); }
  function cmp(a, b) { take("rational"); return im("cmp", im("*", a.n, b.d), im("*", b.n, a.d)); }
  function eq(a, b) { return cmp(a, b) === 0n; }
  function le(a, b) { return cmp(a, b) <= 0n; }
  function check(ok, name) { take("assertions"); if (!ok) throw Error("oracle:" + name); }
  function s(a) { return a.n.toString() + "/" + a.d.toString(); }
  function vs(a) { return a.map(s); }
  function ceilGrid(a, denominator) {
    take("roundings");
    if (denominator < 1n || denominator > 32n) throw Error("fixed_grid_domain");
    const z = im("*", a.n, denominator);
    let k = im("/", z, a.d);
    if (im("%", z, a.d) > 0n) k = im("+", k, 1n);
    return q(k, denominator);
  }
  function fits(v, b) {
    if (v.length !== 4 || b.length !== 4) throw Error("four_resources");
    let ok = true;
    for (let j = 0; j < 4; j++) if (!le(v[j], b[j])) ok = false;
    return ok;
  }
  function dot(p, v) {
    if (p.length !== v.length || p.length > 2) throw Error("fixed_dot_domain");
    let out = q(0n);
    for (let i = 0; i < p.length; i++) out = add(out, mul(p[i], v[i]));
    return out;
  }
  function packed(r) {
    return { policy: r.policy, utility: s(r.u), resources: vs(r.c), feasible: r.feasible };
  }
  try {
    const Z = q(0n), O = q(1n), H = q(1n, 2n);
    const resourceOrder = ["moment_eta5", "negative_quality", "pixel", "physical_MAC"];

    active = "F01_same_mu_pasting";
    const f1 = { name: active, status: "started", policies: [] }; records.push(f1);
    const eps = q(1n, 512n), off = mul(sub(O, eps), H);
    const mu = [[add(off, eps), off], [off, add(off, eps)]];
    for (const w of mu) check(eq(add(w[0], w[1]), O), "F01_mu_sum");
    const actions = [
      { label: "L", c: [O, Z, q(511n, 2048n), O] },
      { label: "H", c: [O, Z, q(1535n, 2048n), O] }
    ];
    const base = [O, Z, H, O];
    function rowsForPair(c) {
      const rows = [];
      for (let j = 0; j < 4; j++) {
        const d = [sub(c[0][j], base[j]), sub(c[1][j], base[j])];
        rows.push(mu.map(w => dot(w, d)));
      }
      return rows;
    }
    function allNonpositive(rows) {
      let ok = true;
      for (const row of rows) for (const x of row) if (!le(x, Z)) ok = false;
      return ok;
    }
    const all1 = [];
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) {
      take("policy_maps");
      const rows = rowsForPair([actions[i].c, actions[j].c]);
      all1.push({ name: actions[i].label + actions[j].label, rows, feasible: allNonpositive(rows) });
    }
    check(all1.length === 4 && all1.filter(r => r.feasible).length === 3, "F01_complete_inventory");
    check(all1[1].name === "LH" && all1[1].feasible && all1[2].name === "HL" && all1[2].feasible,
          "F01_two_feasible_whole_policies");
    check(eq(all1[1].rows[2][0], q(-1n, 1024n)) && eq(all1[1].rows[2][1], Z), "F01_LH_vertices");
    check(eq(all1[2].rows[2][0], Z) && eq(all1[2].rows[2][1], q(-1n, 1024n)), "F01_HL_vertices");
    check(!all1[3].feasible && all1[3].rows[2].every(x => eq(x, q(511n, 2048n))), "F01_paste_violates");
    const mixContext = actions[0].c.map((x, j) => mul(H, add(x, actions[1].c[j])));
    const mixRows = rowsForPair([mixContext, mixContext]);
    check(allNonpositive(mixRows) && mixRows[2].every(x => eq(x, q(-1n, 2048n))), "F01_whole_half_mixture");
    f1.policies = all1.map(r => ({ policy: r.name, feasible: r.feasible, same_mu_rows: r.rows.map(vs) }));
    Object.assign(f1, { status: "complete", epsilon: s(eps), mu: mu.map(vs), resource_order: resourceOrder,
      exact_policy_count: 4, feasible_policy_count: 3, pasted_policy: "HH",
      half_complete_policy_mixture_rows: mixRows.map(vs) });

    active = "F02_conditional_budget";
    const f2 = { name: active, status: "started", policies: [] }; records.push(f2);
    const childResources = [[O, Z, Z, O], [O, Z, O, q(2n)]];
    const menus = [
      [{ c: childResources[0], u: Z }, { c: childResources[1], u: O }],
      [{ c: childResources[0], u: Z }, { c: childResources[1], u: H }]
    ];
    const rootBudget = [O, Z, H, q(5n, 2n)];
    function rootResources(a, b) {
      const out = a.map((x, j) => mul(H, add(x, b[j])));
      out[3] = add(O, out[3]); // One actually declared shared prefix, not both branches.
      return out;
    }
    function rootValue(a, b) { return mul(H, add(a, b)); }
    const all2 = [];
    let brute = null;
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) {
      take("policy_maps"); take("path_checks");
      const a = menus[0][i], b = menus[1][j];
      check(le(add(O, a.c[3]), q(3n)) && le(add(O, b.c[3]), q(3n)), "F02_all_positive_path_budget");
      const c = rootResources(a.c, b.c), u = rootValue(a.u, b.u);
      const row = { policy: [i, j], c, u, feasible: fits(c, rootBudget) };
      all2.push(row);
      if (row.feasible && (brute === null || cmp(u, brute.u) > 0n)) brute = row;
    }
    function childAt(index, budget) {
      let best = null;
      for (let a = 0; a < 2; a++) {
        take("action_checks");
        const r = menus[index][a];
        if (fits(r.c, budget) && (best === null || cmp(r.u, best.u) > 0n)) best = { ...r, action: a };
      }
      return best;
    }
    const childTable = menus.map((_, i) => childResources.map(b => childAt(i, b)));
    let dp = null, feasibleTuples = 0;
    const tuples = [];
    for (let i = 0; i < 2; i++) for (let j = 0; j < 2; j++) {
      take("budget_tuples");
      const a = childTable[0][i], b = childTable[1][j], bound = rootResources(childResources[i], childResources[j]);
      const feasible = a !== null && b !== null && fits(bound, rootBudget);
      if (feasible) {
        feasibleTuples++;
        const c = rootResources(a.c, b.c), u = rootValue(a.u, b.u);
        check(fits(c, bound), "F02_actual_resource_below_commitment");
        if (dp === null || cmp(u, dp.u) > 0n) dp = { policy: [a.action, b.action], c, u, feasible: true };
      }
      tuples.push({ budget_indices: [i, j], root_bound: vs(bound), feasible });
    }
    const naiveA = childAt(0, rootBudget), naiveB = childAt(1, rootBudget);
    check(brute !== null && dp !== null && eq(brute.u, H) && eq(dp.u, H), "F02_two_independent_optima");
    check(dp.policy.join(",") === "1,0" && brute.policy.join(",") === "1,0", "F02_exact_witness");
    check(fits(dp.c, rootBudget) && eq(dp.c[2], H) && eq(dp.c[3], q(5n, 2n)), "F02_resource_account");
    check(naiveA !== null && naiveB !== null && eq(rootValue(naiveA.u, naiveB.u), Z), "F02_root_budget_copy_loses_value");
    check(feasibleTuples === 3, "F02_full_budget_tuple_count");
    Object.assign(f2, { status: "complete", exact_policy_count: 4, child_budget_state_count: 4,
      budget_tuple_count: 4, feasible_budget_tuples: feasibleTuples, root_budget: vs(rootBudget),
      policies: all2.map(packed), tuples, brute: packed(brute), budget_dp: packed(dp),
      naive_same_root_budget_value: s(rootValue(naiveA.u, naiveB.u)),
      shared_prefix_MAC: "1/1", path_MAC_cap: "3/1" });

    active = "F03_grid_and_lottery";
    const f3 = { name: active, status: "started" }; records.push(f3);
    const third = q(1n, 3n), quarter = q(1n, 4n);
    const terminal = [{ c: [O, Z, Z, O], u: Z }, { c: [O, Z, third, O], u: O }];
    function choosePure(cap, denominator) {
      let best = null;
      for (let a = 0; a < 2; a++) {
        take("action_checks");
        const r = terminal[a], cert = denominator === null ? r.c : r.c.map(x => ceilGrid(x, denominator));
        if (fits(cert, cap) && (best === null || cmp(r.u, best.u) > 0n)) best = { action: a, u: r.u, c: r.c, cert };
      }
      return best;
    }
    const cap = [O, Z, third, O], exact = choosePure(cap, null), grids = [];
    check(exact !== null && eq(exact.u, O), "F03_exact_boundary_value");
    for (const n of [4n, 7n, 10n]) {
      const best = choosePure(cap, n), upper = ceilGrid(third, n);
      check(cmp(upper, third) > 0n && best !== null && eq(best.u, Z), "F03_grid_jump_" + n);
      grids.push({ denominator: n.toString(), certified_high_cost: s(upper), best_value: s(best.u), gap: "1/1" });
    }
    const slack = choosePure([O, Z, q(7n, 12n), O], 4n);
    check(slack !== null && eq(slack.u, O), "F03_strict_slack_recovers");
    const lotteryCap = [O, Z, quarter, O], lotteryRows = [];
    const rounded = terminal.map(r => r.c.map(x => ceilGrid(x, 4n)));
    let trueBest = null, upperBest = null;
    for (let k = 0n; k <= 4n; k++) {
      take("lottery_points");
      const t = q(k, 4n), other = sub(O, t);
      check(eq(add(t, other), O), "F03_flow_conservation");
      const c = terminal[0].c.map((x, j) => add(mul(other, x), mul(t, terminal[1].c[j])));
      const cert = rounded[0].map((x, j) => add(mul(other, x), mul(t, rounded[1][j])));
      const feasible = fits(c, lotteryCap), certified = fits(cert, lotteryCap);
      check(feasible === le(mul(t, third), quarter), "F03_independent_linear_bound");
      check(fits(c, cert), "F03_conservative_certificate");
      if (feasible && (trueBest === null || cmp(t, trueBest) > 0n)) trueBest = t;
      if (certified && (upperBest === null || cmp(t, upperBest) > 0n)) upperBest = t;
      lotteryRows.push({ high_weight: s(t), utility: s(t), resources: vs(c), certificate: vs(cert), feasible, certified });
    }
    check(trueBest !== null && eq(trueBest, q(3n, 4n)), "F03_exact_lottery_optimum");
    check(upperBest !== null && eq(upperBest, H), "F03_grid_lottery_lower_value");
    Object.assign(f3, { status: "complete", pure_actions: 2, exact_value: s(exact.u),
      grids, strict_slack_value: s(slack.u), lottery_point_count: 5, lotteryRows,
      exact_lottery_value: s(trueBest), certified_grid_lottery_value: s(upperBest),
      continuous_lottery_proof: "t/3 <= 1/4 iff t <= 3/4; objective t is increasing." });
    active = null;
    return { schema: "hepta.conditional-budget.fixed-fixtures.result.v1", passed: true,
      execution_scope: "three synthetic exact-rational cases only; no actual portfolio evaluation",
      resource_order: resourceOrder, fixture_count: 3, records, work, caps,
      toy_risk_mark: "exp(-5 * 0) = 1; general terminal preference is independently declared",
      production_unknowns_resolved: false, first_error: null };
  } catch (e) {
    return { schema: "hepta.conditional-budget.fixed-fixtures.result.v1", passed: false,
      active, records, work, caps, first_error: { message: String(e && e.message || e) } };
  }
}
