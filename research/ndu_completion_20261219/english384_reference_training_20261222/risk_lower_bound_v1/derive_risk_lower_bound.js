function deriveFiniteRiskLowerBound(graph, policy) {
  "use strict";
  const need = (p, why) => { if (!p) throw new Error(why); };
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const ids = Object.keys(graph.nodes).filter(id => graph.nodes[id].program === "queried");
  const set = new Set(ids), values = {}, marks = {}, order = [];
  const roots = graph.roots.queried;
  const counts = {nodes: 0, terminals: 0, services: 0, choices: 0, edges: 0};
  const integer = x => Number.isSafeInteger(x);
  const support = n => {
    need(Array.isArray(n.support) && n.support.length > 0, "nonempty support");
    need(new Set(n.support).size === n.support.length, "unique support");
    return [...n.support].sort();
  };
  const mass = n => support(n).length;
  function terminal(n) {
    need(n.risk.length === 2, "two terminal risks");
    return n.risk.map(pair => {
      need(pair.length === 2, "rational pair");
      const a = BigInt(pair[0]), b = BigInt(pair[1]), m = BigInt(mass(n));
      need(b > 0n && a >= 0n && a <= b && a * m % b === 0n, "integer error mass");
      return Number(a * m / b);
    });
  }
  function go(id) {
    id = String(id);
    need(set.has(id), "same queried graph");
    if (marks[id] === 2) return values[id].minimum_error_mass;
    need(!marks[id], "acyclic");
    marks[id] = 1;
    const n = graph.nodes[id], m = mass(n);
    need(String(n.id) === id && n.complete === true, "complete node identity");
    let v, minimizing = null;
    if (n.kind === "terminal") {
      need(n.edges.length === 0 && Object.keys(n.actions).length === 0, "terminal stops");
      v = terminal(n); counts.terminals++;
    } else if (n.kind === "service") {
      need(n.edges.length > 0 && Object.keys(n.actions).length === 0, "service partition");
      const worlds = [], childValues = [];
      for (const [cid, weight] of n.edges) {
        const child = graph.nodes[String(cid)];
        need(child && integer(weight) && weight === mass(child), "child absolute mass");
        worlds.push(...support(child)); childValues.push(go(cid)); counts.edges++;
      }
      need(same(worlds.sort(), support(n)), "disjoint exhaustive service support");
      v = [0, 1].map(j => childValues.reduce((a, z) => a + z[j], 0));
      counts.services++;
    } else {
      need(n.kind === "choice" && n.edges.length === 0 && n.legal.length === 4, "choice");
      const actions = Object.entries(n.actions);
      need(actions.length > 0, "nonempty feasible actions");
      for (let a = 0; a < 4; a++) {
        need(typeof n.legal[a] === "boolean", "Boolean legality");
        need(n.legal[a] === Object.hasOwn(n.actions, String(a)), "exact legal action set");
      }
      const alternatives = actions.map(([a, cid]) => {
        need(/^[0-3]$/.test(a) && same(support(graph.nodes[cid]), support(n)), "same information mass");
        counts.edges++;
        return {action: a, value: go(cid)};
      });
      v = [0, 1].map(j => Math.min(...alternatives.map(z => z.value[j])));
      minimizing = [0, 1].map(j => alternatives.filter(z => z.value[j] === v[j]).map(z => z.action));
      counts.choices++;
    }
    need(v.every(x => integer(x) && 0 <= x && x <= m), "bounded integer mass");
    values[id] = {id, kind: n.kind, mass: m, minimum_error_mass: v, minimizing_actions: minimizing};
    marks[id] = 2; order.push(id); counts.nodes++;
    return values[id].minimum_error_mass;
  }
  const rootWorlds = [], rootRows = roots.map(([id, weight]) => {
    need(integer(weight) && weight === mass(graph.nodes[id]), "root absolute mass");
    rootWorlds.push(...support(graph.nodes[id]));
    return {id: String(id), mass: weight, minimum_error_mass: go(id)};
  });
  need(order.length === ids.length && ids.every(id => marks[id] === 2), "all queried nodes covered");
  need(new Set(rootWorlds).size === rootWorlds.length && rootWorlds.length === graph.root_denominator, "root law");
  const minima = [0, 1].map(j => rootRows.reduce((a, r) => a + r.minimum_error_mass[j], 0));
  const witness = {}, active = new Set();
  function witnessGo(id) {
    id = String(id); active.add(id);
    if (witness[id]) return witness[id];
    const n = graph.nodes[id];
    let v;
    if (n.kind === "terminal") v = terminal(n);
    else if (n.kind === "service") {
      const z = n.edges.map(([child]) => witnessGo(child));
      v = [0, 1].map(j => z.reduce((s, r) => s + r[j], 0));
    } else {
      const a = String(policy.by_choice_gid[id]);
      need(Object.hasOwn(n.actions, a) && n.legal[Number(a)], "witness action legal");
      v = witnessGo(n.actions[a]);
    }
    const saved = policy.nodes[id];
    need(saved && saved.active === true && saved.mass === mass(n), "original witness active node");
    need(same(v, saved.minimal_error_mass), "original witness exact risk");
    witness[id] = v; return v;
  }
  const witnessRoots = roots.map(([id]) => witnessGo(id));
  const witnessMass = [0, 1].map(j => witnessRoots.reduce((s, r) => s + r[j], 0));
  const prefixIds = [];
  roots.forEach(([id, weight], i) => {
    const left = "__fit64_risk_prefix_L__" + i, right = "__fit64_risk_prefix_R__" + i;
    for (const [pid, cid] of [[left, right], [right, String(id)]]) {
      const n = policy.nodes[pid], edge = n && n.child_capital;
      need(n && n.active && n.kind === "service" && n.mass === weight, "original prefix service");
      need(edge.length === 1 && edge[0].child === cid && edge[0].active, "original prefix link");
      need(edge[0].mass === weight && same(edge[0].probability, ["1", "1"]), "prefix probability");
      need(same(n.minimal_error_mass, witnessRoots[i]) && same(edge[0].error_mass, witnessRoots[i]), "prefix error conservation");
      active.add(pid); prefixIds.push(pid);
    }
  });
  const affineId = "__hepta_risk_affine_root__", affine = policy.nodes[affineId];
  need(affine && affine.active && affine.kind === "affine" && affine.mass === graph.root_denominator, "original affine root");
  need(affine.child_capital.length === roots.length, "all original prefix outcomes");
  affine.child_capital.forEach((edge, i) => {
    const weight = roots[i][1];
    need(edge.child === "__fit64_risk_prefix_L__" + i && edge.mass === weight && edge.active, "affine child");
    const [a, b] = edge.probability.map(BigInt);
    need(a * BigInt(graph.root_denominator) === b * BigInt(weight) && b > 0n, "root probability");
    need(same(edge.error_mass, witnessRoots[i]), "affine error conservation");
  });
  need(same(affine.minimal_error_mass, witnessMass), "original affine root risk");
  active.add(affineId);
  need(same([...active].sort(), Object.keys(policy.nodes).sort()), "entire original witness visited");
  need(same(witnessMass, policy.root_error_mass) && same(minima, witnessMass), "simultaneous sharpness");
  need(same(minima, policy.available_root_budget), "exactly saturated original budgets");
  return {
    schema: "hepta.fixed-queried-risk-lower-bound-table.v1",
    scope: "Original finite queried graph; frozen encoder, task heads, output grammar and nominal law.",
    method: "Two componentwise backward inductions in one traversal; no NDU value oracle or fitting.",
    root_denominator: graph.root_denominator, root_minimum_error_mass: minima,
    original_budget: policy.available_root_budget, original_policy_error_mass: witnessMass,
    policy_witness_nodes: active.size, counts, root_rows: rootRows,
    reverse_topological_order: order, nodes: values,
    interpretation: {
      relaxed_information_lower_bound: true,
      smaller_public_feature_policy_classes_inherit_bound: true,
      admitted_original_witness_attains_both_components: true,
      finite_task_bound_not_general_model_capability_bound: true,
      new_model_forward_or_fit_calls: 0
    }
  };
}
