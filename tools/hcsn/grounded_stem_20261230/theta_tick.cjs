'use strict';

// Offline fixed-point receipt controller. Positive r means done, negative r
// means retry, zero means no new receipt. A zero *query* TTL means permanent.
const check = (ok, message) => { if (!ok) throw new Error(message); };
const integer = (v, lo, hi) => Number.isSafeInteger(v) && v >= lo && v <= hi;
const f32 = Math.fround;
const MAX = Number.MAX_SAFE_INTEGER;
const H_LIMIT = 2 ** 22;

function make(H) {
  check(integer(H, 1, H_LIMIT), 'H');
  let B = 4;
  while (B < H) B *= 2;
  const f = B / 2 - 1, u = f + H, scale = 2 * B;
  function valid(q) {
    check(q === 0 || (Number.isSafeInteger(q) && Math.abs(q) >= f && Math.abs(q) <= u), 'state');
  }
  function encode(s, age) {
    check(integer(s, -1, 1), 'sign');
    if (s === 0) {
      check(age === null, 'empty age');
      return 0;
    }
    check(integer(age, 0, MAX), 'age');
    return s * (u - Math.min(age, H));
  }
  function decode(q) {
    valid(q);
    return q === 0 ? {s: 0, age: null} : {s: Math.sign(q), age: u - Math.abs(q)};
  }
  // Independent single-tick quantization of the loss in magnitude.
  // Rounding the retained magnitude or rounding ties to even changes the law.
  function tick(q) {
    valid(q);
    if (q === 0) return 0;
    const v = Math.abs(q);
    return Math.sign(q) * (v - Math.floor((v + B / 2) / B));
  }
  function step(q, r, delta) {
    valid(q);
    check(integer(r, -1, 1) && integer(delta, 0, MAX), 'event');
    if (r !== 0) return r * u;  // receipt at END of interval
    if (q === 0) return 0;
    const v = Math.abs(q);
    return Math.sign(q) * (delta >= v - f ? f : v - delta);
  }
  function query(q, L) {
    valid(q);
    check(integer(L, 0, H), 'TTL');
    return q !== 0 && (L === 0 || Math.abs(q) > u - L) ? Math.sign(q) : 0;
  }
  function threshold(L) {
    check(integer(L, 0, H), 'TTL');
    return f32((L === 0 ? f / 2 : u - L + 0.5) / scale);
  }
  function scores(q, L) {
    valid(q);
    const z = f32(q / scale);
    return [-z, z, threshold(L), -1]; // retry, done, abstain, unused
  }
  return Object.freeze({H, B, f, u, scale, encode, decode, tick, step, query, threshold, scores});
}

function winner(scores) {
  let b = 0;
  for (let i = 1; i < 4; i++) if (scores[i] > scores[b]) b = i;
  return [-1, 1, 0, null][b];
}

function exhaustive63() {
  const H = 63, C = make(H);
  const states = [{s: 0, age: null, q: 0}];
  for (const s of [-1, 1]) for (let age = 0; age <= H; ++age)
    states.push({s, age, q: C.encode(s, age)});
  const domain = new Set(states.map(x => x.q));
  check(C.encode(0, null) === 0 && domain.size === 2 * H + 3, 'domain');
  let transitions = 0, decisions = 0, splits = 0, pairs = 0, oversize = 0;
  let minMargin = Infinity;
  for (const {s, age, q} of states) {
    const decoded = C.decode(q);
    check(decoded.s === s && decoded.age === age, 'inverse');
    const reached = s === 0 ? 0 : C.step(C.step(0, s, 0), 0, age);
    check(reached === q, 'reachability');
    let iterated = q;
    for (let d = 0; d <= H; ++d) {
      check(C.step(q, 0, d) === iterated, 'single ticks vs skip');
      iterated = C.tick(iterated);
      for (const r of [-1, 0, 1]) {
        const next = C.step(q, r, d);
        const refSign = r === 0 ? s : r;
        const refAge = r !== 0 ? 0 : s === 0 ? null : Math.min(H, age + d);
        const actual = C.decode(next);
        check(domain.has(next) && actual.s === refSign && actual.age === refAge, 'transition');
        ++transitions;
        for (let L = 0; L <= H; ++L) {
          const wanted = refSign !== 0 && (L === 0 || refAge < L) ? refSign : 0;
          const logits = C.scores(next, L);
          check(C.query(next, L) === wanted && winner(logits) === wanted, 'action');
          const first = wanted === 0 ? 2 : wanted === 1 ? 1 : 0;
          for (let k = 0; k < logits.length; ++k) if (k !== first)
            minMargin = Math.min(minMargin, logits[first] - logits[k]);
          ++decisions;
        }
      }
      for (let e = 0; e <= H; ++e) {
        check(C.step(C.step(q, 0, d), 0, e) === C.step(q, 0, d + e), 'time composition');
        ++splits;
      }
    }
    for (const r of [-1, 0, 1]) {
      check(C.step(q, r, MAX) === C.step(q, r, H), 'large elapsed');
      ++oversize;
    }
  }
  for (let i = 0; i < states.length; ++i) for (let j = i + 1; j < states.length; ++j) {
    const a = states[i], b = states[j];
    const sameSign = a.s === b.s, d = sameSign ? H - Math.max(a.age, b.age) : 0;
    const witness = q => C.query(C.step(q, 0, d), sameSign ? H : 0);
    check(witness(a.q) !== witness(b.q), 'indistinguishable states');
    ++pairs;
  }
  check(minMargin === 1 / (4 * C.B) && pairs === 8256 && decisions === 1585152, '63 coverage');
  return {H, B: C.B, f: C.f, u: C.u, states: states.length, transitions, decisions,
    splits, pairs, oversize, minMargin, disagreements: 0};
}

