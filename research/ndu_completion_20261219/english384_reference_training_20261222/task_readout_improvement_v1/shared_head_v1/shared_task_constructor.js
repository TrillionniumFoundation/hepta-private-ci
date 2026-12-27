"use strict";

/*
 * One exact supervised finite interpolation proposal.
 * No optimizer iterations, model acquisition, encoder, flow, oracle or host I/O.
 * Uses the admitted fraction-free Gram core with its row cap enlarged48->64 only.
 * The caller supplies all source/capsule identity pins and the original integer head.
 */
function constructSharedFullTaskHead(records, provenance, gram, originalHead, expectedPublicRows) {
  const Q = 16777216n, SCALE = 16, INNER = 2097120n;
  const state = {
    schema: "hepta.fit64.shared-full-task-exact-construction.v1",
    complete: false, stage: "input", failure: null,
    supervised_parameter_constructions: 0, optimizer_updates: 0,
    external_model_calls: 0, encoder_calls: 0, flow_calls: 0, oracle_calls: 0,
    host_calls: 0, typed_exports: 0, provenance,
    target_scope: "all64 distinct original full384 public words; fixed FIT64 only",
    original_384_shared_task_architecture: true, prefix_quality_not_assumed: true,
    response_scale_ticks: SCALE, bias_q24: 0, work: {}
  };
  function need(ok, message) { if (!ok) throw new Error(message); }
  const abs = x => x < 0n ? -x : x;
  try {
    need(Array.isArray(records) && records.length === 64, "exact64 full packet records");
    need(provenance && typeof provenance === "object" && !Array.isArray(provenance),
         "explicit caller source provenance");
    need(gram && typeof gram.gramCompile === "function" &&
         originalHead && typeof originalHead.head === "function",
         "pinned original arithmetic modules");
    need(Array.isArray(expectedPublicRows) && expectedPublicRows.length === 64 &&
         expectedPublicRows.every(r => Array.isArray(r.values) && r.values.length === 384),
         "independently pinned original full packet set");
    const expectedKeys = new Set(expectedPublicRows.map(r => JSON.stringify(r.values)));
    need(expectedKeys.size === 64, "distinct admitted original full packet keys");
    const seen = new Set(), total = [0, 0], packets = [], targets = [], rows = [];
    let maximumS = 0n;
    for (let i = 0; i < records.length; i++) {
      const r = records[i], x = r.feature_q24;
      need(Array.isArray(x) && x.length === 384 &&
           x.every(v => Number.isInteger(v) && Math.abs(v) <= Number(Q)),
           "original complete384 Q24 vector");
      const publicKey = JSON.stringify(x);
      need(expectedKeys.has(publicKey) && !seen.has(publicKey),
           "each admitted original full public key exactly once");
      seen.add(publicKey);
      const n = r.mass_by_side, one = r.label_ones_by_side;
      need(Array.isArray(n) && Array.isArray(one) && n.length === 2 && one.length === 2 &&
           n.every(v => Number.isInteger(v) && 0 <= v && v <= 64) &&
           one.every((v, side) => Number.isInteger(v) && 0 <= v && v <= n[side]),
           "exact offline FIT64 supervision counts");
      need(n[0] + n[1] > 0, "positive public cell");
      const mass = n[0] + n[1], ones = one[0] + one[1];
      need(ones === 0 || ones === mass, "pure shared full-packet label cell");
      total[0] += n[0]; total[1] += n[1];
      const label = ones === mass ? 1 : 0, signed = label ? 1 : -1;
      let S = 0n;
      for (const xi of x) S += abs(BigInt(xi));
      maximumS = S > maximumS ? S : maximumS;
      need(2n * Q * BigInt(SCALE) > S + Q,
           "predeclared16 ticks strictly exceeds public quantization error");
      packets.push({values: x.slice()}); targets.push(SCALE * signed);
      rows.push({index: i, label, signed, mass_by_side: n.slice(),
                 label_ones_by_side: one.slice(), sum_abs_q24: S.toString()});
    }
    need(total[0] === 64 && total[1] === 64, "two fixed64 populations");
    need(maximumS === 267106971n, "same publicly predeclared full input envelope");
    state.input_admission = {
      complete: true, full_packet_count: 64, population_mass_by_side: total,
      maximum_sum_abs_q24: maximumS.toString(),
      maximum_error_ticks: [(maximumS + Q).toString(), (2n * Q).toString()],
      guaranteed_signed_score_margin_ticks: [
        (2n * Q * BigInt(SCALE) - maximumS - Q).toString(), (2n * Q).toString()],
      labels_are_offline_only: true,
      public_runtime_input_width: 384, audit_identifiers_used_as_features: false
    };
    state.stage = "one_exact_full384_gram";
    state.supervised_parameter_constructions = 1;
    const compiled = gram.gramCompile(
      packets, Array.from({length: 64}, (_, i) => i), targets, "shared_full_task64");
    state.gram = compiled;
    need(compiled.exact_right_inverse.gram_dimension === 64 &&
         compiled.exact_right_inverse.exact_residual_rows === 64,
         "complete64 exact residual");
    const p = compiled.weights_q24;
    need(Array.isArray(p) && p.length === 384 &&
         p.every(x => Number.isInteger(x) && Math.abs(x) <= Number(Q)),
         "complete exact integer coefficients");
    let square = 0n, l1 = 0n, maximum = 0n;
    for (const value of p) {
      const z = BigInt(value); square += z * z; l1 += abs(z);
      maximum = abs(z) > maximum ? abs(z) : maximum;
    }
    state.parameter_admission = {
      inner_l2_squared_q48: square.toString(),
      inner_l2_bound_squared_q48: (INNER * INNER).toString(),
      l1_q24: l1.toString(), max_abs_q24: maximum.toString(),
      bias_q24: 0,
      original_inner_C: square <= INNER * INNER,
      typed_bounds: l1 <= 3n * Q && maximum <= Q,
      master_coordinate_bound: maximum <= Q / 8n
    };
    if (!Object.entries(state.parameter_admission)
          .filter(([name]) => ["original_inner_C", "typed_bounds", "master_coordinate_bound"].includes(name))
          .every(([, value]) => value === true)) {
      state.stage = "bounded_construction_not_admitted";
      state.complete = true;
      state.constructed = false;
      state.conclusion = "This fixed common-margin bias0 construction did not pass C; original head class infeasibility is not proved.";
      return state;
    }

    state.stage = "original_integer_head_checks";
    state.readout = {rows: [], work: {}, matching_cells: 0, error_mass_by_side: [0, 0]};
    let minimumSigned = null;
    for (let i = 0; i < rows.length; i++) {
      const r = rows[i], score = originalHead.head(p, packets[i].values, state.readout.work);
      const predicted = score > 0n ? 1 : 0, signedScore = BigInt(r.signed) * score;
      minimumSigned = minimumSigned === null || signedScore < minimumSigned ? signedScore : minimumSigned;
      if (predicted === r.label) state.readout.matching_cells++;
      for (let side = 0; side < 2; side++) {
        state.readout.error_mass_by_side[side] += predicted === 0
          ? r.label_ones_by_side[side] : r.mass_by_side[side] - r.label_ones_by_side[side];
      }
      state.readout.rows.push({
        index: i, expected_label: r.label, score_q24: score.toString(),
        prediction: predicted, signed_score_margin_ticks: signedScore.toString(),
        population_mass_by_side: r.mass_by_side,
        label_counts_are_offline_assessment: true
      });
    }
    const work = state.readout.work;
    need(work.head_attempts === 64 && work.head_returns === 64 &&
         work.projection_multiplies === 98304 && work.attention_pairs === 64,
         "all64 original four-dot integer heads evaluated");
    need((work.projection_clips || 0) === 0 && (work.head_output_clips || 0) === 0,
         "original C avoids head clips");
    need(state.readout.matching_cells === 64 && minimumSigned > 0n &&
         state.readout.error_mass_by_side.every(n => n === 0),
         "C plus strict public error margin and original head agree");
    state.readout.minimum_signed_score_margin_ticks = minimumSigned.toString();

    state.stage = "exact_dyadic_master";
    function f64word(code) {
      const value = code / Number(Q);
      need(value * Number(Q) === code && !Object.is(value, -0), "exact p/Q master");
      const buffer = new ArrayBuffer(8), view = new DataView(buffer);
      view.setFloat64(0, value, true);
      return Array.from(new Uint8Array(buffer), x => x.toString(16).padStart(2, "0")).join("");
    }
    state.candidate = {
      schema: "hepta.fit64.shared-full-task-integer-candidate.v1",
      Q24: Number(Q), width: 384,
      weights_q24: p.slice(), bias_q24: 0,
      weights_f64_le: p.map(f64word), bias_f64_le: "0000000000000000",
      shared_between_left_and_right: true,
      query_and_key_q24: "all384 zero",
      value_and_local_q24: "same weights_q24",
      original_task_decision: "score_q24>0 is open; otherwise closed",
      response_scale_ticks: SCALE,
      provenance,
      logical_service: {
        task_reader_reservation: 1, duration: 1,
        nominal_head_cost: ["1", "1024"],
        unchanged_original384_reader_arithmetic: true
      },
      verification: {
        original_inner_C: true,
        cached_integer_full_key_matches: 64,
        cached_integer_error_mass_by_side: [0, 0],
        minimum_signed_score_margin_ticks: minimumSigned.toString(),
        actual_new_typed_exports: null,
        actual_new_Python_or_native_H: null,
        rebuilt_full_graph_or_NDU: null,
        prefix_quality: null,
        no_population_or_production_claim: true
      }
    };
    state.constructed = true; state.complete = true; state.stage = "completed";
    state.conclusion = "One original-class integer task-head candidate constructed on fixed full FIT64 inputs; typed export, actual reader H and new same-law NDU remain separate.";
    return state;
  } catch (error) {
    state.failure = {stage: state.stage, type: error.name, message: String(error.message).slice(0, 2000)};
    state.complete = false; state.constructed = false;
    state.conclusion = "Failed once; no retry, second solve or original-class infeasibility claim.";
    return state;
  }
}
