"use strict";

// Fixed mathematical example only. No I/O, model, data, random source or clock.
// Root may call runFixedEncoderExampleV1 once after reviewing this source.
function runFixedEncoderExampleV1() {
  const limits = Object.freeze({
    rational_constructions: 256, gcd_steps: 16384, comparisons: 128,
    snapshots: 32, actions: 24, checks: 128, bits: 128
  });
  const work = {
    rational_constructions: 0, gcd_steps: 0, comparisons: 0,
    snapshots: 0, actions: 0, checks: 0, max_bits: 0
  };
  const out = {
    schema: "hepta.encoder-recursive.fixed-example.v1",
    complete: false, first_error: null, phase: "initial",
    limits, work, policies: [], active_path: null
  };
  const abs = n => n < 0n ? -n : n;
  const bits = n => abs(n).toString(2).length;
  function debit(k) {
    if (work[k] >= limits[k]) throw new Error("cap:" + k);
    work[k] += 1;
  }
  function bound(n) {
    const b = bits(n);
    if (b > limits.bits) throw new Error("integer_bits");
    work.max_bits = Math.max(work.max_bits, b);
    return n;
  }
  function imul(a, b) {
    if (bits(a) + bits(b) > limits.bits) throw new Error("product_bits");
    return bound(a * b);
  }
  function iadd(a, b) {
    if (Math.max(bits(a), bits(b)) + 1 > limits.bits) throw new Error("sum_bits");
    return bound(a + b);
  }
  function rat(n, d = 1n) {
    debit("rational_constructions");
    bound(n); bound(d);
    if (d <= 0n) throw new Error("denominator");
    let a = abs(n), b = d;
    while (b !== 0n) {
      debit("gcd_steps");
      const r = a % b; a = b; b = r;
    }
    return { n: n / a, d: d / a };
  }
  const add = (a, b) => rat(iadd(imul(a.n, b.d), imul(b.n, a.d)), imul(a.d, b.d));
  const sub = (a, b) => rat(iadd(imul(a.n, b.d), -imul(b.n, a.d)), imul(a.d, b.d));
  const mul = (a, b) => rat(imul(a.n, b.n), imul(a.d, b.d));
  function cmp(a, b) {
    debit("comparisons");
    const l = imul(a.n, b.d), r = imul(b.n, a.d);
    return l < r ? -1 : l > r ? 1 : 0;
  }
  const magnitude = a => ({ n: abs(a.n), d: a.d });
  const word = a => a.n.toString() + "/" + a.d.toString();
  function check(ok, label) {
    debit("checks");
    if (!ok) throw new Error("check:" + label);
  }
  function same(a, b, label) { check(cmp(a, b) === 0, label); }
  const zero = rat(0n), one = rat(1n), half = rat(1n, 2n);
  const psi = y => mul(add(y, mul(y, y)), half);
  const mean = (a, b) => mul(add(a, b), half);

  function newState() {
    return {
      rank: 0, clock: 0, deadline: 3, cursor: [0, 0], paid_mask: 0, output_exists: [false, false],
      limit: [1, 2], used: [0, 0], remaining: [1, 2], held: [0, 0],
      mode: "Ready"
    };
  }
  function menu(s) {
    if (s.mode !== "Ready") return [];
    if (s.rank === 0) return ["R0", "R1"];
    if (s.rank === 1) return ["E0"];
    if (s.rank === 2) return ["E1"];
    return [];
  }
  function invariant(s) {
    return s.rank >= 0 && s.rank <= 3 && s.clock === s.rank && s.clock <= s.deadline &&
      s.paid_mask === [0, 0, 1, 3][s.rank] &&
      s.cursor.every(k => k === 0 || k === 1) &&
      s.cursor[0] + s.cursor[1] === (s.rank === 0 ? 0 : 1) &&
      s.used[0] === (s.rank === 0 ? 0 : 1) && s.used[1] === Math.max(0, s.rank - 1) &&
      s.held[0] === 0 && s.held[1] === 0 &&
      s.used.every((u, k) => u >= 0 && s.remaining[k] >= 0 &&
      s.held[k] >= 0 && u + s.remaining[k] + s.held[k] === s.limit[k]) &&
      s.output_exists.every((v, k) => v === ((s.paid_mask & (1 << k)) !== 0)) &&
      ((s.paid_mask === 3) === (s.mode === "Complete"));
  }
  function snapshot(s) {
    debit("snapshots");
    check(invariant(s), "protected_invariant");
    return {
      rank: s.rank, clock: s.clock, deadline: s.deadline, cursor: s.cursor.slice(), paid_mask: s.paid_mask,
      output_exists: s.output_exists.slice(), limit: s.limit.slice(),
      used: s.used.slice(), remaining: s.remaining.slice(), held: s.held.slice(),
      mode: s.mode, legal_actions: menu(s)
    };
  }
  function step(s, action) {
    if (!menu(s).includes(action)) throw new Error("illegal_action");
    if (s.clock + 1 > s.deadline) throw new Error("deadline");
    const isRefine = action[0] === "R", k = Number(action[1]);
    const cost = isRefine ? [1, 0] : [0, 1];
    const unpaid = 2 - Number(s.output_exists[0]) - Number(s.output_exists[1]);
    const futureHeads = isRefine ? unpaid : unpaid - 1;
    if (s.remaining[0] < cost[0] || s.remaining[1] < cost[1] + futureHeads)
      throw new Error("budget_reservation");
    debit("actions");
    for (let j = 0; j < 2; j++) { s.remaining[j] -= cost[j]; s.held[j] += cost[j]; }
    if (isRefine) s.cursor[k] += 1;
    else { s.paid_mask |= 1 << k; s.output_exists[k] = true; }
    for (let j = 0; j < 2; j++) { s.held[j] -= cost[j]; s.used[j] += cost[j]; }
    s.rank += 1; s.clock += 1;
    if (s.paid_mask === 3) s.mode = "Complete";
  }

  try {
    const good = rat(3n, 4n), bad = rat(1n, 4n), L = rat(3n, 2n);
    function chain(g) {
      const v = [g];
      for (let k = 0; k < 3; k++) v.unshift(psi(v[0]));
      return v;
    }
    const model = chain(half);
    const Delta = [rat(27n, 32n), rat(9n, 16n), rat(3n, 8n), bad];
    for (let t = 0; t < 3; t++) {
      same(Delta[t], mul(L, Delta[t + 1]), "Delta_recurrence");
      same(model[t], psi(model[t + 1]), "model_Bellman");
    }
    const rootValues = [], fullNodes = new Set(), aliasedNodes = new Set();
    out.phase = "enumerate";
    for (let a0 = 0; a0 < 2; a0++) {
      for (let a1 = 0; a1 < 2; a1++) {
        const actions = [a0, a1], row = { actions_by_public_context: actions, paths: [], root_value: null };
        out.policies.push(row);
        const conditional = [];
        for (let x = 0; x < 2; x++) {
          const path = { public_context: x, refinement_output: actions[x], snapshots: [], values: [] };
          row.paths.push(path); out.active_path = path;
          const s = newState();
          path.snapshots.push(snapshot(s));
          for (const action of ["R" + actions[x], "E0", "E1"]) {
            step(s, action); path.snapshots.push(snapshot(s));
          }
          check(s.mode === "Complete" && s.paid_mask === 3 &&
            s.used[0] === 1 && s.used[1] === 2 && s.clock === 3 &&
            s.remaining[0] === 0 && s.remaining[1] === 0, "complete_paid_route");
          const values = chain(actions[x] === x ? good : bad);
          path.values = values.map(word);
          for (let t = 0; t < 4; t++) {
            check(cmp(magnitude(sub(values[t], model[t])), Delta[t]) <= 0, "value_error");
            const key = JSON.stringify(path.snapshots[t]);
            fullNodes.add(x + ":" + key); aliasedNodes.add(key);
          }
          check(values.every(v => cmp(v, zero) >= 0 && cmp(v, one) <= 0), "common_box");
          conditional.push(values[0]);
        }
        const value = mean(conditional[0], conditional[1]);
        rootValues.push(value); row.root_value = word(value);
      }
    }
    out.active_path = null;
    out.phase = "fixed_oracle";
    const goodRoot = rat(3518193n, 8388608n);
    const badRoot = rat(413105n, 8388608n);
    const constantRoot = rat(1965649n, 8388608n);
    const modelRoot = rat(5313n, 32768n);
    const expected = [constantRoot, goodRoot, badRoot, constantRoot];
    for (let i = 0; i < 4; i++) same(rootValues[i], expected[i], "policy_oracle_" + i);
    same(model[0], modelRoot, "alias_model_root");
    check(fullNodes.size === 14 && aliasedNodes.size === 7, "distinct_nodes");
    check(work.snapshots === 32 && work.actions === 24, "enumeration_work");
    check(JSON.stringify(out.policies[0].paths[0].snapshots) ===
      JSON.stringify(out.policies[0].paths[1].snapshots), "protected_alias_exact");
    let best = 0;
    for (let i = 1; i < 4; i++) if (cmp(rootValues[i], rootValues[best]) > 0) best = i;
    check(best === 1, "unique_full_policy");
    const regret = sub(goodRoot, constantRoot);
    same(regret, rat(48517n, 262144n), "alias_regret");
    check(cmp(magnitude(sub(goodRoot, model[0])), Delta[0]) <= 0, "optimal_value_bound");
    check(cmp(magnitude(sub(constantRoot, model[0])), Delta[0]) <= 0, "lift_value_bound");
    check(cmp(regret, add(Delta[0], Delta[0])) <= 0, "lift_regret_bound");
    const nonlinearGap = sub(constantRoot, model[0]);
    same(nonlinearGap, rat(605521n, 8388608n), "nonlinear_information_gap");
    check(cmp(nonlinearGap, zero) > 0, "not_terminal_average");
    check(cmp(regret, zero) > 0, "sound_only_full_gap");

    out.scope = {
      fixed_rational_example: true, physical_PEN_execution: false,
      online_context_is_public: true, classification_labels_used: false,
      root_law: ["1/2", "1/2"], recursive_operator: "(y+y*y)/2",
      driver: "(y*y-y)/2", unit_duration_per_action: 1,
      resource_dimensions: ["refinement_units", "paid_head_calls"],
      physical_prices: null, real_domain_quality_claim: false
    };
    out.enumeration = {
      full_policies: 4, alias_policies: 2, sound_subcatalogue_policies: 1,
      paths: 8, action_calls: 24, snapshots: 32,
      full_nodes_excluding_prereveal: fullNodes.size,
      full_nodes_including_prereveal: fullNodes.size + 1,
      alias_nodes_excluding_prereveal: aliasedNodes.size,
      alias_nodes_including_prereveal: aliasedNodes.size + 1,
      full_best_policy_index: best
    };
    out.model = {
      observed_context_erased: true, protected_state_retained: true,
      terminal_assessment: word(half), values_by_rank: model.map(word),
      alias_actions: [[0, 0], [1, 1]], chosen_tie_policy: [0, 0],
      true_lift_value: word(constantRoot), true_full_optimum: word(goodRoot)
    };
    out.bounds = {
      common_box: ["0/1", "1/1"], L: word(L),
      operator_defects: ["0/1", "0/1", "0/1"],
      terminal_representation_error: word(bad), Delta: Delta.map(word),
      model_rho: ["0/1", "0/1", "0/1", "0/1"],
      model_alpha: ["0/1", "0/1", "0/1"],
      lift_regret: word(regret),
      nonlinear_mean_then_recurse_gap: word(nonlinearGap)
    };
    out.sound_only = {
      exact_public_context_retained: true,
      allowed_refinement: "left_only",
      model_and_true_catalogue_value: word(constantRoot),
      operator_and_terminal_error: "0/1",
      full_true_optimum: word(goodRoot),
      omitted_action_gap: word(regret),
      conclusion: "zero catalogue error does not imply zero full-menu regret"
    };
    out.phase = "complete";
    out.complete = true;
    return out;
  } catch (e) {
    out.complete = false;
    out.first_error = String(e && e.message ? e.message : e);
    return out;
  }
}
