#!/usr/bin/env node
'use strict';

// Offline reconstruction for the GitHub snapshot. No network calls or file writes.
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');

function check(ok, what) {
  if (!ok) throw new Error(what);
}
function digest(text, alg = 'sha256') {
  return createHash(alg).update(text, 'utf8').digest('hex');
}
function metadata(s) {
  // Both manifests are canonical ASCII. String length equals byte length.
  check(/^[\t\n -~]+$/.test(s) && s.endsWith('\n'), 'ASCII and LF required');
  return {bytes: s.length, sha256: digest(s), git_blob: digest('blob ' + s.length + '\0' + s, 'sha1')};
}
function rows(s, header) {
  const lines = s.slice(0, -1).split('\n');
  check(lines.shift() === header, 'header');
  const n = header.split('\t').length;
  let prior = '';
  return lines.map(line => {
    const f = line.split('\t');
    check(f.length === n && f[0] > prior && /hcsn/i.test(f[0]), 'name order or width');
    check(/^[a-zA-Z0-9_./-]+$/.test(f[0]), 'unexpected branch characters');
    prior = f[0];
    for (let i = 1; i < n; ++i) {
      check(/^[a-f0-9]{40}$/.test(f[i]) || (n === 3 && i === 1 && f[i] === '-'), 'SHA');
    }
    return f;
  });
}
function restore(base, changes) {
  const old = metadata(base), delta = metadata(changes);
  check(old.git_blob === '005150e8fcd5e58e19116538a9536aae319183c1', 'base Git object');
  check(old.sha256 === 'bdd2956ec74e7e87a9385fc62420688e0e92a76dac50305ef5d049168434f09a', 'base digest');
  check(delta.sha256 === 'd8b925e3a6bce6fe89fd9715a377b71efb8003436b9e6c100c2b1159889c1b3b', 'delta digest');
  const refs = new Map(rows(base, 'branch\tcommit'));
  const before = refs.size;
  check(before === 264 && new Set(refs.values()).size === before, 'old heads');
  let moved = 0, added = 0;
  for (const [name, prior, next] of rows(changes, 'branch\tbefore\tafter')) {
    if (prior === '-') {
      check(!refs.has(name), 'name already present');
      ++added;
    } else {
      check(refs.get(name) === prior && next !== prior, 'predecessor');
      ++moved;
    }
    refs.set(name, next);
  }
  const table = 'branch\tcommit\n' + [...refs.keys()].sort().map(k => k + '\t' + refs.get(k) + '\n').join('');
  const full = metadata(table), unique_heads = new Set(refs.values()).size;
  check(moved === 4 && added === 1 && refs.size === 265 && unique_heads === 265, 'counts');
  check(full.sha256 === 'faf06e184598ae632468812683f4954e389b861e3fd37d95292ef0ff5aa64215', 'snapshot digest');
  check(full.git_blob === '3abfe5792e678812619487535d40165aec806562', 'computed full Git blob');
  return {table, summary: {before, unchanged: before - moved, moved, added, removed: 0,
    after: refs.size, unique_heads, old, delta, full}};
}

// Sparse exact reduction of a 4 x 1024 integer head. One row and one input
// coordinate may be nonzero. Three zero rows and the two zero anchors remain.
const Q = 1n << 24n, M = (Q + 24n) / 25n, D = 1024n;
const abs = n => n < 0n ? -n : n;
function floorDiv(n, d) { return n / d - (n % d < 0n ? 1n : 0n); }
function decide(score, active) {
  if (abs(score) > 4n * Q) return 'invalid';
  return active && score >= M ? 'select_0' : 'abstain';
}
function probe(w, x, bias, active) {
  const H = floorDiv(w + 32n, 64n), h = floorDiv(x + 2048n, 4096n);
  const R = w - 64n * H, r = x - 4096n * h;
  check(-32n <= R && R < 32n && -2048n <= r && r < 2048n, 'split');
  check(abs(H) <= 24000n && -32768n <= h && h < 32768n, 'narrow operands');
  const N = Q * bias + w * x, T = Q * bias + (H * h << 18n);
  const radius = 32n * (4096n * abs(h) + 2048n * D) + 64n * 2048n * abs(H);
  check(N - T === R * x + 64n * H * r && abs(N - T) <= radius, 'integer envelope');
  const exact = N / Q, lo = (T - radius) / Q, hi = (T + radius) / Q;
  check(lo <= exact && exact <= hi, 'score inclusion');
  const recheck = lo < -4n * Q || hi > 4n * Q || (active && hi > 0n && lo !== hi);
  const guarded = recheck ? decide(exact, active) : decide(lo === hi ? lo : 0n, active);
  check(guarded === decide(exact, active), 'decision');
  return {w, x, bias, active, lo, hi, coarse_score: T / Q, exact_score: exact,
    coarse: decide(T / Q, active), guarded, recheck};
}
function examples() {
  const masked = probe(1n, Q, 4n * Q, false), threshold = probe(-1n, Q, M, true);
  check(masked.coarse === 'abstain' && masked.guarded === 'invalid', 'masked example');
  check(threshold.coarse === 'select_0' && threshold.guarded === 'abstain', 'threshold example');
  let probes = 0, recomputed = 0, unguarded_disagreements = 0;
  for (const w of [-97,-96,-95,-65,-64,-63,-33,-32,-31,-1,0,1,31,32,33,63,64,65,95,96,97])
    for (const x of [-Q,Q])
      for (const rem of [-2049n,-2048n,0n,2047n,2048n])
        for (const center of [-4n * Q,0n,M,4n * Q])
          for (let offset = -2n; offset <= 2n; ++offset)
            for (const active of [false,true]) {
              const p = probe(BigInt(w), x + rem, center + offset, active);
              ++probes;
              if (p.recheck) ++recomputed;
              if (p.coarse !== p.guarded) ++unguarded_disagreements;
            }
  check(probes === 8400 && unguarded_disagreements > 0, 'sweep size');
  return {Q, M, dimension: D, masked, threshold, sweep: {probes, recomputed,
    unguarded_disagreements, guarded_disagreements: 0}};
}
const args = process.argv.slice(2);
check(!args.length || (args.length === 1 && args[0] === '--table'), 'usage: node branch11.cjs [--table]');
const read = name => fs.readFileSync(path.join(__dirname, name), 'utf8');
const {table, summary} = restore(read('hcsn_heads.tsv'), read('branch11_delta.tsv'));
const result = {schema: 'branch11/v1', source_ref: '555700258f7ea8d355527baa56e90ee109349629',
  scope: 'hepta-private-ci named HCSN branches, sequential observation', heads: summary,
  q24_sparse_cases: examples()};
const output = JSON.stringify(result, (_, v) => typeof v === 'bigint' ? v.toString() : v, 2) + '\n';
process.stdout.write(args.length ? table : output);
