function verifyFiniteRiskLowerBound(graph, policy, table) {
  "use strict";
  const checks = [];
  const check = (ok, name) => { if (!ok) throw new Error(name); checks.push(name); };
  const equal = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const ids = Object.keys(graph.nodes).filter(id => graph.nodes[id].program === "queried");
  const position = new Map(table.reverse_topological_order.map((id, i) => [id, i]));
  check(position.size === ids.length && ids.length === Object.keys(table.nodes).length, "whole graph table");
  check(ids.every(id => position.has(id) && table.nodes[id]), "all original queried identities");
  const shape = {nodes: 0, terminals: 0, services: 0, choices: 0, edges: 0};
  for (const id of ids) {
    const n = graph.nodes[id], row = table.nodes[id], m = n.support.length;
    check(n.complete === true && row.id === id && row.kind === n.kind && row.mass === m, "row identity:" + id);
    check(m > 0 && new Set(n.support).size === m, "finite positive support:" + id);
    check(row.minimum_error_mass.length === 2 && row.minimum_error_mass.every(v =>
      Number.isSafeInteger(v) && v >= 0 && v <= m), "integer bounds:" + id);
    const children = n.kind === "choice" ? Object.values(n.actions) : n.edges.map(e => e[0]);
    children.forEach(child => {
      check(position.has(child) && position.get(child) < position.get(id), "strict DAG order:" + id + ":" + child);
      shape.edges++;
    });
    if (n.kind === "terminal") {
      check(children.length === 0, "terminal stopped:" + id);
      for (let j = 0; j < 2; j++) {
        const [a, b] = n.risk[j].map(BigInt);
        check(b > 0n && BigInt(row.minimum_error_mass[j]) * b === a * BigInt(m), "terminal assessment:" + id + ":" + j);
      }
      check(row.minimizing_actions === null, "terminal no action:" + id);
      shape.terminals++;
    } else if (n.kind === "service") {
      const worldUnion = [];
      n.edges.forEach(([child, weight]) => {
        check(weight === graph.nodes[child].support.length, "absolute service mass:" + id);
        worldUnion.push(...graph.nodes[child].support);
      });
      check(equal(worldUnion.sort(), [...n.support].sort()), "service partition:" + id);
      for (let j = 0; j < 2; j++) check(row.minimum_error_mass[j] ===
        children.reduce((s, child) => s + table.nodes[child].minimum_error_mass[j], 0), "service equality:" + id + ":" + j);
      check(row.minimizing_actions === null, "service no action:" + id);
      shape.services++;
    } else {
      check(n.kind === "choice" && n.legal.length === 4, "original choice:" + id);
      for (let a = 0; a < 4; a++) check(n.legal[a] === Object.hasOwn(n.actions, String(a)), "whole legal menu:" + id + ":" + a);
      Object.values(n.actions).forEach(child => check(equal(
        [...graph.nodes[child].support].sort(), [...n.support].sort()), "action preserves support:" + id));
      for (let j = 0; j < 2; j++) {
        const equalActions = [];
        for (const [a, child] of Object.entries(n.actions)) {
          const delta = table.nodes[child].minimum_error_mass[j] - row.minimum_error_mass[j];
          check(delta >= 0, "choice lower inequality:" + id + ":" + j + ":" + a);
          if (delta === 0) equalActions.push(a);
        }
        check(equalActions.length > 0 && equal(equalActions, row.minimizing_actions[j]), "sharp relaxed node:" + id + ":" + j);
      }
      shape.choices++;
    }
    shape.nodes++;
  }
  check(equal(shape, table.counts), "whole graph counts");
  const roots = graph.roots.queried, allWorlds = roots.flatMap(([id, m]) => {
    check(m === graph.nodes[id].support.length, "root absolute mass:" + id);
    return graph.nodes[id].support;
  });
  check(allWorlds.length === 64 && new Set(allWorlds).size === 64 && graph.root_denominator === 64, "same uniform root law");
  const rootMass = [0, 1].map(j => roots.reduce((s, [id]) => s + table.nodes[id].minimum_error_mass[j], 0));
  check(equal(rootMass, table.root_minimum_error_mass) && equal(rootMass, [10, 11]), "two sharp finite lower bounds");
  check(equal(rootMass, policy.root_error_mass) && equal(rootMass, policy.available_root_budget), "same admitted attaining witness");
  const witness = policy.nodes, active = new Set();
  function visit(id) {
    check(!active.has(id), "no duplicated witness path:" + id);
    active.add(id);
    const n = witness[id];
    check(n && n.active === true, "active original witness:" + id);
    if (n.kind === "terminal") {
      const source = graph.nodes[id];
      check(source && source.kind === "terminal", "original witness terminal:" + id);
      for (let j = 0; j < 2; j++) {
        const [a, b] = source.risk[j].map(BigInt);
        check(BigInt(n.minimal_error_mass[j]) * b === a * BigInt(n.mass), "witness terminal mass:" + id + ":" + j);
      }
      return n.minimal_error_mass;
    }
    if (n.kind === "choice") {
      const original = graph.nodes[id], a = String(n.selected_action);
      check(a === policy.by_choice_gid[id] && original.legal[Number(a)], "same actual witness action:" + id);
      check(n.child_capital.length === 1 && n.child_capital[0].child === original.actions[a], "same selected successor:" + id);
    }
    const total = [0, 0];
    for (const edge of n.child_capital) {
      const value = visit(edge.child);
      const [a, b] = edge.probability.map(BigInt);
      check(edge.active && edge.mass === witness[edge.child].mass && b > 0n &&
        a * BigInt(n.mass) === b * BigInt(edge.mass), "witness probability:" + id);
      check(equal(value, edge.error_mass), "same child error allocation:" + id);
      value.forEach((v, j) => { total[j] += v; });
    }
    check(equal(total, n.minimal_error_mass), "witness risk conservation:" + id);
    return total;
  }
  const attained = visit("__hepta_risk_affine_root__");
  check(active.size === 485 && active.size === Object.keys(witness).length, "all485 original witness nodes");
  check(equal(attained, rootMass), "simultaneous attainment");
  return {schema: "hepta.fixed-risk-lower-bound-independent-check.v1", accepted: true,
    check_count: checks.length, graph_counts: shape, root_minimum_error_mass: rootMass,
    root_denominator: 64, original_witness_nodes: active.size,
    method: "Local rational equalities and choice lower inequalities, strict reverse-topological order, original485-node witness conservation.",
    model_calls: 0, NDU_flow_calls: 0, NDU_oracle_calls: 0, fitting_calls: 0,
    population_or_other_program_claim: false};
}
