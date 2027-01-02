// Independent exact full-alpha reference; authored source, zero executions.
// Formal mathematical boundary extension: 0 <= p <= 1, outside EIC1 at endpoints.
// Only p admission and its error text differ from the strict reference; formulas unchanged.
function fullAlphaReference(model, maxHorizon, ops) {
  const {F, add, sub, mul, cmp} = ops;
  const z = F(0n, 1n), one = F(1n, 1n), half = F(1n, 2n);
  if (!Number.isInteger(maxHorizon) || maxHorizon < 0 || maxHorizon > 3)
    throw new RangeError("full reference horizon must be 0..3");
  function parse(value, label) {
    if (typeof value !== "string" || !/^-?\d+(?:\/[1-9]\d*)?$/.test(value))
      throw new TypeError("fraction string required: " + label);
    const bits = value.split("/");
    return F(BigInt(bits[0]), bits.length === 2 ? BigInt(bits[1]) : 1n);
  }
  function bounded(value, low, high, label) {
    if (cmp(value, low) < 0 || cmp(value, high) > 0)
      throw new RangeError("fraction outside domain: " + label);
    return value;
  }
  if (!model || typeof model !== "object" || Array.isArray(model))
    throw new TypeError("explicit model required");
  const keys = ["p", "h", "utility", "actionCost", "observationCost", "discount"];
  if (Object.keys(model).length !== keys.length || keys.some(k => !Object.hasOwn(model, k)))
    throw new TypeError("exact model field set required");
  const p = parse(model.p, "p"), hazard = bounded(parse(model.h, "h"), z, half, "h");
  if (cmp(p, z) < 0 || cmp(p, one) > 0)
    throw new RangeError("formal p must be in the closed interval [0,1]");
  if (!Array.isArray(model.utility) || model.utility.length !== 2 ||
      model.utility.some(row => !Array.isArray(row) || row.length !== 2) ||
      !Array.isArray(model.actionCost) || model.actionCost.length !== 2)
    throw new TypeError("two hidden signs and two terminal actions required");
  const minusOne = sub(z, one);
  const utility = model.utility.map((row, a) => row.map((v, s) =>
    bounded(parse(v, "utility" + a + s), minusOne, one, "utility")));
  const actionCost = model.actionCost.map(v => bounded(parse(v, "actionCost"), z, one, "actionCost"));
  const observationCost = bounded(parse(model.observationCost, "observationCost"), z, one, "observationCost");
  const discount = bounded(parse(model.discount, "discount"), z, one, "discount");
  const noError = sub(one, p), stay = sub(one, hazard);
  const terminal = utility.map((row, a) => row.map(v => sub(v, actionCost[a])));
  const tables = {}, rowCounts = [];
  function put(name, alpha, policy) {
    if (alpha.length !== policy.length) throw new Error("reference layout mismatch");
    tables[name] = Object.freeze({
      alpha: Object.freeze(alpha.map(row => Object.freeze(row))),
      policy: Object.freeze(policy.map(row => Object.freeze(row)))
    });
  }
  for (const phase of ["ordinary", "genesis"])
    put(phase + "_0", terminal.map(row => row.slice()), [[0,-1,-1],[1,-1,-1]]);
  rowCounts.push(2);
  for (let depth = 1; depth <= maxHorizon; depth++) {
    const lower = tables["ordinary_" + (depth - 1)].alpha;
    const expected = 2 + lower.length * lower.length;
    if (expected > 4096) throw new RangeError("full policy table budget exceeded");
    for (const phase of ["ordinary", "genesis"]) {
      const alpha = terminal.map(row => row.slice());
      const policy = [[0,-1,-1],[1,-1,-1]];
      for (let minusChild = 0; minusChild < lower.length; minusChild++) {
        for (let plusChild = 0; plusChild < lower.length; plusChild++) {
          const am = lower[minusChild], ap = lower[plusChild];
          // Hidden order (+,-); sensor order (-,+).
          // Each child already contains all future discounted fees/utility.
          const e0 = add(mul(noError, am[0]), mul(p, ap[0]));
          const e1 = add(mul(p, am[1]), mul(noError, ap[1]));
          let v0 = e0, v1 = e1;
          if (phase === "ordinary") {
            // T[next][old] pullback. No posterior normalization is involved.
            v0 = add(mul(stay, e0), mul(hazard, e1));
            v1 = add(mul(hazard, e0), mul(stay, e1));
          }
          alpha.push([
            sub(mul(discount, v0), observationCost),
            sub(mul(discount, v1), observationCost)
          ]);
          policy.push([2, minusChild, plusChild]);
        }
      }
      if (alpha.length !== expected) throw new Error("full enumeration count mismatch");
      put(phase + "_" + depth, alpha, policy);
    }
    rowCounts.push(expected);
  }
  return Object.freeze({tables: Object.freeze(tables), rowCounts: Object.freeze(rowCounts),
    semantics: "exact rational pre-F32 Bellman coefficient vectors; full policy enumeration",
    order: "terminal 0, terminal 1, minus child outer, plus child inner; children ordinary_(h-1)"});
}
