"use strict";

/* Retained public-state geometry only; never runs a model or optimizes a policy. */
function auditPublicPolicyGeometry(input, H) {
  const Q = 1 << 24;
  const limits = Object.freeze({
    rows: 240, coordinates: 800, graphNodes: 3368, pairVisits: 28680,
    inputBytes: 16 << 20, rationalBits: 8192, productBits: 16385,
    rationalReads: 1920, comparisons: 4000, gcdSteps: 400000,
    resultBytes: 8 << 20
  });
  const work = {input_bytes: 0, rational_reads: 0, comparisons: 0,
    gcd_steps: 0, pair_visits: 0, rectangles: 0};
  const need = (yes, why) => { if (!yes) throw Error(why); };
  const bits = x => (x < 0n ? -x : x).toString(2).length;
  const files = {};
  for (const name of ["SHARED_PUBLIC_POLICY.json", "COMMON_CLOCK_GRAPH.json",
                      "COMMON_CLOCK_TEACHER.json"]) {
    const item = input.files[name];
    need(item && typeof item.original_utf8 === "string", "whole_input:" + name);
    const raw = H.utf8(item.original_utf8);
    work.input_bytes += raw.length;
    need(work.input_bytes <= limits.inputBytes, "input_bytes_cap");
    need(raw.length === item.bytes && H.sha256(raw) === item.sha256, "input_pin:" + name);
    files[name] = H.losslessJSON(item.original_utf8);
  }
  function rat(pair) {
    need(++work.rational_reads <= limits.rationalReads, "rational_read_cap");
    need(Array.isArray(pair) && pair.length === 2 &&
      pair.every(s => typeof s === "string" && s.length <= 2500), "rational_pair");
    need(/^-?(0|[1-9][0-9]*)$/.test(pair[0]) &&
      /^[1-9][0-9]*$/.test(pair[1]) && pair[0] !== "-0", "canonical_integer_text");
    const n = BigInt(pair[0]), d = BigInt(pair[1]);
    need(bits(n) <= limits.rationalBits && bits(d) <= limits.rationalBits, "rational_bits");
    let a = n < 0n ? -n : n, b = d;
    while (b) {
      need(++work.gcd_steps <= limits.gcdSteps, "gcd_cap");
      [a, b] = [b, a % b];
    }
    need(a === 1n, "canonical_rational");
    return {n, d};
  }
  function cmp(a, b) {
    need(++work.comparisons <= limits.comparisons, "comparison_cap");
    const l = a.n * b.d, r = b.n * a.d;
    need(bits(l) <= limits.productBits && bits(r) <= limits.productBits, "product_bits");
    return l < r ? -1 : l > r ? 1 : 0;
  }
  const policy = files["SHARED_PUBLIC_POLICY.json"];
  const graph = files["COMMON_CLOCK_GRAPH.json"];
  const teacher = files["COMMON_CLOCK_TEACHER.json"];
  need(policy.schema === "hepta.FIT64.shared-task-greedy-public-table.v1" &&
    policy.complete === true && policy.unique_public_keys === limits.rows &&
    policy.rows.length === limits.rows, "complete_public_policy");
  need(graph.schema === "hepta.english384.common-clock-phase-graph.v1" &&
    graph.complete === true && Object.keys(graph.nodes).length === limits.graphNodes,
    "complete_matching_graph");
  need(teacher.schema === "hepta.english384.shared-task-common-clock-dp.v1" &&
    teacher.complete === true && teacher.mode === "scalar_utility_oracle" &&
    teacher.profile === graph.profile, "same_teacher");
  const choices = new Set(Object.keys(graph.nodes).filter(g => graph.nodes[g].kind === "choice"));
  need(choices.size === limits.rows, "complete_choice_domain");
  const keys = new Set(), seenGids = new Set(), left = new Map(), right = new Map();
  const groups = new Map(), rows = [];
  const intern = (map, key) => {
    if (!map.has(key)) map.set(key, map.size);
    return map.get(key);
  };
  for (let index = 0; index < policy.rows.length; index++) {
    const row = policy.rows[index], gid = row.audit_new_gid;
    need(typeof gid === "string" && choices.has(gid) && !seenGids.has(gid),
      "unique_real_choice_gid");
    const node = graph.nodes[gid], key = row.canonical_public_key;
    need(typeof key === "string" && !keys.has(key), "unique_complete_public_key");
    const parsed = H.losslessJSON(key);
    need(Array.isArray(parsed) && parsed.length === 2, "public_key_pair");
    const x = parsed[0], mask = parsed[1];
    need(Array.isArray(x) && x.length === limits.coordinates &&
      x.every(v => Number.isSafeInteger(v) && Math.abs(v) <= Q), "public800_q24");
    need(Array.isArray(mask) && mask.length === 4 && mask.every(v => typeof v === "boolean"),
      "four_legal_bits");
    need(H.same(x, node.query_input_q24) && H.same(mask, node.legal), "graph_public_join");
    need(Number.isInteger(row.selected_slot) && row.selected_slot >= 0 &&
      row.selected_slot < 4 && mask[row.selected_slot] &&
      policy.by_gid[gid] === row.selected_slot, "same_legal_table_action");
    const qs = teacher.nodes[gid].q_interval;
    need(Array.isArray(qs) && qs.length === 4, "four_complete_Q_intervals");
    const lows = [], intervals = [];
    for (let a = 0; a < 4; a++) {
      need((qs[a] !== null) === mask[a], "Q_legal_mask");
      if (!mask[a]) { lows.push(null); intervals.push(null); continue; }
      need(Array.isArray(qs[a]) && qs[a].length === 2, "Q_interval_shape");
      const lo = rat(qs[a][0]), hi = rat(qs[a][1]);
      need(cmp(lo, hi) <= 0 && cmp(lo, {n:-4n,d:1n}) >= 0 &&
        cmp(hi, {n:0n,d:1n}) <= 0, "Q_interval_box");
      lows.push(lo); intervals.push(qs[a]);
    }
    let selected = -1;
    for (let a = 0; a < 4; a++) if (mask[a] &&
      (selected < 0 || cmp(lows[a], lows[selected]) > 0)) selected = a;
    need(selected === row.selected_slot, "original_max_lower_min_index_label");
    const lid = intern(left, JSON.stringify(x.slice(0, 384)));
    const rid = intern(right, JSON.stringify(x.slice(384, 768)));
    const controlKey = JSON.stringify([x.slice(768), mask]);
    if (!groups.has(controlKey)) groups.set(controlKey,
      {id: groups.size, rows: [], cells: new Map(), controls: x.slice(768), legal: mask});
    const group = groups.get(controlKey), cell = lid + ":" + rid;
    need(!group.cells.has(cell), "one_real_row_per_controlled_cell");
    const saved = {index, gid, left_id: lid, right_id: rid, control_group: group.id,
      selected_slot: selected, legal: mask, public_key_sha256: H.sha256(key),
      q_interval: intervals};
    rows.push(saved); group.rows.push(saved); group.cells.set(cell, saved);
    keys.add(key); seenGids.add(gid);
  }
  need(seenGids.size === choices.size, "all_choice_rows_joined");
  const rectangles = [], obstacles = [], seenRectangles = new Set();
  for (const group of groups.values()) {
    for (let i = 0; i < group.rows.length; i++) for (let j = i + 1; j < group.rows.length; j++) {
      need(++work.pair_visits <= limits.pairVisits, "pair_cap");
      const a = group.rows[i], d = group.rows[j];
      if (a.left_id === d.left_id || a.right_id === d.right_id) continue;
      const b = group.cells.get(a.left_id + ":" + d.right_id);
      const c = group.cells.get(d.left_id + ":" + a.right_id);
      if (!b || !c) continue;
      const ids = [a.index, b.index, c.index, d.index].sort((x,y) => x-y);
      const key = ids.join(":");
      if (seenRectangles.has(key)) continue;
      seenRectangles.add(key); work.rectangles++;
      const record = {control_group: group.id, indices: [a.index,b.index,c.index,d.index],
        gids: [a.gid,b.gid,c.gid,d.gid],
        actions: [a.selected_slot,b.selected_slot,c.selected_slot,d.selected_slot]};
      rectangles.push(record);
      if (a.selected_slot === d.selected_slot && b.selected_slot === c.selected_slot &&
          a.selected_slot !== b.selected_slot) {
        obstacles.push({...record,
          scope: a.selected_slot === 3 || b.selected_slot === 3 ?
            "strict_unique_margin_requirement_only_slot3_can_use_fallback_ties" :
            "original_unique_selector_requires_incompatible_additive_pair_ordering"});
      }
    }
  }
  const result = {schema:"hepta.public-policy-additive-geometry.v1", complete:true,
    actual_source_result: input.actual_source_result,
    inputs:Object.fromEntries(Object.entries(input.files).map(([n,v]) =>
      [n,{bytes:v.bytes,sha256:v.sha256}])),
    limits, work, rows, groups:[...groups.values()].map(g =>
      ({id:g.id,controls:g.controls,legal:g.legal,row_indices:g.rows.map(r=>r.index)})),
    unique_left_features:left.size, unique_right_features:right.size,
    rectangles, additive_strict_margin_obstacles:obstacles,
    structural_selector_obstacles:obstacles.filter(o =>
      o.scope === "original_unique_selector_requires_incompatible_additive_pair_ordering").length,
    no_obstacle_is_not_a_feasibility_proof:true,
    model_fits:0, Reader_calls:0, graph_rebuilds:0, flow_calls:0,
    uses_hidden_id_as_model_input:false};
  need(H.utf8(JSON.stringify(result)).length <= limits.resultBytes, "result_bytes_cap");
  return result;
}
