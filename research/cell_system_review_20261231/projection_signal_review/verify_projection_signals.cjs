"use strict";
// Exact integer witnesses for TemporalTraceV2 projection and signal aggregation.
// This reference evaluates the mathematical readout, not Rust, HIA or a live owner.

function runProjectionSignalWitnesses() {
  const H = 8n * (1n << 24n);
  const F = 1n << 37n;
  const checks = [];
  const witnesses = [];
  const abs = x => x < 0n ? -x : x;
  const sum = xs => xs.reduce((a, x) => a + x, 0n);
  const serial = x => JSON.parse(JSON.stringify(x, (_, v) =>
    typeof v === "bigint" ? v.toString() : v));
  const equal = (a, b) => JSON.stringify(serial(a)) === JSON.stringify(serial(b));
  function check(name, condition) {
    checks.push({name, accepted: Boolean(condition)});
    if (!condition) throw new Error(name);
  }
  function moments(trace, prediction) {
    if (trace.length < 1 || trace.length > 256 || prediction.length !== trace.length ||
        trace.concat(prediction).some(x => typeof x !== "bigint" || abs(x) > H)) {
      throw new Error("input outside the pinned TemporalTraceV2 Q24 readout domain");
    }
    return {
      width: BigInt(trace.length),
      error_sum_q24: sum(trace.map((x, i) => abs(x - prediction[i]))),
      positive_count: BigInt(trace.filter(x => x > 0n).length)
    };
  }
  function readout(m) {
    return {
      prediction_error_q24: m.error_sum_q24 / m.width,
      active_fraction_ppm: m.positive_count * 1000000n / m.width
    };
  }
  function signal(trace, prediction) {
    return {activation_q24: trace.slice(), ...readout(moments(trace, prediction)),
            projection_count: 0};
  }
  function partition(trace, prediction, indices) {
    const flat = indices.flat();
    if (indices.length < 2 || indices.some(x => x.length === 0) ||
        flat.length !== trace.length ||
        new Set(flat).size !== trace.length ||
        flat.some(i => !Number.isSafeInteger(i) || i < 0 || i >= trace.length)) {
      throw new Error("expected a complete disjoint ordered partition");
    }
    return indices.map(xs => ({
      indices: xs,
      trace: xs.map(i => trace[i]),
      prediction: xs.map(i => prediction[i])
    }));
  }
  function exactAggregate(children) {
    const totals = children.map(x => moments(x.trace, x.prediction))
      .reduce((a, m) => ({
        width: a.width + m.width,
        error_sum_q24: a.error_sum_q24 + m.error_sum_q24,
        positive_count: a.positive_count + m.positive_count
      }), {width: 0n, error_sum_q24: 0n, positive_count: 0n});
    return readout(totals);
  }
  function averageRounded(children, weighted) {
    const entries = children.map(x => ({
      weight: weighted ? BigInt(x.trace.length) : 1n,
      signal: signal(x.trace, x.prediction)
    }));
    const denominator = sum(entries.map(x => x.weight));
    return {
      prediction_error_q24: sum(entries.map(x => x.weight * x.signal.prediction_error_q24)) / denominator,
      active_fraction_ppm: sum(entries.map(x => x.weight * x.signal.active_fraction_ppm)) / denominator
    };
  }
  try {
    {
      const trace = [H, ...Array(255).fill(0n)];
      const prediction = Array(256).fill(0n);
      const children = partition(trace, prediction, [[0], Array.from({length:255}, (_,i)=>i+1)]);
      const parent = readout(moments(trace, prediction));
      const unweighted = averageRounded(children, false);
      check("unequal_width_error_factor_128", parent.prediction_error_q24 === 524288n &&
        unweighted.prediction_error_q24 === 67108864n);
      check("unequal_width_active_fraction", parent.active_fraction_ppm === 3906n &&
        unweighted.active_fraction_ppm === 500000n);
      check("unequal_width_exact_moments", equal(exactAggregate(children), parent));
      witnesses.push({name:"unequal_widths", widths:[1,255], parent, unweighted,
                      exact:exactAggregate(children), prediction_is_zero:true});
    }
    {
      const trace = [1n,0n,3n,0n], prediction = [0n,0n,0n,0n];
      const children = partition(trace, prediction, [[0,1],[2,3]]);
      const parent = readout(moments(trace,prediction));
      const rounded = averageRounded(children,true);
      check("weighted_rounded_errors_still_lose_remainders",
        parent.prediction_error_q24 === 1n && rounded.prediction_error_q24 === 0n);
      check("error_remainders_exact_moments", equal(exactAggregate(children),parent));
      witnesses.push({name:"rounded_error_means", trace, prediction,
        child_signals:children.map(x=>signal(x.trace,x.prediction)), parent, rounded,
        exact:exactAggregate(children)});
    }
    {
      const trace = [1n,0n,0n,1n,1n,0n], prediction = Array(6).fill(0n);
      const children = partition(trace,prediction,[[0,1,2],[3,4,5]]);
      const parent = readout(moments(trace,prediction));
      const rounded = averageRounded(children,true);
      check("weighted_rounded_active_fractions_lose_one_ppm",
        parent.active_fraction_ppm === 500000n && rounded.active_fraction_ppm === 499999n);
      check("active_count_exact_moments", equal(exactAggregate(children),parent));
      witnesses.push({name:"rounded_active_fractions", trace, prediction,
        child_signals:children.map(x=>signal(x.trace,x.prediction)), parent, rounded,
        exact:exactAggregate(children)});
    }
    {
      const trace = [0n,0n,0n,0n];
      const predictionA = [0n,0n,-2n,0n], predictionB = [-1n,0n,-3n,0n];
      const childA = partition(trace,predictionA,[[0,1],[2,3]]);
      const childB = partition(trace,predictionB,[[0,1],[2,3]]);
      const signalsA = childA.map(x=>signal(x.trace,x.prediction));
      const signalsB = childB.map(x=>signal(x.trace,x.prediction));
      const parentA = signal(trace,predictionA), parentB = signal(trace,predictionB);
      check("complete_child_signals_identical", equal(signalsA,signalsB));
      check("parent_error_not_identifiable_from_child_signals",
        parentA.prediction_error_q24 === 0n && parentB.prediction_error_q24 === 1n);
      check("original_predictions_restore_parent_A",
        equal(exactAggregate(childA),readout(moments(trace,predictionA))));
      check("original_predictions_restore_parent_B",
        equal(exactAggregate(childB),readout(moments(trace,predictionB))));
      witnesses.push({name:"nonidentifiable_from_signal_only", trace, predictionA, predictionB,
        signalsA, signalsB, parentA, parentB,
        domain:"generic TemporalTraceV2 accepts these nonzero predictions; the current scalar Reader has zero prediction"});
    }
    {
      const old = [2n,-2n,8n,-8n], drive = [1n,-1n,3n,-3n];
      const tau = 86400000000n, dt = 1n;
      const indices = [[2,0],[3,1]];
      const step = (xs,us) => xs.map((x,i)=>(tau*x+dt*us[i]*F)/(tau+dt));
      const parentNext = step(old,drive);
      const childrenNext = indices.map(ix=>step(ix.map(i=>old[i]),ix.map(i=>drive[i])));
      check("q61_coordinate_projection_commutes",
        equal(childrenNext,indices.map(ix=>ix.map(i=>parentNext[i]))));
      const zeroed = old.map(x=>x/F*F), lostNext = step(zeroed,drive);
      check("q24_roundtrip_changes_next_q61_state", !equal(parentNext,lostNext));
      check("q61_witness_exact_values", equal(parentNext,[3n,-3n,12n,-12n]));
      witnesses.push({name:"q61_projection_and_low_bits", old, drive, tau, dt, indices,
        parentNext, childrenNext, q24_roundtrip_old:zeroed, q24_roundtrip_next:lostNext});
    }
    return serial({
      schema:"hepta.cell-projection-signal.integer-witnesses.v1",
      accepted:true, check_count:checks.length, witness_count:witnesses.length,
      checks,witnesses, execution:"functions.exec V8 BigInt mathematical reference",
      rust_executions:0, hia_executions:0, provider_calls:0, live_owner_writes:0,
      scope:"Constructive finite witnesses and sufficient-statistic identities; no native or task-performance qualification",
      performance_measurement:false
    });
  } catch (error) {
    return serial({schema:"hepta.cell-projection-signal.integer-witnesses.v1",
      accepted:false,error:String(error),checks,witnesses});
  }
}
if (typeof module !== "undefined") module.exports = {runProjectionSignalWitnesses};
