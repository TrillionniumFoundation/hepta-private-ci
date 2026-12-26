"use strict";
// Optional saved native-trace -> affine stopped operator. No model, library exp or IO.
function makePenStoppedAffineV1(makeRational) {
  const MODEL = "2efca33c1270f0f38ca8489db93dbc4ca3326111a48700a3014efe792dcc4f74";
  const ROWS = "284a5cc89d5de03322252d533c2d444b7a44ebc210d200e7afe23561a3507e10";
  const IDS = [0, 1, 24, 512, 1313, 1790, 2048, 3497];
  const RAW = [
    [88,92,2,99,16,66,94,37,70,0,0,24,42,65,100,100],
    [80,100,18,98,60,66,100,29,42,0,0,23,42,61,56,98],
    [88,100,42,77,12,50,0,22,45,0,100,17,73,44,15,49],
    [72,89,88,80,71,100,72,85,100,57,87,18,41,0,0,21],
    [33,80,24,99,82,100,82,77,84,53,100,30,67,9,0,0],
    [50,100,13,80,76,54,100,16,40,0,37,42,53,84,0,98],
    [100,97,23,100,14,67,65,34,43,0,0,26,39,62,93,96],
    [38,100,37,81,12,55,0,28,52,27,100,42,86,26,65,0]
  ];
  const structuralCaps = Object.freeze({
    api_calls: 1, words: 4096, word_equalities: 1200,
    cells: 192, events: 192, exponent_brackets: 386, taylor_terms: 9650
  });
  function fold(trace, utility = null) {
    const R = makeRational({
      integer_ops: 2000000, gcd_steps: 1000000, rational_ops: 250000,
      comparisons: 30000, input_rationals: 32, states: 0, actions: 0,
      atoms: 0, neural_units: 0, q32_products: 0, policies: 0
    });
    const w = Object.fromEntries(Object.keys(structuralCaps).map(k => [k, 0]));
    let stage = "trace_admission";
    const tick = (k, n = 1) => {
      if (!Object.hasOwn(structuralCaps, k) || !Number.isSafeInteger(n) || n < 0 ||
          n > structuralCaps[k] - w[k]) R.fail("structural_limit_" + k);
      w[k] += n;
    };
    const need = (test, code) => { if (!test) R.fail(code); };
    const eq = (a, b) => { tick("word_equalities"); need(a === b, "word_chain"); };
