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
    function word(x) {
      tick("words"); R.integer(x, 0, 0xffffffff, "u32_word");
      need(((x >>> 23) & 255) !== 255, "finite_f32"); return x;
    }
    function arrayWords(x, n) { R.array(x, n, n); return x.map(word); }
    function qword(x) {
      const e = (x >>> 23) & 255, fraction = x & 0x7fffff;
      let n = BigInt(e === 0 ? fraction : fraction + 0x800000);
      if (x >>> 31) n = -n;
      const p = e === 0 ? -149 : e - 150;
      R.tick("integer_ops"); const scale = 1n << BigInt(Math.abs(p)); R.bits(scale);
      return p < 0 ? R.Q(n, scale) : R.Q(R.I("*", n, scale), 1n);
    }
    function expPoint(x) {
      tick("exponent_brackets");
      need(R.cmp(x, R.zero) >= 0 && R.cmp(x, R.Q(2n)) <= 0, "exp_domain");
      let term = R.one, sum = R.one, upper = null;
      for (let n = 1; n <= 25; n++) {
        tick("taylor_terms");
        term = R.div(R.mul(term, x), R.Q(BigInt(n)));
        sum = n % 2 ? R.sub(sum, term) : R.add(sum, term);
        if (n === 24) upper = sum;
      }
      need(R.cmp(sum, R.zero) > 0 && R.cmp(sum, upper) <= 0, "exp_enclosure");
      return [sum, upper]; // S25 <= exp(-x) <= S24 for 0 <= x <= 2.
    }
    function expTime(x) {
      need(R.cmp(x, R.zero) >= 0 && R.cmp(x, R.Q(2n)) <= 0, "clock_domain");
      // Exact outward clock projection, never a replacement midpoint.
      const grid = 18446744073709551616n;
      const scaled = R.I("*", x[0], grid);
      const loN = R.I("/", scaled, x[1]), rem = R.I("%", scaled, x[1]);
      const hiN = rem === 0n ? loN : R.I("+", loN, 1n);
      const lo = R.Q(loN, grid), hi = R.Q(hiN, grid);
      const a = expPoint(lo);
      if (loN === hiN) return a;
      const b = expPoint(hi);
      return [b[0], a[1]];
    }
    function encode(a) { return a.map(R.text); }
    try {
      tick("api_calls");
      R.exactObject(trace, [
        "schema","row_id","model_sha256","rows_sha256","model_duration_word",
        "result","raw_points","normalized","decay","cells","features",
        "attempted_logits","stage","active_cell","work","physical_price","physical_wall_duration"
      ]);
      need(trace.schema === "hepta.pen-native-trace.v1", "trace_schema");
      need(trace.model_sha256 === MODEL && trace.rows_sha256 === ROWS, "source_identity");
      const rowIndex = IDS.indexOf(trace.row_id);
      need(rowIndex >= 0, "fixed_row");
      R.array(trace.raw_points, 16, 16);
      for (let i = 0; i < 16; i++) eq(trace.raw_points[i], RAW[rowIndex][i]);
      need(trace.model_duration_word === 0x3e4ccccd, "model_clock_word");
      need(trace.stage === "Complete" && trace.active_cell === null, "complete_trace");
      need(trace.physical_price === null && trace.physical_wall_duration === null, "physical_scope");
      R.exactObject(trace.result, ["ok","class","spike_count","logits"]);
      need(trace.result.ok === true, "failed_native_not_a_success_law");
      R.integer(trace.result.class, 0, 9, "class");
      R.integer(trace.result.spike_count, 0, 192, "spike_count");
      const logits = arrayWords(trace.result.logits, 10);
      const attempted = arrayWords(trace.attempted_logits, 10);
      for (let i = 0; i < 10; i++) eq(logits[i], attempted[i]);
      R.array(trace.normalized, 8, 8);
      for (const xy of trace.normalized) arrayWords(xy, 2);
      word(trace.decay);
      const features = arrayWords(trace.features, 48);
      R.array(trace.cells, 192, 192);
      const delta = R.Q(13421773n, 67108864n), half = R.Q(1n, 2n);
      const previous = Array.from({length: 24}, () => [0,0,0,0]), events = [];
      for (let i = 0; i < 192; i++) {
        tick("cells"); const c = trace.cells[i];
        R.exactObject(c, ["point","cell","before","after","drive","free","remainder","phase","shape"]);
        need(c.point === Math.floor(i / 24) && c.cell === i % 24, "cell_order");
        const before = arrayWords(c.before, 4), after = arrayWords(c.after, 4);
        word(c.drive); word(c.free); word(c.phase); word(c.shape);
        for (let j = 0; j < 4; j++) eq(before[j], previous[i % 24][j]);
        previous[i % 24] = after;
        const hit = R.cmp(qword(c.free), half) >= 0;
        need(hit === (c.remainder !== null), "native_branch");
        if (hit) {
          tick("events"); word(c.remainder);
          const rest = qword(c.remainder);
          need(R.cmp(rest, R.zero) >= 0 && R.cmp(rest, delta) <= 0, "native_remainder_clock_domain");
          const tau = R.sub(R.mul(R.Q(BigInt(c.point + 1)), delta), rest);
          events.push({point:c.point, cell:c.cell, remainder_word:c.remainder, tau});
        } else eq(after[0], c.free);
      }
      for (let j = 0; j < 24; j++) eq(features[j + 24], previous[j][3]);
      need(events.length === trace.result.spike_count, "hit_count");
      const counts = {
        normalized_coordinates:16,cells_started:192,cells_completed:192,
        decay_f64_exp:1,projection_fma:192,table_fma:384,readout_fma:480,
        sigmoid_exp:384,shape_exp:192,hit_ln:events.length,hit_exp:events.length,hit_expm1:events.length
      };
      R.exactObject(trace.work, Object.keys(counts));
      for (const k of Object.keys(counts)) need(trace.work[k] === counts[k], "native_work_" + k);
      stage = "affine_coefficients";
      const T = R.mul(R.Q(8n), delta), D = expTime(T);
      let K = [R.zero, R.zero];
      const eventTimes = [];
      for (const e of events) {
        const q = expTime(e.tau);
        K = [R.add(K[0], q[0]), R.add(K[1], q[1])];
        eventTimes.push({point:e.point,cell:e.cell,remainder_word:e.remainder_word,
          model_time:R.text(e.tau),discount:encode(q)});
      }
      const rate = [R.sub(R.one, D[1]), R.sub(R.one, D[0])];
      let value = null;
      if (utility !== null) {
        stage = "declared_utility";
        R.exactObject(utility, ["running_rate","hit_debit","terminal_value"]);
        const r = R.read(utility.running_rate), k = R.read(utility.hit_debit), V = R.read(utility.terminal_value);
        const bound = R.Q(1000000n);
        need(R.cmp(R.abs(r), bound) <= 0 && R.cmp(R.abs(V), bound) <= 0 &&
             R.cmp(k, R.zero) >= 0 && R.cmp(k, bound) <= 0, "utility_domain");
        const g = R.sub(V, r);
        const d = R.cmp(g, R.zero) >= 0 ? [R.mul(D[0],g),R.mul(D[1],g)] :
          [R.mul(D[1],g),R.mul(D[0],g)];
        value = encode([R.sub(R.add(r,d[0]),R.mul(k,K[1])),
                        R.sub(R.add(r,d[1]),R.mul(k,K[0]))]);
      }
      return {schema:"hepta.pen-native-affine-option.v1",status:"complete",
        row_id:trace.row_id,model_time:R.text(T),
        operator:"(1-D)*running_rate - K*hit_debit + D*continuation",
        terminal_discount:encode(D),running_rate_coefficient:encode(rate),
        hit_debit_coefficient:encode([R.neg(K[1]),R.neg(K[0])]),
        event_times:eventTimes,value,
        scope:{native_schedule_lift:true,ideal_ode_equivalence:false,physical_admission:null,
          model_time_to_wall_time:null,terminal_utility_binding:utility === null ? "unbound" : "caller_declared"},
        work:{rational:{...R.work},structural:{...w}},caps:{rational:{...R.caps},structural:{...structuralCaps}}};
    } catch (e) {
      return {schema:"hepta.pen-native-affine-option.v1",status:"rejected",stage,
        error:String(e && (e.code || e.message) || e),value:null,
        work:{rational:{...R.work},structural:{...w}},caps:{rational:{...R.caps},structural:{...structuralCaps}}};
    }
  }
  return Object.freeze({fold});
}
