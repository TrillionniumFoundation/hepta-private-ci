"use strict";
return function makeModels(A, input) {
  const { q, read, add, sub, mul, zero, one } = A;
  if (input.schema !== "finite-ndu-performance-input-v1" ||
      input.cases.length !== 4 || input.cases.map(x => x.id).join("") !== "ABCD")
    A.fail("FixedInputIdentity", {});
  const totals = { cases: 0, public_nodes: 0, public_actions: 0, public_branches: 0,
    model_instances: 0, simulator_instances: 0, instantiated_nodes: 0,
    instantiated_actions: 0, instantiated_branches: 0 };
  const seen = new Set();
  function freezeModel(m) {
    A.work(1 + m.nodes.length + m.roots.length);
    for (const n of m.nodes) {
      A.work(1 + n.actions.length);
      for (const a of n.actions) {
        A.work(1 + a.branches.length);
        for (const b of a.branches) Object.freeze(b);
        Object.freeze(a.branches); Object.freeze(a);
      }
      Object.freeze(n.actions); Object.freeze(n);
    }
    for (const r of m.roots) Object.freeze(r);
    Object.freeze(m.nodes); Object.freeze(m.roots);
    Object.freeze(m.binding); Object.freeze(m.stage_Ebar); return Object.freeze(m);
  }
  function terminal(id, stage, g) {
    A.work(1); return { id, stage, g, actions: [] };
  }
  function decision(id, stage, g, pg, E, branches) {
    A.work(3 + branches.length);
    return { id, stage, g, actions: [
      { id: "stop", kind: "stop", prob: sub(one, pg), E: null, branches: [] },
      { id: "go", kind: "continue", prob: pg, E, branches }
    ] };
  }
  function build(id, which) {
    A.work(1);
    if (!["old", "new"].includes(which)) A.fail("FixedVersion", {});
    const s = input.cases.find(x => x.id === id);
    if (!s) A.fail("FixedCase", {});
    const theta = read(which === "old" ? s.theta_old : s.theta_new);
    let nodes, roots, stage_Ebar;
    if (id === "A") {
      nodes = [decision("a0", 0, q(-4), one, read(s.root_E), [{ to: 1, p: one }]),
        decision("a1", 1, read(s.child_stop), theta, read(s.child_E), [{ to: 2, p: one }]),
        terminal("a2", 2, read(s.terminal))];
      roots = [{ to: 0, p: one }]; stage_Ebar = [q(2), one];
    } else if (id === "B") {
      nodes = [decision("b0", 0, read(s.stop[0]), theta, read(s.E), [{ to: 2, p: one }]),
        decision("b1", 0, read(s.stop[1]), theta, read(s.E), [{ to: 3, p: one }]),
        terminal("b2", 1, read(s.go[0])), terminal("b3", 1, read(s.go[1]))];
      roots = [{ to: 0, p: read(s.rho[0]) }, { to: 1, p: read(s.rho[1]) }];
      stage_Ebar = [one];
    } else if (id === "C") {
      nodes = [decision("c0", 0, read(s.stop), theta, read(s.E), [{ to: 1, p: one }]),
        terminal("c1", 1, read(s.terminal))];
      roots = [{ to: 0, p: one }]; stage_Ebar = [one];
    } else {
      const cost = mul(theta, q(1,4)), good = add(q(1,2), mul(theta, q(1,4)));
      const E = add(q(2), mul(q(2), theta));
      nodes = [decision("d0", 0, q(-4), one, E,
          [{ to: 1, p: good }, { to: 2, p: sub(one, good) }]),
        terminal("d1", 1, sub(read(s.reward[0]), cost)),
        terminal("d2", 1, sub(read(s.reward[1]), cost))];
      roots = [{ to: 0, p: one }]; stage_Ebar = [q(4)];
    }
    const ac = nodes.reduce((n, x) => n + x.actions.length, 0);
    const bc = nodes.reduce((n, x) => n + x.actions.reduce((z, a) => z+a.branches.length, 0), 0);
    if (s.N > 2 || nodes.length > 8 || ac > 16 || bc > 16) A.fail("TopologyCap", {});
    if (!seen.has(id)) {
      seen.add(id); totals.cases++; totals.public_nodes += nodes.length;
      totals.public_actions += ac; totals.public_branches += bc;
      if (totals.public_nodes > 32 || totals.public_branches > 64) A.fail("TotalTopologyCap", {});
    }
    totals.model_instances++; totals.instantiated_nodes += nodes.length;
    totals.instantiated_actions += ac; totals.instantiated_branches += bc;
    if (totals.instantiated_nodes > 32 || totals.instantiated_branches > 64)
      A.fail("InstantiatedTopologyCap", {});
    return freezeModel({ case_id: id, version: which, N: s.N, theta,
      binding: { public_space: id + "-complete-history-v1", task: id + "-fixed-reward-v1",
        cost_rule: id === "D" ? "known-theta-quarter-once-at-terminal-v1" : "fixed-net-stop-v1",
        disclosure: "coin-now-result-at-completion-v1", actor: id + "-shared-parameter-v1" },
      nodes, roots, stage_Ebar, mode: id === "D" ? "joint" : "actor" });
  }
  function simulator(realNew) {
    A.work(12);
    if (realNew.case_id !== "D" || realNew.version !== "new") A.fail("SimulatorIdentity", {});
    totals.simulator_instances++; totals.instantiated_nodes += realNew.nodes.length;
    totals.instantiated_actions += 2; totals.instantiated_branches += 2;
    if (totals.instantiated_nodes > 32 || totals.instantiated_branches > 64)
      A.fail("InstantiatedTopologyCap", {});
    const n = realNew.nodes[0], a = n.actions[1];
    const nodes = [ { ...n, actions: [n.actions[0], { ...a,
      branches: [{ to: 1, p: one }, { to: 2, p: zero }] }] }, ...realNew.nodes.slice(1) ];
    return freezeModel({ ...realNew, version: "simulator", nodes,
      roots: realNew.roots.slice(), binding: { ...realNew.binding },
      stage_Ebar: realNew.stage_Ebar.slice() });
  }
  return Object.freeze({ build, simulator, coverage: () => Object.freeze({ ...totals }) });
};
