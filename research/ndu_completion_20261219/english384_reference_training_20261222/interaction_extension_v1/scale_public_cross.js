(function scalePublicCross(base, graph, required) {
  "use strict";
  const Q = 16777216n;
  const SIDE = 2097120n;
  const CONTROL = 8388480n;
  const need = (condition, message) => { if (!condition) throw Error(message); };
  const abs = value => value < 0n ? -value : value;
  const clip = (value, bound) => value < -bound ? -bound : value > bound ? bound : value;
  function rne(value, denominator) {
    need(denominator > 0n, "positive denominator");
    const sign = value < 0n ? -1n : 1n, magnitude = abs(value);
    let quotient = magnitude / denominator, remainder = magnitude % denominator;
    if (2n * remainder > denominator ||
        (2n * remainder === denominator && quotient % 2n === 1n)) quotient++;
    return sign * quotient;
  }
  need(base.schema === "hepta.public-single-cross-actor-candidate.v1", "accepted k1 shape");
  need(base.weights_q24.length === 800 &&
    base.weights_q24.every(row => row.length === 4 && row.every(Number.isSafeInteger)),
    "all original coefficient integers");
  need(base.bias_q24.length === 4 && base.bias_q24.every(Number.isSafeInteger), "four biases");
  need(required.length === 88 && new Set(required.map(row => row.gid)).size === 88,
    "complete original required key set");
  const oldSquares = [];
  for (let action = 0; action < 4; action++) {
    for (let side = 0; side < 2; side++) {
      oldSquares.push(base.weights_q24.slice(side * 384, (side + 1) * 384)
        .reduce((sum, row) => sum + BigInt(row[action]) ** 2n, 0n));
    }
  }
  const maximumSquare = oldSquares.reduce((a, b) => a > b ? a : b);
  need(maximumSquare > 0n && maximumSquare <= SIDE * SIDE, "nonzero admitted parent sides");
  let scale = 1n, scaleSteps = 0;
  while (maximumSquare * (2n * scale) ** 2n <= SIDE * SIDE) {
    scale *= 2n;
    scaleSteps++;
    need(scaleSteps <= 24, "bounded analytic scale selection");
  }
  const weights = base.weights_q24.map((row, index) =>
    row.map(value => index < 768 ? Number(BigInt(value) * scale) : value));
  const bias = base.bias_q24.slice(), parameterChecks = [];
  for (let action = 0; action < 4; action++) {
    const sides = [];
    for (let side = 0; side < 2; side++) {
      const values = weights.slice(side * 384, (side + 1) * 384).map(row => BigInt(row[action]));
      const square = values.reduce((sum, value) => sum + value * value, 0n);
      const l1 = values.reduce((sum, value) => sum + abs(value), 0n);
      const maximum = values.reduce((m, value) => abs(value) > m ? abs(value) : m, 0n);
      need(square <= SIDE * SIDE && l1 <= 3n * Q && maximum <= Q / 8n,
        "original inner C and typed exporter head limits");
      sides.push({squared_codes: String(square), l1_codes: String(l1),
        max_abs_code: String(maximum)});
    }
    const controlL1 = weights.slice(768).reduce((sum, row) => sum + BigInt(Math.abs(row[action])), 0n);
    need(controlL1 <= CONTROL && BigInt(Math.abs(bias[action])) <= SIDE, "original control C");
    parameterChecks.push({action, sides, control_l1: String(controlL1), bias_abs: Math.abs(bias[action])});
  }
  const offset = 32n * scale, denominator = 512n * scale;
  const rows = [];
  let minimumGap = null, clips = 0, maxMixed = 0n, maxCross = 0n;
  for (const binding of required) {
    const node = graph.nodes[binding.gid];
    need(node && node.kind === "choice" && node.query_input_q24.length === 800,
      "original graph input");
    const input = node.query_input_q24, legal = node.legal, target = binding.target;
    need(input.every(Number.isSafeInteger) && legal.length === 4 &&
      legal.every(value => typeof value === "boolean") && legal[target] === true, "public input and target");
    const projections = [], control = [], before = [];
    for (let action = 0; action < 4; action++) {
      const sides = [0, 1].map(side => {
        let dot = 0n;
        for (let index = side * 384; index < (side + 1) * 384; index++)
          dot += BigInt(weights[index][action]) * BigInt(input[index]);
        return clip(rne(dot, Q), 8n * Q);
      });
      let accumulator = BigInt(bias[action]) * Q;
      for (let index = 768; index < 800; index++)
        accumulator += BigInt(weights[index][action]) * BigInt(input[index]);
      const value = rne(accumulator, Q);
      projections.push(sides);
      control.push(value);
      before.push(sides[0] + sides[1] + value);
      need(abs(before[action]) <= 53n * Q / 8n, "original bound before fusion");
    }
    const product = (projections[1][0] + offset) * (projections[1][1] + offset);
    const joint = -rne(7n * product, denominator);
    const mixed = before.slice();
    mixed[1] += joint;
    mixed[2] -= joint;
    const scores = mixed.map(value => {
      const clipped = clip(value, Q / 16n);
      clips += Number(clipped !== value);
      maxMixed = abs(value) > maxMixed ? abs(value) : maxMixed;
      return clipped * 16384n;
    });
    maxCross = abs(joint) > maxCross ? abs(joint) : maxCross;
    const best = scores.filter((_, action) => legal[action]).reduce((a, b) => a > b ? a : b);
    const ties = [0, 1, 2, 3].filter(action => legal[action] && scores[action] === best);
    const selected = ties.length === 1 ? ties[0] : 3;
    const gap = [0, 1, 2, 3].filter(action => action !== target)
      .map(action => (scores[target] - scores[action]) / 16384n).reduce((a, b) => a < b ? a : b);
    need(selected === target && ties.length === 1 && gap > 0n, "all four strict original target");
    minimumGap = minimumGap === null || gap < minimumGap ? gap : minimumGap;
    rows.push({gid: binding.gid, target, selected, ties, legal,
      projections_q24: projections.map(side => side.map(Number)), control_q24: control.map(Number),
      before_fusion_q24: before.map(Number), product_q48: String(product), cross_q24: Number(joint),
      mixed_q24: mixed.map(Number), scores_q32: scores.map(String), gap_q24: Number(gap)});
  }
  function perturbationEnvelope(radius) {
    const rho = BigInt(radius);
    let margin = null;
    const rowBounds = [];
    for (const row of rows) {
      const l = BigInt(row.projections_q24[1][0]) + offset;
      const r = BigInt(row.projections_q24[1][1]) + offset;
      const products = [(l-rho)*(r-rho), (l-rho)*(r+rho), (l+rho)*(r-rho), (l+rho)*(r+rho)];
      const productLow = products.reduce((a, b) => a < b ? a : b);
      const productHigh = products.reduce((a, b) => a > b ? a : b);
      const jointLow = -rne(7n * productHigh, denominator), jointHigh = -rne(7n * productLow, denominator);
      const joint = BigInt(row.cross_q24);
      const low = row.mixed_q24.map(value => BigInt(value) - 3n * rho);
      const high = row.mixed_q24.map(value => BigInt(value) + 3n * rho);
      low[1] += jointLow - joint;
      high[1] += jointHigh - joint;
      low[2] -= jointHigh - joint;
      high[2] -= jointLow - joint;
      const gap = clip(low[row.target], Q / 16n) -
        [0,1,2,3].filter(action => action !== row.target)
          .map(action => clip(high[action], Q / 16n)).reduce((a,b) => a > b ? a : b);
      need(gap > 0n, "strict choice under post-projection perturbations");
      margin = margin === null || gap < margin ? gap : margin;
      rowBounds.push({gid: row.gid, lower_gap_q24: Number(gap)});
    }
    return {radius_q24: radius, minimum_lower_gap_q24: Number(margin), rows: rowBounds,
      scope: "Each of the eight returned projections and four control returns may independently change by at most radius ticks. Audit-only robustness; exact runtime equality remains required."};
  }
  const headBound = 8n * Q, numeratorBound = 7n * (headBound + offset) ** 2n;
  const jointBound = rne(numeratorBound, denominator);
  const mixedBound = 2n * headBound + CONTROL + SIDE + jointBound;
  need(numeratorBound < 2n ** 57n && mixedBound < 2n ** 63n, "full clipped-head signed64 domain");
  need(clips === 0, "all original88 stay inside score clip");
  return {schema: "hepta.public-single-cross-scaled-actor-candidate.v1", Q24: Number(Q),
    weights_q24: weights, bias_q24: bias,
    interaction: {scale: Number(scale), shift_ticks: Number(offset), numerator: -7,
      denominator: Number(denominator), rounding: "signed ties-to-even",
      formula: "J=-RNE(7*(l+32K)*(r+32K)/(512K)); mixed[1]+=J; mixed[2]-=J",
      placement: "after original control and before common clip", new_public_input_coordinates: 0,
      new_cross_scalars: 1, new_side_projection_parameters: 0},
    construction: {scale_selection: "largest power of two allowed by the original side L2 code radius",
      scale_steps: scaleSteps, parent_max_side_squared: String(maximumSquare),
      next_power_squared: String(maximumSquare * (2n * scale) ** 2n),
      original_side_bound_squared: String(SIDE * SIDE), target_used_in_scale_selection: false,
      original_control_and_bias_unchanged: true, new_Gram_solves: 0, new_fit: 0, new_oracle: 0},
    base_C: {all_pass: true, checks: parameterChecks},
    exact_readout: {rows, all88_match: true, all_four_unique: true, min_gap_q24: Number(minimumGap),
      max_abs_mixed_q24: Number(maxMixed), max_abs_cross_q24: Number(maxCross), clipped_values: clips},
    perturbation_256: perturbationEnvelope(256),
    full_domain: {seven_product_abs_max: String(numeratorBound), cross_abs_max: String(jointBound),
      mixed_abs_max: String(mixedBound), signed_i64_safe: true},
    scope: {original_native_class: false, unchanged_original_800_input: true,
      base_parameters_still_original_C: true, new_H_calls: 0, actual_new_typed_export_run: false,
      actual_new_reader_H: false, physical_service_fee_acceptance: false,
      backend: "Root exact BigInt construction and original input verification"}};
})
