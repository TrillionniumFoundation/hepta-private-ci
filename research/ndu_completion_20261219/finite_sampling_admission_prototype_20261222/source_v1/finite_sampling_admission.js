"use strict";

// Source-only bounded arithmetic prototype. No sampling or empirical guarantee.
// The caller must bind this source and the predeclared full input bytes.
function finiteSamplingAdmissionV1(raw) {
  const CAPS = Object.freeze({
    input_chars: 32768, rows: 8, atoms: 8, horizon: 4,
    decimal_chars: 40, bits: 128, gcd_steps_per_call: 256,
    parses: 1, checks: 10000, integer_ops: 50000, rational_ops: 12000,
    gcd_steps: 30000, comparisons: 12000, exports: 8192,
    rows_entered: 8, rows_completed: 8, counts_checked: 64,
    atoms_checked: 64, rank_steps: 4
  });
  const work = {
    parses: 0, checks: 0, integer_ops: 0, rational_ops: 0,
    gcd_steps: 0, comparisons: 0, exports: 0,
    rows_entered: 0, rows_completed: 0, counts_checked: 0,
    atoms_checked: 0, rank_steps: 0, input_chars: 0, max_bits: 0
  };
  const out = {
    schema: "hepta.finite-sampling.admission.result.v1",
    complete: false, accepted: false, first_error: null,
    scope: "conditional_exact_arithmetic_only",
    sampling_hypotheses_verified: false,
    protected_runtime_identity_verified: false,
    rows: [], current_row: null, confidence: null, composition: null,
    work, caps: CAPS, refused_reservation: null
  };
  const context = { stage: "input", row: null, atom: null };
  function fail(code) { const e = new Error(code); e.admission_code = code; throw e; }
  function charge(key, n) {
    const amount = n === undefined ? 1 : n;
    if (work[key] + amount > CAPS[key]) {
      out.refused_reservation = { counter: key, used: work[key], requested: amount, cap: CAPS[key] };
      fail("WorkCap");
    }
    work[key] += amount;
  }
  function requireThat(ok, code) { charge("checks"); if (!ok) fail(code); }
  function object(x, names) {
    requireThat(x !== null && typeof x === "object" && !Array.isArray(x), "ObjectShape");
    const keys = Object.keys(x);
    requireThat(keys.length === names.length, "ObjectFields");
    for (const key of keys) requireThat(names.includes(key), "ObjectFields");
  }
  function array(x, length, max, code) {
    requireThat(Array.isArray(x), code);
    requireThat(x.length <= max && (length === null || x.length === length), code);
  }
  function small(x, min, max, code) {
    requireThat(Number.isSafeInteger(x) && x >= min && x <= max, code); return x;
  }
  function id(x) {
    requireThat(typeof x === "string" && x.length >= 1 && x.length <= 32, "Identifier");
    requireThat(/^[A-Za-z0-9_]+$/.test(x), "Identifier"); return x;
  }
  function bounded(x) {
    const n = (x < 0n ? -x : x).toString(2).length;
    if (n > work.max_bits) work.max_bits = n;
    requireThat(n <= CAPS.bits, "IntegerBits"); return x;
  }
  function int(s, unsigned) {
    requireThat(typeof s === "string" && s.length <= CAPS.decimal_chars, "IntegerEncoding");
    requireThat(/^(0|[1-9][0-9]*|-[1-9][0-9]*)$/.test(s), "IntegerEncoding");
    const x = bounded(BigInt(s));
    if (unsigned) requireThat(x >= 0n, "UnsignedInteger");
    return x;
  }
  function op(kind, a, b) {
    charge("integer_ops");
    let x;
    if (kind === "add") x = a + b;
    else if (kind === "sub") x = a - b;
    else if (kind === "mul") x = a * b;
    else if (kind === "div") { requireThat(b !== 0n, "ZeroDivisor"); x = a / b; }
    else if (kind === "mod") { requireThat(b !== 0n, "ZeroDivisor"); x = a % b; }
    else fail("InternalOperation");
    return bounded(x);
  }
  function gcd(a, b) {
    a = a < 0n ? -a : a;
    let local = 0;
    while (b !== 0n) {
      requireThat(local < CAPS.gcd_steps_per_call, "GcdCap");
      charge("gcd_steps"); local += 1;
      const r = op("mod", a, b); a = b; b = r;
    }
    return a;
  }
  function rat(n, d) {
    charge("rational_ops"); requireThat(d > 0n, "RationalDenominator");
    bounded(n); bounded(d);
    const g = gcd(n, d);
    return [op("div", n, g), op("div", d, g)];
  }
  function readRat(x) {
    array(x, 2, 2, "RationalShape");
    const n = int(x[0], false), d = int(x[1], true);
    requireThat(d > 0n, "RationalDenominator");
    const r = rat(n, d);
    requireThat(r[0] === n && r[1] === d, "NoncanonicalRational");
    return r;
  }
  function add(a, b) { return rat(op("add", op("mul", a[0], b[1]), op("mul", b[0], a[1])), op("mul", a[1], b[1])); }
  function sub(a, b) { return rat(op("sub", op("mul", a[0], b[1]), op("mul", b[0], a[1])), op("mul", a[1], b[1])); }
  function mul(a, b) { return rat(op("mul", a[0], b[0]), op("mul", a[1], b[1])); }
  function cmp(a, b) {
    charge("comparisons");
    const x = op("mul", a[0], b[1]), y = op("mul", b[0], a[1]);
    return x < y ? -1 : x > y ? 1 : 0;
  }
  const ZERO = [0n, 1n], ONE = [1n, 1n], TWO = [2n, 1n];
  function nonnegative(r, code) { requireThat(cmp(r, ZERO) >= 0, code); return r; }
  function fmt(r) { charge("exports", 2); return [r[0].toString(), r[1].toString()]; }
  function integerText(x) { charge("exports"); return x.toString(); }
  function sameRat(a, b) { return a[0] === b[0] && a[1] === b[1]; }
  function maxRat(a, b) { return cmp(a, b) >= 0 ? a : b; }

  try {
    requireThat(typeof raw === "string", "InputString");
    work.input_chars = raw.length;
    requireThat(raw.length <= CAPS.input_chars, "InputSize");
    charge("parses");
    let x;
    try { x = JSON.parse(raw); } catch (_) { fail("InputJSON"); }
    object(x, ["schema", "coverage", "horizon", "required_actions", "rows",
      "delta_budget", "terminal_error", "candidate", "incumbent", "gain_margin"]);
    requireThat(x.schema === "hepta.finite-sampling.admission.input.v1", "Schema");
    context.stage = "catalogue";
    requireThat(x.coverage === "bidirectional", "FullCoverageRequired");
    const H = small(x.horizon, 1, CAPS.horizon, "Horizon");
    array(x.required_actions, H, CAPS.horizon, "ActionCatalogue");
    array(x.rows, null, CAPS.rows, "Rows");
    requireThat(x.rows.length >= 1, "Rows");
    const expected = [], seenRows = [], seenKeys = [];
    for (let t = 0; t < H; t += 1) {
      array(x.required_actions[t], null, CAPS.rows, "ActionCatalogue");
      requireThat(x.required_actions[t].length >= 1, "ActionCatalogue");
      const local = [];
      for (const a0 of x.required_actions[t]) {
        const a = id(a0);
        requireThat(!local.includes(a), "ActionDuplicate"); local.push(a);
        expected.push(String(t) + ":" + a);
      }
    }
    requireThat(expected.length === x.rows.length, "IncompleteActionCatalogue");
    const rowFields = ["id", "rank", "action", "n", "q", "beta", "atoms", "counts",
      "d_rep", "alias_separation", "branch_defect", "span", "lip", "risk_rep_tv", "risk_parent"];
    for (const row of x.rows) {
      object(row, rowFields);
      const rid = id(row.id), rank = small(row.rank, 0, H - 1, "Rank"), action = id(row.action);
      const key = String(rank) + ":" + action;
      requireThat(!seenRows.includes(rid) && !seenKeys.includes(key), "DuplicateRow");
      requireThat(expected.includes(key), "ActionOutsideCatalogue");
      seenRows.push(rid); seenKeys.push(key);
    }
    requireThat(expected.every(k => seenKeys.includes(k)), "IncompleteActionCatalogue");
    const deltaBudget = nonnegative(readRat(x.delta_budget), "ConfidenceBudget");
    requireThat(cmp(deltaBudget, ONE) < 0, "ConfidenceBudget");
    const terminal = nonnegative(readRat(x.terminal_error), "TerminalError");
    const margin = nonnegative(readRat(x.gain_margin), "GainMargin");
    let confidenceSum = ZERO;
    const defects = Array.from({ length: H }, () => ZERO);
    const lipschitz = Array.from({ length: H }, () => ZERO);

    for (const row of x.rows) {
      context.stage = "counts"; context.row = row.id; context.atom = null;
      charge("rows_entered");
      const rec = { id: row.id, rank: row.rank, action: row.action };
      out.current_row = rec;
      const n = int(row.n, true); requireThat(n > 0n, "SampleCount");
      array(row.atoms, null, CAPS.atoms, "Atoms"); requireThat(row.atoms.length >= 1, "Atoms");
      array(row.counts, row.atoms.length, CAPS.atoms, "CountsAtomSet");
      const k = row.atoms.length, atomIds = [], countValues = [], probabilities = [];
      let sum = 0n;
      for (let i = 0; i < k; i += 1) {
        object(row.atoms[i], ["id", "child_rank", "remaining", "cost", "reserve", "capital"]);
        const aid = id(row.atoms[i].id);
        requireThat(!atomIds.includes(aid), "AtomDuplicate"); atomIds.push(aid);
        object(row.counts[i], ["id", "count"]);
        requireThat(row.counts[i].id === aid, "CountsAtomSet");
        const count = int(row.counts[i].count, true);
        charge("counts_checked"); sum = op("add", sum, count); countValues.push(count);
      }
      requireThat(sum === n, "CountTotal");
      for (const count of countValues) probabilities.push(rat(count, n));
      rec.n = integerText(n);
      rec.atom_ids = atomIds.slice();
      rec.probabilities = probabilities.map(fmt);
      rec.zero_frequency_atoms = atomIds.filter((_, i) => countValues[i] === 0n);
      context.stage = "row_confidence";
      const beta = nonnegative(readRat(row.beta), "Beta");
      requireThat(cmp(beta, ONE) < 0, "Beta");
      let rowDelta;
      if (k === 1) {
        requireThat(sameRat(beta, ZERO) && row.q === 0, "SingletonProfile");
        rowDelta = ZERO;
        rec.confidence = { beta: fmt(beta), delta: fmt(rowDelta), lhs: null, rhs: null };
      } else {
        requireThat(cmp(beta, ZERO) > 0, "Beta");
        const q = small(row.q, 1, 16, "DyadicExponent");
        charge("integer_ops"); const denominator = bounded(1n << BigInt(q));
        rowDelta = rat(1n, denominator);
        const lhs = op("mul", op("mul", op("mul", 20n, n), beta[0]), beta[0]);
        const rhs = op("mul", op("mul", op("mul", 7n, BigInt(k + q)), beta[1]), beta[1]);
        rec.confidence = { beta: fmt(beta), delta: fmt(rowDelta), lhs: integerText(lhs), rhs: integerText(rhs) };
        requireThat(lhs >= rhs, "ConfidenceSampleSize");
      }
      confidenceSum = add(confidenceSum, rowDelta);
      context.stage = "structural_budget";
      rec.atom_budgets = [];
      for (let i = 0; i < k; i += 1) {
        const a = row.atoms[i]; context.atom = a.id;
        const remaining = int(a.remaining, true), cost = int(a.cost, true), reserve = int(a.reserve, true);
        charge("atoms_checked");
        const childRank = small(a.child_rank, 1, H, "ChildRank");
        const needed = op("add", cost, reserve);
        rec.atom_budgets.push({ id: a.id, child_rank: childRank, count: integerText(countValues[i]),
          remaining: integerText(remaining), needed: integerText(needed) });
        requireThat(childRank === row.rank + 1, "NonAdjacentRank");
        requireThat(needed <= remaining, "PathBudget");
      }
      context.atom = null; context.stage = "representation";
      const rep = nonnegative(readRat(row.d_rep), "RepresentationBound");
      const separation = nonnegative(readRat(row.alias_separation), "AliasSeparation");
      rec.representation = { d_rep: fmt(rep), known_alias_separation: fmt(separation) };
      requireThat(cmp(mul(TWO, rep), separation) >= 0, "AliasDefect");
      const branch = nonnegative(readRat(row.branch_defect), "BranchDefect");
      const span = nonnegative(readRat(row.span), "BranchSpan");
      const lip = nonnegative(readRat(row.lip), "Lipschitz");
      const riskRep = nonnegative(readRat(row.risk_rep_tv), "RiskRepresentation");
      requireThat(cmp(riskRep, ONE) <= 0, "RiskRepresentation");
      context.stage = "conditional_risk";
      const capitals = row.atoms.map(a => readRat(a.capital));
      const parent = readRat(row.risk_parent);
      let mean = ZERO, lo = capitals[0], hi = capitals[0];
      for (let i = 0; i < k; i += 1) {
        mean = add(mean, mul(probabilities[i], capitals[i]));
        if (cmp(capitals[i], lo) < 0) lo = capitals[i];
        if (cmp(capitals[i], hi) > 0) hi = capitals[i];
      }
      const riskSpan = sub(hi, lo), rawRadius = add(beta, riskRep);
      const radius = cmp(rawRadius, ONE) > 0 ? ONE : rawRadius;
      const buffer = mul(riskSpan, radius), upper = add(mean, buffer), slack = sub(parent, upper);
      rec.risk = { mean: fmt(mean), span: fmt(riskSpan), radius: fmt(radius),
        buffer: fmt(buffer), upper: fmt(upper), parent: fmt(parent), slack: fmt(slack) };
      requireThat(cmp(upper, parent) <= 0, "ConditionalRisk");
      const defect = add(add(rep, branch), mul(span, beta));
      rec.defect = fmt(defect); rec.lipschitz = fmt(lip);
      defects[row.rank] = maxRat(defects[row.rank], defect);
      lipschitz[row.rank] = maxRat(lipschitz[row.rank], lip);
      charge("rows_completed");
      out.rows.push(rec); out.current_row = null;
    }
    context.stage = "confidence_sum"; context.row = null; context.atom = null;
    out.confidence = { sum: fmt(confidenceSum), budget: fmt(deltaBudget) };
    requireThat(cmp(confidenceSum, deltaBudget) <= 0, "ConfidenceAllocation");
    context.stage = "composition";
    object(x.candidate, ["terminal_residual", "rho", "alpha", "estimate"]);
    object(x.incumbent, ["terminal_residual", "residual", "estimate"]);
    array(x.candidate.rho, H, CAPS.horizon, "ResidualShape");
    array(x.candidate.alpha, H, CAPS.horizon, "ResidualShape");
    array(x.incumbent.residual, H, CAPS.horizon, "ResidualShape");
    const rho = x.candidate.rho.map(v => nonnegative(readRat(v), "Residual"));
    const alpha = x.candidate.alpha.map(v => nonnegative(readRat(v), "Gap"));
    const oldResidual = x.incumbent.residual.map(v => nonnegative(readRat(v), "Residual"));
    const newTerminal = nonnegative(readRat(x.candidate.terminal_residual), "Residual");
    const oldTerminal = nonnegative(readRat(x.incumbent.terminal_residual), "Residual");
    const delta = new Array(H + 1), en = new Array(H + 1), eo = new Array(H + 1);
    delta[H] = terminal; en[H] = add(terminal, newTerminal); eo[H] = add(terminal, oldTerminal);
    for (let t = H - 1; t >= 0; t -= 1) {
      charge("rank_steps");
      delta[t] = add(defects[t], mul(lipschitz[t], delta[t + 1]));
      en[t] = add(add(add(rho[t], alpha[t]), defects[t]), mul(lipschitz[t], en[t + 1]));
      eo[t] = add(add(oldResidual[t], defects[t]), mul(lipschitz[t], eo[t + 1]));
    }
    const newValue = readRat(x.candidate.estimate), oldValue = readRat(x.incumbent.estimate);
    const gain = sub(sub(sub(newValue, oldValue), en[0]), eo[0]);
    out.composition = { d: defects.map(fmt), L: lipschitz.map(fmt),
      Delta: delta.map(fmt), candidate_E: en.map(fmt), incumbent_E: eo.map(fmt),
      gain_lower: fmt(gain), gain_margin: fmt(margin) };
    context.stage = "gain";
    requireThat(cmp(gain, margin) > 0, "GainNotStrict");
    // Set completion only after every counted computation, export and gate.
    out.accepted = true; out.complete = true;
  } catch (e) {
    out.accepted = false; out.complete = false;
    out.first_error = { code: e && e.admission_code ? e.admission_code : "InternalException",
      stage: context.stage, row: context.row, atom: context.atom };
  }
  return out;
}