function scaled(H) {
  const C = make(H);
  let probes = 0, minMargin = Infinity;
  for (let a = 0; a <= H; ++a) {
    const v = C.u - a;
    check(C.tick(v) === Math.max(C.f, v - 1), 'positive tick');
    check(C.tick(-v) === -Math.max(C.f, v - 1), 'negative tick');
    check(f32(v / C.scale) === v / C.scale, 'F32 code');
    for (const d of [0, 1, H]) {
      const ref = C.u - Math.min(H, a + d);
      check(C.step(v, 0, d) === ref && C.step(-v, 0, d) === -ref, 'signed age');
      probes += 2;
    }
    if (a === 0) continue;
    const t = C.threshold(a);
    check(t === (v + 0.5) / C.scale, 'F32 threshold');
    minMargin = Math.min(minMargin, t - v / C.scale, (v + 1) / C.scale - t);
  }
  check(minMargin === 1 / (4 * C.B), 'margin');
  return {H, B: C.B, f: C.f, u: C.u, states: 2 * H + 3, probes, minMargin};
}

function controls() {
  const C = make(63);
  const invalid = [
    () => make(0), () => make(H_LIMIT + 1), () => C.encode(0, 0),
    () => C.encode(-1, null), () => C.encode(2, 1), () => C.encode(1, -1),
    () => C.decode(30), () => C.decode(-95), () => C.query(1, 0),
    () => C.step(31, 0, -1), () => C.step(31, 0, 0.5), () => C.step(0, 1, MAX + 1),
    () => C.step(31, 2, 0), () => C.step(31, NaN, 0), () => C.query(0, 64),
    () => C.query(31, -1), () => C.scores(0, 1.5), () => C.tick(Infinity)
  ];
  let rejected = 0;
  for (const run of invalid) {
    try { run(); } catch (e) { if (e.constructor !== Error) throw e; ++rejected; }
  }
  check(rejected === invalid.length, 'failed to reject invalid argument');
  const lastLive = C.B / 2;
  // At exactly 1/2 the nearest EVEN integer is zero.
  check(lastLive / C.B === 0.5, 'tie');
  function nearestEven(x) {
    const n = Math.floor(x);
    return x - n === 0.5 ? n + (n % 2) : Math.round(x);
  }
  const wrongEven = lastLive - nearestEven(lastLive / C.B);
  const tie = {correct: C.query(C.tick(lastLive), 63), nearest_even_loss: C.query(wrongEven, 63)};
  const order = {endpoint: C.query(C.step(0, 1, 63), 63),
    before_interval: C.query(C.step(C.u, 0, 63), 63)};
  const clock = {physical: C.query(C.step(C.u, 0, 0), 1),
    event: C.query(C.step(C.u, 0, 1), 1)};
  check(tie.correct === 0 && tie.nearest_even_loss === 1 &&
        order.endpoint === 1 && order.before_interval === 0 &&
        clock.physical === 1 && clock.event === 0, 'controls');
  // Deliberately outside the certified profile. Use the same formula, L=1.
  const H = H_LIMIT + 2, B = 2 ** 23, u = B/2 - 1 + H, v = u - 1;
  const ideal = (v + 0.5) / (2 * B), stored = f32(ideal), z = f32(v / (2 * B));
  const tooWide = {H, B, v, ideal, stored, expired_exact_action: winner([-z, z, ideal, -1]),
    expired_f32_action: winner([-z, z, stored, -1])};
  check(ideal > z && stored === z && tooWide.expired_exact_action === 0 &&
        tooWide.expired_f32_action === 1, 'F32 tie');
  return {rejected, tie, order, clock, tooWide};
}

function evaluate() {
  const panel = [1, 2, 3, 4, 5, 16, 63, 255, 4096, 1000000, H_LIMIT].map(scaled);
  return {schema: 'theta_tick/v1', arithmetic: 'integer Number and Math.fround',
    exhaustive: exhaustive63(), panel, controls: controls()};
}

module.exports = {make, evaluate};
if (require.main === module) process.stdout.write(JSON.stringify(evaluate(), null, 2) + '\n');
