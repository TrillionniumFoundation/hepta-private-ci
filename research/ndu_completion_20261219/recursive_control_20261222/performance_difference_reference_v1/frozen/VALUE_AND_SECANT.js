"use strict";
return function makeValue(A, retain) {
  const { q, add, sub, mul, div, cmp, abs, zero, one, four, minusFour } = A;
  const same = (a, b) => cmp(a, b) === 0;
  function within(x, lo, hi) { return cmp(x, lo) >= 0 && cmp(x, hi) <= 0; }
  function validate(m) {
    A.work(1 + m.nodes.length + m.roots.length);
    if (!Number.isInteger(m.N) || m.N < 1 || m.N > 2 || m.nodes.length > 8 ||
        m.stage_Ebar.length !== m.N) A.fail("ModelShape", {});
    const ids = new Set(); let actions = 0, branches = 0;
    for (let i = 0; i < m.nodes.length; i++) {
      const n = m.nodes[i]; A.work(1 + n.actions.length);
      if (ids.has(n.id) || typeof n.id !== "string" || n.id.length > 32 ||
          !Number.isInteger(n.stage) || n.stage < 0 || n.stage > m.N ||
          !within(n.g, minusFour, zero)) A.fail("ModelNode", { i });
      ids.add(n.id);
      if (n.stage === m.N) {
        if (n.actions.length !== 0) A.fail("TerminalMenu", { i });
        continue;
      }
      if (!within(m.stage_Ebar[n.stage], one, four)) A.fail("StageBound", { i });
      if (n.actions.length !== 2 || n.actions[0].id !== "stop" || n.actions[1].id !== "go")
        A.fail("CompleteMenu", { i });
      let pi = zero; actions += n.actions.length;
      for (const a of n.actions) {
        A.work(1 + a.branches.length);
        if (!within(a.prob, zero, one)) A.fail("ActorProbability", { i });
        pi = add(pi, a.prob);
        if (a.kind === "stop") {
          if (a.id !== "stop" || a.E !== null || a.branches.length !== 0)
            A.fail("StopShape", { i });
          continue;
        }
        if (a.kind !== "continue" || a.id !== "go" ||
            !within(a.E, one, m.stage_Ebar[n.stage]) || !a.branches.length)
          A.fail("ServiceShape", { i });
        let mass = zero; const children = new Set();
        branches += a.branches.length;
        for (const b of a.branches) {
          if (!Number.isInteger(b.to) || b.to <= i || b.to >= m.nodes.length ||
              m.nodes[b.to].stage !== n.stage+1 || children.has(b.to) ||
              !within(b.p, zero, one)) A.fail("CompleteKernel", { i });
          children.add(b.to); mass = add(mass, b.p);
        }
        if (!same(mass, one)) A.fail("KernelMass", { i });
      }
      if (!same(pi, one)) A.fail("ActorMass", { i });
    }
    if (actions > 16 || branches > 16) A.fail("ModelTopologyCap", {});
    let mass = zero; const roots = new Set();
    for (const r of m.roots) {
      if (!Number.isInteger(r.to) || r.to < 0 || r.to >= m.nodes.length ||
          m.nodes[r.to].stage !== 0 || roots.has(r.to) || !within(r.p, zero, one))
        A.fail("InitialLaw", {});
      roots.add(r.to); mass = add(mass, r.p);
    }
    if (!same(mass, one)) A.fail("InitialMass", {});
  }
  function pair(old, next) {
    const bad = reason => Object.freeze({ valid: false, status: "InvalidComparison", reason });
    if (old.case_id !== next.case_id || old.mode !== next.mode || old.N !== next.N ||
        old.nodes.length !== next.nodes.length) return bad("public-domain");
    A.work(old.nodes.length);
    for (let i = 0; i < old.nodes.length; i++) {
      const a = old.nodes[i], b = next.nodes[i];
      if (a.id !== b.id || a.stage !== b.stage || a.actions.length !== b.actions.length)
        return bad("menu-or-public-node");
      A.work(a.actions.length);
      for (let j = 0; j < a.actions.length; j++)
        if (a.actions[j].id !== b.actions[j].id || a.actions[j].kind !== b.actions[j].kind)
          return bad("menu-or-action");
    }
    validate(old); validate(next);
    for (const key of ["public_space", "task", "cost_rule", "disclosure", "actor"])
      if (old.binding[key] !== next.binding[key]) return bad("binding:" + key);
    if (old.roots.length !== next.roots.length) return bad("initial-law");
    for (let i = 0; i < old.roots.length; i++) {
      A.work();
      if (old.roots[i].to !== next.roots[i].to || !same(old.roots[i].p, next.roots[i].p))
        return bad("initial-law");
    }
    for (let i = 0; i < old.nodes.length; i++) {
      const a = old.nodes[i], b = next.nodes[i]; A.work();
      if (a.id !== b.id || a.stage !== b.stage || a.actions.length !== b.actions.length)
        return bad("menu-or-public-node");
      if (old.mode === "actor" && !same(a.g, b.g)) return bad("actor-changed-stop");
      for (let j = 0; j < a.actions.length; j++) {
        const x = a.actions[j], y = b.actions[j]; A.work(1 + x.branches.length);
        if (x.id !== y.id || x.kind !== y.kind || x.branches.length !== y.branches.length)
          return bad("menu-or-branch-alphabet");
        if (x.kind === "continue") {
          if (old.mode === "actor" && !same(x.E, y.E)) return bad("actor-changed-clock");
          for (let l = 0; l < x.branches.length; l++) {
            if (x.branches[l].to !== y.branches[l].to) return bad("public-child");
            if (old.mode === "actor" && !same(x.branches[l].p, y.branches[l].p))
              return bad("actor-changed-law");
          }
        }
      }
    }
    return Object.freeze({ valid: true, status: "CompatibleFinitePublicModel" });
  }
  function requirePair(old, next) {
    const p = pair(old, next); if (!p.valid) A.fail("InvalidComparison", p); return p;
  }
  function rowsAt(m, i, values) {
    const n = m.nodes[i], out = []; A.work(1+n.actions.length);
    for (const a of n.actions) {
      if (a.kind === "stop") { out.push({ id: a.id, mean: null, Q: n.g }); continue; }
      let mean = zero; A.work(a.branches.length);
      for (const b of a.branches) mean = add(mean, mul(b.p, values[b.to]));
      out.push({ id: a.id, mean, Q: A.flow(a.E, mean) });
    }
    return out;
  }
  function mix(n, rows) {
    let v = zero; A.work(n.actions.length);
    for (let j = 0; j < n.actions.length; j++) v = add(v, mul(n.actions[j].prob, rows[j].Q));
    return v;
  }
  function rootValue(m, values) {
    let v = zero; A.work(m.roots.length);
    for (const r of m.roots) v = add(v, mul(r.p, values[r.to])); return v;
  }
  function evaluate(m) {
    validate(m); const values = new Array(m.nodes.length), rows = new Array(m.nodes.length);
    A.work(2*m.nodes.length);
    for (let i = m.nodes.length-1; i >= 0; i--) {
      const n = m.nodes[i]; rows[i] = rowsAt(m, i, values);
      values[i] = n.stage === m.N ? n.g : mix(n, rows[i]);
      if (!within(values[i], minusFour, zero)) A.fail("ValueRange", { i });
      retain({ phase: "primal-node", model: m.case_id+":"+m.version,
        node: n.id, value: A.show(values[i]) });
    }
    return { values, rows, root: rootValue(m, values) };
  }
  function backup(m, values) {
    if (values.length !== m.nodes.length) A.fail("ValueShape", {});
    const rows = [], totals = []; A.work(2*values.length);
    for (const v of values) if (!within(v, minusFour, zero)) A.fail("CriticRange", {});
    for (let i = 0; i < m.nodes.length; i++) {
      rows.push(rowsAt(m, i, values));
      totals.push(m.nodes[i].stage === m.N ? m.nodes[i].g : mix(m.nodes[i], rows[i]));
    }
    return { rows, totals };
  }
  function physical(m) {
    const nu = m.nodes.map(() => zero); A.work(m.nodes.length + m.roots.length);
    for (const r of m.roots) nu[r.to] = add(nu[r.to], r.p);
    for (let i = 0; i < m.nodes.length; i++) {
      for (const a of m.nodes[i].actions) {
        A.work(1+a.branches.length);
        if (a.kind === "continue") for (const b of a.branches)
          nu[b.to] = add(nu[b.to], mul(mul(nu[i], a.prob), b.p));
      }
    }
    return nu;
  }
  function difference(old, next, left, right) {
    requirePair(old, next);
    const applied = backup(next, left.values), nu = physical(next);
    const mu = next.nodes.map(() => zero), residual = [], terminal = [], advantage = [];
    const chis = next.nodes.map(() => []), identities = [];
    A.work(6*next.nodes.length + next.roots.length);
    for (const r of next.roots) mu[r.to] = add(mu[r.to], r.p);
    for (let i = 0; i < next.nodes.length; i++) {
      const n = next.nodes[i], o = old.nodes[i];
      const delta = sub(right.values[i], left.values[i]);
      if (n.stage === next.N) {
        residual.push(zero); advantage.push(zero); terminal.push(sub(n.g, o.g));
        identities.push({ node: n.id, lhs: delta, rhs: terminal[i] }); continue;
      }
      residual.push(sub(applied.totals[i], left.values[i])); terminal.push(zero);
      let adv = zero, transported = zero;
      for (let j = 0; j < n.actions.length; j++) {
        const a = n.actions[j]; A.work(1+a.branches.length);
        adv = add(adv, mul(sub(a.prob, o.actions[j].prob), left.rows[i][j].Q));
        if (a.kind === "stop") { chis[i].push(null); continue; }
        const chi = A.secant(a.E, right.rows[i][j].mean, applied.rows[i][j].mean);
        chis[i].push(chi);
        for (const b of a.branches) {
          const w = mul(mul(a.prob, chi), b.p);
          transported = add(transported, mul(w, sub(right.values[b.to], left.values[b.to])));
          mu[b.to] = add(mu[b.to], mul(mu[i], w));
        }
      }
      advantage.push(adv);
      identities.push({ node: n.id, lhs: delta, rhs: add(residual[i], transported) });
    }
    let running = zero, end = zero; A.work(next.nodes.length);
    for (let i = 0; i < next.nodes.length; i++) {
      running = add(running, mul(mu[i], residual[i]));
      end = add(end, mul(mu[i], terminal[i]));
    }
    return { mu, nu, residual, terminal, advantage, chis, identities,
      running, end, sum: add(running, end), gain: sub(right.root, left.root) };
  }
  function tv(a, b) {
    if (a.branches.length !== b.branches.length) A.fail("TVAlphabet", {});
    let d = zero; A.work(a.branches.length);
    for (let j = 0; j < a.branches.length; j++) {
      if (a.branches[j].to !== b.branches[j].to) A.fail("TVPublicChild", {});
      d = add(d, abs(sub(a.branches[j].p, b.branches[j].p)));
    }
    return div(d, q(2));
  }
  return Object.freeze({ validate, pair, requirePair, evaluate, backup, physical,
    difference, tv, rootValue, within });
};
