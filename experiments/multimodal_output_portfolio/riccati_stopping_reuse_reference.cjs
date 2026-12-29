"use strict";

// Exact rational comparison of stopping-time reuse and all-pairs clock credit.
// The parent entry is never loaded or called. Its completed moments are inputs.
const LIMITS = Object.freeze({
  q: 100000, integer: 2000000, integerCompare: 2000000, gcd: 1000000,
  structure: 20000, checks: 10000, callbacks: 0, bits: 8192,
  recordBytes: 65536, outputBytes: 262144, millis: 10000
});
const INPUTS = {
  q: ["0", "1/8", "1/2", "3/4", "1"], n: [2, 3, 4, 8, 16],
  nodes: [
    { id: "root", E: ["3/2", "1/4"], p: ["1/2", "1/8"], children: [1, 2] },
    { id: "left", E: ["2", "1/2"], p: ["1/3", "1/10"], children: [3, 4] },
    { id: "right", E: ["5/4", "1/5"], p: ["3/5", "-1/8"], children: [4, 5] },
    { id: "leaf_a", g: ["-3", "1/8"] },
    { id: "leaf_b", g: ["-1", "1/10"] },
    { id: "leaf_c", g: ["-2", "1/6"] }
  ]
};
const PARENT_ACTUAL_BLOB = "087044ab3d74dd85e5b28e3bf248ba22cd5c11de";
const PARENT_MOMENTS = [{"theta":"-1/2","nodes":[{"index":5,"id":"leaf_c","terminal":true,"value":"-25/12","gradient":"1/6","gradientSecond":"1/36","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":4,"id":"leaf_b","terminal":true,"value":"-21/20","gradient":"1/10","gradientSecond":"1/100","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":3,"id":"leaf_a","terminal":true,"value":"-49/16","gradient":"1/8","gradientSecond":"1/64","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":2,"id":"right","terminal":false,"value":"-102948/67357","gradient":"-2329701440/13610896347","gradientSecond":"1419581011803497260858880/2032449054574862828111139","valueLeafWork":"73600/67357","gradientLeafWork":"281914/67357"},{"index":1,"id":"left","terminal":false,"value":"-217756/100131","gradient":"-3814754272/10026217161","gradientSecond":"29508961695473319459968/24494599113005695947417","valueLeafWork":"44800/33377","gradientLeafWork":"156354/33377"},{"index":0,"id":"root","terminal":false,"value":"-16796167432/7889717001","gradient":"-14558843966467596561/27665615269274859556","gradientSecond":"2082101755654032708667264924095195031790285620243490940722029625239/767855555851897342935634575251263917240370013710478944374095826636","valueLeafWork":"3715256875/2629905667","gradientLeafWork":"49848121165285095476/5912487092016495863"}]},{"theta":"0","nodes":[{"index":5,"id":"leaf_c","terminal":true,"value":"-2/1","gradient":"1/6","gradientSecond":"1/36","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":4,"id":"leaf_b","terminal":true,"value":"-1/1","gradient":"1/10","gradientSecond":"1/100","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":3,"id":"leaf_a","terminal":true,"value":"-3/1","gradient":"1/8","gradientSecond":"1/64","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":2,"id":"right","terminal":false,"value":"-140/87","gradient":"-17272/113535","gradientSecond":"14894810144/21483660375","valueLeafWork":"100/87","gradientLeafWork":"374/87"},{"index":1,"id":"left","terminal":false,"value":"-40/17","gradient":"-482/1445","gradientSecond":"8419919/8352100","valueLeafWork":"24/17","gradientLeafWork":"82/17"},{"index":0,"id":"root","terminal":false,"value":"-17580/7381","gradient":"-131893928/272395805","gradientSecond":"6079673965720469740947286/2434604593173680481060375","valueLeafWork":"11364/7381","gradientLeafWork":"32462184/3638833"}]},{"theta":"1/2","nodes":[{"index":5,"id":"leaf_c","terminal":true,"value":"-23/12","gradient":"1/6","gradientSecond":"1/36","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":4,"id":"leaf_b","terminal":true,"value":"-19/20","gradient":"1/10","gradientSecond":"1/100","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":3,"id":"leaf_a","terminal":true,"value":"-47/16","gradient":"1/8","gradientSecond":"1/64","valueLeafWork":"1/1","gradientLeafWork":"1/1"},{"index":2,"id":"right","terminal":false,"value":"-362124/215471","gradient":"-6205117120/46427751841","gradientSecond":"63762728401284766468405760/92595366009344184646843917","valueLeafWork":"259200/215471","gradientLeafWork":"949342/215471"},{"index":1,"id":"left","terminal":false,"value":"-98604/39295","gradient":"-452360928/1544097025","gradientSecond":"8814938423698259072/10586006164405496775","valueLeafWork":"11520/7859","gradientLeafWork":"38758/7859"},{"index":0,"id":"root","terminal":false,"value":"-472589585676/180912233435","gradient":"-14310964450340911821056/32729236206439931899225","gradientSecond":"3734764768633539750706328454856689847103631280626892019930959520051456/1715383660258239404475547648230523832640106027367681874043549212950625","valueLeafWork":"59474029680/36182446687","gradientLeafWork":"572264777864552907806/61270869976973280643"}]}];
let consumed = false, retained = null, originalFailure = null;
function snapshot() { return retained === null ? null : JSON.parse(JSON.stringify(retained)); }
function failure() { return originalFailure; }
function runOnce() {
  if (consumed) throw new Error("ENTRY_CONSUMED");
  consumed = true;
  const start = Date.now();
  const meter = {
    qRequested: 0, qCompleted: 0, integer: 0, integerCompare: 0, gcd: 0,
    structure: 0, checks: 0, callbacks: 0, maxBits: 0, maxPreflightBits: 0, outputBytes: 0
  };
  retained = {
    schema: "hepta.riccati-stopping-reuse-reference.actual.v1",
    state: "RUNNING", complete: false, meter, clockProfiles: [], localCovariances: [],
    dagModels: [], allocations: [], allocationTables: [], zeroGainControls: [], active: null,
    firstError: null, parentActual: PARENT_ACTUAL_BLOB, parentEntryCalls: 0,
    randomCalls: 0, modelCalls: 0, H: 0
  };
  function need(ok, label) { if (!ok) throw new Error(label); }
  function tick(name, limit = name) {
    meter[name] += 1;
    need(meter[name] <= LIMITS[limit], "CAP_" + name);
    need(Date.now() - start <= LIMITS.millis, "CAP_millis");
  }
  function bits(a) { return (a < 0n ? -a : a).toString(2).length; }
  function observed(a) {
    need(typeof a === "bigint", "BIGINT_TYPE");
    const n = bits(a); meter.maxBits = Math.max(meter.maxBits, n);
    need(n <= LIMITS.bits, "CAP_observed_bits");
    return a;
  }
  function icmp(a, b) {
    tick("integerCompare"); observed(a); observed(b);
    return a < b ? -1 : a > b ? 1 : 0;
  }
  function op(kind, a, b) {
    tick("integer"); observed(a); if (b !== undefined) observed(b);
    const estimate = kind === "mul" ? bits(a) + bits(b)
      : kind === "add" || kind === "sub" ? Math.max(bits(a), bits(b)) + 1 : bits(a);
    meter.maxPreflightBits = Math.max(meter.maxPreflightBits, estimate);
    retained.lastInteger = { kind, a: a.toString(), b: b === undefined ? null : b.toString(), estimate };
    need(estimate <= LIMITS.bits, "CAP_preflight_bits");
    let v;
    if (kind === "add") v = a + b;
    else if (kind === "sub") v = a - b;
    else if (kind === "mul") v = a * b;
    else if (kind === "neg") v = -a;
    else {
      need(icmp(b, 0n) !== 0, "INTEGER_DIV_ZERO");
      if (kind === "div") v = a / b;
      else if (kind === "rem") v = a % b;
      else throw new Error("INTEGER_OPCODE");
    }
    return observed(v);
  }
  function gcd(a, b) {
    if (icmp(a, 0n) < 0) a = op("neg", a);
    if (icmp(b, 0n) < 0) b = op("neg", b);
    while (icmp(b, 0n) !== 0) {
      tick("gcd"); const r = op("rem", a, b); a = b; b = r;
    }
    return a;
  }
  class Q {
    constructor(n, d = 1n) {
      tick("qRequested", "q");
      if (typeof n === "number") { need(Number.isSafeInteger(n), "EXACT_INTEGER"); n = BigInt(n); }
      if (typeof d === "number") { need(Number.isSafeInteger(d), "EXACT_INTEGER"); d = BigInt(d); }
      observed(n); observed(d); need(icmp(d, 0n) !== 0, "RATIONAL_DIV_ZERO");
      if (icmp(d, 0n) < 0) { n = op("neg", n); d = op("neg", d); }
      const g = gcd(n, d);
      this.n = op("div", n, g); this.d = op("div", d, g);
      meter.qCompleted += 1;
    }
    add(b) { return new Q(op("add", op("mul", this.n, b.d), op("mul", b.n, this.d)), op("mul", this.d, b.d)); }
    neg() { return new Q(op("neg", this.n), this.d); }
    sub(b) { return this.add(b.neg()); }
    mul(b) { return new Q(op("mul", this.n, b.n), op("mul", this.d, b.d)); }
    div(b) { return new Q(op("mul", this.n, b.d), op("mul", this.d, b.n)); }
    cmp(b) { return icmp(op("mul", this.n, b.d), op("mul", b.n, this.d)); }
    eq(b) { return icmp(this.n, b.n) === 0 && icmp(this.d, b.d) === 0; }
    text() { return this.n.toString() + "/" + this.d.toString(); }
  }
  const qi = (n, d = 1) => new Q(n, d);
  function parse(s) {
    need(typeof s === "string" && s.length <= 512 && /^-?[0-9]+(?:\/[0-9]+)?$/.test(s), "RATIONAL_LITERAL");
    const a = s.split("/"); return new Q(BigInt(a[0]), a.length === 2 ? BigInt(a[1]) : 1n);
  }
  function check(ok, label) { tick("checks"); need(ok, "ASSERT_" + label); }
  function append(list, row, cap) {
    tick("structure"); need(list.length < cap, "CAP_rows");
    const text = JSON.stringify(row);
    need(/^[\x00-\x7f]*$/.test(text) && text.length <= LIMITS.recordBytes, "CAP_record");
    need(meter.outputBytes + text.length + 1 <= LIMITS.outputBytes - 16384, "CAP_output");
    meter.outputBytes += text.length + 1; list.push(row);
  }
  function power(a, n) {
    need(Number.isInteger(n) && n >= 0 && n <= 16, "POWER_DOMAIN");
    let out = qi(1);
    for (let i = 0; i < n; ++i) { tick("structure"); out = out.mul(a); }
    return out;
  }
  try {
    const zero = qi(0), one = qi(1), two = qi(2), four = qi(4);
    const square = x => x.mul(x);
    const sum = rows => rows.reduce((a, b) => a.add(b), zero);
    function binomial(n, k) {
      need(Number.isInteger(n) && n >= 0 && n <= 16 && k >= 0 && k <= n, "BINOMIAL_DOMAIN");
      let value = one;
      for (let i = 1; i <= k; ++i) {
        tick("structure"); value = value.mul(qi(n - i + 1)).div(qi(i));
      }
      return value;
    }
    const mass = (n, k, p) => binomial(n, k).mul(power(p, k)).mul(power(one.sub(p), n - k));
    function clock(q, n) {
      const h = q.mul(one.sub(q));
      return { mean: qi(-4).mul(h),
        variance: qi(16).mul(h).mul(one.sub(qi(4).mul(h))).div(qi(n))
          .add(qi(32).mul(square(h)).div(qi(n * (n - 1)))) };
    }
    for (const qt of INPUTS.q) for (const n of INPUTS.n) {
      retained.active = { phase: "clock", q: qt, n }; tick("structure");
      const q = parse(qt), theory = clock(q, n), h = q.mul(one.sub(q));
      let total = zero, mean = zero, second = zero;
      const low = qi(-4 * Math.floor(n * n / 4), n * (n - 1));
      for (let k = 0; k <= n; ++k) {
        tick("structure");
        const probability = mass(n, k, q), D = qi(-4 * k * (n - k), n * (n - 1));
        check(D.cmp(low) >= 0 && D.cmp(zero) <= 0, "clock_range");
        total = total.add(probability);
        mean = mean.add(probability.mul(D));
        second = second.add(probability.mul(square(D)));
      }
      const variance = second.sub(square(mean));
      check(total.eq(one) && mean.eq(theory.mean) && variance.eq(theory.variance), "binomial_clock_moments");
      let pairReduction = null;
      if (n % 2 === 0) {
        const pairVariance = clock(q, 2).variance.div(qi(n / 2));
        const difference = pairVariance.sub(variance);
        check(difference.eq(qi(32 * (n - 2), n * (n - 1)).mul(square(h)))
          && difference.cmp(zero) >= 0, "all_pairs_vs_disjoint_pairs");
        pairReduction = difference.text();
      }
      if (q.eq(zero) || q.eq(one)) check(mean.eq(zero) && variance.eq(zero), "endpoint_zero");
      append(retained.clockProfiles, { q: qt, n, mean: mean.text(), variance: variance.text(),
        lowerOutput: low.text(), disjointPairVarianceReduction: pairReduction }, 25);
    }
    // Independent finite C, Y and two-dimensional seed blocks check the full
    // matrix covariance identity. C has values 1,3 with P(C=3)=3/4.
    const pc = qi(3, 4), muC = qi(5, 2), varC = qi(3, 4), ps = qi(3, 5);
    const a = [qi(7, 5), qi(-2, 5)];
    const covarianceS = [[qi(96, 25), qi(-96, 25)], [qi(-96, 25), qi(96, 25)]];
    const kappa = [qi(1, 3), qi(-2, 5)];
    for (const n of [2, 3, 4]) for (const m of [1, 2]) for (const qt of ["0", "1/2", "3/4"]) {
      retained.active = { phase: "local_covariance", n, m, q: qt }; tick("structure");
      const q = parse(qt), d = clock(q, n);
      const cMass = [], yMass = [], sMass = [];
      for (let i = 0; i <= n; ++i) {
        tick("structure"); cMass.push(mass(n, i, pc)); yMass.push(mass(n, i, q));
      }
      for (let i = 0; i <= m; ++i) { tick("structure"); sMass.push(mass(m, i, ps)); }
      let probabilityTotal = zero;
      const means = [zero, zero], seconds = [[zero, zero], [zero, zero]];
      for (let ci = 0; ci <= n; ++ci) for (let yi = 0; yi <= n; ++yi)
        for (let sj = 0; sj <= m; ++sj) {
          tick("structure");
          const probability = cMass[ci].mul(yMass[yi]).mul(sMass[sj]);
          const C = one.add(qi(2 * ci, n)), D = qi(-4 * yi * (n - yi), n * (n - 1));
          const S = [qi(-1).add(qi(4 * sj, m)), qi(2).sub(qi(4 * sj, m))];
          const G = S.map((s, i) => C.mul(s).add(D.mul(kappa[i])));
          probabilityTotal = probabilityTotal.add(probability);
          for (let i = 0; i < 2; ++i) {
            means[i] = means[i].add(probability.mul(G[i]));
            for (let j = 0; j < 2; ++j)
              seconds[i][j] = seconds[i][j].add(probability.mul(G[i]).mul(G[j]));
          }
        }
      check(probabilityTotal.eq(one), "local_total_mass");
      const covariance = [[zero, zero], [zero, zero]];
      for (let i = 0; i < 2; ++i) {
        check(means[i].eq(muC.mul(a[i]).add(d.mean.mul(kappa[i]))), "local_gradient_mean");
        for (let j = 0; j < 2; ++j) {
          covariance[i][j] = seconds[i][j].sub(means[i].mul(means[j]));
          const predicted = square(muC).add(varC.div(qi(n))).mul(covarianceS[i][j]).div(qi(m))
            .add(varC.div(qi(n)).mul(a[i]).mul(a[j]))
            .add(d.variance.mul(kappa[i]).mul(kappa[j]));
          check(covariance[i][j].eq(predicted), "full_local_covariance");
        }
      }
      check(covariance[0][0].cmp(zero) >= 0 && covariance[1][1].cmp(zero) >= 0
        && covariance[0][0].mul(covariance[1][1]).sub(square(covariance[0][1])).cmp(zero) >= 0,
        "local_covariance_psd");
      append(retained.localCovariances, { n, m, q: qt, mean: means.map(x => x.text()),
        covariance: covariance.map(row => row.map(x => x.text())) }, 18);
    }
    function factory(E, m) {
      const p = m.div(qi(-4)), r = one.sub(p).mul(one.sub(one.div(E))), s = one.sub(r);
      const q = p.div(s), chi = one.div(E.mul(square(s)));
      check(E.cmp(one) >= 0 && p.cmp(zero) >= 0 && p.cmp(one) <= 0 && s.cmp(zero) > 0,
        "factory_domain");
      return { r, s, q, chi, vc: square(chi).mul(four.mul(r).add(square(r))),
        d: clock(q, 2) };
    }
    for (const [E, m, seedSecond, why] of [[one, qi(-2), one, "unit_clock"],
      [two, qi(-4), one, "certain_one_coin"], [two, qi(-2), zero, "zero_seed"]]) {
      const f = factory(E, m), gain = f.vc.mul(seedSecond).div(two);
      check(gain.eq(zero), "non_strict_gain_control");
      append(retained.zeroGainControls, { name: why, sensitivityVariance: f.vc.text(),
        seedSecondMoment: seedSecond.text(), gain: gain.text() }, 3);
    }
    for (const parent of PARENT_MOMENTS) {
      retained.active = { phase: "dag", theta: parent.theta, node: null }; tick("structure");
      const theta = parse(parent.theta), values = new Array(6);
      const affine = pair => ({ v: parse(pair[0]).add(parse(pair[1]).mul(theta)), d: parse(pair[1]) });
      const prior = new Map(parent.nodes.map(row => [row.index, row]));
      const model = { theta: parent.theta, nodes: [] };
      let rootAllocation = null;
      for (let index = 5; index >= 0; --index) {
        retained.active.node = index; tick("structure");
        const node = INPUTS.nodes[index], old = prior.get(index);
        check(old.id === node.id, "parent_node_identity");
        if (node.g) {
          const g = affine(node.g);
          check(g.v.eq(parse(old.value)) && g.d.eq(parse(old.gradient))
            && square(g.d).eq(parse(old.gradientSecond)), "parent_leaf_constants");
          values[index] = { J: g.v, G: g.d, old2: square(g.d), new2: square(g.d), L: one, H: one };
          append(model.nodes, { index, id: node.id, terminal: true, value: g.v.text(),
            gradient: g.d.text(), oldVariance: "0/1", newVariance: "0/1",
            varianceReduction: "0/1", valueLeafWork: "1/1", gradientLeafWork: "1/1" }, 6);
          continue;
        }
        const E = affine(node.E), p = affine(node.p), np = one.sub(p.v);
        const left = values[node.children[0]], right = values[node.children[1]];
        const avg = (x, y) => p.v.mul(x).add(np.mul(y));
        const meanChild = avg(left.J, right.J), f = factory(E.v, meanChild);
        const J = qi(-4).mul(f.q), k = E.d.div(E.v);
        const la = p.d.div(p.v), lb = p.d.neg().div(np);
        const S = avg(left.G, right.G).add(p.d.mul(left.J.sub(right.J)));
        const conditional = (child, ell, second) => second
          .add(two.mul(ell).mul(child.G).mul(child.J))
          .add(square(ell).mul(qi(-4).mul(child.J)));
        const S2old = avg(conditional(left, la, left.old2), conditional(right, lb, right.old2));
        const S2new = avg(conditional(left, la, left.new2), conditional(right, lb, right.new2));
        const sigmaOld = S2old.sub(square(S)), sigmaNew = S2new.sub(square(S));
        const c2 = square(f.chi), common = two.mul(f.chi).mul(S).mul(f.d.mean).mul(k)
          .add(f.d.variance.add(square(f.d.mean)).mul(square(k)));
        const G = f.chi.mul(S).add(f.d.mean.mul(k));
        const old2 = c2.add(f.vc).mul(S2old).add(common);
        const new2 = c2.add(f.vc.div(two)).mul(S2new).add(common);
        const oldVariance = old2.sub(square(G)), newVariance = new2.sub(square(G));
        const delta = oldVariance.sub(newVariance);
        const childDelta = avg(left.old2.sub(left.new2), right.old2.sub(right.new2));
        const predictedDelta = c2.add(f.vc.div(two)).mul(childDelta).add(f.vc.div(two).mul(S2old));
        const L = avg(left.L, right.L).div(f.s);
        const A = avg(left.H.add(left.L), right.H.add(right.L)), H = two.mul(L).add(A);
        check(J.eq(parse(old.value)) && G.eq(parse(old.gradient)) && old2.eq(parse(old.gradientSecond)),
          "retained_parent_moments_not_parent_entry");
        check(sigmaOld.cmp(zero) >= 0 && sigmaNew.cmp(zero) >= 0
          && sigmaOld.sub(sigmaNew).eq(childDelta), "seed_covariance_induction");
        check(delta.eq(predictedDelta) && delta.cmp(zero) > 0 && newVariance.cmp(zero) >= 0,
          "strict_dag_variance_improvement");
        check(L.eq(parse(old.valueLeafWork)) && H.eq(parse(old.gradientLeafWork)),
          "unchanged_expected_oracle_work");
        values[index] = { J, G, old2, new2, L, H };
        append(model.nodes, { index, id: node.id, terminal: false, value: J.text(),
          gradient: G.text(), oldVariance: oldVariance.text(), newVariance: newVariance.text(),
          varianceReduction: delta.text(), relativeVarianceReduction: delta.div(oldVariance).text(),
          valueLeafWork: L.text(), gradientLeafWork: H.text(),
          childSeedVarianceReduction: childDelta.text() }, 6);
        if (index === 0) rootAllocation = { f, S, sigmaNew, k, L, A, H, baselineVariance: newVariance };
      }
      append(retained.dagModels, model, 3);
      const a0 = rootAllocation;
      function allocated(n, m) {
        const d = clock(a0.f.q, n);
        return { n, m, cost: qi(n).mul(a0.L).add(qi(m).mul(a0.A)),
          variance: square(a0.f.chi).add(a0.f.vc.div(qi(n))).mul(a0.sigmaNew).div(qi(m))
            .add(a0.f.vc.div(qi(n)).mul(square(a0.S))).add(d.variance.mul(square(a0.k))) };
      }
      const cached = [], table = { theta: parent.theta, rows: [] };
      retained.active = { phase: "allocation_moments", theta: parent.theta, table };
      for (let n = 2; n <= 8; ++n) {
        const row = [];
        for (let m = 1; m <= 8; ++m) {
          tick("structure");
          const candidate = allocated(n, m); row.push(candidate);
          append(table.rows, { n, m, expectedCost: candidate.cost.text(),
            variance: candidate.variance.text() }, 56);
        }
        cached.push(row);
      }
      append(retained.allocationTables, table, 3);
      check(cached[0][0].variance.eq(a0.baselineVariance), "allocation_baseline");
      for (const multiplier of [1, 2, 4]) {
        retained.active = { phase: "allocation", theta: parent.theta, multiplier };
        const budget = a0.H.mul(qi(multiplier));
        let best = null, feasible = 0, reducedBest = null;
        for (let n = 2; n <= 8; ++n) {
          let maximumM = null, previous = null;
          for (let m = 1; m <= 8; ++m) {
            tick("structure"); const candidate = cached[n - 2][m - 1];
            if (previous) check(candidate.variance.cmp(previous) <= 0, "variance_nonincreasing_m");
            previous = candidate.variance;
            if (candidate.cost.cmp(budget) > 0) continue;
            feasible += 1; maximumM = candidate;
            if (best === null || candidate.variance.cmp(best.variance) < 0) best = candidate;
          }
          if (maximumM && (reducedBest === null || maximumM.variance.cmp(reducedBest.variance) < 0))
            reducedBest = maximumM;
        }
        check(best !== null && reducedBest !== null && best.variance.eq(reducedBest.variance),
          "exact_integer_enumeration_vs_maximum_m");
        check(best.variance.cmp(a0.baselineVariance) <= 0 && best.cost.cmp(budget) <= 0,
          "allocation_respects_expected_budget");
        append(retained.allocations, { theta: parent.theta, multiplier, feasible,
          budget: budget.text(), n: best.n, m: best.m, expectedCost: best.cost.text(),
          variance: best.variance.text(), baselineVariance: a0.baselineVariance.text(),
          scope: "root-local allocation; fixed improved child estimators; expected terminal work only" }, 9);
      }
    }
    check(retained.clockProfiles.length === 25 && retained.localCovariances.length === 18
      && retained.dagModels.length === 3 && retained.allocations.length === 9
      && retained.zeroGainControls.length === 3 && retained.allocationTables.length === 3, "complete_grid");
    check(meter.qRequested === meter.qCompleted, "all_rationals_completed");
    retained.state = "COMPLETED"; retained.complete = true; retained.active = null;
    retained.elapsedMillis = Date.now() - start;
    const out = snapshot();
    need(JSON.stringify(out).length <= LIMITS.outputBytes, "CAP_final_output");
    return out;
  } catch (error) {
    originalFailure = error; retained.state = "FAILED"; retained.complete = false;
    retained.firstError = { name: error.name, message: error.message, stack: error.stack };
    retained.elapsedMillis = Date.now() - start;
    throw error;
  }
}
if (typeof module !== "undefined") {
  module.exports = { runOnce, snapshot, failure, LIMITS };
  if (typeof require === "function" && require.main === module) {
    try { process.stdout.write(JSON.stringify(runOnce()) + "\n"); }
    catch (error) { process.stderr.write(JSON.stringify(snapshot()) + "\n"); throw error; }
  }
}
