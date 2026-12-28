function runUncertainLedgerReference() {
  "use strict";
  const cap = Object.freeze({ rational_operations: 4096, comparisons: 4096, gcd_steps: 50000, reduced_bits: 128, intermediate_bits: 256, checks: 256 });
  const work = { rational_operations: 0, comparisons: 0, gcd_steps: 0, max_reduced_bits: 0, max_intermediate_bits: 0 };
  const out = { schema: "hepta.uncertain-completion-ledger-reference.v1", complete: false, mathematical_reference_only: true, caps: cap, checks: [], derivative_points: [], five_rows: [], deadline_points: [], runtime_calls: 0, model_calls: 0, owner_calls: 0, old_fixture_calls: 0 };
  const ab = x => x < 0n ? -x : x;
  function bits(x) { return ab(x).toString(2).length; }
  function intermediate(x) {
    work.max_intermediate_bits = Math.max(work.max_intermediate_bits, bits(x));
    if (bits(x) > cap.intermediate_bits) throw Error("intermediate_bit_budget");
    return x;
  }
  function q(n, d = 1n) {
    if (++work.rational_operations > cap.rational_operations) throw Error("arithmetic_budget");
    n = intermediate(BigInt(n)); d = intermediate(BigInt(d));
    if (d === 0n) throw Error("zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = ab(n), b = d;
    while (b !== 0n) {
      if (++work.gcd_steps > cap.gcd_steps) throw Error("gcd_budget");
      const r = a % b; a = b; b = r;
    }
    n /= a; d /= a;
    work.max_reduced_bits = Math.max(work.max_reduced_bits, bits(n), bits(d));
    if (Math.max(bits(n), bits(d)) > cap.reduced_bits) throw Error("reduced_bit_budget");
    return Object.freeze({ n, d });
  }
  function read(s) {
    if (typeof s !== "string" || !/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s)) throw Error("rational_text");
    const p = s.split("/"), r = q(p[0], p[1] || "1");
    if (show(r) !== s) throw Error("noncanonical_rational");
    return r;
  }
  function show(x) { return x.d === 1n ? String(x.n) : String(x.n) + "/" + String(x.d); }
  const add = (a, b) => q(intermediate(a.n * b.d) + intermediate(b.n * a.d), intermediate(a.d * b.d));
  const neg = a => q(-a.n, a.d);
  const sub = (a, b) => add(a, neg(b));
  const mul = (a, b) => q(intermediate(a.n * b.n), intermediate(a.d * b.d));
  const div = (a, b) => q(intermediate(a.n * b.d), intermediate(a.d * b.n));
  const abs = a => q(ab(a.n), a.d);
  function cmp(a, b) {
    if (++work.comparisons > cap.comparisons) throw Error("comparison_budget");
    const v = intermediate(a.n * b.d) - intermediate(b.n * a.d);
    intermediate(v); return v < 0n ? -1 : v > 0n ? 1 : 0;
  }
  function check(name, condition) {
    if (out.checks.length >= cap.checks) throw Error("check_budget");
    out.checks.push({ name, passed: !!condition });
    if (!condition) throw Error("assertion_failed:" + name);
  }
  function same(name, a, b) { check(name, cmp(a, b) === 0); }
  try {
    const z = q(0), one = q(1), four = q(4), sixteen = q(16);
    function flow(E, y) {
      if (cmp(E, one) < 0 || cmp(y, neg(four)) < 0 || cmp(y, z) > 0) throw Error("flow_domain");
      return div(mul(mul(four, E), y), sub(four, mul(sub(E, one), y)));
    }
    function strict(rows) {
      if (rows.some(r => !r || !r.lo || !r.hi)) return { status: "incomplete" };
      for (const r of rows) if (cmp(r.lo, r.hi) > 0) throw Error("invalid_interval");
      const winners = rows.map((r, i) => rows.every((s, j) => i === j || cmp(r.lo, s.hi) > 0) ? i : -1).filter(i => i >= 0);
      return winners.length === 1 ? { status: "strict_winner", winner: winners[0] } : { status: "ambiguous" };
    }
    for (const eText of ["1", "17/16", "4/3"]) {
      const E = read(eText);
      for (const yText of ["-4", "-3", "-2", "-1", "0"]) {
        const y = read(yText), D = sub(four, mul(sub(E, one), y)), D2 = mul(D, D);
        const fy = div(mul(sixteen, E), D2);
        const fe = div(mul(mul(four, y), add(four, y)), D2);
        const a = add(four, mul(add(E, one), y));
        const rhs = div(mul(a, a), mul(E, D2));
        const key = eText + ":" + yText;
        check(key + ":positive_denominator", cmp(D, four) >= 0);
        check(key + ":denominator_upper", cmp(D, mul(four, E)) <= 0);
        check(key + ":fy_lower", cmp(fy, div(one, E)) >= 0);
        check(key + ":fy_upper", cmp(fy, E) <= 0);
        check(key + ":fe_nonpositive", cmp(fe, z) <= 0);
        same(key + ":exact_derivative_identity", sub(div(one, E), abs(fe)), rhs);
        check(key + ":log_parameter_lipschitz", cmp(mul(E, abs(fe)), one) <= 0);
        out.derivative_points.push({ E: eText, y: yText, denominator: show(D), fy: show(fy), fe: show(fe), identity_rhs: show(rhs) });
      }
      same(eText + ":zero_fixed", flow(E, z), z);
      same(eText + ":minus_four_fixed", flow(E, neg(four)), neg(four));
    }
    const eHi = read("4/3"), costSpan = read("1/8");
    const gross = ["-1", "-11/8", "-7/4", "-9/4", "-11/4"].map(read);
    const expectedLower = ["-48/35", "-16/9", "-80/37", "-304/115", "-368/119"].map(read);
    const rows = gross.map((g, i) => {
      const mlo = sub(g, costSpan), lo = flow(eHi, mlo), hi = flow(one, g);
      same("five_row_lower:" + i, lo, expectedLower[i]);
      same("five_row_upper:" + i, hi, g);
      out.five_rows.push({ action: i, mean_lower: show(mlo), mean_upper: show(g), lower: show(lo), upper: show(hi) });
      return { lo, hi };
    });
    same("geometric_upper", div(one, sub(one, read("3/16"))), read("16/13"));
    check("geometric_upper_below_four_thirds", cmp(read("16/13"), eHi) < 0);
    const winner = strict(rows);
    check("five_menu_strict_winner", winner.status === "strict_winner" && winner.winner === 0);
    same("uniform_strict_gap", sub(rows[0].lo, rows[1].hi), read("1/280"));
    const overlap = rows.map(r => ({ ...r })); overlap[1].hi = rows[0].lo;
    check("closed_endpoint_overlap_is_ambiguous", strict(overlap).status === "ambiguous");
    const incomplete = rows.slice(); incomplete[4] = null;
    check("fifth_competitor_missing_is_incomplete", strict(incomplete).status === "incomplete");
    const loB = read("-7/4"), maxU = read("-1");
    same("local_regret_bound", sub(maxU, loB), read("3/4"));
    same("local_regret_endpoint_attains_bound", sub(read("-1"), read("-7/4")), sub(maxU, loB));
    const a0 = read("1/64"), d = read("1/2");
    same("deadline_log_parameter", mul(mul(four, a0), d), read("1/32"));
    same("deadline_exponential_geometric_upper", div(one, sub(one, read("1/32"))), read("32/31"));
    same("deadline_early_value_lower", flow(read("32/31"), read("-1")), read("-128/125"));
    same("deadline_early_gap_lower", sub(read("-128/125"), read("-2")), read("122/125"));
    for (const eText of ["1/16", "1/256", "1/65536"]) {
      const epsilon = read(eText), early = sub(d, epsilon), late = add(d, epsilon);
      check(eText + ":early_legal", cmp(add(early, d), one) < 0);
      check(eText + ":late_illegal", cmp(add(late, d), one) > 0);
      same(eText + ":time_distance", sub(late, early), mul(q(2), epsilon));
      check(eText + ":early_refine_beats_emit", cmp(read("-128/125"), read("-2")) > 0);
      check(eText + ":late_failure_loses_to_emit", cmp(read("-4"), read("-2")) < 0);
      check(eText + ":claimed_duration_bound_cannot_cover_jump", cmp(mul(read("3/32"), mul(q(2), epsilon)), read("122/125")) < 0);
      out.deadline_points.push({ epsilon: eText, early: show(early), late: show(late), duration: "1/2", deadline: "1", early_legal: ["Emit", "Refine"], late_legal: ["Emit"], early_value_strict_lower: "-128/125", late_value: "-2" });
    }
    out.complete = true;
    out.passed = out.checks.length;
  } catch (error) {
    out.error = { name: error.name, message: error.message };
    out.passed = out.checks.filter(c => c.passed).length;
  }
  out.work = { ...work };
  return out;
}
