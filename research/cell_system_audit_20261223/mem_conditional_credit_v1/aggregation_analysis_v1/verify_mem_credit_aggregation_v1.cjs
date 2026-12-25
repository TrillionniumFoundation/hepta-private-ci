function verifyMemCreditAggregationV1() {
  const Q = 1n << 24n;
  const abs = x => x < 0n ? -x : x;
  const rne = (x, d) => {
    if (d <= 0n) throw new Error("positive divisor required");
    const a = abs(x), q = a / d, r = a % d;
    const rounded = q + ((2n * r > d || (2n * r === d && q % 2n === 1n)) ? 1n : 0n);
    return x < 0n ? -rounded : rounded;
  };
  const clip = (x, lo, hi) => x < lo ? lo : x > hi ? hi : x;
  const histogram = values => {
    const out = {};
    for (const value of values) out[String(value)] = (out[String(value)] || 0) + 1;
    return out;
  };
  const verify = (name, theta, targets, eta) => {
    if (theta % 4n !== 0n || abs(theta) > Q || eta < 0n || eta > Q ||
        targets.some(y => abs(y) > Q / 4n)) throw new Error("profile domain");
    const n = BigInt(targets.length), memory = theta / 4n;
    const outputGradients = targets.map(y => 2n * (memory - y));
    if (outputGradients.some(g => abs(g) > Q)) throw new Error("trace input domain");
    const credits = outputGradients.map(g => rne(g, 4n));
    const cumulative = credits.reduce((a, b) => a + b, 0n);
    const step = rne(eta * cumulative, Q);
    const candidate = 4n * rne(clip(theta - step, -Q, Q), 4n);
    const nextMemory = candidate / 4n;
    const numerator = m => targets.reduce((sum, y) => sum + (m - y) ** 2n, 0n);
    const before = numerator(memory), after = numerator(nextMemory);
    const sumY = targets.reduce((sum, y) => sum + y, 0n);
    const exactGap = (nextMemory - memory) * (n * (nextMemory + memory) - 2n * sumY);
    if (after - before !== exactGap) throw new Error("exact quadratic identity");
    const twiceExactGradient = n * memory - sumY;
    if (abs(2n * cumulative - twiceExactGradient) > n) throw new Error("credit error bound");
    const idealScaled = clip(2n * Q * theta - eta * twiceExactGradient, -2n * Q * Q, 2n * Q * Q);
    if (abs(2n * Q * candidate - idealScaled) > eta * n + 5n * Q) throw new Error("projection error bound");
    return {
      name, n: String(n), theta_q24: String(theta), eta_q24: String(eta),
      targets_q24_histogram: histogram(targets), credits_q24_histogram: histogram(credits),
      cumulative_credit_q24: String(cumulative), rounded_step_q24: String(step),
      candidate_theta_q24: String(candidate), exact_loss_before_numerator: String(before),
      exact_loss_after_numerator: String(after), exact_loss_denominator: String(Q * Q),
      exact_loss_gap_numerator: String(exactGap),
      exact_gradient_twice_q24: String(twiceExactGradient),
      continuous_step_meets_eta_le_16_over_n: eta * n <= 16n * Q,
      continuous_step_meets_eta_le_8_over_n: eta * n <= 8n * Q
    };
  };
  const identical = Array.from({length: 64}, () => Q / 64n);
  const results = [
    verify("64 uses: unnormalised eta=1 increases loss 49-fold", 0n, identical, Q),
    verify("same inputs: eta=1/8 reaches exact optimum", 0n, identical, Q / 8n),
    verify("same inputs: eta=1/4 has equal loss", 0n, identical, Q / 4n),
    verify("8 uses: Q24 credit and grid ties raise numerator from 11 to 13", 4n,
      [-1n, -1n, 2n, 2n, 1n, 1n, 1n, 0n], Q)
  ];
  if (BigInt(results[0].exact_loss_after_numerator) !== 49n * BigInt(results[0].exact_loss_before_numerator) ||
      results[1].exact_loss_after_numerator !== "0" ||
      results[2].exact_loss_after_numerator !== results[2].exact_loss_before_numerator ||
      results[3].exact_loss_before_numerator !== "11" || results[3].exact_loss_after_numerator !== "13") {
    throw new Error("declared exact counterexamples do not hold");
  }
  return {
    schema: "hepta.mem.credit-aggregation.exact-arithmetic.v1",
    status: "FOUR_EXACT_ARITHMETIC_CASES_VERIFIED",
    arithmetic: "JavaScript BigInt only; rational losses represented by exact integer numerator and denominator",
    profile_q: String(Q),
    data_source: "Four declared synthetic algebraic inputs, no study data",
    actual_execution: {arithmetic_cases: 4, reader_calls: 0, hia_native_calls: 0, model_training: 0, rust_tests: 0},
    results
  };
}

module.exports = verifyMemCreditAggregationV1;
if (require.main === module) console.log(JSON.stringify(verifyMemCreditAggregationV1(), null, 2));
