"use strict";
return function prepareOnce(sources, inputText, truthText) {
  const names = ["RATIONAL.js", "MODEL.js", "VALUE_AND_SECANT.js", "CONSERVATIVE_UPDATE.js"];
  if (Object.keys(sources).sort().join("|") !== names.slice().sort().join("|"))
    throw new Error("ExactSourceSetRequired");
  const factories = names.map(name => {
    if (typeof sources[name] !== "string" || utf8Bytes(sources[name]) >= 524288)
      throw new Error("SourceSize");
    return new Function(sources[name])();
  });
  let consumed = false, arithmetic = null, retainedBytes = 0;
  let state = { schema: "finite-ndu-performance-result-v1", status: "NOT_RUN",
    attempted_cases: 0, completed_cases: [], checks: [], events: [], first_error: null,
    metrics: null, coverage: null, entry_invocations: 0 };
  function utf8Bytes(s) {
    let bytes = 0;
    for (let i = 0; i < s.length; i++) {
      const c = s.charCodeAt(i);
      if (c < 128) bytes++; else if (c < 2048) bytes += 2;
      else if (c >= 0xd800 && c <= 0xdbff && i+1 < s.length &&
          s.charCodeAt(i+1) >= 0xdc00 && s.charCodeAt(i+1) <= 0xdfff) { bytes += 4; i++; }
      else bytes += 3;
    }
    return bytes;
  }
  function retain(list, item) {
    const bytes = utf8Bytes(JSON.stringify(item)) + 2;
    if (retainedBytes + bytes > 120000) arithmetic.fail("OutputPrefixBudget", { bytes, retainedBytes });
    retainedBytes += bytes; list.push(item);
  }
  function pack(x) {
    arithmetic.work();
    if (Array.isArray(x) && x.length === 2 && typeof x[0] === "bigint" && typeof x[1] === "bigint")
      return arithmetic.show(x);
    if (Array.isArray(x)) return x.map(pack);
    if (x !== null && typeof x === "object") {
      const y = {}; for (const [k,v] of Object.entries(x)) y[k] = pack(v); return y;
    }
    if (typeof x === "bigint") throw new Error("UnwrappedIntegerOutput");
    return x;
  }
  function run() {
    if (consumed) throw new Error("EntryAlreadyConsumed");
    consumed = true; state.entry_invocations = 1; state.status = "RUNNING";
    try {
      arithmetic = factories[0](); const A = arithmetic;
      if (typeof inputText !== "string" || typeof truthText !== "string" ||
          utf8Bytes(inputText) > 32768 || utf8Bytes(truthText) > 32768)
        A.fail("InputByteCap", {});
      A.work(inputText.length + truthText.length);
      const input = JSON.parse(inputText), truth = JSON.parse(truthText);
      if (truth.schema !== "finite-ndu-performance-independent-truth-v1" ||
          truth.cases.length !== 4 || truth.cases.map(x => x.id).join("") !== "ABCD")
        A.fail("TruthIdentity", {});
      const M = factories[1](A, input);
      const V = factories[2](A, e => retain(state.events, e));
      const C = factories[3](A, V);
      const { q, read, add, sub, mul, div, cmp, zero, one } = A;
      function check(label, passed, observed = null, expected = null) {
        A.work(); const record = { label, passed: passed === true, observed, expected };
        retain(state.checks, record);
        if (!record.passed) A.fail("AssertionFailed", record);
      }
      const eq = (label, actual, expected) => check(label, cmp(actual, read(expected)) === 0,
        A.show(actual), expected);
      const equal = (label, a, b) => check(label, cmp(a,b) === 0, A.show(a), A.show(b));
      function checkCritic(id, critic, xi, oldValues) {
        for (let i = 0; i < critic.length; i++)
          check(id+":critic-bound:"+i, cmp(A.abs(sub(critic[i],oldValues[i])),xi[i]) <= 0);
      }
      function checkAdmission(id, admission, trueGain) {
        check(id+":complete-admission", admission.completed === true);
        check(id+":lower-valid", cmp(admission.lower,trueGain) <= 0,
          A.show(admission.lower), "<= "+A.show(trueGain));
        if (admission.status === "GuaranteedImprovement")
          check(id+":positive-true-gain", cmp(trueGain,zero) > 0);
      }
      for (const id of ["A","B","C","D"]) {
        state.attempted_cases++; A.work();
        const expected = truth.cases.find(t => t.id === id).expected;
        const old = M.build(id,"old"), next = M.build(id,"new");
        check(id+":same-public-model", V.pair(old,next).valid);
        const left = V.evaluate(old), right = V.evaluate(next);
        const d = V.difference(old,next,left,right);
        eq(id+":old",left.root,expected.old); eq(id+":new",right.root,expected.new);
        eq(id+":gain",d.gain,expected.gain); equal(id+":exact-expansion",d.sum,d.gain);
        for (const x of d.identities) equal(id+":node-identity:"+x.node,x.lhs,x.rhs);
        const products = [one];
        for (let k = 0; k < next.N; k++) products.push(mul(products[k],next.stage_Ebar[k]));
        for (let i = 0; i < next.nodes.length; i++) {
          const n = next.nodes[i], bound = products[n.stage];
          check(id+":occupancy-lower:"+n.id,cmp(d.mu[i],div(d.nu[i],bound)) >= 0);
          check(id+":occupancy-upper:"+n.id,cmp(d.mu[i],mul(d.nu[i],bound)) <= 0);
          if (old.mode === "actor") equal(id+":actor-residual:"+n.id,d.residual[i],d.advantage[i]);
          for (let j = 0; j < n.actions.length; j++) if (n.actions[j].kind === "continue") {
            const E = n.actions[j].E, chi = d.chis[i][j];
            check(id+":secant-lower:"+n.id,cmp(chi,div(one,E)) >= 0);
            check(id+":secant-upper:"+n.id,cmp(chi,E) <= 0);
          }
        }
        const critic = left.values.slice(), xi = left.values.map(() => zero);
        A.work(2*critic.length);
        if (id === "C") {
          critic[1] = read(input.cases[2].critic_terminal); xi[1] = read(input.cases[2].critic_bound);
        }
        checkCritic(id,critic,xi,left.values);
        const admission = C.assess(old,next,critic,xi);
        checkAdmission(id,admission,d.gain);
        const extra = {};
        if (id === "A") {
          eq("A:child-advantage",d.advantage[1],expected.child_advantage);
          eq("A:child-secant-mass",d.mu[1],expected.child_secant_mass);
          const wrong = d.advantage[1];
          eq("A:normalized-wrong-gain",wrong,expected.normalized_wrong_gain);
          check("A:normalization-is-wrong",cmp(wrong,d.gain) !== 0);
          eq("A:conservative-lower",admission.lower,expected.conservative_gain_lower);
          check("A:guaranteed",admission.status === "GuaranteedImprovement");
          extra.normalized_occupancy_wrong_gain = wrong;
        } else if (id === "B") {
          eq("B:first-local",d.advantage[0],expected.local_advantages[0]);
          eq("B:second-local",d.advantage[1],expected.local_advantages[1]);
          check("B:local-gate-rejects",admission.local_nonnegative_gate === expected.local_uniform_gate);
          check("B:global-gate-accepts",admission.status === "GuaranteedImprovement");
          equal("B:global-lower-is-exact",admission.lower,d.gain);
          extra.shared_actor_go_probabilities = next.nodes.slice(0,2).map(n => n.actions[1].prob);
          equal("B:same-theta-both-contexts",extra.shared_actor_go_probabilities[0],
            extra.shared_actor_go_probabilities[1]);
        } else if (id === "C") {
          eq("C:estimated-positive",admission.estimates[0],expected.estimated_advantage);
          eq("C:change-scaled-error",admission.errors[0],expected.weighted_error);
          eq("C:valid-negative-lower",admission.lower,expected.lower);
          check("C:optimistic-update-not-certified",admission.status === "NotCertified");
          check("C:optimistic-score-positive",cmp(admission.estimates[0],zero) > 0);
          const coarse = mul(q(1,4),add(A.abs(sub(next.nodes[0].actions[0].prob,old.nodes[0].actions[0].prob)),
            A.abs(sub(next.nodes[0].actions[1].prob,old.nodes[0].actions[1].prob))));
          check("C:actual-change-bound-tighter",cmp(admission.errors[0],coarse) < 0);
          const identity = C.assess(old,old,critic,xi);
          eq("C:identity-advantage",identity.estimates[0],expected.identity_advantage);
          eq("C:identity-error",identity.errors[0],expected.identity_error);
          eq("C:identity-lower",identity.lower,"0");
          check("C:identity-nondecrease",identity.status === "CertifiedNondecrease");
          extra.coarse_error = coarse; extra.identity = identity;
        } else {
          eq("D:new-operator-old-value",d.residual[0],expected.new_operator_old_value_residual);
          eq("D:new-secant",d.chis[0][1],expected.new_secant);
          eq("D:terminal-contribution",d.end,expected.terminal_contribution);
          check("D:omitting-terminal-is-wrong",cmp(d.running,d.gain) !== 0);
          const b = next.nodes[0].actions[1].branches;
          const oldMeanUnderNew = add(mul(b[0].p,left.values[1]),mul(b[1].p,left.values[2]));
          const proxy = sub(A.flow(old.nodes[0].actions[1].E,oldMeanUnderNew),left.root);
          eq("D:old-clock-cost-proxy",proxy,expected.old_clock_cost_proxy_gain);
          check("D:proxy-false-positive",cmp(proxy,zero) > 0 && cmp(d.gain,zero) < 0);
          const simulator = M.simulator(next), simulated = V.evaluate(simulator);
          const simulatedGain = sub(simulated.root,left.root);
          eq("D:simulator-value",simulated.root,expected.simulator_new);
          eq("D:simulator-gain",simulatedGain,expected.simulator_gain);
          eq("D:simulator-TV",V.tv(next.nodes[0].actions[1],simulator.nodes[0].actions[1]),expected.simulator_TV);
          const simulationAdmission = C.assess(old,next,critic,xi,simulator);
          checkAdmission("D:simulator",simulationAdmission,d.gain);
          check("D:model-error-rejects",simulationAdmission.status === "NotCertified");
          const clock = admission.detail[0][1].clock_log_bound;
          eq("D:log-ratio-rational-upper",clock.upper,"1");
          check("D:log-upper-not-exact",clock.exact === false);
          eq("D:joint-critic-coefficient",admission.detail[0][1].mixed_coefficient,"12");
          const rejected = [];
          for (const field of ["public_space","task","cost_rule"]) {
            A.work();
            const altered = { ...next, binding: { ...next.binding, [field]: "mismatch" } };
            const r = V.pair(old,altered);
            check("D:reject-"+field,r.status === "InvalidComparison"); rejected.push(r);
          }
          const alteredMenu = { ...next, nodes: [{ ...next.nodes[0],
            actions: next.nodes[0].actions.slice(0,1) }, ...next.nodes.slice(1)] };
          const r = V.pair(old,alteredMenu);
          check("D:reject-menu",r.status === "InvalidComparison"); rejected.push(r);
          extra.old_clock_cost_proxy_gain = proxy; extra.simulator_gain = simulatedGain;
          extra.simulation_admission = simulationAdmission; extra.rejections = rejected;
        }
        retain(state.completed_cases,pack({ id, theta_old: old.theta, theta_new: next.theta,
          node_ids: old.nodes.map(n => n.id), old: left, next: right, difference: d,
          critic, xi, admission, extra }));
      }
      state.coverage = M.coverage();
      check("all-four-complete",state.completed_cases.length === 4);
      check("fixed-topology",state.coverage.public_nodes === 12 &&
        state.coverage.public_actions === 12 && state.coverage.public_branches === 7 &&
        state.coverage.instantiated_nodes === 27 && state.coverage.instantiated_branches === 16);
      A.checkTime(); state.metrics = A.snapshot(); state.status = "COMPLETED";
      const encoded = JSON.stringify(state);
      if (utf8Bytes(encoded) > 131072) A.fail("OutputByteCap", {});
      A.checkTime(); return JSON.parse(encoded);
    } catch (error) {
      state.status = "FAILED";
      if (state.first_error === null) state.first_error = { name: error.name,
        message: error.message, code: error.code || null, detail: error.detail || null };
      state.metrics = arithmetic ? arithmetic.snapshot() : null;
      throw error;
    }
  }
  return Object.freeze({ run, snapshot: () => JSON.parse(JSON.stringify(state)) });
};
