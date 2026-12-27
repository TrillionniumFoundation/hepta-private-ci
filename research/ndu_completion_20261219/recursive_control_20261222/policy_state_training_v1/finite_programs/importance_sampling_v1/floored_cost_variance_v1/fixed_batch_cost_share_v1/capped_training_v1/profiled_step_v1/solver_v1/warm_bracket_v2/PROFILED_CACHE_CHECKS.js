"use strict";

/* Independent cache provenance and curve checks; no solver dependency. */
function verifyProfiledCacheTrace(V, check, M, fixture, result) {
  const {q, read, text, add, sub, mul, div, cmp, dot} = V;
  const zero = q(0n), one = q(1n);
  const label = fixture.id + ":cache";
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const objective = JSON.stringify({A: M.A.map(text), c: M.c.map(text), l: M.l.map(text),
    n: fixture.input.n, m_lower: text(M.mlo), m_upper: text(M.mhi),
    L: text(M.L), eta_max: text(M.etaMax), tolerance: text(read(fixture.input.tolerance)),
    D: text(M.D)});
  check(label + ":objective", result.cache_objective_key === objective);
  const ledger = result.trial_return_ledger, history = result.history, w = result.work;
  check(label + ":ledger_count", Array.isArray(ledger) && ledger.length === w.trial_returns &&
    ledger.length <= 112);
  check(label + ":ledger_bytes", w.trial_ledger_bytes === ledger.reduce(
    (n, row) => n + JSON.stringify(row).length + 1, 0) && w.trial_ledger_bytes <= 57344);
  for (let j = 0; j < ledger.length; j += 1) {
    const e = ledger[j], row = history[e.iteration], gamma = read(e.gamma);
    check(label + ":ledger:" + j, e.trial_return_id === j + 1 &&
      Number.isInteger(e.iteration) && e.iteration >= 0 && row !== undefined &&
      e.profile_return_id === e.trial_return_id + e.iteration + 1 &&
      e.chosen_vertex === row.linear.chosen_vertex &&
      cmp(gamma, zero) >= 0 && cmp(gamma, one) <= 0);
  }
  history.forEach((row, i) => check(label + ":profile_id:" + i,
    row.current.profile_return_id === i + 1 + ledger.filter(e => e.iteration < i).length));
  check(label + ":last_profile_id", result.last_returned_profile.value.profile_return_id === w.profile_returns);
  const endpointMemo = new Set();
  function keyFor(iteration) {
    const row = history[iteration], chosen = row.linear.chosen_vertex;
    return {objective_key: objective, t: row.current.t, chosen_vertex: chosen,
      vertex: M.vertices[chosen].map(text)};
  }
  function endpoint(ep, key, availableAt, name) {
    const memo = JSON.stringify([ep, key, availableAt]);
    if (endpointMemo.has(memo)) return;
    endpointMemo.add(memo);
    const origin = ep.origin, sourceRow = history[origin.iteration];
    check(name + ":origin_iteration", sourceRow !== undefined &&
      Number.isInteger(origin.iteration) && origin.iteration >= 0 && origin.iteration <= availableAt);
    check(name + ":origin_key", same(key, keyFor(origin.iteration)));
    const gamma = read(ep.gamma);
    check(name + ":gamma", cmp(gamma, zero) >= 0 && cmp(gamma, one) <= 0);
    if (origin.kind === "accepted_iteration") {
      check(name + ":accepted_origin", ep.gamma === "0" &&
        origin.profile_return_id === sourceRow.current.profile_return_id &&
        ep.profile_return_id === origin.profile_return_id);
    } else {
      check(name + ":trial_kind", origin.kind === "trial");
      const e = ledger[origin.trial_return_id - 1];
      check(name + ":trial_origin", e !== undefined &&
        e.iteration === origin.iteration && e.gamma === ep.gamma &&
        e.profile_return_id === origin.profile_return_id &&
        ep.profile_return_id === origin.profile_return_id);
    }
    const t0 = key.t.map(read), vertex = key.vertex.map(read);
    const direction = vertex.map((x, i) => sub(x, t0[i]));
    const t = t0.map((x, i) => add(x, mul(gamma, direction[i])));
    const a = M.profile(t), expected = {
      point: a.point.map(text), t: a.t.map(text), z: text(a.z), q: a.probabilities.map(text),
      eta: text(a.eta), H: text(a.H), C: text(a.C), S: text(a.S), F: text(a.F),
      Psi: text(a.Psi), Delta: text(a.Delta), gradient: a.gradient.map(text),
      evaluation: "profiled_full", profile_gradient: a.profileGradient.map(text),
      profile_branch: a.branch, directional_derivative: text(dot(a.profileGradient, direction))
    };
    check(name + ":independent_value_and_derivative",
      Object.keys(expected).every(k => same(ep[k], expected[k])));
  }
  function replay(step, key, name) {
    const begin = step.starting_endpoint_records, end = step.endpoint_records;
    const fresh = ledger.filter(e => e.iteration === step.from_iteration);
    const warm = step.cache_lookup.status === "hit";
    let cursor = warm ? 0 : 1;
    let lo = read(begin.low.gamma), hi = read(begin.high.gamma);
    let loOrigin = begin.low.origin, hiOrigin = begin.high.origin;
    const t0 = key.t.map(read), v = key.vertex.map(read);
    const direction = v.map((x, i) => sub(x, t0[i]));
    check(name + ":bisection_count", Number.isInteger(step.bisections) &&
      step.bisections >= 0 && step.bisections <= 12);
    if (!warm) check(name + ":fresh_right_endpoint",
      fresh.length >= 1 && fresh[0].gamma === "1" &&
      begin.high.origin.trial_return_id === fresh[0].trial_return_id &&
      begin.low.origin.kind === "accepted_iteration" &&
      begin.low.origin.iteration === step.from_iteration);
    for (let j = 0; j < step.bisections; j += 1) {
      const e = fresh[cursor], mid = div(add(lo, hi), q(2n));
      check(name + ":midpoint:" + j, e !== undefined && e.gamma === text(mid));
      const t = t0.map((x, i) => add(x, mul(mid, direction[i])));
      const a = M.profile(t), sign = cmp(dot(a.profileGradient, direction), zero);
      const origin = {kind: "trial", iteration: step.from_iteration,
        trial_return_id: e.trial_return_id, profile_return_id: e.profile_return_id};
      if (sign === 0) { lo = mid; hi = mid; loOrigin = origin; hiOrigin = origin; }
      else if (sign > 0) { lo = mid; loOrigin = origin; }
      else { hi = mid; hiOrigin = origin; }
      cursor += 1;
      if (sign === 0) check(name + ":stop_at_exact_root", j === step.bisections - 1);
    }
    check(name + ":continued_bracket", end.low.gamma === text(lo) && end.high.gamma === text(hi) &&
      same(end.low.origin, loOrigin) && same(end.high.origin, hiOrigin));
    const standard = step.standard_gamma;
    if (standard !== text(lo) && standard !== text(hi)) {
      check(name + ":fresh_standard", fresh[cursor] !== undefined && fresh[cursor].gamma === standard);
      cursor += 1;
    }
    check(name + ":only_fresh_returns", cursor === fresh.length);
  }
  const steps = new Map();
  function insert(step) {
    if (step === null || step === undefined) return;
    const old = steps.get(step.from_iteration);
    if (old) check(label + ":duplicate_step_identical:" + step.from_iteration, same(old, step));
    else steps.set(step.from_iteration, step);
  }
  history.forEach(row => insert(row.preceding_step));
  if (result.pending_evaluation !== null) insert(result.pending_evaluation.preceding_step);
  insert(result.pending_step);
  const ordered = [...steps.values()].sort((a, b) => a.from_iteration - b.from_iteration);
  check(label + ":lookup_count", ordered.length === w.line_searches && w.cache_lookups === w.line_searches);
  let saved = null, hits = 0, misses = 0, stores = 0, started = 0;
  for (let i = 0; i < ordered.length; i += 1) {
    const step = ordered[i], name = label + ":step:" + i, key = keyFor(i), lookup = step.cache_lookup;
    check(name + ":ordered_key", step.from_iteration === i && same(step.cache_key, key));
    check(name + ":lookup_source", lookup.source_iteration === (saved === null ? null : saved.created_by_iteration));
    const matches = saved === null ? null : {
      same_previous_step: saved.created_by_iteration === i - 1,
      same_objective: saved.key.objective_key === key.objective_key,
      same_point: same(saved.key.t, key.t),
      same_vertex: saved.key.chosen_vertex === key.chosen_vertex && same(saved.key.vertex, key.vertex)
    };
    if (matches !== null) check(name + ":match_facts",
      Object.keys(matches).every(k => !Object.hasOwn(lookup, k) || lookup[k] === matches[k]));
    if (lookup.status === "started") {
      started += 1;
      check(name + ":partial_lookup", step.status !== "complete" && i === ordered.length - 1);
    } else {
      const expectHit = matches !== null && Object.values(matches).every(Boolean);
      check(name + ":hit_iff_exact_key", lookup.status === (expectHit ? "hit" : "miss"));
      if (expectHit) {
        hits += 1;
        check(name + ":reused_exact_endpoints", same(step.starting_endpoint_records,
          {low: saved.low, high: saved.high}));
      } else {
        misses += 1;
        check(name + ":miss_reason", lookup.reason === (saved === null ? "empty" : "key_mismatch"));
      }
    }
    for (const field of ["starting_endpoint_records", "endpoint_records"]) {
      const endpoints = step[field];
      if (endpoints === null) continue;
      endpoint(endpoints.low, key, i, name + ":" + field + ":low");
      endpoint(endpoints.high, key, i, name + ":" + field + ":high");
    }
    const end = step.endpoint_records, b = step.bracket;
    if (end !== null) check(name + ":endpoint_bracket_join",
      b.lower === end.low.gamma && b.upper === end.high.gamma &&
      b.derivative_lower === end.low.directional_derivative &&
      b.derivative_upper === end.high.directional_derivative &&
      b.lower_value === end.low.Psi && b.upper_value === end.high.Psi);
    if (step.status !== "complete") {
      check(name + ":no_partial_cache_write", !Object.hasOwn(step, "cache_write"));
      continue;
    }
    check(name + ":complete_endpoints", end !== null && step.starting_endpoint_records !== null);
    replay(step, key, name + ":replay");
    const eligible = b.root_bracketed && cmp(read(end.low.gamma), read(end.high.gamma)) < 0 &&
      cmp(read(end.low.directional_derivative), zero) > 0 &&
      cmp(read(end.high.directional_derivative), zero) < 0;
    check(name + ":strict_sign_cache_only", (step.cache_write !== null) === eligible);
    if (eligible) {
      const expected = {created_by_iteration: i, key, low: end.low, high: end.high};
      check(name + ":cache_write", same(step.cache_write, expected));
      saved = expected;
      stores += 1;
    } else saved = null;
  }
  check(label + ":counter_join", w.cache_hits === hits && w.cache_misses === misses &&
    w.cache_stores === stores && w.cached_endpoint_reuses === 2 * hits &&
    w.cache_lookups === hits + misses + started);
  check(label + ":final_cache", same(result.bracket_cache, saved));
  if (fixture.id === "capped_nonoptimal" && w.line_searches >= 3) {
    check(label + ":fixed_stagnation_hit", ordered[2].cache_lookup.status === "hit");
    check(label + ":changed_first_point_missed", ordered[1].cache_lookup.status === "miss" &&
      ordered[1].cache_lookup.same_point === false && ordered[1].cache_lookup.same_vertex === false);
  }
}
